# Project Development Instructions

## Scope and source of truth

Maintain the executable TikTok Reach Lab research pipeline, creator-focused local UI, and API. Read README, technical documentation, and shared modules before changing behavior. The main result is a useful creator report: what is working, up to three evidence-based actions and one next-post experiment. Keep detailed model evidence available without making a precise viral probability or classifier cutoff the main creator recommendation.

The statistical classifier uses publication metadata; frozen training references support observed comparisons. Gemini interprets those analytics and can examine an actual uploaded video after explicit consent. Link interpretation receives statistics and caption only: never claim it watched the linked video. A failed or unavailable provider keeps the local report useful. TikTok retrieval is limited to available public or authorized data. Never invent missing counts, content-model probabilities, follower normalization, retention, causal reasons or measured growth.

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

The model's measured limits remain explicit; software completion or fluent coaching is not a claim of accurate future virality prediction. Compare candidate models using validation, report test metrics honestly as a reused research evaluation, and collect a fresh evaluation period before independent accuracy claims. Preserve previous artifacts/reports before deliberate retraining. Update README and technical/product documentation when changing implemented behavior. Keep future proposals separate from shipped capabilities.

## Coaching and paid-work contract

The selected goal is reach, engagement, saves, shares, product promotion, affiliate commission or shop orders. Audience, product brief, market and advice language are coaching context, never prediction features. Keep server-built measurements authoritative. Commerce priorities require valid fact and curated strategy citations; source URLs come from the server registry. Respect source review dates and exclude expired trend-sensitive rules. Google Trends PH RSS refreshes every ten minutes through one bounded, fixed-source background task. Exclude stale and mismatched-market topics from AI context. Search interest cannot establish TikTok technique popularity. Feed updates must not trigger AI or invalidate paid-review reservations. No commerce predictor or approved TikTok Discovery integration is implemented. See SOURCE_REVIEW.md and COMMERCE_RESEARCH.md before changing commerce assumptions. Separate observations, unknowns, weak historical signals and proposed experiments. A next test names one change and a matching metric; do not promise uplift or describe correlation as causation.

Page loads and app restarts must never invoke Gemini. Paid work needs explicit consent and the server access key. Use durable atomic request reservations and the daily attempt allowance; never silently retry a failed/uncertain request. New coaching cache identities must include request kind, relevant analytics, goal/audience, model/prompt version and the existing principal scope. Preserve legacy stored review identities rather than turning an old request into a new charge. Keep the state volume private and persistent; see SECURITY.md before changing these rules.
