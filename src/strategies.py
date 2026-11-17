"""Versioned source selection; browsing and paid provider work never happen here."""
from datetime import date
from functools import lru_cache
import json
from pathlib import Path

COMMERCE_GOALS = {"product_promotion", "affiliate", "seller"}


@lru_cache(maxsize=1)
def library():
    return json.loads(Path(__file__).with_name("strategy_library.json").read_text(encoding="utf-8"))


def strategy_pack(goal, market="PH", *, today=None):
    data = library()
    today = today or date.today()
    fresh = today <= date.fromisoformat(data["review_due"])
    rules = [item for item in data["strategies"] if goal in item["goals"] and (fresh or not item["trend_sensitive"])]
    ids = {key for rule in rules for key in rule["sources"]}
    return {"version": data["version"], "reviewed_on": data["reviewed_on"], "review_due": data["review_due"],
            "freshness": "reviewed" if fresh else "review_due", "live_trends": False, "market": market,
            "scope": data["scope"], "strategies": rules,
            "sources": [source for source in data["sources"] if source["id"] in ids]}


def sources_for(pack, strategy_ids):
    source_ids = {source for rule in pack.get("strategies", []) if rule["id"] in strategy_ids for source in rule["sources"]}
    return [item for item in pack.get("sources", []) if item["id"] in source_ids]


def dataset_registry():
    return json.loads(Path(__file__).with_name("commerce_datasets.json").read_text(encoding="utf-8"))
