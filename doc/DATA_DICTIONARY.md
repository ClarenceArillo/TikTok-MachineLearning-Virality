# Data Dictionary and Feature Policy

Source: local `dataset/train-00000-of-00010.parquet`, a shard of SFYuki/TikTok-10M. The raw audit has 1,000,000 rows, 55 columns, and 998,590 unique post IDs. `outputs/run/schema_audit.csv` records actual Arrow types and null counts for every column after notebook 01 runs.

## Modeling policy

Only eight raw fields enter the publication-time feature builder: `create_time`, `duration`, `desc`, `challenges`, `music_duration`, `music_original`, `poi_category`, and `poi_tt_type_name_super`. Content metadata is assumed to describe the original post; edit history is unavailable. No feature can bypass this allowlist by appearing in a source row.

Views define an age-adjusted observed target: compare with the **training-only 95th percentile in the same snapshot-age band**. Other engagement counts are descriptive outcomes. Training outcomes also supply a separate creator reference: view distributions by age and engagement rates per 1,000 views. This reference supports published-video comparisons; it never enters the pre-publication feature matrix. `stats_time` defines age; `max(stats_time, collected_time)` defines availability. Neither observation timestamps nor age/cutoff context enter predictors.

There is no follower-count column, no full media payload, and no sufficient aligned repeated-snapshot corpus for growth modeling. Raw IDs support validation, deduplication, and subgroup reporting only.

## All 55 source columns

| Column | Meaning / interpretation | Implemented treatment |
| --- | --- | --- |
| id | Video/post identifier | Required; deduplicate within availability window |
| collected_time | Record collection timestamp | Availability audit only |
| create_time | Publication Unix seconds | UTC posting features and splits |
| desc | Caption/description | Deterministic text statistics; caption text for training-fitted TF-IDF candidates |
| duet_display | Duet display control | Excluded; timing/semantics not relied on |
| duet_enabled | Duet permission flag | Excluded; mutable control |
| duet_info_duet_from_id | Source duet post identifier | Excluded |
| is_ad | Advertisement flag | Excluded; historical availability unverified |
| item_comment_status | Comment permission/status | Excluded; mutable control |
| item_mute | Muting/status flag | Excluded; may change after publication |
| item_control_can_repost | Repost control | Excluded |
| official_item | Official-item flag | Excluded; timing unverified |
| original_item | Original-item flag | Excluded; timing unverified |
| share_enabled | Share control | Excluded |
| playlist_id | Creator playlist identifier | Excluded |
| stitch_display | Stitch display control | Excluded |
| stitch_enabled | Stitch permission | Excluded |
| diversification_id | Internal platform classification identifier | Excluded; generation time unverified |
| stats_time | Count snapshot timestamp | Age and availability only |
| collect_count | Saves/bookmarks | Outcome analysis only |
| comment_count | Comments | Outcome analysis only |
| digg_count | Likes | Outcome analysis only |
| play_count | Recorded views | Target only, never a predictor |
| share_count | Shares | Outcome analysis only |
| vq_score | Platform quality score of unverified provenance/timing | Excluded |
| duration | Video duration in seconds | Numeric content feature |
| share_cover | Cover asset metadata/URLs | Excluded |
| poi_id | Tagged point-of-interest identifier | Excluded |
| poi_name | Tagged place name | Excluded |
| address | Tagged place address | Excluded |
| city | Tagged place city | Excluded from initial model |
| city_code | Tagged place city code | Excluded |
| country_code | Tagged location/country code | Excluded; not proof of creator/viewer market |
| poi_category | Tagged place category | Optional categorical feature |
| father_poi_id | Parent location identifier | Excluded |
| father_poi_name | Parent location name | Excluded |
| poi_tt_type_code | Platform place taxonomy code | Excluded |
| poi_tt_type_name_medium | Middle-level place taxonomy | Excluded from initial model |
| poi_tt_type_name_super | Broad place taxonomy | Optional categorical feature |
| poi_tt_type_name_tiny | Fine place taxonomy | Excluded |
| user_id | Creator identifier | New-creator diagnostic only; not a predictor |
| user_avatar_larger | Avatar asset URL | Excluded |
| user_avatar_medium | Avatar asset URL | Excluded |
| user_avatar_thumb | Avatar asset URL | Excluded |
| user_tt_seller | Seller status at collection | Excluded; historical status unavailable |
| user_verified | Verified status at collection | Excluded; historical status unavailable |
| challenges | Hashtag/challenge list, often JSON | Challenge count; parsed text for training-fitted TF-IDF candidates |
| music_id | Audio identifier | Excluded; no full-data popularity aggregation |
| music_title | Audio title | Excluded from initial model |
| music_album | Audio album | Excluded |
| music_author_name | Audio author | Excluded |
| music_duration | Audio duration in seconds | Numeric content feature |
| music_original | Original audio flag, t/f | Categorical content feature |
| music_play_url | Audio asset URL | Excluded |
| url | Post URL | Excluded |

## Derived context and feature treatment

- `create_time_dt`, `stats_time_dt`, `collected_time_dt`: parsed UTC timestamps.
- `available_time`: later collection/stats time; both must parse.
- `snapshot_age_days`: nonnegative delay from publication to stats observation.
- `age_band`: `[0,1]`, `(1,7]`, `(7,30]`, `(30,90]`, `(90,180]`, `(180,365]`, `(365,infinity)` days.
- `view_cutoff`: training-derived cohort percentile, only for supported cohorts (minimum 1,000 records by default).
- `viral`: nullable target; unsupported cohorts do not become negative examples.

These fields define labels and audits only. The final allowlist of engineered numeric/categorical predictors is stored in artifact metadata and `src/features.py`.

Numeric predictor missingness is imputed using training medians; nonpositive durations are treated as missing. Categorical missingness is represented as `UNKNOWN`; rare and unseen categories are handled by the training-fitted encoder. Caption/hashtag vocabulary and inverse document frequencies are fitted on training only for text candidates. Validation/test captions never fit the vocabulary, imputer or encoder. Never impute missing outcomes or invalid timestamps as zero.

`goal` and `audience` are application coaching context, not source dataset fields or classifier inputs. Audience text does not establish follower count, geography or a measured audience segment. An uploaded video's local file properties and Gemini observations are also not newly learned reach predictors.

Schema null counts do not detect empty-string sentinels. The audit records source values without inventing semantic interpretations for undocumented platform flags. Place categories describe a tagged location, not necessarily video topic, creator home, or audience location.
