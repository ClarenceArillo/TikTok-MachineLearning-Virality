# TikTok Reach Lab

Review TikTok drafts and published performance, analyze product/affiliate metrics, and discover Philippine search trends. Built with FastAPI, a historical metadata model and optional Gemini advice.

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
| Design system | `/assets/design-system.html` |
| Privacy / terms | `/privacy`, `/terms` |
| API docs (local mode) | `/docs` |

Serve through FastAPI; opening HTML directly or using a static preview does not run application routes or authentication. Local mode permits workspace access without login. Google/TikTok buttons require provider credentials; production dashboard access requires a verified session.

Predictions require the trusted `models/virality.joblib` artifact. For a fresh checkout without it, install `requirements-dev.txt`, provide `dataset/train-00000-of-00010.parquet`, then run `python -m src.train --config configs/default.json`. Serving an existing artifact does not require the dataset.

## Features and configuration

- Review video drafts, inspect TikTok links, estimate historical reach, or enter analytics manually.
- Choose audience growth, product promotion, affiliate commission or Shop orders. Commerce reports use supplied counts; no sales predictor is trained.
- Browse/filter Google Trends PH topics and use a topic in a draft. Official RSS refreshes every ten minutes while the server runs. Fresh topics can inform relevant AI experiments; search trends do not verify TikTok styles or sounds.
- Optional Gemini reviews require server-side `GEMINI_API_KEY`, an available `GEMINI_MODEL`, `VIRALITY_API_KEY`, and explicit submission consent. Page loads and trend refreshes never call Gemini. Saved reviews may reuse earlier trend context.

Create a private root `.env` using [`.env.example`](.env.example) as a reference. Production also requires HTTPS, both OAuth clients, allowed hosts, controller/contact details and durable private state. Follow the [deployment runbook](doc/DEPLOYMENT.md).

## Evidence and documentation

The model supplies a limited historical signal, with no guarantee of views, sales or creative uplift. Dataset commercial-use rights and Philippine representativeness remain unverified. KuaiSearch, VideoAVE and MicroLens are excluded from active commerce recommendations. Automated TikTok Discovery access is not implemented.

The latest review recorded **90 Python tests**, DOM interaction checks and live local HTTP/feed checks passing. Real OAuth, live AI advice quality and desktop/mobile visual rendering remain unverified. Details and dates are in the [verification record](doc/VERIFICATION.md).

- [Deployment and configuration](doc/DEPLOYMENT.md)
- [Security, consent and AI cost controls](doc/SECURITY.md)
- [Product guide](doc/TikTok_Virality_Product_Engineering_Guide.md) and [technical implementation](doc/TikTok_Virality_Prediction_Technical_Documentation.md)
- [Media/link API contracts](doc/MEDIA_AND_LINK_ANALYSIS.md)
- [Data dictionary](doc/DATA_DICTIONARY.md), [current source review](doc/SOURCE_REVIEW.md) and [commerce research](doc/COMMERCE_RESEARCH.md)
