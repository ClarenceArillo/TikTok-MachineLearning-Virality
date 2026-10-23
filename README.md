# TikTok Viral Post Prediction & Virality Factor Analysis

Machine learning system to predict whether a TikTok post will achieve virality and identify key contributing factors, built with strict prediction-time target leakage prevention.

## Dataset
* **Source**: [Hugging Face `SFYuki/TikTok-10M`](https://huggingface.co/datasets/SFYuki/TikTok-10M/tree/main/data)
* **Local File**: `dataset/train-00000-of-00010.parquet` (1,000,000 rows, 55 columns, ~963 MB)

## Documentation
* [Feature Columns Data Dictionary](doc/DATA_DICTIONARY.md): Complete field guide for all 55 dataset columns, data types, missing rates, and leakage classifications.
* [Technical Documentation](doc/TikTok_Virality_Prediction_Technical_Documentation.md): Comprehensive project architecture, roadmap, and modeling guidelines.
* [AI Agent Project Prompt](doc/AI_AGENT_PROJECT_PROMPT.md): System prompt and experimental constraints.

## Project Structure
* `dataset/`: Raw parquet data files (never modified directly).
* `doc/`: Technical documentation and data dictionaries.
* `notebooks/`:
  * `01_data_understanding.ipynb`: Initial data audit, schema validation, and missing value checks.
  * `02_eda.ipynb`: Exploratory data analysis and factor correlations.
* `outputs/`:
  * `figures/`: Visualizations and distribution charts.
  * `reports/`: Audit summaries and metric CSV files.
* `src/`: Modular feature engineering and modeling pipelines.
* `models/`: Saved model weights and artifact files.