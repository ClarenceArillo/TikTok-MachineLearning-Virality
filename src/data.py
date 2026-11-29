"""Data validation, snapshot selection, and point-in-time splits."""
from dataclasses import dataclass
from pathlib import Path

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
    for column in OUTCOMES:
        counts = pd.to_numeric(result[column], errors="coerce")
        if counts.isna().any() or counts.lt(0).any() or not np.isfinite(counts).all():
            counts = counts.where(counts.ge(0) & np.isfinite(counts))
        result[column] = counts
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
    validation_start, test_start = split_boundaries(config)
    conflicting = prepared.groupby("id")["create_time"].nunique()
    if (conflicting > 1).any():
        raise ValueError("Repeated post IDs disagree about publication time")
    return checked_splits(*(choose_snapshot(rows) for rows in partition_records(prepared, validation_start, test_start)))


def split_boundaries(config):
    validation_start, test_start = pd.Timestamp(config.validation_start), pd.Timestamp(config.test_start)
    if validation_start.tzinfo is None or test_start.tzinfo is None or validation_start >= test_start:
        raise ValueError("Split boundaries must be timezone-aware and validation_start < test_start")
    return validation_start, test_start


def partition_records(prepared, validation_start, test_start):
    created, available = prepared["create_time_dt"], prepared["available_time"]
    valid = prepared["eligible"]
    return (
        prepared.loc[valid & created.lt(validation_start) & available.lt(validation_start)],
        prepared.loc[valid & created.ge(validation_start) & created.lt(test_start) & available.lt(test_start)],
        prepared.loc[valid & created.ge(test_start)],
    )


def checked_splits(train, validation, test):
    for name, rows in zip(("train", "validation", "test"), (train, validation, test)):
        if len(rows) < 100:
            raise ValueError(f"Insufficient {name} records after point-in-time filtering: {len(rows)}")
    return Splits(train, validation, test)


def dataset_files(path):
    """Resolve a file, a Parquet directory, or a glob in deterministic order."""
    path = Path(path)
    if path.is_file():
        return [path]
    paths = sorted(path.glob("*.parquet") if path.is_dir() else path.parent.glob(path.name))
    files = [file for file in paths if file.is_file() and file.suffix.lower() == ".parquet"]
    if not files:
        raise ValueError(f"No Parquet files matched {path}")
    return files


def extract_splits(paths, config, *, batch_size=65536):
    """Read projected Arrow batches and retain only rows eligible for a split."""
    boundaries = split_boundaries(config)
    columns = ("train", "validation", "test")
    partitions = {name: [] for name in columns}
    identities = []
    audit = {"raw_rows": 0, "invalid_rows": 0, "after_time_boundaries": dict.fromkeys(columns, 0)}
    audit["missing_or_invalid_counts"] = dict.fromkeys(OUTCOMES, 0)
    for path in paths:
        source = parquet.ParquetFile(path)
        missing = set(REQUIRED_COLUMNS) - set(source.schema_arrow.names)
        if missing:
            raise ValueError(f"{path.name} is missing required columns: {sorted(missing)}")
        for batch in source.iter_batches(batch_size=batch_size, columns=REQUIRED_COLUMNS):
            prepared = prepare_records(batch.to_pandas())
            prepared["source_row"] += audit["raw_rows"]
            audit["raw_rows"] += len(prepared)
            audit["invalid_rows"] += int((~prepared["eligible"]).sum())
            identities.append(prepared[["id", "create_time"]])
            for name in OUTCOMES:
                audit["missing_or_invalid_counts"][name] += int(prepared[name].isna().sum())
            for name, rows in zip(columns, partition_records(prepared, *boundaries)):
                audit["after_time_boundaries"][name] += len(rows)
                if len(rows):
                    partitions[name].append(choose_snapshot(rows))
    if not identities:
        raise ValueError("The selected Parquet files contain no rows")
    identity = pd.concat(identities, ignore_index=True)
    repeated = identity.loc[identity["id"].duplicated(keep=False)]
    if repeated.groupby("id")["create_time"].nunique().gt(1).any():
        raise ValueError("Repeated post IDs disagree about publication time")
    audit["raw_unique_posts"] = int(identity["id"].nunique())
    audit["unavailable_before_split"] = audit["raw_rows"] - audit["invalid_rows"] - sum(audit["after_time_boundaries"].values())
    selected = []
    for name, batches in partitions.items():
        if not batches:
            raise ValueError(f"Insufficient {name} records after point-in-time filtering: 0")
        rows = choose_snapshot(pd.concat(batches, ignore_index=True)).reset_index(drop=True)
        selected.append(rows)
    audit["selected_snapshots"] = dict(zip(columns, map(len, selected)))
    return checked_splits(*selected), audit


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
