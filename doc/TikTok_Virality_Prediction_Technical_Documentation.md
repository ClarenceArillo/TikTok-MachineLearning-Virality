**TECHNICAL DOCUMENTATION**

**TikTok Viral Post Prediction and Virality Factor Analysis**

Machine Learning Project Using a 1,000,000-Row Parquet Dataset

Dataset: train-00000-of-00010.parquet

**Goal: predict potential virality and identify factors associated with viral posts**

2026

# **Executive Technical Summary**

This project develops a machine learning system for predicting whether a TikTok post is likely to become viral and for identifying measurable factors associated with viral performance. The supplied dataset contains 1,000,000 rows and includes post metadata, timestamps, descriptions, engagement statistics, video properties, location information, creator attributes, challenges, and music information.

The central technical issue is prediction-time leakage. play\_count, share\_count, comment\_count, digg\_count, and collect\_count are outcomes that accumulate after publication. If the intended system decides whether a post deserves additional distribution before those outcomes occur, final engagement counts must not be used as predictors.

The project should therefore contain two related experiments:

* Pre-publication model: uses only information available at or before publication.  
* Early-performance model: uses engagement observed during a defined early window, such as the first 15, 30, or 60 minutes.

A recommended first target is binary VIRAL versus NOT VIRAL, where VIRAL is defined using a documented percentile of final play\_count, such as the top 5%. Test alternative thresholds such as 1%, 10%, and 20% to determine whether findings are stable.

The recommended development sequence is: data audit → target definition → leakage audit → EDA → feature engineering → temporal split → baseline models → XGBoost/Random Forest → tuning → evaluation → interpretability → error analysis → deployment simulation.

## **Recommended Technical Stack**

| Component | Technology | Purpose |
| :---- | :---- | :---- |
| Language | Python | Data processing and ML |
| Data | PyArrow / Polars / pandas | Efficient Parquet processing |
| ML | scikit-learn | Preprocessing, baselines, metrics |
| Primary model | XGBoost | Nonlinear tabular classification |
| Visualization | Matplotlib / Plotly | EDA and model analysis |
| Interpretability | SHAP | Feature contribution analysis |
| Development | VS Code | Implementation and experiments |
| Storage | Parquet | Efficient large-data format |

# **1\. Project Roadmap — Where to Start**

Start with Phase 1, not with model training. Your first technical milestone is a verified understanding of the dataset and a formal definition of the prediction problem.

| Phase | Task | Main output |
| :---- | :---- | :---- |
| 1 | Dataset audit | Schema, null, duplicate, cardinality and timestamp report |
| 2 | Target definition | Formal viral/not-viral rule |
| 3 | Leakage audit | Allowed/disallowed feature list |
| 4 | EDA | Relationship findings and charts |
| 5 | Feature engineering | Model-ready feature table |
| 6 | Data split | Chronological train/validation/test sets |
| 7 | Baselines | Majority \+ Logistic Regression \+ tree baseline |
| 8 | Advanced models | Random Forest and XGBoost |
| 9 | Validation | Tuning, PR-AUC, calibration |
| 10 | Interpretability | Feature importance \+ SHAP |
| 11 | Error analysis | False positives/negatives and subgroup results |
| 12 | Deployment simulation | Virality score/ranking integration |

# **2\. Problem Definition**

The hypothetical platform problem is: given a newly created post and information available at a defined prediction time, estimate the probability that the post will eventually achieve unusually high performance. This probability could become one signal in a larger recommendation/ranking system.

## **Research Questions**

1. Can machine learning predict whether a post will become viral?  
2. Which post, creator, music, location and metadata features are associated with virality?  
3. Are relationships nonlinear or interactive?  
4. Does duration relate to viral probability?  
5. Does posting time relate to viral probability?  
6. Do original, verified, seller or official status affect the probability?  
7. Do music and challenge characteristics add predictive information?  
8. How much does early engagement improve prediction over metadata alone?  
9. Does the model generalize to later time periods and unseen creators?

# **3\. Dataset Description**

The file train-00000-of-00010.parquet contains 1,000,000 rows. The supplied schema contains 55 columns covering identifiers, time, text, platform settings, engagement, video quality/duration, location, creator, challenge, music and URL information.

## **Column Data Dictionary**

| Column | Meaning | Type | Initial treatment |
| :---- | :---- | :---- | :---- |
| id | Post ID | Identifier | Exclude from direct modeling |
| collected\_time | Record collection time | Datetime | Temporal audit |
| create\_time | Post creation time | Datetime | Important predictor source |
| desc | Post description/caption | Text | Engineer text features |
| duet\_display | Duet display setting | Categorical | Potential feature |
| duet\_enabled | Duet enabled | Binary | Potential feature |
| duet\_info\_duet\_from\_id | Original duet source ID | Identifier | Do not use raw ID |
| is\_ad | Advertisement indicator | Binary | Potential feature/subgroup |
| item\_comment\_status | Comment control/status | Categorical | Potential feature |
| item\_mute | Mute/control status | Categorical | Audit values first |
| item\_control\_can\_repost | Repost permission | Binary | Potential feature |
| official\_item | Official-item indicator | Binary | Potential feature |
| original\_item | Original-content indicator | Binary | Potential feature |
| share\_enabled | Sharing enabled | Binary | Potential feature |
| playlist\_id | Playlist ID | Identifier | Use cautiously |
| stitch\_display | Stitch display setting | Categorical | Potential feature |
| stitch\_enabled | Stitch enabled | Binary | Potential feature |
| diversification\_id | Diversification/system ID | Identifier | Audit for leakage |
| stats\_time | Statistics timestamp | Datetime | Critical for snapshots |
| collect\_count | Collection/save count | Numeric | Outcome or early signal |
| comment\_count | Comment count | Numeric | Outcome or early signal |
| digg\_count | Like/digg count | Numeric | Outcome or early signal |
| play\_count | Play/view count | Numeric | Primary candidate outcome |
| share\_count | Share count | Numeric | Outcome or early signal |
| vq\_score | Video-quality score | Numeric | Use only if available at prediction time |
| duration | Video duration | Numeric | Potential predictor |
| share\_cover | Share-cover field | Categorical | Audit values |
| poi\_id | Place ID | Identifier | Prefer derived category |
| poi\_name | Place name | Categorical | High cardinality |
| address | Address | Text | Consider geographic abstraction |
| city | City | Categorical | Potential feature |
| city\_code | City code | Categorical | Potential feature |
| country\_code | Country code | Categorical | Potential feature |
| poi\_category | Place category | Categorical | Potential feature |
| father\_poi\_id | Parent place ID | Identifier | Prefer category |
| father\_poi\_name | Parent place name | Categorical | Potential feature |
| poi\_tt\_type\_code | Platform place type | Categorical | Potential feature |
| poi\_tt\_type\_name\_medium | Medium place category | Categorical | Potential feature |
| poi\_tt\_type\_name\_super | Super place category | Categorical | Potential feature |
| poi\_tt\_type\_name\_tiny | Fine place category | Categorical | Potential feature |
| user\_id | Creator ID | Identifier | Use for historical aggregates, not raw ID |
| user\_avatar\_larger | Avatar URL | URL | Exclude |
| user\_avatar\_medium | Avatar URL | URL | Exclude |
| user\_avatar\_thumb | Avatar URL | URL | Exclude |
| user\_tt\_seller | Seller indicator | Binary | Potential feature |
| user\_verified | Verified indicator | Binary | Potential feature |
| challenges | Challenge/hashtag information | Text/list | Engineer |
| music\_id | Music ID | Identifier | Use derived historical features |
| music\_title | Music title | Text | Potential feature |
| music\_album | Album | Text/categorical | Potential feature |
| music\_author\_name | Music author | Categorical | Potential feature |
| music\_duration | Music duration | Numeric | Potential feature |
| music\_original | Original music indicator | Binary | Potential feature |
| music\_play\_url | Music URL | URL | Exclude |
| url | Post URL | URL | Exclude |

# **4\. Data Audit and Preparation**

## **4.1 Ingestion**

10. Load the Parquet file and verify approximately 1,000,000 rows.  
11. Verify that all expected columns exist.  
12. Inspect dtypes and convert timestamps consistently.  
13. Calculate null counts and missingness percentages.  
14. Check duplicate post IDs and duplicate records.  
15. Calculate unique-value counts for categorical and identifier fields.  
16. Inspect minimum, maximum, quantiles and distributions for numeric variables.  
17. Record the raw-data audit before changing the dataset.

## **4.2 Missing Values**

Do not automatically treat missing values as errors. A missing location or music field may mean that the post has no corresponding attribute. Preserve this distinction.

* Categorical: use an explicit UNKNOWN category where appropriate.  
* Numeric predictors: use model-native missing handling or a documented imputation strategy.  
* Never impute the target.  
* Do not convert missing engagement to zero unless the data definition proves that missing means zero.

## **4.3 Identifiers and URLs**

Raw IDs can cause memorization. The model should not learn that a particular user\_id or music\_id itself means viral. Use identifiers for joins and leakage-safe historical aggregation instead.

# **5\. Virality Target Construction**

## **5.1 Primary Binary Target**

Define VIRAL \= 1 for posts whose final play\_count is above a chosen percentile threshold and VIRAL \= 0 otherwise. A practical first experiment is the top 5%. The exact threshold must be reported after inspecting the distribution.

Repeat the analysis using alternative thresholds such as top 1%, 10%, and 20%. If the important factors change substantially, report the instability.

## **5.2 Composite Virality**

As a secondary experiment, construct a composite engagement/virality score using plays, shares, comments, and diggs. Prefer percentile or normalized components to prevent one extremely large count from dominating. This score is useful for analysis but should remain separate from the primary binary target.

## **5.3 Prediction-Time Boundary**

For pre-publication prediction, final play\_count, share\_count, comment\_count, digg\_count and collect\_count are target/outcome variables and must not be inputs. For early prediction, use only values recorded inside the selected observation window.

# **6\. Leakage Prevention**

| Variable | Pre-publication | Early-performance | Reason |
| :---- | :---- | :---- | :---- |
| play\_count | Exclude | Snapshot only | Future outcome |
| share\_count | Exclude | Snapshot only | Future engagement |
| comment\_count | Exclude | Snapshot only | Future engagement |
| digg\_count | Exclude | Snapshot only | Future engagement |
| collect\_count | Exclude | Snapshot only | Future engagement |
| create\_time | Use | Use | Known at publication |
| duration | Use | Use | Video property |
| original\_item | Use | Use | Post metadata |
| user\_verified | Use | Use | Creator attribute |
| music attributes | Use | Use | Available with post |
| location | Use | Use | Available if supplied |
| vq\_score | Conditional | Conditional | Must verify production timing |
| stats\_time | For windows | For windows | Defines observation time |

Every engineered feature must also have a timestamp rule. Creator history, music popularity, challenge popularity and category performance must be computed using only records available before the current post.

# **7\. Feature Engineering**

## **7.1 Time Features**

* Hour, day of week, month/week.  
* Weekend indicator.  
* Cyclic hour/day encodings for linear models.  
* Time between create\_time and stats\_time for snapshot construction.

## **7.2 Description and Challenge Features**

* Character count and word count.  
* Hashtag count.  
* Mention count.  
* URL presence.  
* Emoji/special-character counts if encoding is reliable.  
* TF-IDF from desc/challenges as an optional non-deep-learning text experiment.

## **7.3 Creator History**

The dataset does not list follower\_count. Therefore, do not claim follower-size effects unless follower data is actually available. Instead, construct leakage-safe historical creator features.

* Creator post count before the current post.  
* Historical median/mean plays.  
* Historical viral rate.  
* Historical share rate.  
* Historical engagement rate.

## **7.4 Video and Music**

* Duration and duration bins.  
* vq\_score if timing is valid.  
* Music-present indicator.  
* music\_original and music\_duration.  
* Music historical popularity, calculated only from previous posts.

## **7.5 Location**

* Country, city and POI category hierarchy.  
* Missing-location indicator.  
* Group rare high-cardinality categories.

# **8\. Exploratory Data Analysis**

EDA must answer the research questions and expose data problems before modeling.

18. Plot play\_count using a logarithmic scale.  
19. Compare viral and non-viral distributions.  
20. Calculate viral rate by hour and day.  
21. Calculate viral rate by duration bins.  
22. Compare original versus non-original posts.  
23. Compare verified versus non-verified creators.  
24. Compare seller versus non-seller accounts.  
25. Compare major countries and location categories.  
26. Compare original versus non-original music.  
27. Analyze description/challenge characteristics.  
28. Measure correlations and rank correlations for numeric features.  
29. Compare missingness between viral and non-viral groups.

For categorical relationships, always show category sample size together with viral rate. Small categories can create misleading percentages.

# **9\. Modeling Strategy**

| Model | Purpose | Role |
| :---- | :---- | :---- |
| Majority baseline | Minimum benchmark | Required |
| Logistic Regression | Simple interpretable baseline | Required |
| Decision Tree | Nonlinear rule baseline | Useful |
| Random Forest | Tree ensemble | Strong benchmark |
| XGBoost | Gradient-boosted trees | Primary candidate |
| TF-IDF \+ Logistic Regression | Text-only/combined text experiment | Optional |

## **9.1 XGBoost Rationale**

XGBoost is recommended as the main tabular model because the dataset contains nonlinear relationships, categorical/encoded variables, missing values and interactions. It can capture patterns such as duration thresholds or combinations of time, creator status and content type that a simple linear classifier may miss.

## **9.2 Avoiding Unnecessary Deep Learning**

Deep learning is not required for the core project. A strong non-deep-learning implementation can use engineered tabular features, TF-IDF for text, Random Forest and XGBoost. This is easier to train, explain and deploy for a one-million-row tabular dataset.

# **10\. Train, Validation and Test Design**

Use a chronological split as the primary evaluation because trends, music, topics and creator behavior change over time.

* Train: earliest approximately 70%.  
* Validation: next approximately 15%.  
* Test: latest approximately 15%.

Use cross-validation inside the training period for tuning. Where practical, perform an additional creator-group evaluation so that the same user does not appear in both training and evaluation.

A random split may be used as a secondary benchmark, but it should not replace the temporal test.

# **11\. Evaluation Metrics**

| Metric | Meaning | Why it matters |
| :---- | :---- | :---- |
| Precision | Fraction of predicted viral posts that are actually viral | Controls false promotion |
| Recall | Fraction of actual viral posts detected | Controls missed viral content |
| F1 | Balance of precision and recall | Overall classification summary |
| ROC-AUC | Ranking discrimination | General model comparison |
| PR-AUC | Precision-recall performance | Important for rare viral classes |
| Log loss | Quality of probability estimates | Probability quality |
| Brier score | Calibration error | Reliability of predicted probability |
| Confusion matrix | Counts of TP/TN/FP/FN | Error analysis |

Do not use accuracy as the only metric. If virality is defined as a rare top percentile, PR-AUC, precision, recall and calibration are especially important.

# **12\. Virality Factor Analysis and Interpretability**

The project has two outputs: prediction and explanation. Feature importance alone does not prove that a factor causes virality.

## **12.1 Required Methods**

* Model feature importance for global ranking.  
* SHAP values for global and individual explanations.  
* Binned viral-rate analysis for nonlinear relationships.  
* Feature ablation to measure the contribution of feature groups.  
* Subgroup analysis by country, content type, creator status and time period.

## **12.2 Factors to Test**

| Factor | Relationship to investigate |
| :---- | :---- |
| Duration | Whether specific duration ranges have higher viral rates |
| Posting hour | Whether certain hours are associated with higher viral rates |
| Day of week | Whether audience behavior differs by day |
| Original item | Whether original content performs differently |
| Verified status | Whether verified creators have different baseline performance |
| Seller status | Whether commercial accounts behave differently |
| Music original | Whether original music differs from reused music |
| Music author | Whether particular music sources are associated with performance |
| Challenges | Whether challenge/topic participation is associated with virality |
| Location | Whether geographic categories show different viral rates |
| Description | Whether text characteristics add predictive value |
| Early shares | Whether early sharing is a strong signal of later virality |
| Early engagement | Whether early response improves prediction |

# **13\. Early-Performance Virality Model**

A realistic feed-ranking research design should test whether the platform can identify potential viral content after observing a small amount of initial engagement.

## **13.1 Suggested Windows**

* 0–5 minutes  
* 0–15 minutes  
* 0–30 minutes  
* 0–60 minutes

Choose one window first, preferably 30 minutes if stats\_time supports sufficient temporal resolution.

## **13.2 Early Features**

* Plays per minute.  
* Shares per play.  
* Comments per play.  
* Diggs per play.  
* Collections per play.  
* Growth/acceleration between snapshots, if multiple stats timestamps exist.

This experiment can directly compare 'content-only prediction' against 'content \+ early response prediction'.

# **14\. Large-Scale Data Engineering for 1,000,000 Rows**

* Read only the columns needed for each experiment.  
* Keep the original Parquet file unchanged.  
* Use PyArrow/Polars when pandas memory usage becomes inconvenient.  
* Avoid repeatedly copying the full table.  
* Process expensive text features separately.  
* Use 100,000–300,000 rows for early prototyping if necessary, then run the final experiment on the full dataset.

Randomly reducing the data to 20,000 rows does not solve class-balance issues. Sampling is appropriate for development speed, not as a method for artificially fixing the target distribution.

# **15\. Experiment Plan**

| Experiment | Features | Model | Purpose |
| :---- | :---- | :---- | :---- |
| E1 | Metadata | Logistic Regression | Baseline |
| E2 | Metadata | Random Forest | Nonlinear baseline |
| E3 | Metadata | XGBoost | Primary model |
| E4 | Metadata \+ engineered text | XGBoost | Test content contribution |
| E5 | TF-IDF text | Logistic Regression | Text contribution |
| E6 | Metadata \+ creator history | XGBoost | Creator effect |
| E7 | Metadata \+ early engagement | XGBoost | Early virality |
| E8 | Best feature set | Best model | Temporal holdout |
| E9 | Best feature set | Best model | Creator-group generalization |
| E10 | Feature-group ablation | Best model | Identify useful feature families |

# **16\. Error Analysis**

| Outcome | Interpretation | Questions |
| :---- | :---- | :---- |
| False positive | Predicted viral but not viral | What patterns caused overprediction? |
| False negative | Viral but missed | What viral patterns are missing? |
| True positive | Correctly detected viral | What features recur? |
| True negative | Correctly rejected | What distinguishes ordinary posts? |

Repeat error analysis by content category, country, creator status, duration and time period. A model that performs well overall may still fail for particular groups.

# **17\. Hypothetical Feed/FYP Integration**

The virality model should not directly decide whether a post is shown to a user. In a realistic hypothetical platform architecture, it would be one signal in a larger ranking pipeline.

| Stage | Function |
| :---- | :---- |
| 1 | Candidate generation |
| 2 | Safety and policy filtering |
| 3 | Virality probability prediction |
| 4 | User-specific relevance prediction |
| 5 | Quality/diversity/freshness constraints |
| 6 | Ranking |
| 7 | Exploration for uncertain/new content |
| 8 | Monitoring and model-drift detection |

A post being likely to go viral is not the same as being the best post for a particular viewer. A real recommendation system must also consider relevance, safety, diversity, fairness, freshness and user experience.

# **18\. Decision Threshold and Calibration**

A probability threshold of 0.50 should not automatically be considered optimal. Evaluate the precision-recall trade-off across thresholds.

* Measure precision and recall at multiple thresholds.  
* Determine how many posts would be selected at each threshold.  
* Calibrate probabilities.  
* For ranking, consider using the probability as a continuous score instead of a hard viral/not-viral decision.

# **19\. Reproducibility and Project Structure**

| Folder | Purpose |
| :---- | :---- |
| data/raw/ | Original Parquet data |
| data/processed/ | Clean/model-ready data |
| reports/eda/ | EDA charts and tables |
| reports/models/ | Metrics and model reports |
| models/ | Saved model/preprocessor artifacts |
| src/data/ | Loading and validation |
| src/features/ | Feature engineering |
| src/models/ | Training/evaluation |
| src/analysis/ | SHAP and factor analysis |
| configs/ | Experiment parameters |
| notebooks/ | Exploration |
| tests/ | Pipeline/data tests |
| README.md | Setup and reproduction instructions |

## **Experiment Logging**

* Dataset/file version.  
* Feature set.  
* Prediction-time definition.  
* Train/validation/test dates.  
* Random seed, when applicable.  
* Model and hyperparameters.  
* All evaluation metrics.  
* Decision threshold.  
* Saved model location.

# **20\. Validation Checklist**

* Row count and schema verified.  
* Duplicates investigated.  
* Missing values documented.  
* Viral threshold documented.  
* Prediction-time boundary documented.  
* Leakage audit completed.  
* Chronological test split used.  
* Creator leakage considered.  
* Baseline models trained.  
* XGBoost compared with simpler models.  
* PR-AUC reported.  
* Probability calibration evaluated.  
* SHAP/feature importance completed.  
* Feature ablation completed.  
* False positives and false negatives inspected.  
* Subgroup performance evaluated.  
* Temporal robustness evaluated.  
* Limitations documented.  
* Final model and preprocessing saved.  
* Results are reproducible from recorded configuration.

# **21\. Limitations**

* The dataset does not expose every factor used by a real recommendation platform.  
* Virality is an operational definition based on observed engagement.  
* Associations do not prove causal relationships.  
* Platform distribution can create feedback loops not represented in a static dataset.  
* Music and topic trends can change rapidly.  
* Creator history can act as a proxy for audience size or prior exposure.  
* Final engagement cannot be used as a pre-publication feature.  
* The schema supplied here has no direct follower\_count column.  
* Location may represent tagged location rather than viewer location.  
* The dataset alone cannot prove that increasing distribution causes a post to become viral.

# **22\. Expected Final Outputs**

30. Data-quality report.  
31. Complete data dictionary.  
32. Virality target and threshold analysis.  
33. Leakage audit.  
34. EDA and relationship analysis.  
35. Feature-engineering specification.  
36. Baseline model results.  
37. Random Forest and XGBoost comparison.  
38. Final tuned model.  
39. Temporal test evaluation.  
40. Precision-recall and calibration analysis.  
41. SHAP/feature-importance report.  
42. Feature-ablation report.  
43. Error-analysis report.  
44. Pre-publication versus early-performance comparison.  
45. Hypothetical feed-integration architecture.  
46. Reproducible project structure.

# **23\. Exact Step-by-Step Development Sequence**

47. Create the repository and preserve train-00000-of-00010.parquet as raw data.  
48. Load the file and verify 1,000,000 rows and the expected schema.  
49. Generate the data-quality report: types, nulls, duplicates, cardinality and timestamps.  
50. Inspect the play\_count distribution and calculate key percentiles.  
51. Define VIRAL using a documented percentile threshold.  
52. Create the prediction-time feature policy.  
53. Remove all outcome leakage from the pre-publication feature set.  
54. Perform EDA comparing viral and non-viral posts.  
55. Engineer time, duration, text-statistic, music, location and creator-history features.  
56. Create chronological train/validation/test sets.  
57. Train majority and Logistic Regression baselines.  
58. Train Decision Tree and Random Forest.  
59. Train XGBoost.  
60. Tune the strongest models using the training/validation data.  
61. Evaluate the final model once on the untouched test set.  
62. Perform threshold and calibration analysis.  
63. Run SHAP and global feature importance.  
64. Perform feature ablation.  
65. Perform subgroup and error analysis.  
66. Construct an early-performance dataset if stats\_time supports snapshots.  
67. Compare pre-publication and early-performance models.  
68. Document limitations and avoid causal claims.  
69. Save the final model, preprocessing, configuration, metrics and figures.  
70. Write the final research paper from actual experimental results.

# **24\. Conclusion**

The one-million-row TikTok dataset is appropriate for a substantial machine learning project focused on virality prediction and factor analysis. Its combination of engagement, post metadata, creator attributes, music, location, text and timestamps allows the project to investigate both what can be known before publication and what becomes predictable after early audience response.

The most important methodological principle is to separate prediction time from outcome time. Final engagement values define or help define the outcome, but they cannot be used as predictors for a genuine pre-publication system. Early engagement may be used only when it is explicitly restricted to a defined observation window.

A strong non-deep-learning implementation can use Logistic Regression as a baseline, Random Forest as a nonlinear benchmark, and XGBoost as the main model. SHAP, feature ablation, temporal testing and subgroup analysis should then be used to understand the factors behind the predictions.

The final project should answer three questions: how well can virality be predicted before engagement occurs; how much does early engagement improve prediction; and which factors consistently distinguish viral from non-viral posts?

# **Appendix A — Interpretation Rules**

* Feature importance is not causal importance.  
* Correlation is not causation.  
* Accuracy alone is not sufficient.  
* Final engagement variables are outcomes for pre-publication prediction.  
* Raw IDs can cause memorization and leakage.  
* Temporal testing is essential for a changing social-media environment.  
* The viral threshold is a project definition and must be reported.  
* Balanced data is not automatically a problem.  
* Randomly taking 20,000 rows does not fix class balance.  
* All conclusions must be supported by actual experiments.

# **Appendix B — Note About the Sample Row**

The request refers to sample2 row data, but the actual row values were not included in the material available when this document was generated. The documentation therefore uses the supplied schema and one-million-row dataset description. When the sample row is available, use it to validate timestamp formats, null representations, list/string encoding, and the actual values of fields such as duet\_display, stitch\_display, share\_cover, diversification\_id and vq\_score.