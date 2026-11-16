"""Explicit publication-time content allowlist shared by training and serving."""
import json
import re

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


RAW_FEATURES = [
    "create_time", "duration", "desc", "challenges", "music_duration",
    "music_original", "poi_category", "poi_tt_type_name_super",
]
NUMERIC_FEATURES = [
    "duration", "music_duration", "hour_sin", "hour_cos", "weekday_sin",
    "weekday_cos", "month", "desc_missing", "caption_characters", "caption_words",
    "caption_questions", "caption_mentions", "caption_has_url", "challenge_count",
]
CATEGORICAL_FEATURES = ["music_original", "poi_category", "poi_tt_type_name_super"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def parse_challenges(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (list, tuple)):
        return list(value)
    if not isinstance(value, str) or not value.strip():
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return [part for part in re.split(r"[,;|]", value) if part.strip()]


def build_features(frame):
    missing = set(RAW_FEATURES) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing input fields: {sorted(missing)}")
    result = pd.DataFrame(index=frame.index)
    created = pd.to_datetime(frame["create_time"], unit="s", utc=True, errors="coerce")
    for name in ["duration", "music_duration"]:
        result[name] = pd.to_numeric(frame[name], errors="coerce").where(lambda values: values > 0)
    for prefix, values, period in [("hour", created.dt.hour, 24), ("weekday", created.dt.dayofweek, 7)]:
        result[f"{prefix}_sin"] = np.sin(2 * np.pi * values / period)
        result[f"{prefix}_cos"] = np.cos(2 * np.pi * values / period)
    result["month"] = created.dt.month
    caption = frame["desc"].fillna("").astype(str)
    result["desc_missing"] = frame["desc"].isna().astype(int)
    result["caption_characters"] = caption.str.len()
    result["caption_words"] = caption.str.split().str.len()
    result["caption_questions"] = caption.str.count(r"\?")
    result["caption_mentions"] = caption.str.count(r"@\w+")
    result["caption_has_url"] = caption.str.contains(r"https?://|www\.", case=False).astype(int)
    result["challenge_count"] = frame["challenges"].map(parse_challenges).map(len)
    for column in CATEGORICAL_FEATURES:
        result[column] = frame[column].fillna("UNKNOWN").astype(str).replace("", "UNKNOWN")
    result[NUMERIC_FEATURES] = result[NUMERIC_FEATURES].astype("float32")
    return result[FEATURES]


def make_preprocessor():
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scale", StandardScaler()),
    ])
    categorical = OneHotEncoder(
        handle_unknown="infrequent_if_exist", min_frequency=30,
        max_categories=32, sparse_output=False, dtype=np.float32,
    )
    return ColumnTransformer([
        ("numeric", numeric, NUMERIC_FEATURES),
        ("categorical", categorical, CATEGORICAL_FEATURES),
    ])
