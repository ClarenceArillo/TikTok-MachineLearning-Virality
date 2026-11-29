"""Verify the local artifact, API examples, and executed notebook evidence."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from contextlib import ExitStack
from dataclasses import replace


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
import httpx

from src.api import create_app
from src.config import Config, resolve
from src.model import load_bundle, sha256_file
from src.train import write_json
from src.security import SecuritySettings
from scripts.create_sample_video import make_sample_video


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", help="Also verify an already running service instead of an in-process app")
    arguments = parser.parse_args()
    config = Config.load(ROOT / "configs/default.json")
    output = resolve(config.output)
    manifest = json.loads((output / "artifact_manifest.json").read_text())
    model_path = resolve(config.model)
    bundle = load_bundle(model_path)
    if sha256_file(model_path) != manifest["sha256"] or bundle.metadata["run_id"] != manifest["run_id"]:
        raise ValueError("Artifact does not match the run manifest")
    notebook_results = []
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        notebook = json.loads(path.read_text(encoding="utf-8"))
        code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
        if not code_cells or any(cell.get("execution_count") is None for cell in code_cells):
            raise ValueError(f"Notebook has unexecuted code cells: {path.name}")
        if any(item.get("output_type") == "error" for cell in code_cells for item in cell["outputs"]):
            raise ValueError(f"Notebook contains an execution error: {path.name}")
        notebook_results.append({"notebook": path.name, "executed_code_cells": len(code_cells), "errors": 0})
    headers = {"X-API-Key": os.getenv("VIRALITY_API_KEY", "")}
    with ExitStack() as stack:
        if arguments.base_url:
            client = stack.enter_context(httpx.Client(base_url=arguments.base_url, headers=headers, timeout=30))
        else:
            state_directory = stack.enter_context(tempfile.TemporaryDirectory())
            security = replace(SecuritySettings.from_environment(), state_path=Path(state_directory) / "security.sqlite3")
            client = stack.enter_context(TestClient(create_app(model_path, security_settings=security), base_url="http://localhost", headers=headers))
        ready = client.get("/health/ready")
        ready.raise_for_status()
        if ready.json()["run_id"] != manifest["run_id"]:
            raise ValueError("Readiness has a different model run ID")
        for example, endpoint in [("prediction", "predict"), ("benchmark", "benchmark")]:
            payload = json.loads((ROOT / "examples" / f"{example}.json").read_text())
            response = client.post(f"/api/{endpoint}", json=payload)
            response.raise_for_status()
            result = response.json()
            if endpoint == "predict" and bundle.metadata.get("test_reliability") and not result["statistics"]["holdout_reliability"]:
                raise ValueError("Prediction is missing the saved calibration statistics")
            if endpoint == "benchmark" and payload.get("prior_snapshots"):
                growth = result["creator_report"]["statistics"]["growth"]
                if len(growth["points"]) != len(payload["prior_snapshots"]) + 1 or not growth.get("projection"):
                    raise ValueError("Benchmark example did not return its observed growth and scenario")
        landing = client.get("/")
        landing.raise_for_status()
        if "Make your next post" not in landing.text:
            raise ValueError("The public landing page is not being served")
        login = client.get("/login")
        login.raise_for_status()
        for path in ("/privacy", "/terms"):
            client.get(path).raise_for_status()
        dashboard = client.get("/dashboard")
        if dashboard.status_code == 303:
            if dashboard.headers.get("location") != "/login":
                raise ValueError("An anonymous workspace redirect did not lead to login")
        else:
            dashboard.raise_for_status()
        if client.get("/assets/index.html").status_code != 404:
            raise ValueError("A dashboard HTML asset is reachable outside its route guard")
        client.get("/assets/app.js").raise_for_status()
        client.get("/assets/analytics.js").raise_for_status()
        client.get("/assets/style.css").raise_for_status()
        client.get("/api/capabilities").raise_for_status()
        snapshot = {"url": "https://www.tiktok.com/@example/video/6718335390845095173", "goal": "saves", "snapshot": {"views": 10000, "age_days": 10, "shares": 20, "saves": 10, "comments": 5}}
        comparison = client.post("/api/inspect-link", json=snapshot)
        comparison.raise_for_status()
        if comparison.json()["snapshot_source"] != "user_supplied" or comparison.json()["status"] != "complete":
            raise ValueError("Explicit link snapshot was not compared correctly")
        published_report = comparison.json()["creator_report"]
        if published_report["mode"] != "published" or not published_report["priorities"] or len(published_report["priorities"]) > 3 or len(published_report["metrics"]) > 4:
            raise ValueError("Published creator report is missing actionable bounded analytics")
        with tempfile.TemporaryDirectory() as temporary:
            clip = make_sample_video(Path(temporary) / "clip.mp4")
            with clip.open("rb") as stream:
                video = client.post("/api/video", files={"video": ("clip.mp4", stream, "video/mp4")}, data={"context": json.dumps({"scheduled_at": "2026-11-16T18:00:00+08:00", "caption": "Synthetic software fixture"})})
            video.raise_for_status()
            if video.json()["media"]["duration"] != 3 or video.json()["creative_review"]["status"] != "not_requested":
                raise ValueError("Local video analysis did not return the expected measured duration/review status")
            draft_report = video.json()["creator_report"]
            if draft_report["mode"] != "draft" or not draft_report["priorities"] or not draft_report["next_test"]["change"] or len(draft_report["metrics"]) > 2:
                raise ValueError("Draft creator report did not provide a focused editing plan")
    report = {
        "run_id": manifest["run_id"], "artifact_checksum": "passed", "real_model_api_examples": "passed",
        "api_target": arguments.base_url or "in-process FastAPI app",
        "real_video_upload": "passed", "link_snapshot_comparison": "passed",
        "creator_reports": "passed: bounded metrics, prioritized actions, and one next experiment for drafts and published snapshots",
        "statistical_analytics": "passed: saved calibration statistics, repeated view counts, and the growth scenario",
        "live_gemini_request": "not requested; configure credentials and explicitly opt in to review",
        "notebooks": notebook_results,
        "browser_visual_check": "Not performed by this script; requires separate browser verification",
        "docker_build_and_run": "Not performed by this script; requires separate Docker build/run verification",
    }
    write_json(output / "verification.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
