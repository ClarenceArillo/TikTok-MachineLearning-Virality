"""Reproducible point-in-time training, selection, evaluation, and packaging."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import uuid

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_curve
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from src.config import Config, resolve
from src.data import describe_splits, fit_cutoffs, label_records, prepare_records, read_dataset, split_records
from src.evaluation import calibration_table, metrics
from src.features import FEATURES, RAW_FEATURES, build_features, make_preprocessor
from src.model import ModelBundle, log_odds, sha256_file


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def make_candidates(seed):
    return {
        "prevalence": DummyClassifier(strategy="prior"),
        "logistic": LogisticRegression(max_iter=600, C=.2, random_state=seed),
        "random_forest": RandomForestClassifier(
            n_estimators=100, max_depth=14, min_samples_leaf=30, max_samples=.8,
            n_jobs=4, random_state=seed,
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=120, max_leaf_nodes=15, learning_rate=.08,
            l2_regularization=5, early_stopping=False, random_state=seed,
        ),
    }


def train(config):
    print("Loading selected Parquet columns and checking availability dates...", flush=True)
    dataset_path = resolve(config.dataset)
    raw = read_dataset(dataset_path)
    prepared = prepare_records(raw)
    splits = split_records(prepared, config)
    cutoffs = fit_cutoffs(splits.train, config.percentile, config.minimum_cohort)
    coverage = describe_splits(splits, cutoffs)
    train_rows = label_records(splits.train, cutoffs).dropna(subset=["viral"])
    validation = label_records(splits.validation, cutoffs).dropna(subset=["viral"])
    test = label_records(splits.test, cutoffs).dropna(subset=["viral"])
    if config.max_training_rows and len(train_rows) > config.max_training_rows:
        train_rows = train_rows.sample(config.max_training_rows, random_state=config.seed).sort_values("create_time_dt")
    midpoint = validation["create_time_dt"].sort_values().iloc[len(validation) // 2] if len(validation) else None
    calibration = validation.loc[validation["create_time_dt"] < midpoint] if midpoint is not None else validation
    selection = validation.loc[validation["create_time_dt"] >= midpoint] if midpoint is not None else validation
    for name, rows in [("train", train_rows), ("calibration", calibration), ("selection", selection), ("test", test)]:
        if len(rows) < 50 or rows["viral"].nunique() < 2:
            raise ValueError(f"{name} needs at least 50 supported records with both classes; inspect dates and cohort coverage")
    print(coverage.to_string(index=False), flush=True)
    train_features = build_features(train_rows)
    calibration_features = build_features(calibration)
    selection_features = build_features(selection)
    candidates, comparison = {}, []
    with threadpool_limits(limits=4):
        for name, classifier in make_candidates(config.seed).items():
            print(f"Fitting {name} on {len(train_rows):,} rows...", flush=True)
            pipeline = Pipeline([("preprocess", make_preprocessor()), ("model", classifier)])
            pipeline.fit(train_features, train_rows["viral"].astype(int))
            calibrator = None
            if name != "prevalence":
                raw_calibration = pipeline.predict_proba(calibration_features)[:, 1]
                calibrator = LogisticRegression(C=1, random_state=config.seed)
                calibrator.fit(log_odds(raw_calibration), calibration["viral"].astype(int))
            probabilities = pipeline.predict_proba(selection_features)[:, 1]
            if calibrator is not None:
                probabilities = calibrator.predict_proba(log_odds(probabilities))[:, 1]
            scores = metrics(selection["viral"], probabilities)
            comparison.append({"model": name, **scores})
            candidates[name] = (pipeline, calibrator, probabilities)
    best = max(comparison, key=lambda entry: (entry["average_precision"], -entry["brier"]))["model"]
    pipeline, calibrator, selection_probabilities = candidates[best]
    precision, recall, thresholds = precision_recall_curve(selection["viral"].astype(int), selection_probabilities)
    f1_values = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    decision_threshold = float(thresholds[int(np.argmax(f1_values))])
    run_id = uuid.uuid4().hex[:12]
    versions = {package: importlib.metadata.version(package) for package in ["scikit-learn", "pandas", "numpy", "pyarrow", "joblib"]}
    metadata = {
        "artifact_schema": 1, "run_id": run_id, "created_utc": datetime.now(timezone.utc).isoformat(),
        "selected_model": best, "decision_threshold": decision_threshold, "config": config.to_dict(),
        "versions": versions, "feature_fields": RAW_FEATURES, "engineered_features": FEATURES,
        "dataset_sha256": sha256_file(dataset_path), "dataset_bytes": dataset_path.stat().st_size,
        "raw_rows": len(raw), "raw_unique_posts": int(raw["id"].nunique()),
        "invalid_rows": int((~prepared["eligible"]).sum()), "fitted_rows": len(train_rows),
        "coverage": coverage.to_dict(orient="records"), "comparison": comparison,
        "cohorts": cutoffs.reset_index().astype({"age_band": str}).to_dict(orient="records"),
        "validation_calibration_rows": len(calibration), "validation_selection_rows": len(selection),
        "target": f"Training-derived top {100 * (1 - config.percentile):.6g}% observed views within snapshot-age band",
        "limitations": [
            "Historical single-snapshot benchmark; no follower counts or measured growth trajectories.",
            "Age cohorts are broad; age adjustment does not remove every source of confounding.",
            "Content metadata is assumed to reflect publication; edit history is unavailable.",
            "The selected sample is not established as representative of all TikTok uploads.",
            "Historical performance does not validate a new market, year, or creator population.",
        ],
        "training_duration_range": [float(train_rows["duration"].min()), float(train_rows["duration"].max())],
        "training_post_range": [str(train_rows["create_time_dt"].min()), str(train_rows["create_time_dt"].max())],
        "new_creator_test_rows": int((~test["user_id"].isin(train_rows["user_id"])).sum()),
    }
    bundle = ModelBundle(pipeline, calibrator, metadata, cutoffs)
    print(f"Selected {best}; evaluating locked test set...", flush=True)
    with threadpool_limits(limits=4):
        test_probabilities = bundle.predict(test)
    metadata["test_metrics"] = metrics(test["viral"], test_probabilities, decision_threshold)
    baseline_probability = float(train_rows["viral"].mean())
    metadata["test_prevalence_baseline"] = metrics(test["viral"], np.full(len(test), baseline_probability), decision_threshold)
    metadata["selection_metrics"] = metrics(selection["viral"], selection_probabilities, decision_threshold)
    output = resolve(config.output)
    output.mkdir(parents=True, exist_ok=True)
    coverage.to_csv(output / "split_coverage.csv", index=False)
    cutoffs.to_csv(output / "age_cutoffs.csv")
    pd.DataFrame(comparison).drop(columns="confusion_matrix").to_csv(output / "model_comparison.csv", index=False)
    calibration_table(test["viral"], test_probabilities).to_csv(output / "calibration.csv", index=False)
    predictions = test[["id", "create_time_dt", "age_band", "duration", "poi_category", "viral"]].copy()
    predictions["probability"] = test_probabilities
    predictions["predicted"] = (test_probabilities >= decision_threshold).astype(int)
    predictions["new_creator"] = ~test["user_id"].isin(train_rows["user_id"])
    predictions.to_csv(output / "test_predictions.csv", index=False)
    subgroup_records = []
    for field in ["age_band", "poi_category", "new_creator"]:
        for group, records in predictions.groupby(field, observed=True, dropna=False):
            subgroup_records.append({"field": field, "group": str(group), **metrics(records["viral"], records["probability"], decision_threshold)})
    pd.DataFrame(subgroup_records).drop(columns="confusion_matrix").to_csv(output / "subgroups.csv", index=False)
    errors = predictions.loc[predictions["viral"] != predictions["predicted"]].copy()
    errors["error_type"] = np.where(errors["predicted"].eq(1), "false_positive", "false_negative")
    errors.head(200).to_csv(output / "errors.csv", index=False)
    print("Computing validation permutation importance...", flush=True)
    importance_rows = selection_features.sample(min(2000, len(selection)), random_state=config.seed)
    with threadpool_limits(limits=4):
        importance = permutation_importance(
            pipeline, importance_rows, selection.loc[importance_rows.index, "viral"].astype(int),
            n_repeats=2, scoring="average_precision", random_state=config.seed, n_jobs=1,
        )
    pd.DataFrame({"feature": FEATURES, "importance": importance.importances_mean, "std": importance.importances_std}).sort_values(
        "importance", ascending=False,
    ).to_csv(output / "feature_importance.csv", index=False)
    model_path = resolve(config.model)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    staged = model_path.with_suffix(".tmp")
    joblib.dump(bundle, staged, compress=3)
    os.replace(staged, model_path)
    write_json(output / "report.json", metadata)
    write_json(output / "artifact_manifest.json", {"run_id": run_id, "model": config.model, "sha256": sha256_file(model_path)})
    print(f"Saved {model_path}\nTest metrics: {json.dumps(metadata['test_metrics'])}", flush=True)
    return bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/default.json")
    arguments = parser.parse_args()
    train(Config.load(arguments.config))


if __name__ == "__main__":
    main()
