# Generated evidence

`run/` is the current reproducible experiment. Its model metadata and artifact manifest identify the exact run. Notebook plots are saved under `run/figures/`; source-data audits, cutoffs, selection/evaluation metrics, calibration, and feature importance are saved alongside them.

Per-post test predictions and error examples are generated locally and ignored by Git. The aggregate report is exposed by the app without publishing individual post IDs.

`reports/` and `figures/` retain the original exploratory audits for historical reference. They predate the new target and availability-aware split; they are not the source of current labels or model results. In particular, older timestamp-null summaries used a different parser. Use `run/schema_audit.csv` and `run/data_audit.json` for the current audit.

The default paths represent one current experiment and are overwritten on retraining. Copy the model and run directory together before a new experiment if you need to retain prior evidence. `executed/` is the execution script's default notebook output directory; `--in-place` instead saves cell outputs in `notebooks/`.
