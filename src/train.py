"""Reproducible point-in-time training, selection, evaluation, and packaging."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import uuid
import shutil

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
from src.features import CONTENT_FEATURES, FEATURES, RAW_FEATURES, build_content_features, build_features, make_content_preprocessor, make_preprocessor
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


def creator_reference(training_rows):
    """Summarize outcomes from the training period for descriptive creator comparisons.

    These outcomes never enter the publication-time prediction feature matrix.
    """
    quantiles = {"p10": .10, "p25": .25, "p50": .5, "p75": .75, "p90": .9, "p95": .95, "p99": .99}
    metrics_by_column = {"likes": "digg_count", "comments": "comment_count", "shares": "share_count", "saves": "collect_count"}
    def engagement(rows):
        valid = rows.loc[rows["play_count"] > 0]
        result = {}
        for metric, column in metrics_by_column.items():
            rates = pd.to_numeric(valid[column], errors="coerce") / valid["play_count"] * 1000
            rates = rates.loc[np.isfinite(rates) & rates.ge(0)]
            if len(rates):
                result[metric] = {label: float(rates.quantile(value)) for label, value in quantiles.items() if label in {"p25", "p50", "p75", "p90"}}
        return result
    reference = {"version": 1, "scope": "historical_training_sample", "age_bands": {}, "view_size_edges": [0, 1000, 10000, 100000, 1000000, None], "view_size_labels": ["under_1k", "1k_10k", "10k_100k", "100k_1m", "1m_plus"], "engagement_groups": {}}
    for band, rows in training_rows.groupby("age_band", observed=True):
        reference["age_bands"][str(band)] = {"rows": len(rows), "views": {label: float(rows["play_count"].quantile(value)) for label, value in quantiles.items()}, "engagement_per_1000": engagement(rows)}
        sizes = pd.cut(rows["play_count"], [0, 1000, 10000, 100000, 1000000, np.inf], labels=reference["view_size_labels"], right=False, include_lowest=True)
        for size in reference["view_size_labels"]:
            group = rows.loc[sizes.eq(size)]
            if len(group) >= 100:
                reference["engagement_groups"][f"{band}|{size}"] = {"rows": len(group), "engagement_per_1000": engagement(group)}
    return reference


def train(config):
    print("Loading selected Parquet columns and checking availability dates...", flush=True)
    dataset_path = resolve(config.dataset)
    raw = read_dataset(dataset_path)
    prepared = prepare_records(raw)
    splits = split_records(prepared, config)
    cutoffs = fit_cutoffs(splits.train, config.percentile, config.minimum_cohort)
    coverage = describe_splits(splits, cutoffs)
    train_rows = label_records(splits.train, cutoffs).dropna(subset=["viral"])
    references = creator_reference(train_rows)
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
    candidates, comparison, candidate_failures = {}, [], {}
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
        content_train = build_content_features(train_rows)
        content_calibration = build_content_features(calibration)
        content_selection = build_content_features(selection)
        content_designs = {}
        for name, strength, text_only in [("caption_logistic", .3, True), ("content_logistic_c03", .3, False), ("content_logistic_c1", 1.0, False), ("content_logistic_c3", 3.0, False)]:
            print(f"Fitting {name} with training-only TF-IDF...", flush=True)
            if text_only not in content_designs:
                preprocess = make_content_preprocessor(text_only)
                try:
                    design_train = preprocess.fit_transform(content_train)
                except ValueError as error:
                    if not any(message in str(error) for message in ["empty vocabulary", "no terms remain", "max_df corresponds to < documents than min_df"]):
                        raise
                    content_designs[text_only] = None
                else:
                    content_designs[text_only] = (
                        preprocess, design_train, preprocess.transform(content_calibration),
                        preprocess.transform(content_selection),
                    )
            if content_designs[text_only] is None:
                candidate_failures[name] = "No supported caption vocabulary in training data"
                print(f"Skipping {name}: {candidate_failures[name]}", flush=True)
                continue
            preprocess, design_train, design_calibration, design_selection = content_designs[text_only]
            classifier = LogisticRegression(C=strength, solver="liblinear", max_iter=300, tol=.001, random_state=config.seed)
            classifier.fit(design_train, train_rows["viral"].astype(int))
            pipeline = Pipeline([("preprocess", preprocess), ("model", classifier)])
            calibrator = LogisticRegression(C=1, random_state=config.seed)
            calibrator.fit(log_odds(classifier.predict_proba(design_calibration)[:, 1]), calibration["viral"].astype(int))
            probabilities = calibrator.predict_proba(log_odds(classifier.predict_proba(design_selection)[:, 1]))[:, 1]
            comparison.append({"model": name, **metrics(selection["viral"], probabilities)})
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
        "training_positive_rate": float(train_rows["viral"].mean()),
        "validation_probability_quantiles": {f"p{percentile}": float(np.quantile(selection_probabilities, percentile / 100)) for percentile in [25, 50, 75, 90]},
        "uses_caption_text": best in {"caption_logistic", "content_logistic_c03", "content_logistic_c1", "content_logistic_c3"},
        "creator_reference": references,
        "evaluation_status": "Reused June 2025 research holdout; improvements selected using May validation only. Independent future validation is still required.",
        "versions": versions, "feature_fields": RAW_FEATURES,
        "engineered_features": ["caption_text"] if best == "caption_logistic" else CONTENT_FEATURES if best.startswith("content_") else FEATURES,
        "dataset_sha256": sha256_file(dataset_path), "dataset_bytes": dataset_path.stat().st_size,
        "raw_rows": len(raw), "raw_unique_posts": int(raw["id"].nunique()),
        "invalid_rows": int((~prepared["eligible"]).sum()), "fitted_rows": len(train_rows),
        "coverage": coverage.to_dict(orient="records"), "comparison": comparison,
        "candidate_failures": candidate_failures,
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
    print(f"Selected {best} using validation; evaluating reused research holdout...", flush=True)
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
    importance_source = content_selection if metadata["uses_caption_text"] else selection_features
    importance_rows = importance_source.sample(min(2000, len(selection)), random_state=config.seed)
    with threadpool_limits(limits=4):
        importance = permutation_importance(
            pipeline, importance_rows, selection.loc[importance_rows.index, "viral"].astype(int),
            n_repeats=2, scoring="average_precision", random_state=config.seed, n_jobs=1,
        )
    pd.DataFrame({"feature": importance_rows.columns, "importance": importance.importances_mean, "std": importance.importances_std}).sort_values(
        "importance", ascending=False,
    ).to_csv(output / "feature_importance.csv", index=False)
    model_path = resolve(config.model)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    if model_path.exists():
        archive = resolve("outputs/archive") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive.mkdir(parents=True, exist_ok=True)
        shutil.copy2(model_path, archive / model_path.name)
        previous_report = output / "report.json"
        if previous_report.exists():
            shutil.copy2(previous_report, archive / "report.json")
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
