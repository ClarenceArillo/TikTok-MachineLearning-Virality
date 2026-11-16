# TikTok Reach Lab - Product Engineering Guide

Updated 16 November 2026.

## Implemented product

A local, deployable research application that answers two questions:

1. From draft metadata, how likely is unusually high observed reach under the historical model's target?
2. Given a video's actual views and age, did it exceed its matching historical age-cohort benchmark?

The local data supports these workflows. It does not provide aligned media, follower counts, fixed-age growth series, or a Philippine/2026 holdout. The earlier upload/Gemini product proposal is future work, not implemented functionality.

## User journeys

### Pre-publish metadata estimate

Enter duration, caption, challenges, scheduled local posting time, and optional audio/place metadata. The browser converts posting time to a timezone-aware timestamp. The server applies the same feature builder and fitted preprocessing used in training.

Show the estimated probability for the explicit historical target, whether it exceeds the validation-selected operating threshold, the model run ID, and warnings. Do not convert it into a guarantee of a particular view count or an assessment of the video's creative quality.

Dates outside the training period carry an explicit warning. Optional missing inputs use trained missing-value handling. Do not infer creator follower count, general content category, actual sound quality, or viewer geography from unrelated fields.

### Observed performance comparison

Enter views and age measured at the same snapshot, with optional likes/comments/shares/saves. The server compares views with the training-derived 95th-percentile cutoff of the matching age band. Unsupported cohorts return no verdict.

Show the cohort's size, cutoff, relative view ratio, and optional engagement-per-view ratios. These are observed outcomes, not inputs to pre-publication prediction. Division by zero yields an unavailable ratio.

### Model evidence

Display actual model selection results, temporal split coverage, cohort thresholds, test average precision, positive prevalence, Brier score, and limitations. The interface must use artifact metadata rather than invented statistics or a stale independent report file.

## Engineering boundaries

| Concern | Implementation |
| --- | --- |
| Source of truth | Shared Python modules, versioned JSON config, ModelBundle metadata |
| Leakage | Training-only cutoffs/preprocessing; outcomes available before future publication partitions |
| Duplicate records | Latest snapshot available at each split boundary, one post per partition |
| Serving | FastAPI and a static HTML/CSS/JS interface in the same process/origin |
| Artifact packaging | Pipeline, calibrator, cutoffs, versions, dataset hash, and evidence together |
| Validation | Strict request schemas, bounded finite inputs, timezone requirement, forbidden extra fields |
| Health | Separate process liveness and artifact readiness |
| Access | Optional environment API key; add proper user authentication for a multi-user public service |
| Data handling | No caption/outcome persistence by this app; no third-party model or scraper calls |
| Deployment | Non-root Docker container; artifact included, raw dataset excluded |
| Tests | Synthetic boundary tests and API tests, plus real-data notebook/API execution |

The service can be run without cloud accounts. External hosting is prepared through the Dockerfile and runbook; it is not automatically published by development scripts.

## Model quality versus software readiness

The real-data model provides modest discrimination: about 0.115 test average precision versus 0.087 positive prevalence. It is suitable as a transparent research baseline, not evidence of accurate future virality predictions for every creator.

Keep the model evidence screen and warnings visible. Claims should say "historical metadata estimate" or "age-adjusted observed comparison." Feature importance does not establish an edit's causal effect. Known limitations are part of the report, not hidden in deployment settings.

## Development workflow

1. Change shared modules/configuration first; keep all outcome and snapshot fields outside the feature allowlist.
2. Run unit/API checks on synthetic data before costly training.
3. Train deliberately on the local immutable shard. Preserve previous artifacts/reports before replacing the current run.
4. Compare on validation; do not repeatedly optimize against the current June test.
5. Execute the six notebooks and inspect their outputs. Each code cell must have a title and short description before it, and a markdown interpretation after it.
6. Verify the app against the artifact; build the container on a Docker-capable host, then follow the readiness/rollback procedure.

## Future work requiring additional evidence

- Collect consented, timestamped, fixed-age outcomes and historical creator audience size.
- Obtain a fresh evaluation set before changing the model after inspecting the current test results.
- Add draft media analysis only with a reproducible feature extractor and outcome-linked examples. A video upload alone does not supply metadata that the current model was trained to interpret visually.
- Add optional Gemini critique only as a separate, consented creative-review feature. Do not manufacture a model probability from LLM opinion.
- Validate Philippine, current-year, language, and creator subgroups on suitable permitted data before claiming those capabilities.

See [technical documentation](TikTok_Virality_Prediction_Technical_Documentation.md), [data policy](DATA_DICTIONARY.md), and [deployment runbook](DEPLOYMENT.md) for the implemented contracts.
