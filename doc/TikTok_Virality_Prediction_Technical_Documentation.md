# TikTok Reach Lab - Technical Documentation

Updated 16 November 2026. This document describes the implemented software, not a list of experiments assumed to have been completed.

## 1. Prediction problem

Predict unusually high **observed snapshot reach for video age** from publication-time content metadata. Separately, compare a known snapshot with a historical reference. There is no measured growth-rate target and no follower-size normalization because these inputs are absent.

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

All timestamp parsing is UTC. Missing or malformed publication/stats/collection times, negative age, negative/missing views, and missing IDs are excluded. Availability is `max(stats_time, collected_time)`.

Repeated posts are resolved **after** applying a split's availability limit: select the latest stats snapshot available then, with collection time and source row as deterministic tie breakers. A later snapshot never replaces an earlier training snapshot. Conflicting publication times for the same ID stop training.

Default split:

| Partition | Publication window | Availability rule | Eligible posts |
| --- | --- | --- | ---: |
| Training | Before May 1, 2025 UTC | Available before May 1 | 229,665 |
| Validation | May 1 through May 31 UTC | Available before June 1 | 29,633 |
| Test | June 1 onward UTC | Use recorded observation | 33,237 |

All default split rows have supported age cohorts. These calendar dates were selected using timestamp coverage, before model evaluation. The abandoned publication-only 70/15/15 split had zero outcomes available at its February training boundary and was unsuitable for deployment simulation.

The validation partition is divided at its publication-time midpoint. Earlier validation rows fit a sigmoid probability calibrator. Later validation rows select the candidate by average precision (Brier score breaks a tie) and choose the F1-maximizing decision threshold. Both halves' outcomes are available before the test period. This is an internal validation split, not a claim of separate point-in-time deployment between its two halves.

The selected model is not refit on validation/test. Test labels are used only for final reporting and post-selection diagnostics. Do not tune after reading test results; a revised experiment needs a fresh independent evaluation period.

## 4. Prediction-time feature policy

`src/features.py` defines the raw and engineered allowlists. No feature selection is performed on test data.

| Group | Features | Treatment |
| --- | --- | --- |
| Posting time | UTC cyclic hour/day, calendar month | Derived from supplied publication time |
| Video/audio | duration, music_duration, music_original | Content metadata |
| Caption | length, word count, missing flag, questions, mentions, URL flag | Deterministic draft-text features |
| Challenges | challenge count | JSON/list parser shared with inference |
| Tagged places | poi_category, poi_tt_type_name_super | Optional content context; not viewer geography |

The dataset does not include edit history. The analysis assumes caption, audio, duration, and tagged-place metadata reflect publication; this cannot be fully verified historically. Mutable creator badges, seller status, post settings, internal quality/taxonomy scores, and creator history are excluded from the initial model to reduce unverifiable timing assumptions.

All five engagement counts, raw identifiers, media URLs, collection/stats timestamps, snapshot ages, age cohorts, cutoffs, and target labels are excluded from predictors. Creator IDs are used only to report a new-creator test subgroup. No target encoding or history aggregation across future rows is performed.

## 5. Preprocessing, fitting, and calibration

Training-only preprocessing:

- Numeric: median imputation with empty columns retained, then standard scaling.
- Categorical: one-hot encoding, infrequent category grouping, at most 32 categories per raw field, unseen-category handling.
- Four candidates: constant training-prevalence baseline, regularized logistic regression, random forest, and histogram gradient boosting.
- Random seeds: 42. Model parameters are explicit in `src/train.py`; software versions and configuration are saved with the artifact.
- No oversampling or outcome features are used. Histogram boosting disables internal random early-stopping validation.
- Logistic sigmoid calibration uses log-odds of raw probabilities on the dedicated calibration partition. The constant baseline remains uncalibrated.

The source shard is read with selected columns. All eligible records determine cutoffs. By default all 229,665 eligible training records fit classifiers; a development cap, if explicitly configured, is recorded.

## 6. Actual results and interpretation

The default run selected random forest. Its June-post test results are average precision 0.11519, positive prevalence 0.08653, ROC-AUC 0.57331, Brier score 0.08005, precision 0.15092, and recall 0.09944 at the validation-selected threshold of approximately 0.08580. Top-5%-ranked precision is about 0.15644 (lift 1.8079).

This is modest discrimination with substantial errors. A functioning service does not make the model ready for guaranteed or consequential predictions. Calibration plots and subgroup results must accompany interpretation. New-market/year performance is unverified. Test prevalence may drift away from 5% because its thresholds remain frozen.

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

Modules: `config.py`, `data.py`, `features.py`, `evaluation.py`, `model.py`, `train.py`, `research.py`, and `api.py`. Notebooks call these modules instead of reimplementing label logic. The obsolete draft `src/virality_target.py` has been replaced by `src/data.py`; the empty `test.ipynb` was removed.

Artifact serialization uses joblib. Load only a trusted artifact generated by this pipeline, and keep the pinned runtime versions. The loader checks artifact schema and scikit-learn compatibility. Dataset and artifact SHA256 values identify the input and generated model. The run ID ties API evidence to the artifact.

## 8. API and operational behavior

`POST /api/predict` accepts only validated metadata. Extra fields (including outcome counts) are rejected. Posting times must include timezone information; numeric inputs must be finite and bounded. Responses expose historical probability, frozen decision threshold, target definition, run ID, and scope warnings.

`POST /api/benchmark` accepts views, age, and optional engagement counts. It returns a frozen cohort cutoff, observed verdict, reference size, views-to-cutoff ratio, and per-view engagement ratios. Zero-view rates are null; unsupported cohorts return 422. Benchmark engagement does not feed the predictive model.

`GET /api/model` serves artifact evidence. Liveness and readiness are separate; missing/incompatible models return 503 for readiness and prediction. Inputs are not saved by application code. A configurable API key protects POST endpoints; HTML/JS have no embedded secret. Body size is capped at 64 KiB. Public deployment additionally needs TLS, rate limiting, appropriate authentication, and resource limits at the hosting proxy.

## 9. Verification and reproducibility

See README for pinned dependencies and commands. Tests cover timestamp availability, duplicate snapshot selection, target isolation, unsupported cohorts, allowlist invariance to outcomes, API validation/authentication/body limits, artifact round trip, readiness, and notebook hierarchy. All notebooks follow title, description, code, and interpretation in separate markdown/code cells.

Full notebooks can be executed through `scripts/execute_notebooks.py`. Notebook 04 defaults to inspecting the saved artifact; intentional retraining is explicit. Exact metrics can vary with dependency/platform changes; use the saved manifest and pinned versions when comparing.

Engineering references: [scikit-learn leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html), [time-ordered validation](https://scikit-learn.org/stable/modules/cross_validation.html), and [FastAPI container deployment](https://fastapi.tiangolo.com/deployment/docker/). The project adds explicit label-availability filtering rather than relying on chronological row ordering alone.
