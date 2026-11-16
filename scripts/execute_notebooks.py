"""Execute all guided notebooks in isolated kernels and save their outputs."""
import argparse
from pathlib import Path
import sys

import nbformat
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in-place", action="store_true", help="Save outputs in notebooks/ rather than outputs/executed/")
    arguments = parser.parse_args()
    target = ROOT / "outputs/executed"
    target.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        print(f"Executing {path.name}...", flush=True)
        notebook = nbformat.read(path, as_version=4)
        client = NotebookClient(notebook, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}})
        client.execute()
        nbformat.write(notebook, path if arguments.in_place else target / path.name)
        print(f"Completed {path.name}", flush=True)


if __name__ == "__main__":
    main()
