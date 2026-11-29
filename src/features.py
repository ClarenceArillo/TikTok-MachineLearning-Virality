"""Explicit publication-time content allowlist shared by training and serving."""
import json
import re
import unicodedata

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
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
ENRICHED_NUMERIC = CONTENT_NUMERIC_FEATURES + [
    "plain_words", "unique_tags", "caption_exclamations", "caption_digits",
    "caption_emoji", "uppercase_share", "audio_to_video",
]
ENRICHED_CATEGORICAL = CATEGORICAL_FEATURES + ["duration_band", "caption_band", "tag_band", "audio_coverage_band"]
ENRICHED_FEATURES = ["story_text", "tag_text"] + ENRICHED_NUMERIC + ENRICHED_CATEGORICAL
HASHTAG = re.compile(r"#([\w\u0300-\u036f]+)")
MENTION_OR_LINK = re.compile(r"https?://\S+|www\.\S+|@[\w.]+", re.IGNORECASE)
EMOJI = re.compile(r"[\u2600-\u27bf\U0001f000-\U0001faff]")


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


def normalized_tags(caption, challenges):
    matches = HASHTAG.findall(caption)
    supplied = (str(value).strip().lstrip("#")[:100] for value in parse_challenges(challenges)[:50])
    return dict.fromkeys(tag for value in [*matches[:50], *supplied]
                         if (tag := unicodedata.normalize("NFKC", value).casefold()) and not any(char.isspace() for char in tag))


def build_enriched_features(frame):
    """Derive topical text and nonlinear metadata from the publication allowlist."""
    result = build_content_features(frame)
    captions = frame["desc"].fillna("").astype(str).str.slice(0, 10000)
    captions = captions.map(lambda value: unicodedata.normalize("NFKC", value))
    tags = [normalized_tags(caption, challenges) for caption, challenges in zip(captions, frame["challenges"])]
    result["tag_text"] = [" ".join(values) for values in tags]
    result["story_text"] = captions.str.replace(MENTION_OR_LINK, " ", regex=True).str.replace(HASHTAG, " ", regex=True)
    plain = result["story_text"].astype(object)
    result["plain_words"] = plain.str.count(re.compile(r"\b\w+\b"))
    result["unique_tags"] = list(map(len, tags))
    result["caption_exclamations"] = plain.str.count("!")
    result["caption_digits"] = plain.str.count(re.compile(r"\d"))
    result["caption_emoji"] = plain.str.count(EMOJI)
    result["uppercase_share"] = plain.str.count("[A-Z]") / plain.str.count("[A-Za-z]").clip(lower=1)
    result["audio_to_video"] = (result["music_duration"] / result["duration"]).clip(upper=8)
    for name, values, edges in [
        ("duration_band", result["duration"], [0, 7, 12, 20, 30, 45, 59, 61, 90, 180, np.inf]),
        ("caption_band", result["plain_words"], [-1, 0, 2, 5, 10, 20, 40, np.inf]),
        ("tag_band", result["unique_tags"], [-1, 0, 2, 5, 10, 20, np.inf]),
        ("audio_coverage_band", result["audio_to_video"], [0, .75, .98, 1.02, 1.5, 3, np.inf]),
    ]:
        result[name] = pd.cut(values, edges, labels=False).fillna(-1).astype(int).astype(str)
    return result


def make_enriched_preprocessor():
    numeric = Pipeline([
        ("impute", SimpleImputer(strategy="median", keep_empty_features=True)), ("scale", StandardScaler()),
    ])
    transformers = [
        ("story", TfidfVectorizer(ngram_range=(1, 2), min_df=4, max_features=75000,
                                  sublinear_tf=True, strip_accents="unicode", dtype=np.float32), "story_text"),
        ("tags", TfidfVectorizer(token_pattern=r"(?u)\S+", min_df=4, max_features=25000,
                                 sublinear_tf=True, dtype=np.float32), "tag_text"),
        ("numeric", numeric, ENRICHED_NUMERIC),
        ("categorical", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20,
                                      max_categories=40, dtype=np.float32), ENRICHED_CATEGORICAL),
    ]
    return ColumnTransformer(transformers, sparse_threshold=1.0, transformer_weights={"tags": .8})


def scale_tokens(matrix, weights):
    return csr_matrix(matrix).multiply(weights).tocsr()
