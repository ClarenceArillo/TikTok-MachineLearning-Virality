"""Audits and reusable exploratory summaries for notebooks and reports."""
import json

import numpy as np
import pandas as pd
import pyarrow.parquet as parquet

from src.config import resolve
from src.data import OUTCOMES, prepare_records, read_dataset


def audit_dataset(path, output):
    path, output = resolve(path), resolve(output)
    output.mkdir(parents=True, exist_ok=True)
    source = parquet.ParquetFile(path)
    schema = pd.DataFrame({"column": source.schema_arrow.names, "dtype": [str(field.type) for field in source.schema_arrow]})
    nulls = dict.fromkeys(source.schema_arrow.names, 0)
    for batch in source.iter_batches(batch_size=20000):
        for name, column in zip(batch.schema.names, batch.columns):
            nulls[name] += column.null_count
    schema["null_count"] = schema["column"].map(nulls)
    schema["null_percent"] = 100 * schema["null_count"] / source.metadata.num_rows
    schema.to_csv(output / "schema_audit.csv", index=False)
    frame = read_dataset(path)
    prepared = prepare_records(frame)
    summary = {
        "rows": source.metadata.num_rows, "columns": len(source.schema_arrow),
        "unique_posts": int(frame["id"].nunique()), "repeated_post_rows": int(frame["id"].duplicated().sum()),
        "invalid_rows": int((~prepared["eligible"]).sum()),
        "first_published": str(prepared["create_time_dt"].min()),
        "last_published": str(prepared["create_time_dt"].max()),
        "first_available": str(prepared["available_time"].min()),
        "last_available": str(prepared["available_time"].max()),
        "age_days": prepared["snapshot_age_days"].describe().to_dict(),
    }
    (output / "data_audit.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    prepared[OUTCOMES + ["duration", "snapshot_age_days"]].describe(percentiles=[.01, .5, .95, .99]).to_csv(output / "numeric_audit.csv")
    return schema, summary


def group_summary(rows, field):
    eligible = rows.dropna(subset=["viral"])
    return eligible.groupby(field, dropna=False, observed=True).agg(
        rows=("viral", "size"), viral_rate=("viral", "mean"), median_views=("play_count", "median"),
    ).sort_values("rows", ascending=False)


def log_view_values(rows):
    return np.log1p(rows["play_count"])
