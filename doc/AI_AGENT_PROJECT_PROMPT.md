# Project Development Instructions

## Scope and source of truth

Maintain the executable TikTok Reach Lab research pipeline, local UI, and API. Read README, technical documentation, and the actual shared modules before changing behavior. Do not claim unimplemented video, Gemini, scraping, follower-normalization, or early-growth features exist.

## Target and time boundaries

- Virality means observed views at or above the training-only 95th percentile within snapshot-age band.
- Preserve the immutable raw Parquet shard.
- Availability is the later of stats and collection times.
- Select duplicate snapshots only after applying the partition's availability boundary.
- Use the explicit May/June 2025 boundaries in configuration. Publication-only 70/15/15 is not valid for these observation dates.
- Fit cutoffs/preprocessing on training only; calibrate on the earlier validation subset and select on the later subset.
- Never use the final test to tune, select, or recalibrate. A changed research claim needs a fresh independent evaluation.
- Unsupported/invalid records remain unlabeled and their exclusions are reported.

## Feature contract

Use only the allowlists in `src/features.py`. Do not add outcomes, timestamps of later observations, age cohorts, raw IDs, internal scores, creator status, or historical outcome aggregates without establishing their actual prediction-time availability. Content metadata currently assumes no later edits; disclose that limitation.

## Notebook contract

Every section follows this exact order:

1. Markdown `## Section title`.
2. Short `**Description:**` paragraph in the same markdown cell.
3. Code cell.
4. Markdown `**Interpretation:**` paragraph below the code.

Do not make interpretations headings or code comments. Do not invent results. Use shared functions instead of copying feature/target/splitting implementations. Preserve personal notebook notes unless an intentional regeneration is requested.

## Verification and reporting

Run `python -m unittest discover -s tests -v` and relevant notebook/API checks after changes. Document what actually ran and any environment limits. Keep the trained artifact, report run ID, and data/model hashes together. Use pinned runtime versions. The artifact format uses trusted local joblib files, never arbitrary user uploads.

The baseline currently has modest discrimination; software completion is not a claim of guaranteed virality accuracy. Update README and technical/product documentation when changing implemented behavior. Keep future proposals separate from shipped capabilities.
