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
    parser.add_argument("--notebook", action="append", help="Execute only this notebook filename; repeat for multiple files")
    arguments = parser.parse_args()
    target = ROOT / "outputs/executed"
    target.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    paths = [ROOT / "notebooks" / name for name in arguments.notebook] if arguments.notebook else sorted((ROOT / "notebooks").glob("*.ipynb"))
    if any(path.resolve().parent != (ROOT / "notebooks").resolve() or not path.is_file() for path in paths):
        parser.error("Choose an existing notebook filename inside notebooks/")
    for path in paths:
        print(f"Executing {path.name}...", flush=True)
        notebook = nbformat.read(path, as_version=4)
        client = NotebookClient(notebook, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}})
        client.execute()
        nbformat.write(notebook, path if arguments.in_place else target / path.name)
        print(f"Completed {path.name}", flush=True)


if __name__ == "__main__":
    main()
