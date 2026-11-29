# Verification Record

## ETL, analytics and trends, 27 November 2026

| Check | Observed result |
| --- | --- |
| Training and artifact | Run `9fa94beae61a` processed 1,000,000 raw rows and fit 229,665 posts. The prior model and report were archived. The artifact checksum and readiness run ID matched. |
| Python tests | 96 passed, including cross-shard deduplication, Unicode feature parity, growth scenarios, watch metrics, evidence validation and market-specific trend matching. |
| Browser | Desktop and 390px mobile Chrome rendered growth and prediction plots. Verified the actual form submissions, source filter, Taiwan-to-draft handoff and zero automatic AI submissions. |
| HTTP and live feeds | Real model prediction, snapshot comparison, video upload and both Google RSS feeds succeeded. |
| Providers | Gemini and approved TikTok Discovery were tested with fixtures. The live Discovery connection awaits advertiser credentials. |

The paired creator-bootstrap interval for May average precision gain was −0.00484 to +0.01069. The reused June holdout showed improved average precision and lower threshold recall. See the [run report](../outputs/run/report.json).

## Follow-up review, 19 November 2026

- Existing regression suite: 83 tests passed. Seven new trend tests passed separately (90 total), covering response bounds, unsafe XML, redirects, stale data exclusion, market scope, citation validation, coalesced refreshes and paid-review identity stability.
- Updated DOM check passed trends navigation, topic filtering, transfer to draft, commerce forms, consent toggles and no automatic AI submissions.
- Actual local HTTP service returned 200 for landing/login/dashboard and fresh Google Trends PH data (10 topics). `/assets/index.html` returned 404. The landing CTA routes through login; dashboard exposes Home and Sign in. CSS/JS URLs are versioned against stale caches.
- Syntax and patch whitespace checks passed. Production auth tests passed in the regression suite. Provider credentials are absent, so live Google/TikTok OAuth was not exercised. No live Gemini submission was made.
- Browser inventory failed with unavailable access host and native app timeout. DOM checks do not establish desktop/mobile visual quality.
- VideoAVE, MicroLens and KuaiSearch were removed from active commerce recommendations. KuaiSearch files moved to ignored `dataset/excluded/kuaisearch_demo/`; its downloader was retired. See SOURCE_REVIEW.md for retained dataset provenance/rights limitations.
- Single-worker SQLite and deployment limits below still apply. No approved TikTok Discovery integration, alpha Google Trends API access, new PH sales corpus or live creative-style API is claimed.

The following records describe the 17 November 2026 revision of model run `0e302fb1763f`.

## Current model and creator-report revision

### Commerce extension, 17 November 2026

| Check | Observed result |
| --- | --- |
| Unit/API/security suite | 75 tests passed; includes nine commerce tests for goals, feature isolation, denominators/zero values, conditional intervals, source expiry, citation validation, provider reuse and manual endpoints |
| UI behavior | `scripts/verify_commerce_ui.cjs` passed against the actual HTML/JS using temporary jsdom: goal/brief visibility, commerce and video payloads, optional views/age, unknown versus zero, research references and no automatic AI submissions |
| Real-artifact smoke | Serving run/hash unchanged; UI/assets, strategies, dataset registry, local commerce report, commerce benchmark and metadata prediction succeeded in a temporary in-process service |
| Syntax | Python compile checks and `node --check web/app.js` passed |
| Model experiment | Two word/character challengers fit 229,665 training rows and used the original 14,816 calibration / 14,817 selection rows. AP 0.15027 / 0.14959 versus serving 0.15118; neither passed the predeclared gate. Serving model retained; test holdout not evaluated |
| External dataset audit | KuaiSearch publisher demo pinned to commit/hash; item, ranking and relevance tables contain 200 rows each. Ranking has 24 clicks and zero purchases; no conversion model fit |
| Provider scope | New commerce AI calls were exercised with mocks. No live Gemini request or independent PH conversion validation was performed |

The DOM checks verify interaction/payload behavior, not browser rendering, responsive geometry or real Gemini advice quality. See [commerce research](COMMERCE_RESEARCH.md), `outputs/model_research/comparison.json`, `outputs/research/commerce_dataset_audit.json` and `outputs/research/commerce_tests.txt` for this extension's evidence.

### Public experience, identity and consent revision, 17 November 2026

| Check | Observed result |
| --- | --- |
| Unit/API/security suite | 83 tests passed, including production dashboard/API gating, account-session logout, OAuth state/browser binding and expiry, Google PKCE/nonce handling, TikTok minimal identity, secure cookie flags and no persisted provider tokens/subjects |
| Consent control behavior | jsdom check passed: draft and published Gemini checkboxes stay operable when the provider is unavailable; checked consent is sent only on submit, can be withdrawn, and page load makes no provider request |
| Application smoke check | `scripts/verify_project.py` passed against model run `0e302fb1763f`, including landing, login/policy routes, dashboard gating, direct HTML-asset denial, API examples and real video/link flows |
| Dependency security | `pip-audit -r requirements.txt` reported no known vulnerabilities |
| Syntax and patch hygiene | `compileall` and `git diff --check` passed |
| Real provider login | Not exercised. Google and TikTok token/profile calls were mocked; real provider app registration, review and credentials are not configured in this workspace |
| Container deployment | Not run. Docker CLI is installed, but Docker Desktop's Linux engine was unavailable at verification time |
| Browser visual QA | Not run. DOM behavior passed; desktop/mobile rendering still needs a real browser check |

Production startup now fails closed until both OAuth clients, the public HTTPS origin, matching allowed host, controller name, privacy contact and strong API key are configured. The app's login identity is not a saved workspace, role system or per-account reporting database. The service remains a single-worker SQLite deployment; shared transactional infrastructure is required before replicas. The operator must review the generated privacy notice and terms for the actual legal entity and business practices.

### Existing serving artifact

| Check | Observed result |
| --- | --- |
| Deliberate retraining | Eight candidates fit on 229,665 eligible training posts; `content_logistic_c03` selected on validation only |
| Train-only text preprocessing | Caption/hashtag TF-IDF vocabulary and inverse document frequencies fit on training; combined content candidates omit calendar month/hour/weekday |
| Calibration and selection | 14,816 early-May calibration rows; 14,817 later-May selection rows |
| Validation comparison | Average precision 0.15118 versus random forest 0.10201; selected-model ROC-AUC 0.72628 and Brier 0.04046 |
| Reused research evaluation | 33,237 June posts; AP 0.17646 versus prior 0.11519; ROC-AUC 0.64742 versus prior 0.57331; Brier 0.07788 |
| Creator reference | Training-only view and response-rate summaries for seven age bands and 20 age/view-size groups |
| Rollback copy | Previous artifact and report retained under ignored `outputs/archive/20261116T204311Z/` |

The revised candidate was chosen using validation rather than the June metrics. June was already inspected during earlier development, so this is a reused research evaluation, not an independent future-performance test. The model still has limited discrimination and substantial errors. The trained bundle and current manifest/report in `outputs/run/` are the source of truth for its identity.

## Previous deployment and security checks

The following completed checks were recorded for the previous artifact, run `7430e783df12`. They establish those observed results and are not evidence that a newly changed image or artifact has already passed a fresh deployment run.

| Check | Observed result |
| --- | --- |
| Real source audit | 1,000,000 records, 55 columns, 998,590 distinct posts; all 55 fields documented |
| Training | Four models fit/compared; random forest selected using validation only |
| Point-in-time boundaries | Training observations before May posts; validation observations before June test posts |
| Final evaluation | 33,237 test posts; AP 0.11519, prevalence 0.08653, ROC-AUC 0.57331 |
| Unit/API/security suite | 55 tests passed, including durable review reuse across restarts, atomic concurrent reservations/daily limits, SQL parameter safety, host/origin checks and forged-forwarding resistance |
| Notebook execution | Seven notebooks have executed outputs, 29 code cells, zero execution errors; new notebook 07 executed during this review |
| Notebook hierarchy | Every code cell has a preceding title/description and following markdown interpretation |
| Python and JavaScript syntax | `compileall` and `node --check web/app.js` passed |
| Dependencies | `pip check` passed; fresh-install dependency resolution passed |
| Artifact manifest | SHA256 and run ID verified against the local trained bundle |
| Local HTTP service | Readiness, metadata prediction, observed benchmark, and real MP4 upload returned successful real-model responses |
| Native video formats | MP4, MOV and WebM probes decoded a frame and returned measured properties |
| Live TikTok inspection | Official example post resolved with exact public-page counts and completed the age comparison; missing-count/unsafe-redirect paths tested with mocked responses |
| Gemini SDK | Client/options/schema validated locally; review success, failure, invalid timestamps and deletion failure tested using mocks |
| Linux Docker build | Image `tiktok-reach-lab` built successfully with pinned runtime dependencies |
| Container startup | Non-root `appuser`, read-only root filesystem, temporary /tmp, readiness healthy |
| Container contents | Source dataset excluded |
| Container HTTP checks | UI/assets, readiness, example prediction, observed benchmark, multipart MP4 analysis, and explicit link-snapshot comparison succeeded |
| Hardened proxy stack | Production-mode app behind Nginx passed metadata/video/link checks; wrong key401, foreign origin403, endpoint limit429 with Retry-After, production /docs404 |
| Restart persistence | Application container restart retained the endpoint rate limit through its named state volume |
| Provider cost controls | Same video/caption/model under a changed posting time and restarted app used one mocked provider call total; page refresh reads used zero provider calls |
| Dependency security audit | Patched web/async/.env dependencies; pip-audit checked 49 dependency records and reported zero known vulnerability entries |

For that previous run, the prediction example returned the same probability (approximately 0.07935) from the native Python service and Linux container. Its artifact SHA256 was `03e47d15b97e213f586cd19d640eda8d5bf08a3eec186a82bd0625920182cc4a`. Use the current artifact manifest for the new run's hash.

That earlier review replaced JSON-body buffering with streaming limits, added temporary video inspection and explicit provider cleanup, and pooled/cached TikTok retrieval. A local 25-repeat single-row forest comparison measured median 135.78 ms with four prediction jobs versus 126.29 ms with one, with identical probability. Those historical timings do not benchmark the newly selected model or establish a load-test guarantee.

## Verification limits

The browser access host was unavailable, so desktop/mobile visual rendering and real browser interaction were not inspected. DOM behavior, JavaScript delivery and the actual HTTP/API route behavior were checked. The application has not been published to an external host or tested under production load. Docker verification could not run because the local Linux engine was unavailable.

Earlier checks used mocked Gemini calls. The 19 November review made no live Gemini request, regardless of local credential availability. Provider mocks verify request/response handling and cleanup; they do not verify model access, API quota, or creative-review quality. TikTok public availability can vary by post, region and server environment; successful retrieval of one example does not establish access to every post.

The software checks do not establish strong predictive accuracy. The measured discrimination is modest, and historical calibration does not validate new-market or 2026 performance.

Security controls reduce application abuse; they do not establish immunity to DDoS or arbitrary prompt injection. TLS/public-edge protection and public load tests were not provisioned. Google/TikTok login now separates cached review text by keyed account pseudonym, but this revision does not provide saved user workspaces, roles or billing separation; SQLite state supports one app worker. Preserve the state volume to retain login state, rate limits and paid-review reuse. See [security controls and residual risks](SECURITY.md).

## Repeat the checks

```powershell
python -m unittest discover -s tests -v
python scripts/execute_notebooks.py --in-place
python scripts/verify_project.py
node --check web/app.js
powershell -File scripts/verify_container.ps1
```

The container verification script builds the image, starts a temporary loopback-only service on port 18080, checks API examples against the saved run, and removes its own test container. Current machine-readable notebook/artifact/API verification is saved at `outputs/run/verification.json`. Retraining produces a new run ID and requires a new verification record.
