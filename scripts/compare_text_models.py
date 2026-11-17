"""Bounded validation-only challenger experiment; leaves the serving model intact."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json
import time

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from src.config import Config, resolve
from src.data import read_dataset, prepare_records, split_records, label_records
from src.evaluation import metrics
from src.features import build_content_features, make_multilingual_preprocessor
from src.model import ModelBundle, load_bundle, log_odds, sha256_file
from src.train import write_json


def main():
    started = time.monotonic()
    config = Config.load(resolve("configs/default.json"))
    champion = load_bundle(resolve(config.model))
    if sha256_file(resolve(config.dataset)) != champion.metadata["dataset_sha256"]:
        raise ValueError("The champion and challenger must use the same dataset")
    print("Preparing the same train/calibration/selection partitions; test labels are not read.", flush=True)
    splits = split_records(prepare_records(read_dataset(resolve(config.dataset))), config)
    training = label_records(splits.train, champion.cutoffs).dropna(subset=["viral"])
    validation = label_records(splits.validation, champion.cutoffs).dropna(subset=["viral"])
    midpoint = validation.create_time_dt.sort_values().iloc[len(validation) // 2]
    calibration = validation.loc[validation.create_time_dt < midpoint]
    selection = validation.loc[validation.create_time_dt >= midpoint]
    if len(training) != champion.metadata["fitted_rows"]:
        raise ValueError("Training population differs from the serving model")
    output = resolve("outputs/model_research")
    output.mkdir(parents=True, exist_ok=True)
    y = selection.viral.astype(int)
    with threadpool_limits(limits=4):
        incumbent = champion.predict(selection)
        results = [{"model": "serving_" + champion.metadata["selected_model"], **metrics(y, incumbent)}]
        print("Fitting training-only word + character TF-IDF.", flush=True)
        preprocessor = make_multilingual_preprocessor()
        design = preprocessor.fit_transform(build_content_features(training))
        calibration_design = preprocessor.transform(build_content_features(calibration))
        selection_design = preprocessor.transform(build_content_features(selection))
        winner = None
        for strength in (.1, .3):
            name = f"word_character_c{strength}"
            print(f"Fitting {name}: {design.shape}", flush=True)
            classifier = LogisticRegression(C=strength, solver="liblinear", max_iter=300, tol=.001, random_state=config.seed)
            classifier.fit(design, training.viral.astype(int))
            calibrator = LogisticRegression(C=1, random_state=config.seed)
            calibrator.fit(log_odds(classifier.predict_proba(calibration_design)[:, 1]), calibration.viral.astype(int))
            probabilities = calibrator.predict_proba(log_odds(classifier.predict_proba(selection_design)[:, 1]))[:, 1]
            scores = metrics(y, probabilities)
            results.append({"model": name, **scores})
            print(json.dumps({"candidate": name, "average_precision": scores["average_precision"], "brier": scores["brier"]}), flush=True)
            if winner is None or scores["average_precision"] > winner[0]["average_precision"]:
                winner = (scores, name, classifier, calibrator, probabilities)
        baseline = results[0]
        scores, name, classifier, calibrator, probabilities = winner
        gain = scores["average_precision"] - baseline["average_precision"]
        gate = gain >= .003 and scores["brier"] <= baseline["brier"] + .0002
        record = {
            "status": "candidate_available" if gate else "serving_model_retained",
            "serving_run_id": champion.metadata["run_id"], "dataset_sha256": champion.metadata["dataset_sha256"],
            "selection_rows": len(selection), "calibration_rows": len(calibration), "training_rows": len(training),
            "selection_policy": "Predeclared AP gain >= .003 and Brier degradation <= .0002 on May selection only. No test-driven tuning or automatic promotion.",
            "candidate": name, "average_precision_gain": gain, "comparison": results,
            "test_evaluated": False, "elapsed_seconds": round(time.monotonic()-started, 1),
            "scope": "Historical reach only; no Philippine commerce conversion labels are available.",
        }
        if gate:
            metadata = {**champion.metadata, "selected_model": name, "uses_caption_text": True,
                        "selection_metrics": scores, "candidate_only": True,
                        "validation_probability_quantiles": {f"p{p}": float(np.quantile(probabilities, p/100)) for p in (25,50,75,90)}}
            # Inherited holdout scores must never be attributed to the challenger.
            metadata.pop("test_metrics", None)
            metadata.pop("test_prevalence_baseline", None)
            joblib.dump(ModelBundle(Pipeline([("preprocess", preprocessor), ("model", classifier)]), calibrator, metadata, champion.cutoffs), resolve("models/text_challenger.joblib"), compress=3)
            record["artifact"] = "models/text_challenger.joblib"
        write_json(output / "comparison.json", record)
        print(json.dumps({k:v for k,v in record.items() if k != "comparison"}, indent=2), flush=True)


if __name__ == "__main__":
    main()
