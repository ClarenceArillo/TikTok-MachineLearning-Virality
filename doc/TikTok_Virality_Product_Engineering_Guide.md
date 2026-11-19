# TikTok Reach Lab - Product Engineering Guide

Updated 19 November 2026.

## Implemented product

A local, deployable application for creators deciding what to improve in their next video. Its main workflows answer:

1. What can I improve in this draft before publishing?
2. How is my published video's recorded reach and engagement performing against the available historical reference?
3. What should I keep, what should I change first, and how will I check that change on the next post?

The statistical model and frozen training reference produce the analytics. Gemini, when explicitly enabled, interprets that evidence and can examine an uploaded video to propose edits. A local report remains available without Gemini. The main result emphasizes a plain-language assessment, a few relevant measurements, strengths, prioritized actions, and one next-post experiment.

The dataset does not provide aligned media outcomes, follower counts, growth series, or a Philippine/2026 holdout. Its reference describes the sampled posts; it is not a creator's expected reach or an audience-normalized benchmark. Gemini suggestions do not modify the trained model's score and are not evidence that a particular edit will cause more views.

## User journeys

### Entry and discovery

The landing page at `/` routes its main CTA to `/login`. Unconfigured providers explain their setup status; local mode offers workspace access. Production requires a verified session for `/dashboard`. Workspace navigation includes Home, Sign in and authenticated sign-out. Privacy and terms remain public.

Trending topics fetches Google Trends PH RSS every ten minutes while the server runs, including without visitors. Users can filter topics, inspect their source and transfer a topic to a draft. Fresh topics can guide opted-in AI experiments with source citations. Search interest does not establish popular editing styles, sounds or purchase intent. Creative Center is linked for manual research; automated TikTok Discovery is not implemented.


### Commerce goals and analytical decisions

The Philippines-first extension adds product promotion, TikTok affiliate commission and TikTok Shop orders. Goal selection comes first and opens a product brief: supported benefit, buyer objection, offer, destination, market and AI advice language. Audience growth goals remain available. These are coaching inputs, never untrained prediction features.

Published reports use product impressions, clicks, attributed orders, GMV, actual commission and spend when supplied. They name denominators, preserve unknowns, expose uncertainty and choose a stage-specific test. They do not infer sales from likes or label rates against an absent Philippine baseline. **Analyze my numbers** supports local commerce analysis without a model, link or paid AI request; an unsupported historical age cohort does not prevent the separate commerce decision.

The AI receives a dated, sourced strategy pack and must cite valid strategy and fact IDs for every commerce priority. Sources and dataset assessments are visible under **Research & sources**. Expired forecast rules are suppressed. Google Trends PH RSS supplies live search topics. No authorized Shop importer or trained sales predictor is implemented. See [current source decisions](SOURCE_REVIEW.md). See [commerce research and implementation decisions](COMMERCE_RESEARCH.md).

### Draft review

Upload a supported video, add its caption and hashtags, choose a goal, and optionally describe the intended audience. Duration comes from the decoded file. The browser converts the proposed posting time to a timezone-aware timestamp. The server applies the same feature builder and fitted preprocessing used in training.

The local report identifies available planning signals and proposes a test; it does not claim observed audience response. Optional Gemini review receives the uploaded media and analysis and can ground edits in visible or audible content. Content-specific timestamps must be within the measured duration. The report should make the first useful action clear without requiring a creator to interpret a probability, classifier threshold, video codec, pixel dimensions, or model run ID.

A metadata-only form remains useful when the file is unavailable. Its advice has less evidence: it cannot see the opening, delivery, sound or editing. Dates outside the training period carry a warning. Optional missing model inputs use trained missing-value handling; no field is invented from an unrelated attribute.

Editing inputs marks an existing result as needing recalculation. Provider consent is separate from submitting local analysis. Loading states, a visible provider status and access-key guidance explain whether a local or AI-assisted report was produced. Failed provider work keeps the usable local report.

### Observed performance comparison

Paste a supported TikTok link. The app uses available exact public or authorized counts and publication time. If TikTok withholds them, enter views and age measured at the same snapshot, with optional likes, comments, shares and saves. Missing counts stay missing. The app identifies the source and observation time.

The report explains recorded reach relative to historical posts of a similar age. Engagement is described per 1,000 views and, where the stored reference supports it, compared with historical rates. An unavailable cohort or rate produces a limitation, never an invented benchmark. A standalone count, such as 50 saves, is more useful alongside its denominator and the creator's goal. Division by zero yields an unavailable rate.

Optional Gemini interpretation receives the available statistics, caption, goal, audience and local report. It does not watch the linked video. It may propose an opening or caption experiment, but must not claim a scene, pacing issue or retention drop was observed. Upload the actual file for content-specific observations.

Published counts describe what happened; they do not establish why. Do not diagnose weak retention, poor watch time, a weak opening, algorithm suppression, or a causal reason for reach from a snapshot. These outcomes never become pre-publication model inputs.

### Goals and next-post experiments

The supported goals are reach, engagement, saves and shares; reach is the default. Intended audience is optional context for wording and suggestions, not a trained audience feature. Advice focuses on the selected goal and limits competing changes.

Each next test names a concrete change, a metric to watch, and a success signal. For reach, compare views at the same post age and inspect the retention curve in TikTok Studio when available; the app does not retrieve that curve. For saves or shares, compare the corresponding rate per 1,000 views; the engagement experiment focuses on meaningful comments and their rate. Use several comparable posts and change one thing at a time. This is a practical learning loop, not a controlled causal experiment or guaranteed uplift forecast.

### Model evidence

Keep actual model selection results, temporal split coverage, cohort thresholds, test average precision, positive prevalence, Brier score and limitations in model evidence. The main creator report should not turn a weak historical score into a precise prediction of views or a promise of virality. Evidence must come from artifact metadata rather than an independent stale report.

`/assets/design-system.html` remains a development reference using the workspace's shared CSS tokens and components. The creator-facing footer links to model evidence. The layout adapts to narrow screens, preserves keyboard access to optional fields and tables, and respects reduced-motion preferences.

## Engineering boundaries

| Concern | Implementation |
| --- | --- |
| Source of truth | Shared Python modules, versioned JSON config, ModelBundle metadata |
| Leakage | Training-only cutoffs/preprocessing; outcomes available before future publication partitions |
| Duplicate records | Latest snapshot available at each split boundary, one post per partition |
| Serving | FastAPI and a static HTML/CSS/JS interface in the same process/origin |
| Artifact packaging | Pipeline, calibrator, cutoffs, training-derived creator reference, versions, dataset hash, and evidence together |
| Validation | Strict request schemas, bounded finite inputs, timezone requirement, forbidden extra fields |
| Health | Separate process liveness and artifact readiness |
| Access | Production Google/TikTok OAuth sessions gate the dashboard; API keys authorize programmatic writes. Local development access is optional. No saved workspaces or roles. |
| Paid-work protection | Server key plus consent; durable review reuse and attempt reservation before Gemini, daily cap, no automatic retry of uncertain attempts |
| Abuse protection | Per-client/global endpoint limits, exact host/origin checks, decoder process deadline, and hardened Nginx/container configuration |
| Retained data | Private security database retains review text/hashed request identity and counters; original video files are temporary |
| Data handling | Local temporary file cleanup; TikTok calls for explicit link inspection; Gemini only after consent; uploaded Gemini files have remote deletion attempted after review |
| Coaching evidence | Local reports distinguish observed statistics, limited model signals and suggested experiments; Gemini receives the analysis, with media only for uploaded drafts |
| Deployment | Non-root Docker container; artifact included, raw dataset excluded |
| Tests | Synthetic boundary tests and API tests, plus real-data notebook/API execution |

The service can be run without cloud accounts. External hosting is prepared through the Dockerfile and runbook; it is not automatically published by development scripts.

## Model quality versus software readiness

The current model evidence is recorded in README and the technical documentation. Its predictive limits remain part of the report even if a revised feature set improves a historical metric. Software completion does not establish accurate future virality predictions for every creator.

Keep the model evidence screen and plain-language warnings available. Claims should describe a historical metadata signal or an age-adjusted observed comparison. Separate evidence from hypotheses and suggested edits. Feature importance, a generated explanation or a predicted score change does not establish an edit's causal effect.

## Development workflow

1. Change shared modules/configuration first; keep all outcome and snapshot fields outside the feature allowlist.
2. Run unit/API checks on synthetic data before costly training.
3. Train deliberately on the local immutable shard. Preserve previous artifacts/reports before replacing the current run.
4. Compare on validation; do not repeatedly optimize against the current June test.
5. Execute the seven notebooks and inspect their outputs. Each code cell must have a title and short description before it, and a markdown interpretation after it. `--notebook 07_video_and_link_analysis.ipynb` executes just the new media examples.
6. Verify the app against the artifact; build the container on a Docker-capable host, then follow the readiness/rollback procedure.

## Future work requiring additional evidence

- Collect consented, timestamped, fixed-age outcomes and historical creator audience size.
- Obtain a fresh evaluation set before changing the model after inspecting the current test results.
- Collect outcome-linked media examples before training a classifier on visual/audio embeddings. The shipped local probe and Gemini editor do not supply validated media-based virality probabilities.
- Evaluate Gemini coaching on timestamp grounding, statistical fidelity and usefulness with creators. Generated advice remains advisory and separate from fitting the statistical model.
- Validate Philippine, current-year, language, and creator subgroups on suitable permitted data before claiming those capabilities.

See [technical documentation](TikTok_Virality_Prediction_Technical_Documentation.md), [data policy](DATA_DICTIONARY.md), and [deployment runbook](DEPLOYMENT.md) for the implemented contracts.
