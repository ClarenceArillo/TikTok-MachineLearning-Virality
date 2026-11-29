"""Reproducible point-in-time training, selection, evaluation, and packaging."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import uuid
import shutil

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer
from threadpoolctl import threadpool_limits

from src.config import Config, resolve
from src.data import dataset_files, describe_splits, extract_splits, fit_cutoffs, label_records
from src.evaluation import calibration_table, metrics, paired_precision_interval, reliability_bins
from src.features import (
    CONTENT_FEATURES, ENRICHED_FEATURES, FEATURES, RAW_FEATURES, build_enriched_features,
    make_content_preprocessor, make_enriched_preprocessor, make_preprocessor, scale_tokens,
)
from src.model import ModelBundle, ProbabilityBlend, load_bundle, log_odds, sha256_file


MINIMUM_AP_GAIN = .003
MAXIMUM_BRIER_INCREASE = .0002


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def make_candidates(seed, threads):
    return {
        "prevalence": DummyClassifier(strategy="prior"),
        "logistic": LogisticRegression(max_iter=600, C=.2, random_state=seed),
        "random_forest": RandomForestClassifier(
            n_estimators=100, max_depth=14, min_samples_leaf=30, max_samples=.8,
            n_jobs=threads, random_state=seed,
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


def selection_candidates(train_rows, calibration, selection, config, incumbent):
    train_features = build_enriched_features(train_rows)
    calibration_features = build_enriched_features(calibration)
    selection_features = build_enriched_features(selection)
    y_train = train_rows["viral"].to_numpy(dtype=int)
    y_calibration = calibration["viral"].to_numpy(dtype=int)
    y_selection = selection["viral"].to_numpy(dtype=int)
    candidates, comparison, failures = {}, [], {}

    def record(name, pipeline, version, raw_calibration=None, raw_selection=None, calibrator=None):
        if raw_selection is None:
            raw_selection = pipeline.predict_proba(selection_features)[:, 1]
        if name != "prevalence" and calibrator is None:
            if raw_calibration is None:
                raw_calibration = pipeline.predict_proba(calibration_features)[:, 1]
            calibrator = LogisticRegression(C=1, random_state=config.seed).fit(log_odds(raw_calibration), y_calibration)
        probabilities = raw_selection if calibrator is None else calibrator.predict_proba(log_odds(raw_selection))[:, 1]
        scores = metrics(y_selection, probabilities)
        comparison.append({"model": name, **scores})
        candidates[name] = (pipeline, calibrator, probabilities, version)
        print(f"  {name}: AP={scores['average_precision']:.5f} Brier={scores['brier']:.5f}", flush=True)

    def sparse_design(name, preprocess):
        try:
            design = preprocess.fit_transform(train_features, y_train)
        except ValueError as error:
            if not any(message in str(error).lower() for message in ("empty vocabulary", "no terms remain", "max_df corresponds")):
                raise
            failures[name] = "Insufficient publication-time vocabulary"
            return None
        return design, preprocess.transform(calibration_features), preprocess.transform(selection_features)

    def sparse_classifier(name, preprocess, matrices, strength, version, labels=None, scale=None):
        fit, cal, sel = matrices
        steps = [("preprocess", preprocess)]
        if scale is not None:
            steps.append(("token_weights", FunctionTransformer(scale_tokens, kw_args={"weights": scale})))
        classifier = LogisticRegression(C=strength, solver="liblinear", max_iter=300, tol=.0005, random_state=config.seed)
        classifier.fit(fit, y_train if labels is None else labels)
        pipeline = Pipeline([*steps, ("model", classifier)])
        if labels is None:
            record(name, pipeline, version, classifier.predict_proba(cal)[:, 1], classifier.predict_proba(sel)[:, 1])
        return pipeline

    with threadpool_limits(limits=config.training_threads):
        if incumbent is not None:
            raw_selection = incumbent.pipeline.predict_proba(incumbent.transform_input(selection))[:, 1]
            raw_calibration = incumbent.pipeline.predict_proba(incumbent.transform_input(calibration))[:, 1]
            version = incumbent.metadata.get("feature_version") or ("content" if incumbent.metadata.get("uses_caption_text") else "metadata")
            record("incumbent", incumbent.pipeline, version, raw_calibration, raw_selection, incumbent.calibrator)
        for name, classifier in make_candidates(config.seed, config.training_threads).items():
            print(f"Fitting {name} on {len(train_rows):,} rows...", flush=True)
            pipeline = Pipeline([("preprocess", make_preprocessor()), ("model", classifier)])
            pipeline.fit(train_features, y_train)
            record(name, pipeline, "metadata")
        for text_only, options in [(True, [("caption_logistic", .3)]),
                                   (False, [("content_logistic_c03", .3), ("content_logistic_c1", 1.0), ("content_logistic_c3", 3.0)])]:
            if incumbent is not None and not text_only:
                # One fresh legacy fit also covers changes in solver behavior from a pinned upgrade.
                options = options[:1]
            preprocess = make_content_preprocessor(text_only)
            matrices = sparse_design(options[0][0], preprocess)
            if matrices is not None:
                for name, strength in options:
                    sparse_classifier(name, preprocess, matrices, strength, "content")
        print("Building normalized story, hashtag and nonlinear metadata features...", flush=True)
        preprocess = make_enriched_preprocessor()
        matrices = sparse_design("enriched_content", preprocess)
        if matrices is not None:
            for name, strength in [("enriched_c008", .08), ("enriched_c025", .25), ("enriched_c06", .6)]:
                sparse_classifier(name, preprocess, matrices, strength, "enriched")
            fit = matrices[0]
            presence = csr_matrix(fit, copy=True)
            presence.data[:] = 1
            positive = np.asarray(presence[y_train == 1].sum(axis=0)).ravel()
            negative = np.asarray(presence.sum(axis=0)).ravel() - positive
            del presence
            ratio = np.log((positive + 2) / (y_train.sum() + 4)) - np.log((negative + 2) / ((1 - y_train).sum() + 4))
            weights = np.clip(.5 + np.abs(ratio), .5, 3).astype(np.float32)
            weighted = tuple(scale_tokens(matrix, weights) for matrix in matrices)
            sparse_classifier("enriched_token_weights", preprocess, weighted, .16, "enriched", scale=weights)
            del weighted
            thresholds = train_rows.groupby("age_band", observed=True)["play_count"]
            auxiliary = []
            for quantile in (.80, .98):
                cutoff = train_rows["age_band"].astype(object).map(thresholds.quantile(quantile))
                labels = train_rows["play_count"].ge(cutoff).to_numpy(dtype=int)
                if len(np.unique(labels)) == 2:
                    auxiliary.append(sparse_classifier("auxiliary", preprocess, matrices, .12, "enriched", labels=labels))
            if len(auxiliary) == 2:
                ensemble = ProbabilityBlend([candidates["enriched_c025"][0], *auxiliary], [.70, .15, .15])
                record("enriched_ordinal_blend", Pipeline([("model", ensemble)]), "enriched")
            del matrices
            eligible = [entry for entry in comparison if entry["model"].startswith("enriched_")]
            enriched = max(eligible, key=lambda entry: entry["average_precision"])["model"]
            base = "incumbent" if incumbent is not None else "content_logistic_c03"
            if base in candidates:
                for name, weights in [("content_blend", [.5, .5]), ("content_metadata_blend", [.45, .45, .10])]:
                    names = [enriched, base, "random_forest"][:len(weights)]
                    ensemble = ProbabilityBlend([candidates[key][0] for key in names], weights)
                    record(name, Pipeline([("model", ensemble)]), "enriched")
    return candidates, comparison, failures


def train(config):
    print("Loading selected Parquet columns and checking availability dates...", flush=True)
    paths = dataset_files(resolve(config.dataset))
    splits, audit = extract_splits(paths, config)
    shards = [{"file": path.name, "bytes": path.stat().st_size, "sha256": sha256_file(path)} for path in paths]
    dataset_hash = shards[0]["sha256"] if len(shards) == 1 else hashlib.sha256(
        json.dumps(shards, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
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
    model_path = resolve(config.model)
    incumbent = None
    if model_path.is_file():
        prior = load_bundle(model_path)
        comparable = all(prior.metadata.get("config", {}).get(field) == getattr(config, field)
                         for field in ("validation_start", "test_start", "percentile", "minimum_cohort", "max_training_rows", "seed"))
        if comparable and prior.metadata.get("dataset_sha256") == dataset_hash and len(selection) == prior.metadata.get("validation_selection_rows"):
            incumbent = prior
    candidates, comparison, candidate_failures = selection_candidates(train_rows, calibration, selection, config, incumbent)
    promotion = {"minimum_average_precision_gain": MINIMUM_AP_GAIN, "maximum_brier_increase": MAXIMUM_BRIER_INCREASE}
    ranked = sorted(comparison, key=lambda entry: (entry["average_precision"], -entry["brier"]), reverse=True)
    if incumbent is None:
        best = ranked[0]["model"]
        promotion["status"] = "no_comparable_incumbent"
    else:
        baseline = next(record for record in comparison if record["model"] == "incumbent")
        best = next((record["model"] for record in ranked
                     if record["average_precision"] - baseline["average_precision"] >= MINIMUM_AP_GAIN
                     and record["brier"] - baseline["brier"] <= MAXIMUM_BRIER_INCREASE), "incumbent")
        promotion.update({"incumbent_run_id": incumbent.metadata["run_id"], "incumbent_model": incumbent.metadata["selected_model"],
                          "incumbent_selection": baseline, "status": "retained" if best == "incumbent" else "promoted",
                          "highest_validation_ap": ranked[0]["model"]})
        challenger = next(record for record in ranked if record["model"] != "incumbent")
        promotion["best_challenger_ap_gain"] = challenger["average_precision"] - baseline["average_precision"]
        promotion["best_challenger_ap_gain_interval_95"] = paired_precision_interval(
            selection["viral"], candidates[challenger["model"]][2], candidates["incumbent"][2],
            selection["user_id"], config.seed,
        )
    pipeline, calibrator, selection_probabilities, feature_version = candidates[best]
    selected_model = incumbent.metadata["selected_model"] if best == "incumbent" else best
    engineered = {"enriched": ENRICHED_FEATURES, "content": CONTENT_FEATURES, "metadata": FEATURES}[feature_version]
    if best == "incumbent":
        engineered = incumbent.metadata.get("engineered_features", engineered)
    elif best == "caption_logistic":
        engineered = ["caption_text"]
    elif best.startswith("content_") and best.endswith("blend"):
        base_features = incumbent.metadata.get("engineered_features", CONTENT_FEATURES) if incumbent else CONTENT_FEATURES
        forest_features = FEATURES if best == "content_metadata_blend" else []
        engineered = list(dict.fromkeys([*engineered, *base_features, *forest_features]))
    precision, recall, thresholds = precision_recall_curve(selection["viral"].astype(int), selection_probabilities)
    f1_values = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    decision_threshold = float(thresholds[int(np.argmax(f1_values))])
    run_id = uuid.uuid4().hex[:12]
    versions = {package: importlib.metadata.version(package) for package in ["scikit-learn", "pandas", "numpy", "pyarrow", "joblib"]}
    metadata = {
        "artifact_schema": 1, "run_id": run_id, "created_utc": datetime.now(timezone.utc).isoformat(),
        "selected_model": selected_model, "decision_threshold": decision_threshold, "config": config.to_dict(), "promotion": promotion,
        "training_positive_rate": float(train_rows["viral"].mean()),
        "validation_probability_quantiles": {f"p{percentile}": float(np.quantile(selection_probabilities, percentile / 100)) for percentile in [25, 50, 75, 90]},
        "uses_caption_text": feature_version != "metadata", "feature_version": feature_version,
        "creator_reference": references,
        "evaluation_status": "Reused historical holdout. Candidates were selected on the preceding validation period. Independent future validation is still required.",
        "versions": versions, "feature_fields": RAW_FEATURES,
        "engineered_features": engineered,
        "dataset_sha256": dataset_hash, "dataset_bytes": sum(shard["bytes"] for shard in shards),
        "dataset_shards": shards, "etl": audit,
        "raw_rows": audit["raw_rows"], "raw_unique_posts": audit["raw_unique_posts"],
        "invalid_rows": audit["invalid_rows"], "fitted_rows": len(train_rows),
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
    print(f"Selected {selected_model} using validation; evaluating reused research holdout...", flush=True)
    with threadpool_limits(limits=config.training_threads):
        test_probabilities = bundle.predict(test)
    metadata["test_metrics"] = metrics(test["viral"], test_probabilities, decision_threshold)
    baseline_probability = float(train_rows["viral"].mean())
    metadata["test_prevalence_baseline"] = metrics(test["viral"], np.full(len(test), baseline_probability), decision_threshold)
    metadata["selection_metrics"] = metrics(selection["viral"], selection_probabilities, decision_threshold)
    metadata["test_reliability"] = reliability_bins(test["viral"], test_probabilities)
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
    importance_sample = selection.sample(min(2000, len(selection)), random_state=config.seed)
    importance_rows = bundle.transform_input(importance_sample)[engineered]
    with threadpool_limits(limits=config.training_threads):
        importance = permutation_importance(
            pipeline, importance_rows, importance_sample["viral"].astype(int),
            n_repeats=2, scoring="average_precision", random_state=config.seed, n_jobs=1,
        )
    pd.DataFrame({"feature": importance_rows.columns, "importance": importance.importances_mean, "std": importance.importances_std}).sort_values(
        "importance", ascending=False,
    ).to_csv(output / "feature_importance.csv", index=False)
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
