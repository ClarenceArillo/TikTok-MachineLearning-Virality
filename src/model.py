"""Serializable prediction bundle and validated artifact loading."""
from dataclasses import dataclass
from pathlib import Path
import hashlib

import joblib
import numpy as np
import sklearn
from scipy.special import expit
from sklearn.base import BaseEstimator, ClassifierMixin

from src.features import build_content_features, build_enriched_features, build_features


def log_odds(probabilities):
    clipped = np.clip(probabilities, 1e-6, 1 - 1e-6)
    return np.log(clipped / (1 - clipped)).reshape(-1, 1)


@dataclass
class ModelBundle:
    pipeline: object
    calibrator: object
    metadata: dict
    cutoffs: object

    def transform_input(self, raw_rows):
        if self.metadata.get("feature_version") == "enriched":
            return build_enriched_features(raw_rows)
        if self.metadata.get("uses_caption_text", False):
            return build_content_features(raw_rows)
        return build_features(raw_rows)

    def predict(self, raw_rows):
        features = self.transform_input(raw_rows)
        probabilities = self.pipeline.predict_proba(features)[:, 1]
        if self.calibrator is not None:
            probabilities = self.calibrator.predict_proba(log_odds(probabilities))[:, 1]
        return probabilities


class ProbabilityBlend(ClassifierMixin, BaseEstimator):
    """Blend the log odds of fitted component classifiers on their shared input."""

    def __init__(self, estimators, weights):
        self.estimators = estimators
        self.weights = weights

    @property
    def classes_(self):
        return self.estimators[0].classes_

    def __sklearn_is_fitted__(self):
        return all(hasattr(estimator, "classes_") for estimator in self.estimators)

    def fit(self, features, labels):
        for estimator in self.estimators:
            estimator.fit(features, labels)
        return self

    def predict_proba(self, features):
        scores = np.column_stack([log_odds(estimator.predict_proba(features)[:, 1]).ravel() for estimator in self.estimators])
        probability = expit(scores @ self.weights)
        return np.column_stack([1 - probability, probability])


def load_bundle(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError("Model artifact missing. Run: python -m src.train --config configs/default.json")
    bundle = joblib.load(path)
    if not isinstance(bundle, ModelBundle) or bundle.metadata.get("artifact_schema") != 1:
        raise ValueError("Unsupported model artifact; retrain with this source version")
    if bundle.metadata["versions"]["scikit-learn"] != sklearn.__version__:
        raise ValueError("scikit-learn version differs from training; install pinned dependencies or retrain")
    return bundle


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
