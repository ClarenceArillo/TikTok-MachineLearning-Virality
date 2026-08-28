# Working With an AI Agent: Instagram Virality ML Project Prompt Guide

This document gives you step-by-step prompts to use with an AI agent while completing the Instagram viral post prediction project.

The goal is to help you guide the agent clearly, avoid vague requests, and make sure each stage produces useful project artifacts.

## Project Context to Give the Agent First

Use this prompt at the beginning of a new AI-agent session:

```text
You are helping me complete a machine learning project titled "Predicting Instagram Post Virality Using Machine Learning for Content Ranking and Recommendation."

The dataset is Instagram_Analytics.csv. The target variable is performance_bucket_label with four classes: low, medium, high, and viral.

The project must predict Instagram post performance while avoiding data leakage. For the main model, do not use post-publication outcome features such as likes, comments, shares, saves, reach, impressions, engagement_rate, or followers_gained as predictors.

The main prediction features should come from account, content, and posting-time information, such as account_type, follower_count, media_type, content_category, traffic_source, has_call_to_action, post_hour, day_of_week, caption_length, and hashtags_count.

The project should compare classification models such as Logistic Regression, Decision Tree, Random Forest, and XGBoost. It should evaluate accuracy, precision, recall, F1-score, and confusion matrix. It should also explain that predicted viral probability can be used as one signal in a hypothetical ranking system, but it is not the same as a real personalized Instagram recommendation algorithm.

Before making changes, inspect the existing files and documentation, then follow the existing project direction.
```

## Step 1: Inspect the Project Folder

Use this when you want the agent to understand what already exists:

```text
Inspect my project folder. Identify the dataset, documentation files, and any code or notebook files. Summarize the current project structure and tell me what files still need to be created to complete the machine learning workflow.
```

Expected output:

- project folder summary
- existing documentation summary
- missing notebooks/scripts list
- recommended next action

## Step 2: Understand the Dataset

Use this before writing any modeling code:

```text
Analyze Instagram_Analytics.csv. Show the number of rows and columns, column names, data types, missing values, duplicate rows, target class distribution, and basic descriptive statistics. Also identify which columns are safe prediction features and which columns may cause data leakage.
```

Expected output:

- dataset shape
- column summary
- missing-value report
- target distribution
- leakage feature list
- safe feature list

## Step 3: Define the ML Problem Clearly

Use this when writing the problem statement or methodology:

```text
Help me define the machine learning problem for this project. Explain why this is a multiclass classification problem, what the target variable is, what the model should predict, and why post-publication engagement metrics must be excluded from the main prediction model.
```

Expected output:

- formal problem definition
- target explanation
- prediction-time explanation
- data leakage explanation

## Step 4: Create a Clean Project Structure

Use this before creating notebooks or scripts:

```text
Create a clean project structure for this Instagram virality prediction project. Include folders for notebooks, source code, outputs, models, reports, and figures. Do not delete existing files. Add only the folders and starter files needed for a clear machine learning workflow.
```

Suggested structure:

```text
dataset/
doc/
notebooks/
src/
outputs/
outputs/figures/
outputs/reports/
models/
```

## Step 5: Create the Data Understanding Notebook

Use this for the first notebook:

```text
Create a notebook for data understanding. It should load Instagram_Analytics.csv, display dataset shape, preview rows, list column types, check missing values, check duplicates, inspect the target distribution, and save useful summary tables or figures to the outputs folder.
```

Expected file:

```text
notebooks/01_data_understanding.ipynb
```

## Step 6: Create the EDA Notebook

Use this for exploratory analysis:

```text
Create an exploratory data analysis notebook for this project. Analyze how performance_bucket_label relates to media_type, account_type, content_category, follower_count, post_hour, day_of_week, caption_length, hashtags_count, and has_call_to_action. Include clear plots and short written observations after each major chart.
```

Expected file:

```text
notebooks/02_eda.ipynb
```

## Step 7: Build the Feature Policy

Use this before preprocessing:

```text
Create a feature policy for the project. Separate columns into safe pre-publication prediction features, post-publication leakage features, identifier columns, target columns, and optional analysis-only columns. Explain the reason for each group.
```

Recommended safe main-model features:

```text
account_type
follower_count
media_type
content_category
traffic_source
has_call_to_action
post_hour
day_of_week
caption_length
hashtags_count
```

Recommended leakage features to exclude from the main model:

```text
likes
comments
shares
saves
reach
impressions
engagement_rate
followers_gained
```

## Step 8: Build the Preprocessing Pipeline

Use this when creating reusable code:

```text
Create a preprocessing pipeline for the Instagram virality classification project. Use safe pre-publication features only. Handle categorical variables with one-hot encoding, numerical variables with appropriate preprocessing, and split the data into train and test sets. Keep the pipeline compatible with Logistic Regression, Decision Tree, Random Forest, and XGBoost.
```

Expected outputs:

- clean feature matrix
- target vector
- train/test split
- reusable preprocessing pipeline

## Step 9: Train a Baseline Model

Use this before advanced models:

```text
Train a simple baseline model for performance_bucket_label. First calculate the random or majority-class baseline. Then train Logistic Regression using the safe pre-publication features. Evaluate accuracy, precision, recall, F1-score, and confusion matrix. Explain whether the model performs meaningfully above the baseline.
```

Expected output:

- baseline score
- Logistic Regression metrics
- confusion matrix
- short interpretation

## Step 10: Train Decision Tree and Random Forest

Use this after the baseline:

```text
Train Decision Tree and Random Forest classifiers using the same safe pre-publication features and preprocessing strategy. Compare their performance against Logistic Regression using accuracy, macro precision, macro recall, macro F1-score, and confusion matrices. Save the results in a model comparison table.
```

Expected output:

- Decision Tree metrics
- Random Forest metrics
- comparison table
- interpretation

## Step 11: Train XGBoost

Use this if XGBoost is available in the environment:

```text
Train an XGBoost classifier for the Instagram virality prediction task using the safe pre-publication features. Evaluate it with the same metrics as the other models. Compare it against Logistic Regression, Decision Tree, and Random Forest. If XGBoost is not installed, explain how to install it or provide a fallback model.
```

Expected output:

- XGBoost metrics
- updated comparison table
- best-model discussion

## Step 12: Run the Leakage Experiment

Use this to prove why leakage matters:

```text
Run a controlled leakage experiment. Train one model using only safe pre-publication features and another model that incorrectly includes post-publication engagement metrics such as likes, comments, shares, saves, reach, impressions, engagement_rate, and followers_gained. Compare their performance and explain why the leakage model is not valid for pre-publication prediction.
```

Expected output:

- safe model result
- leakage model result
- explanation of artificially high performance
- warning for final report

## Step 13: Tune the Best Model

Use this only after the first model comparison:

```text
Select the best-performing valid model from the safe-feature experiments. Tune its most important hyperparameters using cross-validation. Do not tune on the test set. Report the best parameters, validation performance, final test performance, and whether tuning improved the model.
```

Expected output:

- selected model
- hyperparameter search space
- best parameters
- validation metrics
- final test metrics

## Step 14: Explain Model Results

Use this when preparing interpretation:

```text
Explain the best valid model. Show feature importance or model coefficients where appropriate. If possible, use SHAP for interpretability. Clearly state that feature importance shows association with model predictions, not causation.
```

Expected output:

- top influential features
- plots or tables
- careful interpretation
- causation warning

## Step 15: Generate Viral Probability

Use this when creating prediction output:

```text
Create a prediction function that accepts a new Instagram post's safe pre-publication features and returns the predicted class plus the probability of each performance bucket, especially the probability of the viral class.
```

Expected output:

- reusable prediction function
- example input
- example output
- viral probability value

## Step 16: Build the Conceptual Ranking Layer

Use this for the recommendation/ranking part:

```text
Design a conceptual content-ranking score that uses predicted viral probability as one signal. Combine it with hypothetical signals such as freshness, relevance, content quality, safety, and diversity. Explain that this is not Instagram's real algorithm and that viral probability alone should not determine ranking.
```

Example ranking formula:

```text
ranking_score =
    0.35 * viral_probability
  + 0.25 * relevance_score
  + 0.15 * freshness_score
  + 0.15 * quality_score
  + 0.10 * diversity_score
```

## Step 17: Create a Ranking Simulation

Use this if you need a demo:

```text
Create a ranking simulation using sample posts. For each post, calculate predicted viral probability, assign hypothetical relevance/freshness/quality/diversity scores, compute a final ranking score, and sort posts from highest to lowest. Explain how the ranking changes when viral probability is only one component.
```

Expected output:

- simulated candidate posts
- ranking score table
- sorted ranking output
- explanation

## Step 18: Save the Trained Model

Use this near the end of modeling:

```text
Save the final valid preprocessing pipeline and trained model to the models folder. Also create a short script that can load the saved model and make predictions on new Instagram post examples.
```

Expected outputs:

```text
models/instagram_virality_model.pkl
src/predict.py
```

## Step 19: Create Final Figures and Tables

Use this for report assets:

```text
Generate final report-ready figures and tables for this project, including target distribution, important EDA charts, model comparison table, confusion matrix for the best valid model, feature importance, and the leakage experiment comparison. Save them in outputs/figures and outputs/reports.
```

Expected outputs:

- PNG charts
- CSV or Markdown tables
- final model comparison

## Step 20: Write the Methodology Section

Use this for documentation:

```text
Write the methodology section for my final project report. Include dataset description, feature selection, data leakage prevention, preprocessing, train/test split, baseline model, model comparison, evaluation metrics, leakage experiment, model explainability, and conceptual ranking simulation.
```

Expected output:

- polished methodology text
- academic tone
- clear ML workflow

## Step 21: Write the Results Section

Use this after experiments are complete:

```text
Write the results and discussion section using the actual model metrics from my experiment outputs. Compare all valid models, identify the best model, explain whether performance is above the baseline, discuss confusion matrix patterns, and interpret the leakage experiment.
```

Important instruction:

```text
Use actual results from the generated output files. Do not invent metrics.
```

## Step 22: Write the Limitations Section

Use this for a defensible final report:

```text
Write the limitations section for this project. Discuss dataset limitations, missing user-level behavior, missing watch-time and retention data, lack of image/video/content understanding, target-label limitations, data leakage risk, and why this project cannot reproduce Instagram's real personalized recommendation system.
```

Expected output:

- honest limitations
- clear distinction between prediction and recommendation
- future work ideas

## Step 23: Write the Conclusion

Use this at the end:

```text
Write the conclusion for my Instagram virality prediction project. Summarize the goal, dataset, modeling approach, best result, data leakage lesson, ranking-system concept, limitations, and future improvements.
```

Expected output:

- final conclusion
- concise academic style
- no exaggerated claims

## Step 24: Review the Whole Project

Use this before submission:

```text
Review the entire project folder as if you are grading it. Check the documentation, notebooks, code, outputs, figures, model files, and final report. Identify missing pieces, inconsistent claims, invented metrics, data leakage problems, unclear explanations, and formatting issues.
```

Expected output:

- project readiness checklist
- issues to fix
- final recommendations

## Step 25: Ask the Agent to Fix Issues

Use this after the review:

```text
Fix the issues found in the project review. Keep changes focused. Do not delete existing work unless it is clearly unnecessary or duplicated. After fixing, summarize exactly what changed and what still needs manual review.
```

Expected output:

- fixed files
- short change summary
- remaining manual checks

## Step 26: Prepare for Presentation

Use this if you need slides or speaking notes:

```text
Create a presentation outline for this project. Include slides for project title, problem statement, dataset, data leakage, feature selection, EDA insights, model comparison, best model, leakage experiment, ranking simulation, limitations, conclusion, and future work. Add short speaker notes for each slide.
```

Expected output:

- slide-by-slide outline
- speaker notes
- clean story flow

## Step 27: Final Submission Checklist

Use this at the very end:

```text
Create a final submission checklist for this project. Check that the dataset is present, notebooks run in order, code is organized, outputs are saved, model metrics are real, leakage is addressed, documentation is complete, and the final report does not claim to reproduce Instagram's actual recommendation algorithm.
```

## Prompts for Common Problems

### If the Model Accuracy Is Low

```text
My valid pre-publication model accuracy is close to the 25% random baseline. Help me explain this result academically. Make it clear that this does not mean the project failed; it may show that the available pre-publication features are insufficient for reliable four-class virality prediction.
```

### If the Leakage Model Performs Much Better

```text
The model using engagement metrics performs much better than the safe model. Help me explain why this is data leakage and why those results should not be used as the main model performance.
```

### If XGBoost Is Not Available

```text
XGBoost is not available in my environment. Update the project workflow to continue with Logistic Regression, Decision Tree, and Random Forest. Explain that XGBoost was planned but omitted due to environment limitations.
```

### If the Agent Tries to Claim This Is Instagram's Real Algorithm

```text
Revise the explanation. Do not claim this project reproduces Instagram's real recommendation algorithm. State that this is a simplified academic model for predicting post performance and a conceptual demonstration of how viral probability could be used as one ranking signal.
```

### If the Agent Invents Results

```text
Check the actual output files and notebook results. Replace any invented or placeholder metrics with real measured values. If a metric has not been generated yet, mark it as TBD instead of making it up.
```

## Best Way to Work With the Agent

Give the agent one stage at a time. A strong workflow is:

```text
1. Inspect the project.
2. Understand the dataset.
3. Define safe and leakage features.
4. Build preprocessing.
5. Train baseline models.
6. Compare models.
7. Run leakage experiment.
8. Interpret results.
9. Build ranking simulation.
10. Write final documentation.
11. Review and fix before submission.
```

Do not ask the agent to "finish everything" in one prompt unless you are ready to carefully review the result. This project has an important methodological detail: the model must not use future engagement information when the goal is pre-publication prediction.

## Master Prompt for a Full Work Session

Use this when you want the agent to work across several steps in one session:

```text
Work on the Instagram virality prediction project end to end for the next development stage.

First inspect the current project files. Then identify the next missing or incomplete step in the ML workflow. Make focused changes only. Preserve existing documentation and do not delete files without asking.

Use Instagram_Analytics.csv as the dataset. The target is performance_bucket_label. For the main valid model, exclude post-publication leakage features: likes, comments, shares, saves, reach, impressions, engagement_rate, and followers_gained.

Build or update the workflow using safe pre-publication features only. Evaluate models using accuracy, precision, recall, F1-score, and confusion matrix. Compare against the approximate 25% random baseline for four balanced classes.

If you create metrics, use real computed results only. Do not invent numbers. If a step cannot be completed, explain why and tell me the exact next action.

At the end, summarize changed files, generated outputs, commands/tests run, and remaining tasks.
```

