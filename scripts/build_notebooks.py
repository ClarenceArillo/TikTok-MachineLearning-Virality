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
    save("03_model_preparation.ipynb", "03 - Target and model preparation", "Construct point-in-time splits, frozen age-band targets, metadata baselines, and the caption-plus-metadata feature frame. This notebook inspects preparation without fitting a classifier or vocabulary.", [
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
        ("Build content and metadata feature matrices", "Use the shared content feature builder and compare the columns consumed by the selected content model with the original metadata baselines. Preprocessing is learned later on training only.", '''from src.features import build_content_features, build_features, CONTENT_FEATURES, FEATURES, RAW_FEATURES
X_train, X_validation, X_test = [build_content_features(rows) for rows in [train_rows, validation_rows, test_rows]]
y_train, y_validation, y_test = [rows["viral"].astype(int) for rows in [train_rows, validation_rows, test_rows]]
print("Shared serving frame shapes:", X_train.shape, X_validation.shape, X_test.shape)
print("Aligned train indexes:", X_train.index.equals(y_train.index))
display(X_train[CONTENT_FEATURES].head())
print("Publication-time raw allowlist:", RAW_FEATURES)
print("Selected content model columns:", CONTENT_FEATURES)
print("Metadata baseline columns:", FEATURES)
print("Metadata-only training shape:", build_features(train_rows).shape)''', "The serving frames have identical columns and aligned rows. The current combined model consumes caption/hashtag text plus nine numeric and three categorical features; it omits month, hour, and weekday. Original metadata baselines use 17 engineered columns. TF-IDF vocabulary, imputation, scaling, and categories are fitted on training alone in notebook 04."),
        ("Verify that observed outcomes cannot change features", "Change recorded outcomes on a small copy and assert that the publication-time content features remain identical.", '''from src.data import OUTCOMES
sample = train_rows.head(10).copy()
original_features = build_content_features(sample)
sample[OUTCOMES] = 999999999
pd.testing.assert_frame_equal(original_features, build_content_features(sample))
print("PASS: changing views, likes, comments, shares, and saves leaves all prediction features unchanged")''', "The predictor reads only the publication-time allowlist. Observed outcomes, snapshot-age context, raw identifiers, creator badges, internal platform scores, and post-publication settings cannot enter through this builder. Outcome counts remain available separately for target construction and descriptive creator comparisons."),
    ])
    save("04_model_training.ipynb", "04 - Train, calibrate, and select", "Compare candidates using training records and separate May calibration and selection subsets. The June research holdout was examined in earlier work and is reported without using it to choose this upgrade.", [
        ("Set up paths", "Use the same configuration and outputs as the command-line trainer.", SETUP, "The trained artifact contains preprocessing, the selected classifier, its calibrator, cutoffs, and experiment metadata together."),
        ("Run or inspect the reproducible experiment", "Set RUN_TRAINING to True to reproduce the experiment. The default reads the existing real-data artifact without retraining or repeating holdout predictions.", '''RUN_TRAINING = False
from src.model import load_bundle
from src.train import train
if RUN_TRAINING:
    bundle = train(config)
else:
    bundle = load_bundle(resolve(config.model))
report = bundle.metadata
print("Run ID:", report["run_id"])
print("Selected:", report["selected_model"])
print("Fitted records:", report["fitted_rows"])
print("Dataset SHA256:", report["dataset_sha256"])
display(pd.DataFrame(report["comparison"]).drop(columns="confusion_matrix"))''', "Eight candidates are compared: prevalence, metadata logistic regression, random forest, histogram gradient boosting, caption-only TF-IDF logistic regression, and three caption-plus-metadata logistic settings. Run 0e302fb1763f selects the combined model with C=0.3: later-May average precision is 0.151 versus 0.102 for random forest. Caption and hashtag vocabulary is learned from training alone; combined candidates omit month, hour, and weekday. The improvement is in historical ranking, not guaranteed reach."),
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
        ("Review the creator comparison references", "Inspect view ranges and engagement reference coverage learned only from eligible training posts. These summaries support post-publication comparisons.", '''reference = report["creator_reference"]
rows = [{"age_band": band, "training_posts": group["rows"], "median_views": group["views"]["p50"], "top_5_percent_views": group["views"]["p95"]} for band, group in reference["age_bands"].items()]
display(pd.DataFrame(rows))
print("Detailed age-and-view groups:", len(reference["engagement_groups"]))
print("Training positive rate:", report["training_positive_rate"])
display(pd.Series(report["validation_probability_quantiles"], name="May selection probability"))''', "All 229,665 training posts support seven age references; 20 age-and-view-size groups contain at least 100 posts. Likes, comments, shares, and saves per 1,000 views describe observed response and never enter the publication-time classifier. Sparse detailed groups fall back to the broader age reference. Selection probability quantiles support qualitative draft signals, not promises of a particular view count."),
    ])
    save("05_model_evaluation.ipynb", "05 - Historical temporal evaluation", "Inspect the saved June research holdout after validation selection. June was examined before this upgrade, so these results are a reused research check. A new future sample is needed for independent validation.", [
        ("Set up paths and load saved evidence", "Read the selected artifact's metadata; do not fit or select models in this notebook.", SETUP + '\nfrom src.model import load_bundle\nreport = load_bundle(resolve(config.model)).metadata\nprint("Run ID:", report["run_id"])\nprint(report["evaluation_status"])', "The report is attached to the exact model artifact, with run ID and dataset hash. Candidate choice, sigmoid calibration, and the decision threshold use May validation only. Historical June estimates remain conditional on the sampled dataset and its observation process; they are not a fresh independent test."),
        ("Compare research holdout metrics with the prevalence baseline", "Average precision measures rare-class ranking; Brier score and log loss assess probability quality. Precision and recall use the frozen May validation threshold.", '''display(pd.DataFrame({"selected_model": report["test_metrics"], "prevalence_baseline": report["test_prevalence_baseline"]}))''', "Run 0e302fb1763f achieves average precision 0.176 on 33,237 June posts with 0.087 positive prevalence; ROC-AUC is 0.647 and Brier score is 0.078. The prior random forest scored 0.115 average precision. At the validation-selected threshold, precision is 0.247 and recall is 0.145, so most high-reach posts are still missed. This supports a limited historical signal, not highly accurate virality or future-view prediction."),
        ("Plot precision-recall and calibration", "Use the already saved test predictions to visualize ranking and reliability without changing the model.", '''from sklearn.metrics import PrecisionRecallDisplay
predictions = pd.read_csv(RUN_DIR / "test_predictions.csv")
calibration = pd.read_csv(RUN_DIR / "calibration.csv")
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
PrecisionRecallDisplay.from_predictions(predictions["viral"], predictions["probability"], ax=axes[0])
axes[0].axhline(predictions["viral"].mean(), linestyle="--", color="#999999", label="Prevalence")
axes[0].legend()
axes[1].plot(calibration["mean_probability"], calibration["observed_rate"], marker="o", color="#146450")
axes[1].plot([0, 1], [0, 1], linestyle="--", color="#999999")
axes[1].set(xlabel="Mean predicted probability", ylabel="Observed positive rate", title="Reused June research calibration")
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
with TestClient(create_app(resolve(config.model)), base_url="http://localhost") as client:
    print("Readiness:", client.get("/health/ready").json())
    response = client.post("/api/predict", json=payload)
    response.raise_for_status()
    display(pd.Series(response.json()))''', "This endpoint returns a historical metadata estimate with explicit scope warnings. Inputs do not include views or engagement. Uploaded-file inspection and optional Gemini content review are exercised in notebook 07."),
        ("Check observed reach against a reference cohort", "Use outcomes only in the separate post-publication endpoint.", '''snapshot = json.loads((PROJECT_ROOT / "examples/benchmark.json").read_text())
with TestClient(create_app(resolve(config.model)), base_url="http://localhost") as client:
    response = client.post("/api/benchmark", json=snapshot)
    response.raise_for_status()
    display(pd.Series(response.json()))''', "This is an observed snapshot comparison. Engagement rates are descriptive ratios, not inputs to the pre-publication classifier. Unsupported age cohorts return an explicit validation error rather than a fabricated cutoff."),
        ("Confirm input guards and launch commands", "Check that a future-outcome field cannot be submitted as a prediction input, then display reproducible commands.", '''with TestClient(create_app(resolve(config.model)), base_url="http://localhost") as client:
    invalid = client.post("/api/predict", json={**payload, "play_count": 1000000})
    print("Outcome field rejected:", invalid.status_code == 422)
print("Local: python -m uvicorn src.api:app --host 127.0.0.1 --port 8000")
print("Tests: python -m unittest discover -s tests -v")
print("Container: docker build -t tiktok-reach-lab .")
print("See doc/DEPLOYMENT.md for configuration and rollout checks.")''', "A ready endpoint requires a compatible trained artifact. The container packages only serving code, web assets, and the model, not the raw dataset. Passing software checks does not establish adequate model quality for high-stakes or guaranteed commercial claims."),
    ])


def build_media_notebook():
    save("07_video_and_link_analysis.ipynb", "07 - Creator video and performance reports", "Turn uploaded drafts and published snapshots into a focused improvement plan using the real model and shared API. This notebook makes no paid Gemini requests.", [
        ("Set up shared paths", "Use the trained artifact and shared serving code.", SETUP, "This notebook exercises serving behavior. It does not refit the classifier, recalculate cutoffs, or tune against the reused research holdout."),
        ("Build a draft improvement plan", "Upload a real three-second software test clip and read the creator report: limited historical signal, priorities and one next test.", '''import os
import tempfile
from fastapi.testclient import TestClient
from scripts.create_sample_video import make_sample_video
from src.api import create_app
from src.settings import MediaSettings
from src.security import SecuritySettings

video_path = make_sample_video(PROJECT_ROOT / "outputs/demo-video.mp4")
context = {"scheduled_at": "2026-11-16T18:00:00+08:00", "caption": "A synthetic software test clip", "goal": "saves", "audience": "New creators"}
test_state = tempfile.TemporaryDirectory()
security = SecuritySettings(state_path=Path(test_state.name) / "security.sqlite3")
application = create_app(resolve(config.model), media_settings=MediaSettings(), security_settings=security)
headers = {"X-API-Key": os.getenv("VIRALITY_API_KEY", "")}
with TestClient(application, base_url="http://localhost", headers=headers) as client:
    with video_path.open("rb") as stream:
        response = client.post("/api/video", files={"video": ("demo.mp4", stream, "video/mp4")}, data={"context": json.dumps(context)})
    response.raise_for_status()
    result = response.json()
draft_report = result["creator_report"]
print(draft_report["headline"])
display(pd.DataFrame(draft_report["metrics"]))
display(pd.DataFrame(draft_report["priorities"]))
display(pd.Series(draft_report["next_test"]))
print("AI status:", draft_report["ai_status"])''', "The report offers focused next steps without treating probability as creative quality. The model uses caption text, duration and post details; it cannot judge the actual opening or sound. Synthetic noise is a software fixture, not meaningful performance evidence. Gemini receives no upload here; scene-specific creative review needs explicit consent."),
        ("Separate published reach from viewer response", "Simulate blocked retrieval, then supply views, shares, saves and comments from the same snapshot. Training references describe sampled posts, not a creator's usual audience.", '''import httpx
transport = httpx.MockTransport(lambda request: httpx.Response(403))
application = create_app(resolve(config.model), media_settings=MediaSettings(), http_transport=transport, security_settings=security)
link = "https://www.tiktok.com/@example/video/6718335390845095173"
with TestClient(application, base_url="http://localhost", headers=headers) as client:
    blocked = client.post("/api/inspect-link", json={"url": link})
    blocked.raise_for_status()
    supplied = client.post("/api/inspect-link", json={"url": link, "goal": "saves", "snapshot": {"views": 10000, "age_days": 10, "likes": 500, "shares": 20, "saves": 10, "comments": 5}})
    supplied.raise_for_status()
print("Without verified counts:", blocked.json()["status"])
print("Snapshot provenance:", supplied.json()["snapshot_source"])
published_report = supplied.json()["creator_report"]
print(published_report["headline"])
display(pd.DataFrame(published_report["metrics"]))
display(pd.DataFrame(published_report["priorities"]))
display(pd.Series(published_report["next_test"]))''', "Modest views can coexist with strong sharing or saving. Response rates use training-only references for age and, when supported, view-count group. Missing counts stay unknown, and small samples are not treated as reliable patterns. The manual snapshot is labeled user_supplied. A link review cannot watch the clip or diagnose a retention problem."),
        ("Understand optional interpretation and cost controls", "Read non-secret capabilities. Gemini receives computed analytics plus either the uploaded clip or published caption/counts, only after explicit consent.", '''with TestClient(application, base_url="http://localhost", headers=headers) as client:
    display(pd.Series(client.get("/api/capabilities").json()))
print("Set GEMINI_API_KEY, GEMINI_MODEL and a strong VIRALITY_API_KEY in the root .env, then restart.")
print("Choose Improve a draft or Review a TikTok post. Gemini is unchecked by default.")
print("Refresh/startup never calls Gemini; matching saved analyses reuse their durable result.")
print("Changed content, goal/audience, meaningful analytics or model can create new consented work.")
test_state.cleanup()''', "Gemini explains supported evidence and proposes at most three priorities and one test. Uploaded observations require valid timestamps; published advice uses caption/counts only. AI cannot replace server-built metrics, and invalid output falls back to analytics. Durable reservations, a shared daily cap and no automatic retries protect paid work across refreshes/restarts. Provider behavior is mock-tested; live advice quality and quota require a configured Google API project."),
    ])


if __name__ == "__main__":
    main()
    build_media_notebook()
