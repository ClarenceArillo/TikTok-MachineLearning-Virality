# TikTok Virality Prediction — Feature Columns Data Dictionary

This document provides a comprehensive reference for all **55 columns** in the 1,000,000-row dataset [`dataset/train-00000-of-00010.parquet`](file:///c:/Users/CLARENCE/OneDrive/Documents/SoloCode/Machine%20Learning/TiktokViralPred/dataset/train-00000-of-00010.parquet) (sourced from Hugging Face `SFYuki/TikTok-10M`).

---

## 1. Executive Summary & Leakage Policy

Prediction-time leakage is the primary vulnerability in social media virality modeling. Columns are classified into distinct modeling tiers:

| Tier | Purpose | Columns | Modeling Policy |
| :--- | :--- | :--- | :--- |
| **Target & Outcomes** | Performance outcomes | `play_count`, `digg_count`, `comment_count`, `share_count`, `collect_count` | **STRICT LEAKAGE RISK**: Only use to formulate target variable (e.g. top 5% `play_count`). Never use as inputs in pre-publication models. |
| **Pre-Publication Metadata** | Content, creator, audio, location, and post settings | `duration`, `desc`, `challenges`, `create_time`, `user_verified`, `music_title`, `poi_category`, etc. | **SAFE PREDICTORS**: Information available when the creator hits "Publish". |
| **System & Auditing Timestamps** | Scraper and statistics update timestamps | `collected_time`, `stats_time` | Use strictly for auditing data recency and early-window availability. |
| **Identifiers** | Unique database keys | `id`, `user_id`, `music_id`, `playlist_id`, `poi_id`, etc. | **DO NOT USE RAW**: Memorization risk. Use solely for joins or leakage-safe chronological aggregations. |
| **Media URLs & Static Assets** | CDN URLs and cover metadata | `url`, `music_play_url`, `user_avatar_*`, `share_cover` | **EXCLUDE**: Static asset URLs carry high cardinality and zero predictive generalizability. |

---

## 2. Quick Reference Summary Table (All 55 Columns)

| # | Column Name | Raw Dtype | Missing (%) | Category | Recommended Modeling Action |
| :-: | :--- | :--- | :-: | :--- | :--- |
| 1 | `id` | `int64` | 0.0% | Identifier | Post ID; exclude from direct training. |
| 2 | `collected_time` | `string` | 0.0% | System Timestamp | Timestamp when scraper recorded post; exclude from predictors. |
| 3 | `create_time` | `int64` | 0.0% | Pre-Pub Temporal | Unix epoch; extract hour, day of week, month, and time splits. |
| 4 | `desc` | `string` | 1.12% | Pre-Pub Text | Post caption; extract length, word count, hashtags, sentiment. |
| 5 | `duet_display` | `int64` | 0.0% | Post Setting | UI display control for duets (0 = normal). |
| 6 | `duet_enabled` | `string` (`t`/`f`) | 0.0% | Post Setting | Whether duet interaction is enabled by author. |
| 7 | `duet_info_duet_from_id`| `float64` | 0.19% | Identifier | Parent video ID if duet; binary flag: `is_duet = id > 0`. |
| 8 | `is_ad` | `string` (`t`/`f`) | 0.0% | Post Attribute | Commercial advertisement flag. |
| 9 | `item_comment_status` | `int64` | 0.0% | Post Setting | Comment permission status (0 = open, 3 = closed/restricted). |
| 10 | `item_mute` | `string` (`t`/`f`) | 0.19% | Audio Setting | Audio mute status flag. |
| 11 | `item_control_can_repost`| `string` (`t`/`f`) | 0.0% | Post Setting | Whether video reposting is permitted. |
| 12 | `official_item` | `string` (`t`/`f`) | 0.0% | Post Attribute | Platform official badge / verified post status. |
| 13 | `original_item` | `string` (`t`/`f`) | 0.0% | Post Attribute | Original content declaration. |
| 14 | `share_enabled` | `string` (`t`/`f`) | 0.0% | Post Setting | Sharing permission flag. |
| 15 | `playlist_id` | `float64` | 85.46% | Identifier | Associated creator playlist ID; binary flag: `has_playlist`. |
| 16 | `stitch_display` | `int64` | 0.0% | Post Setting | UI display control for stitches (0 = normal). |
| 17 | `stitch_enabled` | `string` (`t`/`f`) | 0.0% | Post Setting | Whether stitch interaction is enabled by author. |
| 18 | `diversification_id` | `float64` | 7.72% | System Tag | Internal content diversification / taxonomy cluster ID. |
| 19 | `stats_time` | `string` | 0.0% | System Timestamp | Timestamp when engagement counts were queried. |
| 20 | `collect_count` | `int64` | 0.0% | Target / Outcome | Number of bookmarks/saves (post-publication engagement). |
| 21 | `comment_count` | `int64` | 0.0% | Target / Outcome | Number of comments (post-publication engagement). |
| 22 | `digg_count` | `int64` | 0.0% | Target / Outcome | Number of likes/diggs (post-publication engagement). |
| 23 | `play_count` | `int64` | 0.0% | Primary Target | Total view count (primary target threshold source). |
| 24 | `share_count` | `int64` | 0.0% | Target / Outcome | Number of times shared (post-publication engagement). |
| 25 | `vq_score` | `float64` | 0.0% | Video Quality | Algorithmic video quality score (range 0–100). |
| 26 | `duration` | `int64` | 0.0% | Video Property | Video length in seconds. |
| 27 | `share_cover` | `string` | 0.0% | Media Asset | JSON/URL structure for preview cover; exclude. |
| 28 | `poi_id` | `int64` | 0.0% | Identifier | Point of Interest ID (0 = none/unspecified). |
| 29 | `poi_name` | `string` | 0.0% | Location Text | Name of tagged physical location/establishment. |
| 30 | `address` | `string` | 0.0001% | Location Text | Street address of tagged location. |
| 31 | `city` | `string` | 62.30% | Location Categorical | City name where post is tagged. |
| 32 | `city_code` | `float64` | 0.0% | Location Categorical | Geonames/internal city numeric identifier code. |
| 33 | `country_code` | `int64` | 0.0% | Location Categorical | Numeric country code (e.g. 6252001 for US). |
| 34 | `poi_category` | `string` | 0.0% | Location Categorical | Primary POI category (e.g. 'Outdoors', 'Food and Drink'). |
| 35 | `father_poi_id` | `string` | 62.87% | Identifier | Parent location/metro entity ID. |
| 36 | `father_poi_name` | `string` | 62.30% | Location Categorical | Parent location name (e.g., metropolitan area or region). |
| 37 | `poi_tt_type_code` | `string` | 0.0% | Location Categorical | Hexadecimal taxonomic code for location classification. |
| 38 | `poi_tt_type_name_medium` | `string` | 0.0% | Location Categorical | Mid-level category classification for location. |
| 39 | `poi_tt_type_name_super` | `string` | 0.0% | Location Categorical | Broadest category classification for location. |
| 40 | `poi_tt_type_name_tiny` | `string` | 3.21% | Location Categorical | Most specific granularity of location type. |
| 41 | `user_id` | `int64` | 0.0% | Identifier | Unique creator ID; use for historical aggregates only. |
| 42 | `user_avatar_larger` | `string` | 0.0% | Media URL | High-res avatar CDN link; exclude. |
| 43 | `user_avatar_medium` | `string` | 0.0% | Media URL | Medium-res avatar CDN link; exclude. |
| 44 | `user_avatar_thumb` | `string` | 0.0% | Media URL | Thumbnail avatar CDN link; exclude. |
| 45 | `user_tt_seller` | `string` (`t`/`f`) | 2.84% | Creator Attribute | Whether author is registered as a TikTok Shop seller. |
| 46 | `user_verified` | `string` (`t`/`f`) | 0.0% | Creator Attribute | Whether creator has a verified blue checkmark badge. |
| 47 | `challenges` | `extension<arrow.json>` | 0.0% | Pre-Pub Text / Tags | JSON array of hashtag/challenge names without '#'. |
| 48 | `music_id` | `float64` | 0.10% | Identifier | Unique audio track ID; use for past track virality stats. |
| 49 | `music_title` | `string` | 0.06% | Audio Attribute | Track title string. |
| 50 | `music_album` | `string` | 74.73% | Audio Attribute | Official album name (often missing for original audio). |
| 51 | `music_author_name` | `string` | 0.28% | Audio Attribute | Artist or creator of the audio track. |
| 52 | `music_duration` | `float64` | 0.11% | Audio Attribute | Length of the audio track in seconds. |
| 53 | `music_original` | `string` (`t`/`f`) | 0.0% | Audio Attribute | Whether audio was created by the user or from commercial music. |
| 54 | `music_play_url` | `string` | 3.52% | Media URL | Audio file CDN download link; exclude. |
| 55 | `url` | `string` | 0.0% | Media URL | Web link to post; exclude from modeling. |

---

## 3. Detailed Column Descriptions & Engineering Guide

### 3.1 Post Identifiers & URLs (Directly Excluded)

These features must be excluded from feature vectors to prevent overfitting and memorization.

* **`id`** (`int64`, non-null: 100%):
  * **Description**: Unique 64-bit integer identifier assigned to each TikTok video.
  * **Usage**: Primary key for tracking predictions and joining results. Never include in model matrices.
* **`url`** (`string`, non-null: 100%):
  * **Description**: Canonical web URL for the TikTok post (format: `https://tiktok.com/@/video/<id>`).
  * **Usage**: Discard during preprocessing.
* **`share_cover`** (`string`, non-null: 100%):
  * **Description**: Formatted string containing dimensions and CDN URL for the preview image.
  * **Usage**: Discard during tabular modeling.

---

### 3.2 Target & Outcome Metrics (Strict Leakage)

All 5 columns below are final post-publication outcomes. They represent the cumulative engagement accrued between `create_time` and `stats_time`.

* **`play_count`** (`int64`, non-null: 100%):
  * **Description**: Total video view count.
  * **ML Role**: **Primary Target Variable**. Virality is defined as:
    $$\text{viral} = \mathbb{I}(\text{play\_count} \ge \text{Percentile}_{95}(\text{play\_count}))$$
  * **Caution**: Must NEVER be used as a predictor.
* **`digg_count`** (`int64`, non-null: 100%):
  * **Description**: Total likes ("diggs") received.
  * **ML Role**: Target analysis / secondary composite virality score only.
* **`comment_count`** (`int64`, non-null: 100%):
  * **Description**: Total comments posted on the video.
  * **ML Role**: Target analysis / secondary composite score only.
* **`share_count`** (`int64`, non-null: 100%):
  * **Description**: Total shares via external apps or in-app forwarding.
  * **ML Role**: Target analysis / secondary composite score only.
* **`collect_count`** (`int64`, non-null: 100%):
  * **Description**: Total times users saved/bookmarked the post.
  * **ML Role**: Target analysis / secondary composite score only.

---

### 3.3 Timestamps & Temporal Features

* **`create_time`** (`int64`, non-null: 100%):
  * **Description**: Unix timestamp (seconds since epoch) when the video was published.
  * **Feature Engineering**:
    * Datetime conversion: `pd.to_datetime(df['create_time'], unit='s', utc=True)`
    * Hour of day: `hour` (0–23) + cyclical features ($\sin(2\pi \cdot \text{hour}/24)$, $\cos(2\pi \cdot \text{hour}/24)$)
    * Day of week: `dayofweek` (0 = Monday, 6 = Sunday)
    * Weekend indicator: `is_weekend` (1 if day $\ge 5$, 0 otherwise)
    * Chronological split: Sort by `create_time` to establish strictly ordered Train / Validation / Test sets.
* **`collected_time`** (`string`, non-null: 100%):
  * **Description**: ISO-8601 timestamp with timezone when data was scraped.
  * **Usage**: Data collection audit only.
* **`stats_time`** (`string`, non-null: 100%):
  * **Description**: ISO-8601 timestamp with timezone when engagement metrics were queried.
  * **Usage**: Audit the lag between publication and snapshot ($\Delta t = \text{stats\_time} - \text{create\_time}$). Useful to confirm whether early snapshot windows exist.

---

### 3.4 Video Properties & Platform Controls (Safe Pre-Publication)

* **`duration`** (`int64`, non-null: 100%):
  * **Description**: Total video length in seconds (typically 5 to 600 seconds).
  * **Feature Engineering**: Raw duration, log-transformed duration $\log(1 + \text{duration})$, and duration bins (`<15s`, `15-30s`, `30-60s`, `>60s`).
* **`vq_score`** (`float64`, non-null: 100%):
  * **Description**: TikTok's internal visual quality score (values ranging from ~0 to ~86).
  * **Feature Engineering**: Continuous numeric predictor. Inspect calibration across production batches.
* **`duet_enabled`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Author allowed other users to record a split-screen duet with this video.
  * **Feature Engineering**: Binary encoding (`'t'` $\to 1$, `'f'` $\to 0$).
* **`stitch_enabled`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Author allowed other users to clip and integrate up to 5 seconds of this video into their own.
  * **Feature Engineering**: Binary encoding (`'t'` $\to 1$, `'f'` $\to 0$).
* **`duet_display`** & **`stitch_display`** (`int64`, non-null: 100%):
  * **Description**: Platform display layout flag (predominantly 0 for default).
* **`duet_info_duet_from_id`** (`float64`, null: 0.19%):
  * **Description**: Post ID of the source video if this post is itself a duet.
  * **Feature Engineering**: Derive binary flag `is_duet_response = (duet_info_duet_from_id > 0).astype(int)`. Discard raw ID.
* **`item_comment_status`** (`int64`, non-null: 100%):
  * **Description**: Post comment access configuration (0 = comments enabled, 3 = comments disabled/restricted).
  * **Feature Engineering**: Binary flag `comments_allowed = (item_comment_status == 0).astype(int)`.
* **`item_mute`** (`string`, `'t'`/`'f'`, null: 0.19%):
  * **Description**: Indicates whether the video audio has been muted (copyright or user muting).
  * **Feature Engineering**: Binary flag `is_muted = (item_mute == 't').astype(int)`.
* **`item_control_can_repost`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Whether reposting is permitted for this video.
* **`official_item`** & **`original_item`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Flags designating verified/official platform assets or original uploads.
* **`share_enabled`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Flag indicating if post sharing is enabled.
* **`is_ad`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Whether the post is paid advertisement/sponsored content.
  * **Feature Engineering**: Binary indicator `is_ad = (is_ad == 't').astype(int)`. Useful for subgroup analysis.
* **`playlist_id`** (`float64`, null: 85.46%):
  * **Description**: ID of creator's video collection/series if assigned.
  * **Feature Engineering**: Derive binary feature `in_playlist = playlist_id.notna().astype(int)`.
* **`diversification_id`** (`float64`, null: 7.72%):
  * **Description**: Internal recommendation content category / diversity pool ID (e.g. 10003, 10086).
  * **Feature Engineering**: Group rare categories; target encode or frequency encode using strictly prior data.

---

### 3.5 Text & Challenge Features

* **`desc`** (`string`, null: 1.12%):
  * **Description**: The video caption written by the creator.
  * **Feature Engineering**:
    * `desc_char_length`: Total character count.
    * `desc_word_count`: Number of words.
    * `desc_has_question`: Contains `'?'`.
    * `desc_has_exclamation`: Contains `'!'`.
    * `desc_mention_count`: Count of user tags (`@username`).
    * `desc_has_url`: Binary flag if a web URL is detected.
    * `desc_is_empty`: Binary flag for missing or whitespace-only captions.
* **`challenges`** (`extension<arrow.json>`, non-null: 100%):
  * **Description**: JSON array of hashtag/challenge names without the `#` prefix (e.g., `["rollercoaster", "fy", "foryou"]`).
  * **Feature Engineering**:
    * `challenge_count`: Number of tags attached (`len(challenges)`).
    * `has_challenge`: Binary indicator (`challenge_count > 0`).
    * Specific viral indicator flags: Presence of generic discovery tags (`#fyp`, `#foryou`, `#viral`).
    * Historical challenge virality: Rate of viral posts using that challenge in past posts (leakage-safe expanding window).

---

### 3.6 Location & POI Features

* **`poi_id`** (`int64`, non-null: 100%):
  * **Description**: Unique identifier for the Point of Interest (0 indicates no POI attached).
  * **Feature Engineering**: `has_poi = (poi_id != 0).astype(int)`.
* **`poi_name`** & **`address`** (`string`):
  * **Description**: Specific business or landmark name and street address. High cardinality; exclude raw text or extract entity presence.
* **`city`**, **`city_code`**, **`country_code`** (`string` / `float64` / `int64`):
  * **Description**: Geographic location coordinates and region codes.
  * **Feature Engineering**: Binary indicator `has_city = city.notna().astype(int)`. Frequency encode top cities; group remainder into `'Other'`.
* **`poi_category`**, **`father_poi_name`** (`string`):
  * **Description**: High-level location categories (e.g. "Place and Address", "Food and Drink", "Recreation and Sport").
  * **Feature Engineering**: Categorical one-hot or target encoding.
* **`poi_tt_type_code`**, **`poi_tt_type_name_super`**, **`poi_tt_type_name_medium`**, **`poi_tt_type_name_tiny`** (`string`):
  * **Description**: TikTok's 4-tier hierarchical taxonomic classification of places (Super $\to$ Medium $\to$ Tiny).
  * **Feature Engineering**: Use `poi_tt_type_name_super` and `medium` for robust low-cardinality categorical variables.

---

### 3.7 Creator Features

* **`user_id`** (`int64`, non-null: 100%):
  * **Description**: Unique 64-bit creator account ID.
  * **ML Role**: **NEVER USE RAW AS A PREDICTOR**.
  * **Feature Engineering**: Expanding window historical creator statistics (e.g., prior posts count, prior average views, prior virality rate computed *strictly on posts dated before the current post's `create_time`*).
* **`user_verified`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Verified public figure / organization badge indicator.
  * **Feature Engineering**: Binary indicator `user_verified = (user_verified == 't').astype(int)`.
* **`user_tt_seller`** (`string`, `'t'`/`'f'`, null: 2.84%):
  * **Description**: E-commerce / TikTok Shop seller account badge.
  * **Feature Engineering**: Binary indicator `is_seller = (user_tt_seller == 't').astype(int)`.
* **`user_avatar_*`** (`string`, non-null: 100%):
  * **Description**: CDN links to creator profile pictures. Discard.

---

### 3.8 Audio & Music Features

* **`music_id`** (`float64`, null: 0.10%):
  * **Description**: Unique audio track identifier.
  * **Feature Engineering**: Leakage-safe historical audio popularity (e.g., number of times audio was used prior to current post's `create_time`).
* **`music_original`** (`string`, `'t'`/`'f'`, non-null: 100%):
  * **Description**: Original sound recorded by user (`'t'`) vs. licensed commercial audio (`'f'`).
  * **Feature Engineering**: Binary indicator `is_original_sound = (music_original == 't').astype(int)`.
* **`music_duration`** (`float64`, null: 0.11%):
  * **Description**: Total track duration in seconds.
  * **Feature Engineering**: Audio duration numeric feature, ratio of video duration to audio duration: $\frac{\text{duration}}{\text{music\_duration} + 1}$.
* **`music_title`** & **`music_author_name`** (`string`):
  * **Description**: Track name and artist name.
  * **Feature Engineering**: Top artist indicators, title text character count, or match with trending artist lists.
* **`music_album`** (`string`, null: 74.73%):
  * **Description**: Album name (frequently null for user-generated original audio).
  * **Feature Engineering**: Binary flag `music_has_album = music_album.notna().astype(int)`.
* **`music_play_url`** (`string`, null: 3.52%):
  * **Description**: Audio CDN stream URL. Discard.

---

## 4. Feature Pipeline Blueprint

```mermaid
flowchart TD
    A["Raw Parquet Record (55 Cols)"] --> B{"Feature Filter & Separation"}
    
    B -->|"Outcome / Target Metrics"| C["play_count, digg_count, comment_count, share_count, collect_count"]
    C --> C1["Define Target: viral = (play_count >= P95)"]
    
    B -->|"Static Identifiers & URLs"| D["id, url, user_avatar_*, music_play_url, share_cover"]
    D --> D1["Exclude from ML Features (Keep id for evaluation joins)"]
    
    B -->|"Safe Pre-Publication Features"| E["Content & Video Attributes"]
    B -->|"Safe Pre-Publication Features"| F["Creator & Audio Attributes"]
    B -->|"Safe Pre-Publication Features"| G["Text & Challenge Attributes"]
    B -->|"Safe Pre-Publication Features"| H["Location & POI Attributes"]
    B -->|"Safe Pre-Publication Features"| I["create_time"]
    
    E --> J["Feature Engineering & Encoding"]
    F --> J
    G --> J
    H --> J
    I --> J
    
    J --> K["Chronological Train / Val / Test Split"]
    K --> L["Model Training (Baseline / XGBoost / LightGBM)"]
```
