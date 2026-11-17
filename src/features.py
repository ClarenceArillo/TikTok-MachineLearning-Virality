"""Explicit publication-time content allowlist shared by training and serving."""
import json
import re

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer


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
CONTENT_NUMERIC_FEATURES = [
    name for name in NUMERIC_FEATURES
    if name not in {"month", "hour_sin", "hour_cos", "weekday_sin", "weekday_cos"}
]
CONTENT_FEATURES = ["caption_text"] + CONTENT_NUMERIC_FEATURES + CATEGORICAL_FEATURES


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


def build_content_features(frame):
    """Build publication-time text and metadata without reading observed outcomes."""
    result = build_features(frame)
    captions = frame["desc"].fillna("").astype(str).str.slice(0, 10000)
    tags = frame["challenges"].map(parse_challenges).map(lambda values: " ".join(str(value) for value in values))
    result["caption_text"] = captions + " " + tags
    return result


def make_content_preprocessor(text_only=False):
    """Learn vocabulary and feature scaling only when fitted on training records."""
    transformers = [("caption", TfidfVectorizer(
        ngram_range=(1, 2), min_df=5, max_df=.98, max_features=50000,
        sublinear_tf=True, strip_accents="unicode", dtype=np.float32,
    ), "caption_text")]
    if not text_only:
        transformers.extend([
            ("numeric", Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True)), ("scale", StandardScaler())]), CONTENT_NUMERIC_FEATURES),
            ("categorical", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30, max_categories=32, dtype=np.float32), CATEGORICAL_FEATURES),
        ])
    return ColumnTransformer(transformers, sparse_threshold=1.0)


def make_multilingual_preprocessor():
    """Character fragments cover spelling variants and non-space-separated scripts.

    This is an experimental publication-time representation, fitted on train only.
    It does not introduce commerce labels or turn reach into a conversion model.
    """
    base = make_content_preprocessor()
    base.transformers.append(("characters", TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), min_df=10, max_df=.98,
        max_features=40000, sublinear_tf=True, dtype=np.float32,
    ), "caption_text"))
    return base
