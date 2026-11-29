# TikTok Reach Lab - Technical Documentation

Updated 27 November 2026. Start locally with `python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --reload`. See the [runbook](DEPLOYMENT.md) for configuration and production serving.

## 1. Prediction problem

Predict unusually high **observed snapshot reach for video age** from publication-time content metadata. Compare published measurements with historical references and chart the growth of a single post when repeated readings are supplied. These analytics feed a creative plan and one next-post experiment. Optional Gemini interpretation can also inspect uploaded media. The reach model's target is defined by a single selected snapshot per post.

The sampled dataset may not represent ordinary TikTok uploads. Its relatively high view counts do not establish population prevalence. Model probabilities refer to this historical research task, not to a universal probability of becoming viral.

## 2. Target definition

For each post:

```text
age_days = (stats_time - create_time) / 86400 seconds
cutoff(band) = training 95th percentile of play_count in that age band
viral = 1 if observed play_count >= cutoff(band), otherwise 0
```

Age bands use days: `[0,1]`, `(1,7]`, `(7,30]`, `(30,90]`, `(90,180]`, `(180,365]`, `(365,infinity)`. At least 1,000 eligible training rows are required in a reference cohort. Unsupported/invalid records receive no label and are excluded from metric denominators, with coverage reported. Ties can yield slightly more than 5% training positives.

The top 5% rule is **within snapshot-age band**, not a global view-count threshold. A small-view video could qualify only if it exceeds its cohort cutoff; this shard does not substantiate that 100 views would be viral. No benchmark is invented for an unsupported cohort.

Broad age groups still contain residual maturity effects. Snapshot-age adjustment does not recover exact seven-day views or remove all period, creator, topic, and selection differences.

## 3. Snapshot integrity and point-in-time design

The trainer projects required columns from one or more Parquet shards and reads them in Arrow batches. All timestamp parsing is UTC. Missing or malformed publication, stats or collection times, negative age, invalid views, and missing IDs are excluded. Availability is `max(stats_time, collected_time)`. Invalid optional reaction counts become missing. The run report records per-shard hashes and counts at each step.

Repeated posts are resolved **after** applying a split's availability limit: select the latest stats snapshot available then, with collection time and source row as deterministic tie breakers. A later snapshot never replaces an earlier training snapshot. Conflicting publication times for the same ID stop training.

Default split:

| Partition | Publication window | Availability rule | Eligible posts |
| --- | --- | --- | ---: |
| Training | Before May 1, 2025 UTC | Available before May 1 | 229,665 |
| Validation | May 1 through May 31 UTC | Available before June 1 | 29,633 |
| Test | June 1 onward UTC | Use recorded observation | 33,237 |

All default split rows have supported age cohorts. These calendar dates were selected using timestamp coverage, before model evaluation. The abandoned publication-only 70/15/15 split had zero outcomes available at its February training boundary and was unsuitable for deployment simulation.

The validation partition is divided at its publication-time midpoint. Earlier validation rows fit sigmoid probability calibrators. Later validation rows select the candidate and choose the F1-maximizing decision threshold. A comparable incumbent changes only if a challenger gains at least 0.003 average precision with a Brier score increase of at most 0.0002. The paired validation interval resamples whole creators. Both halves' outcomes are available before the test period.

The selected model is not refit on validation/test. Test labels are used for post-selection reporting and diagnostics. The June 2025 research test was already inspected before this feature revision; it remains useful for a transparent historical comparison, but is not a fresh untouched evaluation. Revised candidates are selected using May validation only. Obtain a fresh independent evaluation period before making an improved-generalization claim.

## 4. Prediction-time feature policy

`src/features.py` defines the raw and engineered allowlists. No feature selection is performed on test data.

| Group | Features | Treatment |
| --- | --- | --- |
| Posting time | UTC cyclic hour/day, calendar month | Derived from supplied publication time |
| Video/audio | duration, music_duration, music_original | Content metadata |
| Caption | length, word count, missing flag, questions, mentions, URL flag; text vocabulary for text candidates | Deterministic statistics or training-fitted TF-IDF |
| Challenges | challenge count and parsed text for text candidates | JSON/list parser shared with inference |
| Tagged places | poi_category, poi_tt_type_name_super | Optional content context; not viewer geography |

The dataset does not include edit history. The analysis assumes caption, audio, duration, and tagged-place metadata reflect publication; this cannot be fully verified historically. Mutable creator badges, seller status, post settings, internal quality/taxonomy scores, and creator history are excluded from the initial model to reduce unverifiable timing assumptions.

All five engagement counts, raw identifiers, media URLs, collection/stats timestamps, snapshot ages, age cohorts, cutoffs, and target labels are excluded from predictors. Creator IDs are used only to report a new-creator test subgroup. No target encoding or history aggregation across future rows is performed.

`goal` and optional `audience` guide coaching only and never enter the classifier feature frame. File resolution/audio presence and Gemini observations do not become trained reach predictors. The classifier has no outcome-linked visual/audio embeddings.

## 5. Preprocessing, fitting, and calibration

Training-only preprocessing:

- Numeric: median imputation with empty columns retained, then standard scaling.
- Categorical: one-hot encoding, infrequent category grouping, at most 32 categories per raw field, unseen-category handling.
- Eight candidates: constant training-prevalence baseline, regularized logistic regression, random forest, histogram gradient boosting, caption/hashtag TF-IDF logistic regression, and three TF-IDF-plus-content-metadata logistic variants.
- Text candidates fit a training-only word vocabulary with unigrams/bigrams, `min_df=5`, `max_df=0.98`, at most 50,000 terms and sublinear term frequency. Text-only logistic uses `C=0.3`; combined variants use `C=0.3`, `1` and `3`.
- Combined text candidates retain content numeric/categorical fields but omit calendar month and hour/weekday features. Candidate selection compares each complete pipeline on the same validation-selection rows.
- Text design matrices are reused across regularization candidates rather than refitted repeatedly. Text candidates are skipped when training captions yield no usable vocabulary; the metadata-only candidates remain available.
- Random seeds: 42. Model parameters are explicit in `src/train.py`; software versions and configuration are saved with the artifact.
- No oversampling or outcome features are used. Histogram boosting disables internal random early-stopping validation.
- Logistic sigmoid calibration uses log-odds of raw probabilities on the dedicated calibration partition. The constant baseline remains uncalibrated.

The source shard is read with selected columns. All eligible records determine cutoffs. By default all 229,665 eligible training records fit classifiers; a development cap, if explicitly configured, is recorded.

### Descriptive creator reference

`metadata.creator_reference` is computed from eligible training outcomes before any development row cap. Each supported age band stores its sample size and view quantiles `p10/p25/p50/p75/p90/p95/p99`. Positive-view posts supply likes, comments, shares and saves per 1,000 views with `p25/p50/p75/p90` rate quantiles. Rates exclude missing, nonfinite or negative outcomes rather than treating them as zero.

Additional engagement references group posts by age band and view size: under 1,000; 1,000–9,999; 10,000–99,999; 100,000–999,999; and at least 1 million. These groups require at least 100 training posts. A report can fall back to the pooled supported age-band reference when a size group is too small. No follower count, creator-specific baseline, measured retention or growth trajectory is inferred. These outcome summaries are descriptive lookup evidence; they are excluded from classifier features.

Draft reports use a qualitative historical signal instead of a precise probability. Its ranges come from saved probability quantiles of the later-May validation-selection rows. This describes how the supplied metadata ranks in that historical research task; it does not evaluate the video's creative quality or establish future views. Missing signal metadata receives a limited-evidence fallback.

## 6. Actual results and interpretation

Run `9fa94beae61a` selected an ensemble of the previous caption and metadata model, a normalized caption-and-hashtag challenger and a metadata random forest. Candidates included nonlinear metadata, train-only token weighting and an ordinal ensemble. The selected ensemble uses a sigmoid fit on 14,816 earlier-May rows. On the 14,817 later-May rows, average precision rose from 0.15118 to 0.15423. The paired 95% creator-bootstrap interval for the gain was −0.00484 to +0.01069. Both Brier scores round to 0.04046.

The reused June research test has 33,237 posts and positive prevalence 0.08653. Average precision rose from 0.17646 to 0.17993 and ROC AUC rose from 0.64742 to 0.65508. Brier score moved from 0.07788 to 0.07782. At the current threshold of 0.13245, precision is 0.30038 and recall is 0.10883. At the previous threshold, precision was 0.24748 and recall was 0.14499. The UI displays holdout reliability by score group and an observed 95% Wilson interval for each group.

This improves historical ranking while retaining substantial errors and limited discrimination. It is not a fresh independent test because this research period was already inspected before the feature revision. A functioning service does not make the model ready for guaranteed or consequential predictions. Calibration plots and subgroup results must accompany interpretation. New-market/year performance is unverified. Test prevalence may drift away from 5% because its thresholds remain frozen.

`outputs/run/report.json` is authoritative for the current artifact. Other reports include model comparison, split coverage, age cutoffs, calibration bins, per-post test predictions, age/place/new-creator subgroup metrics, validation permutation importance, and example errors. AUC/AP are null for a single-class subgroup. Metrics distinguish average precision from trapezoidal PR area.

Permutation importance shuffles each engineered feature on a fixed validation sample and measures average-precision change. It is a predictive association diagnostic, not a causal explanation. No SHAP, feature-ablation study, or early-performance comparison is claimed as completed.

## 7. Software architecture

```text
Parquet -> data validation -> availability-filtered snapshot selection
        -> calendar splits -> training-only age cutoffs -> nullable labels
        -> shared feature builder -> training-only sklearn pipelines
        -> calibration -> validation selection -> locked test report
        -> versioned ModelBundle (pipeline + calibrator + cutoffs + metadata)
        -> FastAPI -> local browser interface / API clients
```

Modules include `config.py`, `data.py`, `features.py`, `evaluation.py`, `model.py`, `train.py`, `research.py`, `api.py`, `schemas.py`, `inference.py`, `media.py`, `tiktok.py`, `settings.py`, `http_limits.py`, `security.py` and `security_state.py`. `creator_analytics.py` builds deterministic reports and trusted fact sets; `creator_coach.py` defines the bounded interpretation schema, instructions and evidence validation. Notebooks call these modules instead of reimplementing label logic. The obsolete draft `src/virality_target.py` has been replaced by `src/data.py`; the empty `test.ipynb` was removed.

The buildless UI in `web/` uses shared CSS color/spacing/motion tokens, an inline SVG icon family, and local system fonts. `design-system.html` documents the same components. Client-side navigation supports URL fragments and browser history; forms preserve existing API payloads, reveal invalid optional fields, provide loading/error states and flag results when inputs change. Creator reports keep limitations visible and put detailed model evidence outside the main advice. Ordinary requests time out after 30 seconds; review requests allow up to five minutes. Reduced-motion preferences disable animated transitions and smooth result scrolling.

Artifact serialization uses joblib. Load only a trusted artifact generated by this pipeline, and keep the pinned runtime versions. The loader checks artifact schema and scikit-learn compatibility. Dataset and artifact SHA256 values identify the input and generated model. The run ID ties API evidence to the artifact.

## 8. API and operational behavior

The commerce extension adds `CommerceContext`, `CommerceSnapshot`, `PerformanceInput` and `CommerceAnalysisInput`. Commerce brief fields are excluded by `PredictionInput.as_frame()`. `POST /api/commerce-report` computes a local funnel report without a model dependency or external provider. `POST /api/benchmark` accepts optional commerce context while retaining the historical comparison contract for audience goals. `GET /api/strategies` and `GET /api/commerce-data` serve reviewed rules and dataset assessments; they do not browse or call Gemini.

`src/commerce.py` calculates ratios only with known nonzero denominators. Conditional Wilson ranges are descriptive and require independent one-outcome-per-exposure trials; repeated events need not satisfy that assumption. The server retains its measurement decision, uncertainty, metrics and primary outcome even when Gemini supplies the prose. Commerce priorities require an applicable curated rule ID and a valid server fact ID. Links are resolved from the registry. Review identities include commerce inputs and the dated strategy/prompt context; legacy stored identities remain intact. Research provenance and the negative validation-only text experiment are documented in [COMMERCE_RESEARCH.md](COMMERCE_RESEARCH.md).

`POST /api/predict` accepts validated publication metadata. Posting times must include timezone information and numeric inputs must be finite and bounded. The response includes the historical probability, frozen threshold, training prevalence, validation score quantiles, holdout calibration and evaluation scope.

`POST /api/benchmark` accepts views, age, optional engagement counts, up to 24 `prior_snapshots` and optional `watch` metrics. The response includes the frozen reach comparison when available and server-built growth and retention statistics. A comparison-only request for an unsupported cohort returns 422. Growth, watch and commerce reports can still show their supplied measurements. With at least three eligible recent intervals, the projection uses the median rate and its middle 50% spread for up to 24 hours.

`GET /api/model` serves artifact evidence. Liveness and readiness are separate; missing/incompatible models return 503 for readiness and prediction. Production writes accept a verified account session or API key; HTML/JS contain no provider secrets. JSON bodies are capped at 64 KiB; `/api/video` streams multipart input up to 50 MiB plus 64 KiB overhead into a temporary spooled file. Public deployment requires HTTPS and proxy limits aligned with each endpoint.

`/` serves the public landing page, whose main CTA opens `/login`. Google OIDC uses state, nonce, PKCE and server-side token validation; TikTok Web Login Kit uses browser-bound one-time state and server-side code exchange. Production sessions gate `/dashboard`, use secure HttpOnly cookies, expire after 12 hours and support logout. The private identity database stores token hashes and keyed account pseudonyms, without retaining provider tokens or raw subjects. Public `/privacy` and `/terms` pages use configured operator details. Local mode allows development access. See [security controls](SECURITY.md) for boundaries and limitations.

`GET /api/trends?market=PH` and `?market=TW` expose cached Google RSS and optional approved TikTok Business hashtag rankings with per-source timestamps and freshness. The server fetches each configured source every 600 seconds. It records bounded Google bucket observations across polls and matches fresh topics locally against the submitted brief. Feed updates preserve paid-review identities. See [source review](SOURCE_REVIEW.md).

`POST /api/video` measures a validated uploaded video with PyAV, derives the metadata signal using the shared inference service and builds a local `creator_report`. Optional consented Gemini interpretation receives the analysis and uploaded media. The local classifier has no trained pixel/audio features. `POST /api/inspect-link` validates TikTok URLs/redirects, retrieves available exact counts/publication time, invokes the benchmark when supported and builds the published-post creator report. It explicitly requests a user snapshot when retrieval is blocked. Optional consented Gemini link interpretation receives text analytics and caption, not linked media. `GET /api/capabilities` exposes limits and provider availability without keys. See [media/link contracts](MEDIA_AND_LINK_ANALYSIS.md).

Creator reports accept reach, engagement, saves, shares, product promotion, affiliate or seller goals and optional audience context. `POST /api/benchmark`, `POST /api/commerce-report`, `POST /api/inspect-link` and `POST /api/video` can include opt-in coaching. Each creative plan covers a hook, a retention format, an engagement technique and a sales technique when applicable. The server validates factual and sourced strategy IDs, selects the commerce measurement and retains the measured data.

Security state is stored in a private SQLite database: parameterized queries coordinate per-client/global rate counters, atomic Gemini reservations, daily attempt allowance and reusable results across restarts. A provider attempt requires the shared server key and consent. Page loads never invoke Gemini. New coaching identities include request kind, relevant analytics, goal/audience and model/prompt/principal context; legacy raw-video review records retain their original identities. Failed and interrupted reservations do not silently trigger another provider attempt. Preserve the state volume and use the documented operator CLI for deliberate retries. See [security scope and limits](SECURITY.md).

Native parsing/decoding runs in a child process with a 12-second parent deadline and Linux CPU/address-space bounds. The deployment adds proxy request/connection timeouts, resource limits, exact trusted forwarding addresses, host/origin validation and production schema disabling. Dependency auditing now runs in CI. These controls reduce resource/injection risks; they do not establish immunity to volumetric DDoS or arbitrary multimodal prompt injection. The LLM has no tools and its output cannot issue SQL, change model predictions, or execute application actions.

## 9. Verification and reproducibility

See README for pinned dependencies and commands. Tests cover timestamp availability, duplicate snapshot selection, target isolation, unsupported cohorts, allowlist invariance to outcomes, API validation/authentication/body limits, artifact round trip, readiness, and notebook hierarchy. All notebooks follow title, description, code, and interpretation in separate markdown/code cells.

Full notebooks can be executed through `scripts/execute_notebooks.py`. Notebook 04 defaults to inspecting the saved artifact; intentional retraining is explicit. Exact metrics can vary with dependency/platform changes; use the saved manifest and pinned versions when comparing.

Engineering references: [scikit-learn leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html), [time-ordered validation](https://scikit-learn.org/stable/modules/cross_validation.html), and [FastAPI container deployment](https://fastapi.tiangolo.com/deployment/docker/). The project adds explicit label-availability filtering rather than relying on chronological row ordering alone.
