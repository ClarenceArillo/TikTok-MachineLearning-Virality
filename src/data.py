"""Data validation, snapshot selection, and point-in-time splits."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
import pyarrow.parquet as parquet

from src.features import RAW_FEATURES


OUTCOMES = ["play_count", "digg_count", "comment_count", "share_count", "collect_count"]
REQUIRED_COLUMNS = list(dict.fromkeys(["id", "user_id", "stats_time", "collected_time"] + RAW_FEATURES + OUTCOMES))
AGE_EDGES = [0, 1, 7, 30, 90, 180, 365, np.inf]
AGE_LABELS = ["0-1d", "1-7d", "7-30d", "30-90d", "90-180d", "180-365d", "365d+"]


def read_dataset(path):
    schema = parquet.read_schema(path)
    missing = set(REQUIRED_COLUMNS) - set(schema.names)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")
    return pd.read_parquet(path, columns=REQUIRED_COLUMNS)


def prepare_records(frame):
    result = frame.copy()
    result["create_time_dt"] = pd.to_datetime(result["create_time"], unit="s", utc=True, errors="coerce")
    result["stats_time_dt"] = pd.to_datetime(result["stats_time"], format="mixed", utc=True, errors="coerce")
    result["collected_time_dt"] = pd.to_datetime(result["collected_time"], format="mixed", utc=True, errors="coerce")
    result["available_time"] = result[["stats_time_dt", "collected_time_dt"]].max(axis=1)
    result["snapshot_age_days"] = (result["stats_time_dt"] - result["create_time_dt"]).dt.total_seconds() / 86400
    result["age_band"] = pd.cut(result["snapshot_age_days"], AGE_EDGES, labels=AGE_LABELS, include_lowest=True)
    result["play_count"] = pd.to_numeric(result["play_count"], errors="coerce")
    result["eligible"] = (
        result["id"].notna() & result["user_id"].notna() & result["create_time_dt"].notna()
        & result["stats_time_dt"].notna() & result["collected_time_dt"].notna()
        & result["snapshot_age_days"].ge(0) & result["play_count"].ge(0)
    )
    result["source_row"] = np.arange(len(result))
    return result


def choose_snapshot(rows, before=None):
    eligible = rows.loc[rows["eligible"]]
    if before is not None:
        eligible = eligible.loc[eligible["available_time"] < before]
    return (eligible.sort_values(["stats_time_dt", "collected_time_dt", "source_row"], kind="stable")
            .drop_duplicates("id", keep="last").sort_values(["create_time_dt", "id"], kind="stable"))


@dataclass
class Splits:
    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


def split_records(prepared, config):
    validation_start = pd.Timestamp(config.validation_start)
    test_start = pd.Timestamp(config.test_start)
    if validation_start.tzinfo is None or test_start.tzinfo is None or validation_start >= test_start:
        raise ValueError("Split boundaries must be timezone-aware and validation_start < test_start")
    conflicting = prepared.groupby("id")["create_time"].nunique()
    if (conflicting > 1).any():
        raise ValueError("Repeated post IDs disagree about publication time")
    train = choose_snapshot(prepared.loc[prepared["create_time_dt"] < validation_start], validation_start)
    validation = choose_snapshot(prepared.loc[
        prepared["create_time_dt"].ge(validation_start) & prepared["create_time_dt"].lt(test_start)
    ], test_start)
    test = choose_snapshot(prepared.loc[prepared["create_time_dt"] >= test_start])
    for name, rows in [("train", train), ("validation", validation), ("test", test)]:
        if len(rows) < 100:
            raise ValueError(f"Insufficient {name} records after point-in-time filtering: {len(rows)}")
    return Splits(train, validation, test)


def fit_cutoffs(train, percentile=.95, minimum_cohort=1000):
    stats = train.groupby("age_band", observed=True)["play_count"].agg(
        sample_size="size", view_cutoff=lambda values: values.quantile(percentile),
    )
    stats["supported"] = stats["sample_size"] >= minimum_cohort
    if not stats["supported"].any():
        raise ValueError("No snapshot-age cohort has enough training records")
    return stats


def label_records(rows, cutoffs):
    result = rows.copy()
    supported = cutoffs.loc[cutoffs["supported"], "view_cutoff"]
    result["view_cutoff"] = result["age_band"].astype(object).map(supported)
    labels = (result["play_count"] >= result["view_cutoff"]).astype("Int8")
    result["viral"] = labels.where(result["view_cutoff"].notna())
    return result


def describe_splits(splits, cutoffs):
    records = []
    for name in ["train", "validation", "test"]:
        rows = label_records(getattr(splits, name), cutoffs)
        records.append({
            "split": name, "eligible_rows": len(rows), "labeled_rows": int(rows["viral"].notna().sum()),
            "coverage": float(rows["viral"].notna().mean()), "positive_rate": float(rows["viral"].mean()),
            "first_published": str(rows["create_time_dt"].min()), "last_published": str(rows["create_time_dt"].max()),
            "latest_label_available": str(rows["available_time"].max()),
        })
    return pd.DataFrame(records)
