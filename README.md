# TikTok Reach Lab

A creator-focused video coaching application backed by a reproducible TikTok research pipeline. Upload a draft to plan an edit, or inspect a published link to understand its recorded reach and engagement. The app turns its analysis into a short report: what is working, what to improve first, and one change to test next.

## Creator workflows

The app provides these workflows:

- **Analyze a draft:** upload MP4/MOV/WebM, choose a goal, and optionally describe the intended audience. Local analysis provides a planning report; an optional Gemini review can examine the uploaded content and suggest specific edits.
- **Inspect a published TikTok:** compare recorded views with historical posts of a similar age and explain reactions per 1,000 views. Optional Gemini interpretation turns the available statistics and caption into a focused next-post experiment. If TikTok withholds counts, enter a same-time snapshot.
- **Check performance manually:** use recorded views, video age, and optional engagement counts without a link or cloud account.
- **Inspect model evidence:** examine the historical metadata model, validation results and limitations. Outcome counts are forbidden inputs to pre-publication prediction.

Choose reach, engagement, saves, shares, **product promotion**, **TikTok affiliate commission**, or **TikTok Shop orders**. Commerce goals open a product/buyer brief and default to the Philippines, with a selectable market and AI advice language. Audience and commerce context guide advice; they never become untrained prediction features. Link interpretation receives caption and counts; upload a file for scene-specific observations.

**Analyze my numbers** also accepts product impressions, clicks, orders, GMV, actual commission and spend. Its commerce analysis works without a video link, model inference or AI call. It shows the relevant denominators, missing measurements and a stage-specific experiment. GMV/spend is a descriptive ratio, not incremental ROAS or profit; rates are not labeled above/below market without a suitable baseline.

Commerce AI priorities must cite server facts and a rule from the dated [strategy library](src/strategy_library.json). Sources, dataset assessments and model evidence appear under **Research & sources**. The library was reviewed on **17 November 2026** and is due on **17 December 2026**; expired trend-sensitive rules are excluded. The Trending topics tab now provides live Google Trends PH search topics; creative-technique guidance remains separately sourced and dated. See the [research, decisions and dataset audit](doc/COMMERCE_RESEARCH.md) for primary sources and limitations.

The trained model supplies a limited historical signal, not a precise viral probability to act on. The creator report keeps technical scores and file properties out of the main advice. Model evidence and API compatibility fields remain available for research.

## What "viral" means in the research model

A post is positive when its recorded views meet or exceed the **training-derived 95th percentile for its snapshot-age band**. Snapshot age is `stats_time - create_time`. This is relative observed reach, not a universal view threshold, audience-normalized reach, measured growth rate, or guaranteed future virality.

## API security and Gemini cost controls

Refreshing the page makes no Gemini call. Gemini requires an explicit submission, opt-in consent, and a server access key. Saved results are reused after app restarts when the analysis inputs match; changed content, analytics or coaching context can be a new request. Keep the private state database to retain this protection. See the [request identity and retry rules](doc/SECURITY.md) before changing paid-work behavior.

Before a provider attempt, the app atomically reserves its identity and daily allowance in `state/security.sqlite3`. Completed results and failed/uncertain reservations persist. An interrupted attempt is never silently retried because Google may already have processed it. Preserve this private database or the deployment volume across restarts; deleting it removes prior-review protection. The app caps new Gemini attempts at **10 per UTC day**, with at most **4096 output tokens** per generation request. This is a call allowance, not a precise monetary spending limit.

Default request limits return **429 with Retry-After**: 60 API requests/minute/client, 600 total requests/minute, 6 video submissions/hour/client and 10 link inspections/minute/client. Cached requests still count toward these resource limits. Host/origin checks, keyed access for non-loopback clients, upload bounds, decoder process limits, parameterized SQLite statements, output validation, and safe text rendering are enforced. Public deployments need the included proxy configuration plus HTTPS and an upstream DDoS/WAF service; app rate limits cannot stop a flood saturating the network.

See [security controls, privacy and residual risks](doc/SECURITY.md) and [hardened deployment](doc/DEPLOYMENT.md). The shared server key identifies a private operator/team; this is not a tenant-isolated account system.

## Quick start (PowerShell)

Run `powershell -File scripts/start_local.ps1` and open **http://127.0.0.1:8000/** for the landing page. `/login` shows provider sign-in and `/dashboard` is the local workspace. Opening `web/index.html` directly or using a static preview server does not run the application routes or authentication. Restart an older server after changing Python code.

**Trending topics** reads official Google Trends Philippines RSS every ten minutes while the server runs. Fresh topics inform relevant opted-in AI experiments. Creative-technique guidance is separately sourced and dated; automatic TikTok Discovery access requires an approved Business API integration. See [current source review](doc/SOURCE_REVIEW.md), which supersedes earlier dataset candidates and statements that no live trend feed exists.

Requires Python **3.14**, about 4 GB free RAM for the pipeline, and the local dataset. Run commands from the repository root. A trained artifact has been created on this machine; fresh checkouts must train it.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m src.train --config configs/default.json
.\.venv\Scripts\python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** for the application or **http://127.0.0.1:8000/docs** for the API. If your current Python already has the pinned dependencies, use `python` instead of the virtual-environment path. Serving alone needs only `requirements.txt` and the trained artifact, not the dataset.

The workspace uses a shared warm-neutral design system with a terracotta primary action, larger form and result panels, optional-field disclosures, and reduced-motion support. Open **http://127.0.0.1:8000/assets/design-system.html** for the live palette, typography, spacing, and component reference. The UI remains buildless and uses no external fonts or icon dependencies.

For Linux/macOS, use `python3.14 -m venv .venv` and `.venv/bin/python` in place of the Windows executable.

## Data

The commerce extension includes an audited small publisher demo of [KuaiSearch](https://github.com/benchen4395/KuaiSearch), separate from model training. The 200-row ranking demo has 24 clicks and zero purchases, so it cannot train a purchase classifier. Other candidate datasets and the recommended authorized Philippine Shop/affiliate collection route are documented in [COMMERCE_RESEARCH.md](doc/COMMERCE_RESEARCH.md). No sales-prediction model or account import is claimed. Use `python scripts/audit_commerce_dataset.py` to reproduce the bounded demo audit and `examples/commerce_snapshot.json` as an example request to `/api/benchmark`. The independent `/api/commerce-report` accepts goal, commerce brief, commerce snapshot and optional `video_views`, without requiring age or historical reach inference.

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

Run `0e302fb1763f` selected caption/hashtag TF-IDF plus content-metadata logistic regression (`content_logistic_c03`) from eight candidates using validation only. On 14,817 later-May selection posts, average precision improved from the random-forest baseline's 0.1020 to 0.1512. The earlier 14,816 validation posts were used for calibration.

On the **previously inspected June research test** of 33,237 posts:

| Measure | Previous model | Current model |
| --- | ---: | ---: |
| Average precision | 0.1152 | 0.1765 |
| Positive prevalence | 0.0865 | 0.0865 |
| ROC-AUC | 0.5733 | 0.6474 |
| Precision at each validation-selected threshold | 0.1509 | 0.2475 |
| Recall at that threshold | 0.0994 | 0.1450 |
| Top 5% ranking lift | 1.8079 | 2.8787 |

The revised model improves historical ranking, but discrimination remains limited and many predictions are wrong. These are research comparisons on a reused test period, not independent proof of future accuracy. They do not justify precise view forecasts or guaranteed virality. Actual metadata, calibration, cohort cutoffs, errors and subgroup results live in `outputs/run/`. Training archives the previous artifact and report under ignored `outputs/archive/`; preserve the full run separately if you need every diagnostic output.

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
| `07_video_and_link_analysis.ipynb` | Real multipart video upload and reproducible blocked-link/manual-count workflow |

Notebook 04 loads the existing artifact by default. Set `RUN_TRAINING = True` to retrain deliberately. The execution script defaults to `outputs/executed/`; `--in-place` saves outputs in the notebooks. `scripts/build_notebooks.py` regenerates notebook source and clears outputs; do not run it if you want to preserve personal edits.

## API example

```powershell
$body = Get-Content examples/prediction.json -Raw
Invoke-RestMethod http://127.0.0.1:8000/api/predict -Method Post -ContentType 'application/json' -Body $body
$snapshot = Get-Content examples/benchmark.json -Raw
Invoke-RestMethod http://127.0.0.1:8000/api/benchmark -Method Post -ContentType 'application/json' -Body $snapshot
```

The landing page is `/`; the creator workspace is `/dashboard`. Local mode opens the workspace for development. Production mode requires a verified Google or TikTok session for the dashboard and browser API requests; programmatic clients may continue using `X-API-Key`. `GET /health/live` checks the process; `GET /health/ready` requires a compatible model. The server loads a repository-root `.env` without overriding existing environment variables; restart after changing settings.

## Secure account sign-in

Production sign-in uses server-side OAuth authorization-code flows. Google uses OpenID Connect, `state`, a one-time nonce and PKCE S256; the server verifies the ID-token signature and claims with Google's maintained authentication library. TikTok Login Kit web uses a one-time, browser-bound `state`, exchanges the code on the server, and verifies the account with TikTok's `user.info.basic` API. The app never receives account passwords or retains provider tokens/raw profile identifiers; a server-keyed pseudonymous account ID scopes review reuse. It issues an opaque HttpOnly, Secure, SameSite=Lax session with a 12-hour maximum lifetime. Sign-out revokes it. TikTok sign-in identifies the person only; it does not connect the account or retrieve private Shop data.

For production, register exact HTTPS callbacks in both provider consoles:

```text
https://YOUR_HOST/auth/callback/google
https://YOUR_HOST/auth/callback/tiktok
```

Set `APP_ENV=production`, `PUBLIC_BASE_URL` to the public HTTPS origin only (no path or trailing route), `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, the legal/business `CONTROLLER_NAME`, and a monitored `PRIVACY_CONTACT_EMAIL`. The deployment also requires `VIRALITY_API_KEY` with at least 32 characters and explicit `ALLOWED_HOSTS`. Production fails closed if either OAuth provider or the published controller/contact details are not configured. Put credentials in the platform's secret manager, not in the browser, Git, or a public `.env`. For local development, leave `APP_ENV=local`; sign-in buttons show provider setup state and the workspace remains local-only.

The public routes `/privacy` and `/terms` describe inputs, recipients, optional Gemini consent and state retention; the page templates are [privacy.html](web/privacy.html) and [terms.html](web/terms.html). Terms explain that predictions are estimates and product claims/disclosures remain the creator's responsibility. These pages help the operator communicate processing; they are not a legal-compliance certification. Before launch, the controller must verify the lawful basis, contact/DPO details where applicable, processor terms, actual retention, data-subject request path, market-specific ad rules and TikTok app approval.

## Video upload and Gemini setup

Install the updated dependencies, then create a local `.env` file using `.env.example` as a reference. Keep `VIRALITY_API_KEY` blank for an unprotected localhost session or set your own server access key. Configure Gemini separately:

```dotenv
GEMINI_API_KEY=your-google-ai-studio-api-key
GEMINI_MODEL=gemini-3.8-flash
VIRALITY_API_KEY=your-long-random-server-access-key
```

Select a video-capable model actually available to your API project; change `GEMINI_MODEL` if the example is unavailable. Your Google AI Pro/student subscription does not establish Gemini API quota or billing. Create a key and check your project's tier in [AI Studio](https://aistudio.google.com/apikey). Generate a separate server access key with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and save it as `VIRALITY_API_KEY`. In local mode, the app accepts it in Connection settings; production browser requests use the signed-in account session, while the API key stays in server configuration for programmatic access and Gemini authorization. Gemini requires that server access key plus the upload consent checkbox. Restart and refresh after changing settings.

Uploads are limited to **50 MiB, 180 seconds, and 3840 x 2160 pixels**. PyAV validates/decode-checks the actual contents; a renamed non-video is rejected. The trained classifier uses file duration and your caption/context, with the historical accuracy limits described above. It has no learned video embeddings. The creator report combines this limited signal with local checks; optional Gemini interpretation can use the uploaded content and analysis to suggest evidence-grounded edits. Neither a draft nor a Gemini review has observed audience outcomes. Local temporary uploads are closed/deleted after processing. Remote Gemini file deletion is attempted in a `finally` block, including on review failure; deletion failures are reported.

Review [Google's data terms](https://ai.google.dev/gemini-api/terms) for your API project's tier before opting in with private material. A missing key, rate limit, or failed review preserves the local creator report and returns an explicit review status.

Create a synthetic test clip with `python scripts/create_sample_video.py` and upload `outputs/demo-video.mp4`. No external service is contacted unless Gemini is explicitly selected.

## TikTok links

Open **Inspect TikTok link** and paste a full `https://www.tiktok.com/@creator/video/ID` URL or vm/vt share link. Retrieval checks supported TikTok hosts and each redirect, uses bounded pooled HTTP requests, and caches results for 60 seconds with their original observation timestamp. Exact counts and publication time are required for automatic age comparison; missing/abbreviated counts are never guessed or converted to zero. oEmbed supplies preview details, not verified performance counts. Blocked/private/deleted posts can require a manual same-time snapshot.

For the operator's authorized Display API integration, optionally set `TIKTOK_ACCESS_TOKEN` to a service-configured TikTok OAuth user token with `video.list`; the inspector tries the official Display API first. This is separate from Login Kit sign-in, which requests only `user.info.basic` and does not retain a user token. See [TikTok's query contract](https://developers.tiktok.com/doc/tiktok-api-v2-video-query/).

Optional Gemini interpretation receives the available caption and measured statistics, including the benchmark report. It does not download or watch the linked video. Use a file upload when you want advice on visible scenes, speech, pacing or the opening. A comparison describes this snapshot; record a second snapshot to measure later change.

Routes include `POST /api/video` (multipart file/context/consent), `POST /api/inspect-link` (URL, optional snapshot and optional consented interpretation), and `GET /api/capabilities` (limits/provider status without secrets). Details are in [media and link engineering](doc/MEDIA_AND_LINK_ANALYSIS.md).

## Deployment

```powershell
docker build -t tiktok-reach-lab .
docker run --rm -p 127.0.0.1:8000:8000 --env VIRALITY_API_KEY --mount source=reach-security-state,target=/app/state --read-only --tmpfs /tmp:rw,size=256m tiktok-reach-lab
```

The image copies the local trusted artifact into a non-root serving container and excludes raw data. See [deployment instructions](doc/DEPLOYMENT.md) for environment configuration, health checks, public hosting, and rollback. Container execution requires Docker; Python/API/notebook verification does not establish that an image has been built on this machine.

Set `VIRALITY_API_KEY` in the shell before the Docker command. The host `.env` is not automatically passed to Docker. The named state volume is required for restart-safe rate limits and review reuse. For a proxy, resource limits, private app networking and production settings, use `deploy/compose.yaml` as described in the runbook.

`powershell -File scripts/verify_container.ps1` automates image build, read-only container startup on loopback port 18080, API verification, and test-container cleanup. See the [verification record](doc/VERIFICATION.md) for completed runs and their model identities; rebuild after changing the artifact or application.

## Project structure and documentation

`src/` owns configuration, validation/splits, features, training, metrics, artifact loading, and API serving. `web/` contains a buildless browser UI. `tests/` covers temporal boundaries, target isolation, feature leakage, input guards, API behavior, and notebook structure. `configs/` contains the experiment configuration; `models/` contains generated artifacts.

- [Technical implementation](doc/TikTok_Virality_Prediction_Technical_Documentation.md)
- [Product and engineering scope](doc/TikTok_Virality_Product_Engineering_Guide.md)
- [Data dictionary and feature policy](doc/DATA_DICTIONARY.md)
- [Development instructions](doc/AI_AGENT_PROJECT_PROMPT.md)
- [Deployment runbook](doc/DEPLOYMENT.md)
- [Completed verification and limits](doc/VERIFICATION.md)
- [Video/Gemini/link contracts and review findings](doc/MEDIA_AND_LINK_ANALYSIS.md)

Growth forecasting, follower normalization, learned video-based virality probabilities, and Philippine/2026 model validation require additional outcome-linked data. The upload and Gemini review features do not establish those capabilities.
