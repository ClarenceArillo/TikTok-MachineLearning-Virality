"""Metrics and reports with explicit single-class handling."""
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score, brier_score_loss, confusion_matrix, f1_score,
    log_loss, precision_score, recall_score, roc_auc_score,
)


def metrics(labels, probabilities, threshold=.5):
    labels = np.asarray(labels, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    if len(labels) == 0:
        return {"rows": 0}
    decisions = probabilities >= threshold
    two_classes = len(np.unique(labels)) == 2
    top_count = max(1, int(np.ceil(len(labels) * .05)))
    prevalence = float(labels.mean())
    top_rate = float(labels[np.argsort(-probabilities, kind="stable")[:top_count]].mean())
    return {
        "rows": len(labels), "prevalence": prevalence,
        "average_precision": float(average_precision_score(labels, probabilities)) if two_classes else None,
        "roc_auc": float(roc_auc_score(labels, probabilities)) if two_classes else None,
        "brier": float(brier_score_loss(labels, probabilities)),
        "log_loss": float(log_loss(labels, probabilities, labels=[0, 1])),
        "precision": float(precision_score(labels, decisions, zero_division=0)),
        "recall": float(recall_score(labels, decisions, zero_division=0)),
        "f1": float(f1_score(labels, decisions, zero_division=0)),
        "threshold": float(threshold), "top_5_percent_precision": top_rate,
        "top_5_percent_lift": top_rate / prevalence if prevalence else None,
        "confusion_matrix": confusion_matrix(labels, decisions, labels=[0, 1]).tolist(),
    }


def calibration_table(labels, probabilities):
    frame = pd.DataFrame({"label": np.asarray(labels, dtype=int), "probability": probabilities})
    frame["bin"] = pd.cut(frame["probability"], np.linspace(0, 1, 11), include_lowest=True)
    return frame.groupby("bin", observed=True).agg(
        rows=("label", "size"), mean_probability=("probability", "mean"), observed_rate=("label", "mean"),
    ).reset_index().assign(bin=lambda data: data["bin"].astype(str))


def reliability_bins(labels, probabilities):
    """Equal-frequency held-out groups with descriptive 95% Wilson intervals."""
    frame = pd.DataFrame({"label": np.asarray(labels, dtype=int), "probability": probabilities})
    frame["group"] = pd.qcut(frame["probability"], q=10, labels=False, duplicates="drop").fillna(0)
    rows = []
    for _, group in frame.groupby("group", sort=True):
        size = len(group)
        observed = float(group["label"].mean())
        z = 1.959963984540054
        denominator = 1 + z * z / size
        center = (observed + z * z / (2 * size)) / denominator
        radius = z / denominator * np.sqrt(observed * (1 - observed) / size + z * z / (4 * size * size))
        scores = group["probability"]
        rows.append({"rows": size, "predicted": float(scores.mean()), "observed": observed,
                     "score_min": float(scores.min()), "score_max": float(scores.max()),
                     "observed_interval_95": [max(0., center - radius), min(1., center + radius)]})
    return rows


def paired_precision_interval(labels, candidate, incumbent, creators, seed, repeats=400):
    """Resample creators together because one creator may have several posts."""
    labels = np.asarray(labels, dtype=int)
    _, cluster = np.unique(creators, return_inverse=True)
    size = int(cluster.max()) + 1
    rng = np.random.default_rng(seed)
    differences = []
    for _ in range(repeats):
        counts = np.bincount(rng.integers(size, size=size), minlength=size)[cluster]
        if np.unique(labels[counts > 0]).size < 2:
            continue
        differences.append(average_precision_score(labels, candidate, sample_weight=counts)
                           - average_precision_score(labels, incumbent, sample_weight=counts))
    return np.quantile(differences, [.025, .975]).tolist() if differences else None
