# TikTok Reach Lab

An executable research pipeline and web application for **age-adjusted observed virality**. Train from the local TikTok Parquet shard, inspect temporal evaluation, estimate a draft's historical potential from metadata, and compare a published video's views with its age cohort.

## What "viral" means

A post is positive when its recorded views meet or exceed the **training-derived 95th percentile for its snapshot-age band**. Snapshot age is `stats_time - create_time`. This is relative observed reach, not a universal view threshold, audience-normalized reach, measured growth rate, or guaranteed future virality.

The app has two separate workflows:

- **Pre-publish estimate:** content metadata only; outcome counts are forbidden inputs.
- **Check performance:** recorded views and age compared with frozen training cohort cutoffs; engagement ratios are descriptive.

## Quick start (PowerShell)

Requires Python **3.14**, about 4 GB free RAM for the pipeline, and the local dataset. Run commands from the repository root. A trained artifact has been created on this machine; fresh checkouts must train it.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m src.train --config configs/default.json
.\.venv\Scripts\python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** for the application or **http://127.0.0.1:8000/docs** for the API. If your current Python already has the pinned dependencies, use `python` instead of the virtual-environment path. Serving alone needs only `requirements.txt` and the trained artifact, not the dataset.

For Linux/macOS, use `python3.14 -m venv .venv` and `.venv/bin/python` in place of the Windows executable.

## Data

Place the source shard at `dataset/train-00000-of-00010.parquet`. The file is not included in Git or the container and is never modified by the application. Source: [SFYuki/TikTok-10M](https://huggingface.co/datasets/SFYuki/TikTok-10M). The code's LICENSE does not establish rights to use or redistribute third-party data; review dataset provenance and terms before commercial use.

The supplied shard contains 1,000,000 records and 55 columns, with 998,590 unique post IDs. It has no follower counts or aligned video/audio payload. Repeated IDs are resolved within each split's availability window; they are not treated as a growth-series corpus.

## Reproducible workflow

```powershell
python -m src.train --config configs/default.json
python -m unittest discover -s tests -v
python scripts/execute_notebooks.py --in-place
python scripts/verify_project.py
```

The experiment reads the whole shard, then admits only records whose outcomes were available at the relevant boundary:

| Split | Published | Outcome available | Default eligible posts |
| --- | --- | --- | ---: |
| Train | Before 2025-05-01 UTC | Before 2025-05-01 UTC | 229,665 |
| Validation | May 2025 UTC | Before 2025-06-01 UTC | 29,633 |
| Test | From 2025-06-01 UTC | At its recorded snapshot | 33,237 |

Availability is the later of collection and stats times. Earlier training labels are available before any validation post, and validation labels before any test post. Calibration and selection use separate validation rows. Many source records are deliberately excluded because their labels were collected too late for these boundaries.

The default model is trained on **all eligible training posts**, not an arbitrary 20k sample. `max_training_rows` can explicitly cap classifier fitting for development; cutoffs still use the eligible training population and the cap is recorded in the artifact.

## Actual model evidence

The default real-data run selected random forest from a prevalence baseline, logistic regression, random forest, and histogram gradient boosting. On the 33,237-post test set:

| Measure | Value |
| --- | ---: |
| Average precision | 0.1152 |
| Positive prevalence | 0.0865 |
| ROC-AUC | 0.5733 |
| Precision at validation-selected threshold | 0.1509 |
| Recall at that threshold | 0.0994 |
| Top 5% ranking lift | 1.8079 |

This is **modest predictive performance**. The service works, but these results do not justify claims of highly accurate or guaranteed virality prediction. Actual run metadata, calibration, cohort cutoffs, errors, and subgroup results live in `outputs/run/`. New training overwrites the current run and artifact; preserve copies before starting a new experiment if you need historical comparisons.

## Notebooks

Every section follows **section title -> short description -> code -> results interpretation**. Interpretations are markdown paragraphs below code, not code comments or headings.

| Notebook | Purpose |
| --- | --- |
| `01_data_understanding.ipynb` | Full schema/null audit, repeated IDs, snapshot timing |
| `02_eda.ipynb` | Training-only exploratory analysis |
| `03_model_preparation.ipynb` | Point-in-time splits, target, feature alignment |
| `04_model_training.ipynb` | Training, calibration, selection, permutation importance |
| `05_model_evaluation.ipynb` | Saved test metrics, calibration, subgroups, errors |
| `06_software_and_deployment.ipynb` | Real-artifact API examples and input guards |

Notebook 04 loads the existing artifact by default. Set `RUN_TRAINING = True` to retrain deliberately. The execution script defaults to `outputs/executed/`; `--in-place` saves outputs in the notebooks. `scripts/build_notebooks.py` regenerates notebook source and clears outputs; do not run it if you want to preserve personal edits.

## API example

```powershell
$body = Get-Content examples/prediction.json -Raw
Invoke-RestMethod http://127.0.0.1:8000/api/predict -Method Post -ContentType 'application/json' -Body $body
$snapshot = Get-Content examples/benchmark.json -Raw
Invoke-RestMethod http://127.0.0.1:8000/api/benchmark -Method Post -ContentType 'application/json' -Body $snapshot
```

`GET /health/live` checks the process; `GET /health/ready` requires a compatible model. `GET /api/model` exposes model evidence. Set `VIRALITY_API_KEY` to protect prediction and benchmark requests with `X-API-Key`. The browser has an API-key field and does not persist it. Environment variables must be set in the process environment; `.env` files are not loaded automatically.

## Deployment

```powershell
docker build -t tiktok-reach-lab .
docker run --rm -p 127.0.0.1:8000:8000 tiktok-reach-lab
```

The image copies the local trusted artifact into a non-root serving container and excludes raw data. See [deployment instructions](doc/DEPLOYMENT.md) for environment configuration, health checks, public hosting, and rollback. Container execution requires Docker; Python/API/notebook verification does not establish that an image has been built on this machine.

`powershell -File scripts/verify_container.ps1` automates image build, read-only container startup on loopback port 18080, API verification, and test-container cleanup. A successful Linux container build and API smoke test have been completed for the current artifact; see [verification record](doc/VERIFICATION.md).

## Project structure and documentation

`src/` owns configuration, validation/splits, features, training, metrics, artifact loading, and API serving. `web/` contains a buildless browser UI. `tests/` covers temporal boundaries, target isolation, feature leakage, input guards, API behavior, and notebook structure. `configs/` contains the experiment configuration; `models/` contains generated artifacts.

- [Technical implementation](doc/TikTok_Virality_Prediction_Technical_Documentation.md)
- [Product and engineering scope](doc/TikTok_Virality_Product_Engineering_Guide.md)
- [Data dictionary and feature policy](doc/DATA_DICTIONARY.md)
- [Development instructions](doc/AI_AGENT_PROJECT_PROMPT.md)
- [Deployment runbook](doc/DEPLOYMENT.md)
- [Completed verification and limits](doc/VERIFICATION.md)

Video upload analysis, Gemini review, automatic TikTok scraping, growth forecasting, and Philippine/2026 validation are not implemented or supported by this dataset. They require separate data and engineering, and are not presented as existing product features.
