"""Generate the six guided notebooks with consistent section hierarchy."""
import hashlib
from pathlib import Path

import nbformat


ROOT = Path(__file__).resolve().parents[1]
SETUP = '''from pathlib import Path
import sys
import json

import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display

PROJECT_ROOT = Path.cwd()
if not (PROJECT_ROOT / "configs").exists():
    PROJECT_ROOT = PROJECT_ROOT.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import Config, resolve
config = Config.load(PROJECT_ROOT / "configs/default.json")
RUN_DIR = resolve(config.output)
FIGURE_DIR = RUN_DIR / "figures"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)
pd.set_option("display.max_columns", 20)
print("Project:", PROJECT_ROOT)
print("Run outputs:", RUN_DIR)
'''


def save(name, title, introduction, sections):
    cells = [nbformat.v4.new_markdown_cell(f"# {title}\n\n{introduction}")]
    for number, (heading, description, code, interpretation) in enumerate(sections, 1):
        cells.extend([
            nbformat.v4.new_markdown_cell(f"## {number}. {heading}\n\n**Description:** {description}"),
            nbformat.v4.new_code_cell(code.strip()),
            nbformat.v4.new_markdown_cell(f"**Interpretation:** {interpretation}"),
        ])
    for cell in cells:
        cell.id = hashlib.sha256((cell.cell_type + cell.source).encode()).hexdigest()[:12]
    notebook = nbformat.v4.new_notebook(cells=cells)
    notebook.metadata.kernelspec = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nbformat.write(notebook, ROOT / "notebooks" / name)


def main():
    save("01_data_understanding.ipynb", "01 - Dataset audit", "Inspect the immutable raw shard, including schema, missingness, duplicate IDs, and snapshot timing. These are data-quality checks, not model evaluation.", [
        ("Set up project paths", "Use the repository configuration from either the project root or the notebooks folder.", SETUP, "All later paths resolve to the same repository. The raw Parquet file is read only; generated audit files go under outputs/run."),
        ("Audit all source columns", "Stream all 55 columns to count null values without loading all media URL strings at once.", '''from src.research import audit_dataset
schema, audit = audit_dataset(config.dataset, config.output)
display(schema)
display(pd.Series({key: value for key, value in audit.items() if key != "age_days"}))''', "The shard has 1,000,000 rows and 55 columns, with 998,590 unique post IDs. Repeated IDs require a snapshot-selection rule before splitting; they are not independent videos."),
        ("Inspect numeric outcomes and snapshot ages", "Read the generated numeric audit and visualize the distribution of post ages at observation.", '''from src.data import prepare_records, read_dataset
display(pd.read_csv(RUN_DIR / "numeric_audit.csv", index_col=0))
records = prepare_records(read_dataset(resolve(config.dataset)))
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
records["snapshot_age_days"].plot.hist(bins=60, ax=axes[0], color="#146450")
axes[0].set_title("Age at stats snapshot (days)")
records["create_time_dt"].dt.strftime("%Y-%m").value_counts().sort_index().plot(ax=axes[1], color="#146450")
axes[1].set_title("Post publication month")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "audit_timing.png", dpi=120)
plt.show()''', "Snapshot age ranges from minutes to several years. Lifetime view counts are therefore not directly comparable. Follower counts and measured growth trajectories are absent; a fixed-age outcome cannot be reconstructed from a single recorded count."),
        ("Review label availability and repeated snapshots", "A count is usable for training only after both collection and statistics timestamps have passed.", '''display(records.loc[records["id"].duplicated(keep=False), ["id", "create_time_dt", "stats_time_dt", "available_time", "play_count"]].head(12))
print("Earliest available label:", records["available_time"].min())
print("Invalid rows:", (~records["eligible"]).sum())
print("Availability before old 70% publication boundary:", (records["available_time"] < records["create_time_dt"].quantile(.70)).sum())''', "No labels are available before the old 70% publication boundary in February 2025. A publication-only 70/15/15 split would use future observations. The implemented May/June calendar boundaries instead enforce when labels were actually available."),
    ])
    save("02_eda.ipynb", "02 - Training-only exploration", "Explore age-adjusted observed reach using only eligible training records. Validation and test labels are reserved for model selection and final evaluation.", [
        ("Set up the analysis", "Load shared configuration and plotting utilities.", SETUP, "The same configuration controls this exploration and the training CLI."),
        ("Build the training reference cohorts", "Use only posts published and observed before validation begins. Calculate 95th-percentile cutoffs within prespecified age bands.", '''from src.data import read_dataset, prepare_records, split_records, fit_cutoffs, label_records
splits = split_records(prepare_records(read_dataset(resolve(config.dataset))), config)
cutoffs = fit_cutoffs(splits.train, config.percentile, config.minimum_cohort)
training = label_records(splits.train, cutoffs).dropna(subset=["viral"])
display(cutoffs)
print("Training records:", len(training))
print("Positive prevalence:", training["viral"].mean())''', "The reference cutoffs differ by observation age and are estimated from training alone. Positives comprise approximately 5% within each supported training cohort, allowing ties. This is relative high snapshot reach, not audience-normalized or culturally proven virality."),
        ("Inspect view and age distributions", "Use a log view scale to reveal the long right tail, then show cohort size together with positive rate.", '''import numpy as np
from src.research import group_summary
fig, axis = plt.subplots(figsize=(9, 4))
axis.hist(np.log1p(training["play_count"]), bins=70, color="#146450")
axis.set_xlabel("log(1 + views)")
axis.set_title("Training snapshot reach")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "training_views.png", dpi=120)
plt.show()
display(group_summary(training, "age_band"))''', "A few videos have extremely high reach. Cohort percentiles reduce the influence of scale differences but broad age bands do not fully remove maturity, topic, selection, or historical-period effects."),
        ("Compare duration and place categories", "Show both group counts and age-adjusted positive rates. Tagged places do not identify the video's general topic.", '''training["duration_band"] = pd.cut(training["duration"], [0, 15, 30, 60, 3600], include_lowest=True)
display(group_summary(training, "duration_band"))
display(group_summary(training, "poi_category").head(15))
training["post_hour_utc"] = training["create_time_dt"].dt.hour
display(group_summary(training, "post_hour_utc"))''', "Differences are descriptive associations. A group needs sufficient sample size before its rate is useful, and these comparisons do not establish that editing duration or choosing a tagged place causes reach."),
        ("Inspect content statistics and engagement outcomes", "Feature summaries use only the allowlist. Engagement is inspected separately as an observed outcome.", '''from src.features import build_features
features = build_features(training)
display(features.describe().T)
outcome_names = ["play_count", "digg_count", "comment_count", "share_count", "collect_count"]
display(training.groupby("viral")[outcome_names].median())
print("Raw creator IDs, outcome counts, quality scores, and snapshot ages are absent from features:")
print(features.columns.tolist())''', "Likes, comments, shares, and saves are recorded after posting and remain outside the predictors. Creator status at publication and vq_score availability cannot be verified, so they are also excluded from the first model."),
    ])
    save("03_model_preparation.ipynb", "03 - Target and model preparation", "Construct point-in-time splits, frozen age-band targets, and the explicit feature matrix. This notebook inspects preparation without fitting a classifier.", [
        ("Set up paths", "Use the shared default experiment configuration.", SETUP, "Changing configs/default.json changes the reproducible experiment; it does not silently modify any raw data."),
        ("Select snapshots at the split boundaries", "Training labels must be available before May; validation labels before June. Resolve repeated posts independently within each availability window.", '''from src.data import read_dataset, prepare_records, split_records, fit_cutoffs, describe_splits
prepared = prepare_records(read_dataset(resolve(config.dataset)))
splits = split_records(prepared, config)
cutoffs = fit_cutoffs(splits.train, config.percentile, config.minimum_cohort)
display(describe_splits(splits, cutoffs))
print("Train labels before validation posts:", splits.train["available_time"].max() < splits.validation["create_time_dt"].min())
print("Validation labels before test posts:", splits.validation["available_time"].max() < splits.test["create_time_dt"].min())''', "The default split yields 229,665 training, 29,633 validation, and 33,237 test posts. All eligible split rows have supported age bands. Many raw posts are excluded because their outcomes became available too late for their designated period; they must not be added back to inflate training size."),
        ("Freeze training-derived age cutoffs", "Create nullable labels using a shared training reference. Unsupported cohorts remain unlabeled.", '''from src.data import label_records
train_rows = label_records(splits.train, cutoffs).dropna(subset=["viral"])
validation_rows = label_records(splits.validation, cutoffs).dropna(subset=["viral"])
test_rows = label_records(splits.test, cutoffs).dropna(subset=["viral"])
display(cutoffs)
print("Labeled rows:", len(train_rows), len(validation_rows), len(test_rows))''', "The 95th-percentile rule is fitted once on training. Validation/test prevalence is allowed to differ from 5%; recalculating their percentiles would change the evaluation question using held-out outcomes."),
        ("Build aligned feature matrices", "Derive content and posting-time features with the same function used by the API. Numeric imputation, scaling, and category handling are learned later on training only.", '''from src.features import build_features, FEATURES
X_train, X_validation, X_test = [build_features(rows) for rows in [train_rows, validation_rows, test_rows]]
y_train, y_validation, y_test = [rows["viral"].astype(int) for rows in [train_rows, validation_rows, test_rows]]
print("Feature shapes:", X_train.shape, X_validation.shape, X_test.shape)
print("Aligned train indexes:", X_train.index.equals(y_train.index))
display(X_train.head())
print("Feature allowlist:", FEATURES)''', "Each matrix has identical columns and row alignment. Outcomes, snapshot-age context, raw identifiers, creator badges, internal platform scores, and post-publication settings cannot enter through the feature builder."),
    ])
    save("04_model_training.ipynb", "04 - Train, calibrate, and select", "Run the reusable training pipeline when requested, then inspect its saved selection evidence. The final test is never used to choose a model, calibrator, or decision threshold.", [
        ("Set up paths", "Use the same configuration and outputs as the command-line trainer.", SETUP, "The trained artifact contains preprocessing, the selected classifier, its calibrator, cutoffs, and experiment metadata together."),
        ("Run or inspect the reproducible experiment", "Set RUN_TRAINING to True to reproduce training. The default loads the existing real-data artifact and does not repeat test evaluation.", '''RUN_TRAINING = False
from src.model import load_bundle
from src.train import train
if RUN_TRAINING:
    bundle = train(config)
else:
    bundle = load_bundle(resolve(config.model))
report = bundle.metadata
print("Selected:", report["selected_model"])
print("Fitted records:", report["fitted_rows"])
print("Dataset SHA256:", report["dataset_sha256"])
display(pd.DataFrame(report["comparison"]).drop(columns="confusion_matrix"))''', "Four candidates are compared: prevalence, logistic regression, random forest, and histogram gradient boosting. The default real-data run selects random forest by validation average precision. This selection does not use test scores."),
        ("Review calibration and decision rules", "Validation is split into separate earlier calibration and later selection subsets. Fit a sigmoid calibrator on the first; select the model and F1 decision threshold on the second.", '''print("Calibration rows:", report["validation_calibration_rows"])
print("Selection rows:", report["validation_selection_rows"])
print("Validation-selected decision threshold:", report["decision_threshold"])
display(pd.Series(report["selection_metrics"]))''', "Calibration and selection have disjoint rows, and all their labels are available before the test publication period. Selecting an F1 threshold is a documented operating choice, not proof that false positives and false negatives have equal product cost."),
        ("Inspect predictive associations", "Permutation importance is measured on validation rows, using average precision. Positive values indicate a drop when a feature is shuffled.", '''importance = pd.read_csv(RUN_DIR / "feature_importance.csv")
display(importance)
fig, axis = plt.subplots(figsize=(9, 5))
importance.head(12).sort_values("importance").plot.barh(x="feature", y="importance", ax=axis, color="#146450", legend=False)
axis.set_title("Validation permutation importance")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "validation_importance.png", dpi=120)
plt.show()''', "These are model associations, not causal edit recommendations. Correlated predictors can share importance, and small or negative values can reflect sampling variability. The report uses permutation importance rather than claiming SHAP or causal explanations were implemented."),
    ])
    save("05_model_evaluation.ipynb", "05 - Locked temporal evaluation", "Inspect the saved June-post holdout after model selection. This is reporting from a single locked run, not an opportunity to tune against the test.", [
        ("Set up paths and load saved evidence", "Read the selected artifact's metadata; do not fit or select models in this notebook.", SETUP + '\nfrom src.model import load_bundle\nreport = load_bundle(resolve(config.model)).metadata', "The report is attached to the exact model artifact, with run ID and dataset hash. Historical estimates remain conditional on the sampled dataset and its observation process."),
        ("Compare test metrics with the prevalence baseline", "Average precision measures rare-class ranking; Brier score and log loss assess probability quality. Precision and recall use the frozen validation threshold.", '''display(pd.DataFrame({"selected_model": report["test_metrics"], "prevalence_baseline": report["test_prevalence_baseline"]}))''', "The default random forest achieves about 0.115 average precision on a test set with 0.087 positive prevalence, and about 0.573 ROC-AUC. This is modest discrimination, not evidence of highly accurate virality prediction. At the chosen threshold, precision is about 0.151 and recall about 0.099."),
        ("Plot precision-recall and calibration", "Use the already saved test predictions to visualize ranking and reliability without changing the model.", '''from sklearn.metrics import PrecisionRecallDisplay
predictions = pd.read_csv(RUN_DIR / "test_predictions.csv")
calibration = pd.read_csv(RUN_DIR / "calibration.csv")
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
PrecisionRecallDisplay.from_predictions(predictions["viral"], predictions["probability"], ax=axes[0])
axes[0].axhline(predictions["viral"].mean(), linestyle="--", color="#999999", label="Prevalence")
axes[0].legend()
axes[1].plot(calibration["mean_probability"], calibration["observed_rate"], marker="o", color="#146450")
axes[1].plot([0, 1], [0, 1], linestyle="--", color="#999999")
axes[1].set(xlabel="Mean predicted probability", ylabel="Observed positive rate", title="Test calibration")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "test_evaluation.png", dpi=120)
plt.show()
display(calibration)''', "A curve above positive prevalence shows ranking information, but a small gain has limited decision value. Calibration must be judged with bin counts; a sigmoid fit on May data does not guarantee reliable probabilities after later distribution shift."),
        ("Inspect subgroups and errors", "Report new-creator and age-band results with sample sizes. Read error examples without reselecting the model.", '''subgroups = pd.read_csv(RUN_DIR / "subgroups.csv")
display(subgroups.loc[subgroups["field"].isin(["new_creator", "age_band"])])
display(pd.read_csv(RUN_DIR / "errors.csv").head(15))
print("New-creator test posts:", report["new_creator_test_rows"])
display(pd.Series(report["limitations"]))''', "Single-class or sparse groups cannot support all ranking metrics. New-creator performance is a subgroup diagnostic, not a wholly creator-disjoint training design. The model has no validated Philippine or 2026 holdout, and its scores must not be sold as guaranteed future reach."),
    ])
    save("06_software_and_deployment.ipynb", "06 - Software and deployment checks", "Exercise the real model through the API and document the exact local and container startup paths. No external credentials or deployment account are required for these checks.", [
        ("Set up paths", "Use the trained artifact produced by the shared pipeline.", SETUP, "The API and command-line training use one feature builder and artifact schema, avoiding notebook/serving feature drift."),
        ("Run an in-process API prediction", "Test readiness and predict from the supplied example payload using the trained model.", '''from fastapi.testclient import TestClient
from src.api import create_app
payload = json.loads((PROJECT_ROOT / "examples/prediction.json").read_text())
with TestClient(create_app(resolve(config.model))) as client:
    print("Readiness:", client.get("/health/ready").json())
    response = client.post("/api/predict", json=payload)
    response.raise_for_status()
    display(pd.Series(response.json()))''', "The response is a historical metadata estimate with explicit scope warnings. Inputs do not include views or engagement, and the software does not claim to inspect uploaded video pixels or audio."),
        ("Check observed reach against a reference cohort", "Use outcomes only in the separate post-publication endpoint.", '''snapshot = json.loads((PROJECT_ROOT / "examples/benchmark.json").read_text())
with TestClient(create_app(resolve(config.model))) as client:
    response = client.post("/api/benchmark", json=snapshot)
    response.raise_for_status()
    display(pd.Series(response.json()))''', "This is an observed snapshot comparison. Engagement rates are descriptive ratios, not inputs to the pre-publication classifier. Unsupported age cohorts return an explicit validation error rather than a fabricated cutoff."),
        ("Confirm input guards and launch commands", "Check that a future-outcome field cannot be submitted as a prediction input, then display reproducible commands.", '''with TestClient(create_app(resolve(config.model))) as client:
    invalid = client.post("/api/predict", json={**payload, "play_count": 1000000})
    print("Outcome field rejected:", invalid.status_code == 422)
print("Local: python -m uvicorn src.api:app --host 127.0.0.1 --port 8000")
print("Tests: python -m unittest discover -s tests -v")
print("Container: docker build -t tiktok-reach-lab .")
print("See doc/DEPLOYMENT.md for configuration and rollout checks.")''', "A ready endpoint requires a compatible trained artifact. The container packages only serving code, web assets, and the model, not the raw dataset. Passing software checks does not establish adequate model quality for high-stakes or guaranteed commercial claims."),
    ])


if __name__ == "__main__":
    main()
