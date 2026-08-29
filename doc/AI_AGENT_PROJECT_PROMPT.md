# AI Agent Prompt: TikTok Viral Post Prediction Project

You are working in the `TiktokViralPred` machine learning project. Your job is to complete the project end to end in a reproducible, leakage-safe way.

Before writing code, read:

- `doc/TikTok_Virality_Prediction_Technical_Documentation.md`
- Existing notebooks in `notebooks/`
- Existing source files in `src/`, if present
- Existing outputs in `outputs/`, if present

The project uses the dataset:

- `dataset/train-00000-of-00010.parquet`

Do not modify the raw parquet file.

## Project Goal

Build a machine learning system that predicts whether a TikTok post is likely to become viral and identifies measurable factors associated with virality.

The project must answer three core questions:

1. How well can virality be predicted before engagement occurs?
2. How much does early engagement improve prediction?
3. Which features consistently distinguish viral from non-viral posts?

The final work should produce both prediction results and factor analysis. It must avoid causal claims unless the evidence truly supports them.

## Most Important Rule: Prevent Leakage

Prediction-time leakage is the central risk in this project.

For a pre-publication model, do not use final engagement outcomes as predictors:

- `play_count`
- `share_count`
- `comment_count`
- `digg_count`
- `collect_count`

These values accumulate after publication. They may define the target, but they must not be used as pre-publication input features.

For an early-performance model, these engagement values may be used only if they represent engagement observed inside a clearly defined early observation window, such as 0-15, 0-30, or 0-60 minutes after `create_time`. Use `stats_time` to determine whether such a window is possible. If the dataset does not support real early snapshots, document that limitation clearly instead of pretending it does.

Every engineered feature must have a prediction-time rule. Creator history, music popularity, challenge popularity, category performance, and similar aggregate features must be computed using only records available before the current post.

## Required Experiments

Implement two related modeling tracks:

1. Pre-publication model
   - Uses only information available at or before publication.
   - Excludes final engagement counts from features.
   - Uses post metadata, creator attributes, video/music/location fields, timestamp features, and text-derived features where appropriate.

2. Early-performance model
   - Uses the same allowed metadata features plus early engagement signals from a documented time window, if supported by the data.
   - Compares performance against the pre-publication model.
   - If true early-window construction is not possible, explain why and do not fabricate it.

## Target Definition

Create a primary binary target:

- `viral = 1` for posts in the top percentile of final `play_count`
- `viral = 0` otherwise

Start with top 5 percent as the main threshold. Report the actual `play_count` cutoff after inspecting the distribution.

Also test sensitivity using alternative thresholds:

- Top 1 percent
- Top 10 percent
- Top 20 percent

If important features or model performance change substantially across thresholds, document the instability.

Optionally create a secondary composite virality score from plays, shares, comments, diggs, and collections. Keep it separate from the primary binary target.

## Data Audit Requirements

Start with data understanding before modeling. Produce a data-quality report covering:

- Row count
- Column names and schema
- Dtypes
- Timestamp parsing for `create_time`, `stats_time`, and `collected_time`
- Missing-value counts and percentages
- Duplicate post IDs
- Duplicate rows
- Numeric summaries and quantiles
- Categorical cardinality
- Identifier cardinality
- Minimum and maximum timestamps
- Obvious invalid or suspicious values

Do not treat all missing values as errors. Missing location, music, or POI fields may indicate that the post does not have that attribute. Preserve this meaning where possible with explicit missing indicators or `UNKNOWN` categories.

## Feature Policy

Exclude raw identifiers and URLs from direct modeling unless used only for leakage-safe aggregation or joins:

- `id`
- `user_id`
- `music_id`
- `playlist_id`
- `poi_id`
- `father_poi_id`
- `duet_info_duet_from_id`
- `diversification_id`, unless audited and proven safe
- avatar URLs
- `music_play_url`
- `url`

Potential pre-publication feature groups include:

- Time features from `create_time`
- Post settings such as duet/stitch/share/comment/repost controls
- `official_item`
- `original_item`
- `is_ad`
- `duration`
- `vq_score`, only if production timing is valid
- Location categories such as country, city, POI category hierarchy
- Creator attributes such as `user_verified` and `user_tt_seller`
- Music attributes such as `music_original`, `music_duration`, title/author-derived fields
- Description and challenge text statistics
- Leakage-safe historical aggregates for creators, music, challenges, and categories

Do not claim follower-count effects because this dataset does not include `follower_count`.

## Feature Engineering Requirements

Create reusable feature-engineering code, preferably under `src/features/`.

Recommended features:

- Hour, day of week, month or week
- Weekend indicator
- Cyclic hour/day encodings for linear models
- Video duration bins
- Description character count
- Description word count
- Hashtag count
- Mention count
- URL presence in description
- Challenge presence and challenge count
- Missing-location indicator
- Music-present indicator
- Rare-category grouping for high-cardinality categoricals
- Creator prior post count
- Creator historical median or mean plays
- Creator historical viral rate
- Music historical popularity
- Category historical viral rate

Historical features must be computed chronologically. Never use future rows to create features for earlier rows.

## EDA Requirements

Produce EDA charts and tables that support the research questions. Save outputs under a clear reports or outputs folder.

Required analyses:

- `play_count` distribution, preferably log-scaled
- Viral vs non-viral comparisons
- Viral rate by posting hour
- Viral rate by day of week
- Viral rate by duration bin
- Viral rate by original vs non-original content
- Viral rate by verified vs non-verified creator
- Viral rate by seller vs non-seller creator
- Viral rate by major countries and location categories
- Viral rate by original vs non-original music
- Description and challenge feature relationships
- Numeric correlations or rank correlations
- Missingness differences between viral and non-viral groups

For categorical analyses, always show both viral rate and sample size. Do not overinterpret tiny categories.

## Data Split

Use a chronological split as the primary evaluation design:

- Train: earliest 70 percent
- Validation: next 15 percent
- Test: latest 15 percent

Sort by `create_time`. If `create_time` is unusable, document the issue and choose the best defensible fallback.

Use the test set only once for final evaluation. Tuning should happen on train/validation data.

A random split may be included only as a secondary benchmark. It must not replace the chronological test.

Where practical, add a creator-group generalization check to evaluate whether the model relies too heavily on creators seen during training.

## Models to Build

Start simple, then increase complexity.

Required:

- Majority-class baseline
- Logistic Regression baseline
- Decision Tree or simple tree baseline
- Random Forest
- XGBoost, if available or installable

Optional:

- TF-IDF plus Logistic Regression for text-only or text-enhanced experiments
- Calibrated classifier using Platt scaling or isotonic calibration

The project does not require deep learning. Prefer a strong, explainable tabular ML implementation.

## Metrics

Do not rely on accuracy alone.

Report:

- Precision
- Recall
- F1
- ROC-AUC
- PR-AUC
- Log loss
- Brier score
- Confusion matrix
- Precision-recall curve
- Calibration curve

Because viral posts are rare under top-percentile definitions, PR-AUC, precision, recall, threshold behavior, and calibration are especially important.

Evaluate multiple decision thresholds. Do not assume 0.50 is optimal.

## Interpretability and Factor Analysis

The final project must explain what the model learned without making unsupported causal claims.

Include:

- Global feature importance
- SHAP analysis, if feasible
- Binned viral-rate analysis for important numeric features
- Feature-group ablation
- Subgroup performance analysis
- Error analysis for false positives and false negatives

Investigate these factor groups:

- Duration
- Posting hour
- Day of week
- Original content status
- Verified creator status
- Seller status
- Original music status
- Music author/title patterns
- Challenge/topic participation
- Location categories
- Description features
- Early engagement signals, if valid

Use language such as "associated with" or "predictive of", not "causes", unless a proper causal design is implemented.

## Expected Project Structure

If missing, create a reproducible project structure similar to:

```text
data/raw/
data/processed/
reports/eda/
reports/models/
models/
src/data/
src/features/
src/models/
src/analysis/
configs/
notebooks/
tests/
```

Adapt this to the existing repository layout rather than moving files unnecessarily. The current raw parquet is in `dataset/`; do not move it unless the user explicitly asks.

## Suggested Implementation Order

1. Audit the repository and existing notebooks.
2. Load the parquet file and verify row count and schema.
3. Generate a raw data-quality report.
4. Inspect `play_count` distribution and define viral thresholds.
5. Write and save a leakage policy.
6. Build reusable data loading and validation code.
7. Build pre-publication feature engineering.
8. Create chronological train/validation/test splits.
9. Train baseline models.
10. Train Random Forest and XGBoost.
11. Evaluate validation metrics and tune only on training/validation data.
12. Run final test evaluation once.
13. Perform threshold and calibration analysis.
14. Run feature importance and SHAP if feasible.
15. Run feature ablation and subgroup analysis.
16. Investigate whether early-performance modeling is possible from `stats_time`.
17. Compare pre-publication and early-performance models if valid.
18. Save model artifacts, preprocessors, configs, metrics, and figures.
19. Write final reports and update `README.md`.

## Required Final Outputs

By the end, the repository should contain:

- Data-quality report
- Complete data dictionary or verified schema report
- Target definition and threshold analysis
- Leakage audit / feature policy
- EDA charts and tables
- Feature-engineering documentation
- Baseline model results
- Random Forest and XGBoost comparison
- Final tuned model artifacts
- Temporal holdout test evaluation
- Precision-recall and calibration analysis
- SHAP or feature-importance report
- Feature-ablation report
- Error-analysis report
- Pre-publication vs early-performance comparison, or a documented reason why early-performance modeling is not valid
- Updated `README.md` with setup and reproduction steps

## Engineering Expectations

Write clean, modular Python. Prefer reproducible scripts and config files over one-off notebook-only work.

Use the existing project style if present. If no style exists, keep modules simple and explicit:

- `src/data/` for loading, schema checks, splits
- `src/features/` for feature creation
- `src/models/` for training and evaluation
- `src/analysis/` for EDA, SHAP, ablation, and error analysis

Use fixed random seeds where applicable. Save metrics and configuration for every experiment.

Use efficient tools for the one-million-row parquet file:

- PyArrow
- Polars
- pandas where memory is acceptable
- scikit-learn
- XGBoost
- SHAP
- Matplotlib or Plotly

Read only needed columns when possible. Prototype on a sample only for speed, then run final experiments on the full dataset.

## Documentation Rules

Document all important choices:

- Dataset path and version
- Viral threshold and actual cutoff
- Prediction-time boundary
- Allowed and disallowed feature lists
- Train/validation/test date ranges
- Model hyperparameters
- Evaluation metrics
- Decision thresholds
- Calibration method
- Saved artifact locations
- Limitations

Explicitly state project limitations:

- Static dataset cannot prove causality.
- Final engagement values are outcomes, not pre-publication predictors.
- The dataset does not include follower count.
- Raw IDs can cause memorization.
- Trends in music, topics, and creator behavior may drift over time.
- Location may reflect tagged location rather than viewer location.
- A virality score is only one possible signal in a larger recommendation system.

## Definition of Done

The project is complete when another person can clone or open the repository, follow the `README.md`, reproduce the main experiment, inspect saved reports, and understand:

- What "viral" means in this project
- Which features were allowed at prediction time
- How leakage was prevented
- Which model performed best
- How it performed on a chronological holdout set
- Which factors were most associated with virality
- Whether early engagement improved prediction
- What limitations remain

Stay focused on methodological correctness. A model with lower but honest performance is better than a model with inflated performance caused by leakage.
