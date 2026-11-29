# TikTok Reach Lab

Review TikTok drafts, track published view growth, analyze product and affiliate metrics, and discover live topics in the Philippines and Taiwan. Built with FastAPI, a historical reach model and optional Gemini coaching.

## Run locally

Use Python **3.14**. From the project root, install dependencies once:

```powershell
python -m pip install -r requirements.txt
```

Start the app:

```powershell
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --reload
```

Open **http://127.0.0.1:8000/** for the landing page. Keep the terminal open; press **Ctrl+C** to stop. Alternatively, run `powershell -File scripts/start_local.ps1`. Use `--reload` only for development.

| Page | Path |
| --- | --- |
| Sign in | `/login` |
| Workspace | `/dashboard` |
| Trending topics | `/dashboard#trends` |
| Privacy / terms | `/privacy`, `/terms` |

Serve through FastAPI; opening HTML directly or using a static preview does not run application routes or authentication. Local mode permits workspace access without login. Google/TikTok buttons require provider credentials; production dashboard access requires a verified session.

Predictions require the trusted `models/virality.joblib` artifact. For a fresh checkout without it, install `requirements-dev.txt`, provide `dataset/train-00000-of-00010.parquet`, then run `python -m src.train --config configs/default.json`. Serving an existing artifact does not require the dataset.

Training reads required columns in Arrow batches, filters outcomes by availability, and selects one snapshot per post across files. The `dataset` setting accepts a Parquet file, directory, or glob such as `dataset/train-*.parquet`. Use `training_threads` to set the CPU budget. The run report records shard checksums, exclusions, candidate comparisons and calibration.

## Features and configuration

- **Quick estimate** charts your historical reach score against validation scores and shows how estimated rates compare with observed holdout rates.
- **Analyze my numbers** and **Review a TikTok post** chart repeated view counts. Add at least three earlier readings to see a short-horizon scenario when recent intervals support it. Add watch time and completion for better retention coaching.
- **Creative plans** propose a hook, a retention format and an engagement technique with one metric each. Commerce goals add a sales technique focused on the available product, order or commission data.
- **Trending topics** checks official Google RSS for the Philippines and Taiwan every ten minutes while the server runs. Each listing identifies its source, market and update time. Add `TIKTOK_DISCOVERY_ADVERTISER_ID` and `TIKTOK_DISCOVERY_ACCESS_TOKEN` for approved TikTok Business hashtag rankings. [TikTok Discovery documentation](https://business-api.tiktok.com/portal/docs?id=1825119032526849)
- Optional Gemini coaching uses the supplied analytics and relevant fresh topics. It requires server-side `GEMINI_API_KEY`, an available `GEMINI_MODEL`, `VIRALITY_API_KEY`, and explicit submission consent. Saved reviews may reuse earlier trend context.

Create a private root `.env` using [`.env.example`](.env.example) as a reference. Production also requires HTTPS, both OAuth clients, allowed hosts, controller/contact details and durable private state. Follow the [deployment runbook](doc/DEPLOYMENT.md).

## Evidence and documentation

Run `9fa94beae61a` trained on 229,665 of one million raw rows. The selected ensemble increased average precision from **0.15118 to 0.15423** on May validation and **0.17646 to 0.17993** on the reused June 2025 holdout. The validation estimate is uncertain and recall fell from 14.5% to 10.9% at the respective selected thresholds. Fresh market data is still needed for independent evaluation. [Run report](outputs/run/report.json)

The current verification covers 96 Python tests, desktop and mobile Chrome, the saved model through HTTP, and both live Google feeds. Gemini and TikTok Business Discovery were exercised with fixtures. [Verification record](doc/VERIFICATION.md)

- [Deployment and configuration](doc/DEPLOYMENT.md)
- [Security, consent and AI cost controls](doc/SECURITY.md)
- [Product guide](doc/TikTok_Virality_Product_Engineering_Guide.md) and [technical implementation](doc/TikTok_Virality_Prediction_Technical_Documentation.md)
- [Media/link API contracts](doc/MEDIA_AND_LINK_ANALYSIS.md)
- [Data dictionary](doc/DATA_DICTIONARY.md), [current source review](doc/SOURCE_REVIEW.md) and [commerce research](doc/COMMERCE_RESEARCH.md)
