"""Shared inference responses with no provider or upload dependencies."""
from bisect import bisect_left
import math

import pandas as pd

from src.data import AGE_EDGES, AGE_LABELS


def predict_metadata(payload, bundle):
    probability = float(bundle.predict(payload.as_frame())[0])
    warnings = [
        "Historical metadata estimate; the trained classifier uses content metadata rather than video pixels or sound.",
        "No follower counts or measured growth series are available to this model.",
    ]
    trained_start, trained_end = bundle.metadata["training_post_range"]
    if not pd.Timestamp(trained_start) <= payload.scheduled_at <= pd.Timestamp(trained_end):
        warnings.append("Posting date is outside the training period. Accuracy for this date or market is unverified.")
    missing = [name for name in ["music_duration", "poi_category", "poi_type"] if getattr(payload, name) is None]
    if missing:
        warnings.append("Some optional audio/place details are unspecified; trained missing-value handling is used.")
    model = bundle.metadata
    test_metrics = model.get("test_metrics", {})
    reliability = model.get("test_reliability", [])
    score_group = None
    if reliability and reliability[0]["score_min"] <= probability <= reliability[-1]["score_max"]:
        score_group = next(group for group in reliability if probability <= group["score_max"])
    statistics = {
        "training_baseline": model.get("training_positive_rate"),
        "selection_quantiles": model.get("validation_probability_quantiles", {}),
        "holdout_metrics": {key: test_metrics[key] for key in
                            ("rows", "prevalence", "average_precision", "roc_auc", "brier") if key in test_metrics},
        "holdout_reliability": reliability,
        "holdout_score_group": score_group,
        "evaluation_scope": model.get("evaluation_status"),
    }
    return {
        "historical_probability": probability, "threshold": bundle.metadata["decision_threshold"],
        "above_decision_threshold": probability >= bundle.metadata["decision_threshold"],
        "target": bundle.metadata["target"], "run_id": bundle.metadata["run_id"],
        "warnings": warnings, "missing_optional_fields": missing, "statistics": statistics,
    }


def benchmark_snapshot(payload, bundle):
    band_index = max(0, bisect_left(AGE_EDGES, payload.age_days) - 1)
    age_band = AGE_LABELS[band_index]
    if age_band not in bundle.cutoffs.index or not bool(bundle.cutoffs.loc[age_band, "supported"]):
        raise ValueError(f"Insufficient training reference for age band {age_band}")
    reference = bundle.cutoffs.loc[age_band]
    cutoff = float(reference["view_cutoff"])
    rates = {
        f"{name}_per_view": (getattr(payload, name) / payload.views if payload.views > 0 and getattr(payload, name) is not None else None)
        for name in ["likes", "comments", "shares", "saves"]
    }
    return {
        "age_band": age_band, "views": payload.views, "view_cutoff": cutoff,
        "reference_rows": int(reference["sample_size"]), "age_adjusted_viral": payload.views >= cutoff,
        "views_to_cutoff_ratio": payload.views / cutoff if cutoff > 0 and math.isfinite(cutoff) else None,
        "engagement_rates": rates, "run_id": bundle.metadata["run_id"],
        "interpretation": "Observed snapshot comparison with a historical training cohort; not a prediction or measured growth rate.",
    }
