"""Verify the local artifact, API examples, and executed notebook evidence."""
import argparse
import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
import httpx

from src.api import create_app
from src.config import Config, resolve
from src.model import load_bundle, sha256_file
from src.train import write_json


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
    client_context = httpx.Client(base_url=arguments.base_url, headers=headers, timeout=15) if arguments.base_url else TestClient(create_app(model_path), headers=headers)
    with client_context as client:
        ready = client.get("/health/ready")
        ready.raise_for_status()
        if ready.json()["run_id"] != manifest["run_id"]:
            raise ValueError("Readiness has a different model run ID")
        for example, endpoint in [("prediction", "predict"), ("benchmark", "benchmark")]:
            payload = json.loads((ROOT / "examples" / f"{example}.json").read_text())
            response = client.post(f"/api/{endpoint}", json=payload)
            response.raise_for_status()
        client.get("/").raise_for_status()
        client.get("/assets/app.js").raise_for_status()
        client.get("/assets/style.css").raise_for_status()
    report = {
        "run_id": manifest["run_id"], "artifact_checksum": "passed", "real_model_api_examples": "passed",
        "api_target": arguments.base_url or "in-process FastAPI app",
        "notebooks": notebook_results,
        "browser_visual_check": "Not performed by this script; requires separate browser verification",
        "docker_build_and_run": "Not performed by this script; requires separate Docker build/run verification",
    }
    write_json(output / "verification.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
