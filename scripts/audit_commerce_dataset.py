"""Download and audit the publisher's small KuaiSearch demo, never fit the reach model."""
import hashlib
import json
from pathlib import Path
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import ROOT
from src.train import write_json


def fetch(url, limit=300_000):
    with urlopen(Request(url, headers={"User-Agent": "ReachLab-dataset-audit"}), timeout=30) as response:
        content = response.read(limit+1)
    if len(content) > limit:
        raise ValueError("Demo exceeds its download bound")
    return content


def main():
    repo = "benchen4395/KuaiSearch"
    tree = json.loads(fetch(f"https://api.github.com/repos/{repo}/git/trees/main?recursive=1", 1_000_000))
    commit = tree["sha"]
    directory = ROOT / "dataset/external/kuaisearch_demo"
    directory.mkdir(parents=True, exist_ok=True)
    report = {"dataset": "KuaiSearch publisher demo", "repository": f"https://github.com/{repo}",
              "commit": commit, "accessed_on": datetime.now(ZoneInfo("Asia/Manila")).date().isoformat(), "license_declaration": "Publisher README badge: CC BY 4.0; retain attribution and confirm full release terms before redistribution.",
              "intended_use": "Assess query/product relevance and click/purchase schema for a separate commerce research model.",
              "not_supported": ["Philippines TikTok Shop conversion calibration", "Creative edit causal effects", "Joining anonymous Kuaishou users to TikTok IDs"], "files": []}
    for filename in ("items.jsonl", "rank.jsonl", "relevance.jsonl"):
        url = f"https://raw.githubusercontent.com/{repo}/{commit}/demo/{filename}"
        content = fetch(url)
        records = [json.loads(row) for row in content.decode().splitlines() if row.strip()]
        (directory / filename).write_bytes(content)
        keys = sorted({key for row in records for key in row})
        file_report = {"file": filename, "source": url, "sha256": hashlib.sha256(content).hexdigest(),
                       "bytes": len(content), "rows": len(records), "columns": keys}
        for key in ("is_clicked", "is_purchased"):
            labels = [row[key] for row in records if row.get(key) in (0,1)]
            if labels:
                file_report[key] = {"known_rows": len(labels), "positives": sum(labels), "demo_rate": sum(labels)/len(labels)}
        report["files"].append(file_report)
    write_json(ROOT / "outputs/research/commerce_dataset_audit.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
