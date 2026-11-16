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
