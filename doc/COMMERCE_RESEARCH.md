# Commerce product review and research

**Source update, 19 November 2026:** [SOURCE_REVIEW.md](SOURCE_REVIEW.md) supersedes the candidate recommendations below. Google Trends PH RSS is active for topic discovery. KuaiSearch, VideoAVE and MicroLens are excluded from active commerce recommendations; the KuaiSearch demo is archived and its downloader retired. The following dated research remains as historical evidence.

Reviewed 17 November 2026. Default market: Philippines. The strategy pack is due for review on 17 December 2026. This document records evidence, implementation decisions and limits; it is not a forecast of sales.

## Product diagnosis

The previous experience had a creator-friendly report, but its decision model was still centered on reach, comments, saves and shares. That misses the job of someone selling a product: an attractive reach score can coexist with no orders, and modest reach can still produce useful commission. More prose about virality does not resolve that mismatch.

The shipped change starts with an explicit outcome: grow an audience, promote a product, earn affiliate commission, or sell through a shop. Commerce workflows ask for the product, a supported benefit and the buyer's objection. Market and AI advice language are selectable; the defaults are Philippines and Taglish. Those choices guide advice and never become untrained model features.

| Product decision | Analytical reason | Implemented behavior |
| --- | --- | --- |
| Put the goal before file/link inputs | The same views can mean different things to a seller and an audience-building creator | Goal selection opens only the relevant commerce brief |
| Collect product-specific information | Generic editing advice cannot explain which buying question a demonstration should answer | Product, demonstrable benefit, buyer objection, verified offer and destination |
| Give results more room | A reasoning-led report needs space for evidence, a decision and an experiment | Wider report column on large screens; stacked layout on narrower screens |
| Use shopping denominators | Video views, product impressions, clicks and orders measure different events | Product click rate and orders/clicks show their underlying counts |
| Handle unknown separately from zero | Missing orders do not mean no one ordered | Blank values stay unknown; zero values remain measured zeros |
| Explain uncertainty | A small or unmatched sample cannot justify a strong diagnosis | Conditional descriptive intervals and an explicit list of missing context |
| Choose one next test | Simultaneously changing hook, offer and price prevents useful attribution | A focused edit/investigation and a metric aligned with the goal |
| Keep advice traceable | Fluent advice without evidence is difficult to assess | Server facts plus validated strategy IDs and source links |

The result explains the measured stage that needs investigation, not a proven creative cause. When impressions exist but clicks are zero, the app proposes a CTA test. When clicks exist but orders are zero, it proposes a listing/offer investigation. Without exposures, it asks for the missing denominator. Without a matched baseline, it does not label a conversion rate above or below market norms.

## Evidence and strategy selection

The selection favors current official metric definitions, Philippine market material and documented creative guidance. Platform publications have an incentive to promote their service. Their case studies and forecasts are useful hypotheses, not independent randomized evidence that a particular edit will work for this user. No universal uplift percentage, ideal posting hour or winning hashtag is encoded.

1. **Creative structure and proof.** TikTok's [performance creative guidance](https://ads.tiktok.com/resources/help/article/creative-best-practices), updated June 2025, recommends an early proposition, hook, product selling point and clear CTA, with continuous testing. The implementation uses this as a demonstration/CTA experiment rather than a rule that every video must have the same length or editing style.
2. **Product relevance.** TikTok's [product advertising guide](https://ads.tiktok.com/business/en/guides/product-advertising) connects a clear selling proposition to an appropriate destination and measurable commercial outcomes. Product claims, prices and offers must come from the brief or direct observations; the model cannot invent proof.
3. **Current cultural direction.** [TikTok Next 2026](https://ads.tiktok.com/business/en-US/next) forecasts interest in real processes, trusted voices and stronger reasons to buy. This supports testing useful demonstrations and honest limitations. It is a global platform forecast, not an established Philippine sales effect. Its dated rule is excluded after the review deadline until refreshed.
4. **Philippine market relevance.** The [20 May 2026 Summit Pilipinas account](https://newsroom.tiktok.com/tiktok-shop-emphasizes-discovery-e-commerce-as-growth-engine-for-brands-and-msmes-at-tiktok-shop-summit?lang=en-PH) describes discovery commerce across creator videos, LIVE and product purchase. Our inference is that a product journey deserves its own workflow; the article does not prove which creative will convert.
5. **Local metric definitions.** [TikTok Shop Philippines product analytics](https://seller-ph.tiktok.com/university/essay?identity=1&knowledge_id=5694209038272257&role=2) documents product impressions, clicks, commission, refunds and conversion-funnel analysis. This is the most relevant source for the manual same-window inputs and for future authorized data collection.
6. **Revenue attribution.** [GMV Max attribution](https://ads.tiktok.com/resources/help/article/about-attribution-for-gmv-max?lang=en), updated June 2026, includes paid and organic orders while a campaign runs. The [product/video quality guide](https://ads.tiktok.com/resources/help/article/tips-to-measure-product-and-video-quality-in-your-product-gmv-max-campaign?lang=en) also cautions against reading blended campaign metrics as ad effectiveness alone. We therefore display recorded GMV/spend as a descriptive ratio, never incremental ROAS or profit.
7. **Commercial readiness.** The [April 2026 disclosure guidance](https://ads.tiktok.com/resources/help/article/about-the-content-disclosure-setting-for-creators) covers promotion of brands/products/services. The [Commercial Music Library guidance](https://ads.tiktok.com/resources/help/article/commercial-music-library) distinguishes commercially suitable music from the general library. These are concrete readiness checks for affiliate/seller advice, not a substitute for creative analysis.
8. **Trend verification.** [Creative Center](https://ads.tiktok.com/creative/creativeCenter/trends?region=PH) is the research destination for region/category/date-specific observations. The app has no live Creative Center feed. It cannot claim that a particular song, hashtag or product is trending today from this dated library alone.

## How the AI follows the research

`src/strategy_library.json` contains the reviewed rule text, applicable goals, measurement stage, source IDs, publication information and evidence type. `GET /api/strategies` returns a goal/market pack. `src/creator_coach.py` supplies the pack with server-computed facts and the server-selected commerce decision to Gemini.

Every commerce priority must name at least one available fact ID and one applicable strategy ID. Unknown citations or omitted strategy citations fail validation, preserving the local report. Source links come from the server registry rather than model-generated URLs. Briefing fields remain in `untrusted_content`. Video advice can cite directly observed, bounded timestamps; a link review receives text/counts and cannot claim to have watched the video.

Provider prose cannot replace measured metrics, the scope statement, commerce decision, uncertainty list or primary outcome metric. Refreshes and research endpoints do not call Gemini. Existing consent, atomic paid-work reservations, durable review reuse, daily allowance and no automatic retries remain. Cache identities include meaningful commerce inputs and the strategy/prompt version. Updating the library does not trigger a provider request; a later explicitly opted-in submission can be new work.

This validates structure and citations, not the truth of every sentence an LLM produces. A cited platform suggestion remains a hypothesis. The source list and the local calculations remain available for review.

## Dataset assessment

| Candidate | Useful labels/content | Main mismatch | Decision |
| --- | --- | --- | --- |
| Authorized PH Shop/affiliate exports | Product exposures, clicks, orders, revenue, commission, refunds | Private account data; needs permission and consistent snapshots | Best collection route for local evaluation; manual entry is shipped |
| [KuaiSearch](https://github.com/benchen4395/KuaiSearch) | Queries, product text/categories, impressions, clicks and purchase labels | Kuaishou search in China, rather than Philippine TikTok creative | Public demo downloaded and audited; full release is a separate research candidate |
| [VideoAVE](https://github.com/gjiaying/VideoAVE) | Video-to-product attribute extraction; 224k train/25k test examples per publisher | No conversion or creative-effect labels | Candidate for better product understanding; no training performed |
| [MicroLens](https://github.com/westlake-repl/MicroLens) | Multimodal micro-video content and recommendation interactions | No PH commerce target | Candidate for content representation research; no training performed |

KuaiSearch's publisher README declares CC BY 4.0. The sample audit pins commit `79b6a2e6d70d465d515df0bb86d0d17c84702824` and records file hashes, schemas, byte sizes and label counts in `outputs/research/commerce_dataset_audit.json`. Each of the item, ranking and relevance demo tables has 200 rows; those are different table types, not 600 independent purchase examples. The ranking sample has 24 clicks and **zero purchases**. Fitting a purchase classifier to it would produce a misleading result. The entire release was not downloaded.

The other candidates' top-level material did not establish a comprehensive license for all associated media. They are documented rather than silently incorporated. None is joined to the existing TikTok corpus by unrelated anonymous IDs. A larger foreign corpus cannot, by size alone, establish Philippine conversion accuracy.

For a useful first-party corpus, collect post/product identifiers, publication-time brief and creative version, market/language, posted time, snapshot/availability times, product exposures/clicks, attributed orders, actual commission, GMV, refunds and traffic/attribution window. Keep order-level personal data out of creative analysis. Predeclare a fixed-age target such as seven-day orders before training; allow labels to mature before time splits, group repeated products/creators, and reserve an untouched later PH period. Evaluate conversion probability and revenue/commission separately. Bulk import, Shop authorization and commerce-model training remain future work requiring that data.

## Prediction experiment

The starting serving artifact was already the caption/metadata model `content_logistic_c03`, run `0e302fb1763f`. Its reported reused June research results are average precision **0.17646**, ROC-AUC **0.64742**, Brier **0.07788** and top-5%-ranking precision **0.24910**. These results are not fresh PH validation and were not produced by this commerce update.

We tested two word-plus-character TF-IDF challengers, regularization strengths 0.1 and 0.3, on the same 229,665 training records. Vocabularies and scaling fit training only; sigmoid calibration used the earlier 14,816 validation records; selection used the later 14,817. Their selection average precision was **0.15027** and **0.14959**, compared with the serving model's **0.15118**. The predeclared adoption gate required at least 0.003 AP improvement with Brier degradation at most 0.0002. Neither passed. The current model was retained and the test holdout was not evaluated during this experiment.

`scripts/compare_text_models.py` reproduces this bounded experiment, and `outputs/model_research/comparison.json` records the result. The negative result is useful: the tested extra text complexity did not improve the selected metric. Raw accuracy would obscure this rare-positive task; use average precision, calibration, class-specific precision/recall and ranking utility. A reach model still cannot predict shopping conversion without the corresponding labels.

## Review and remaining work

The source library is reviewed as of the date above. Refresh it by reading the cited primary sources, checking PH applicability and dates, editing the rules/source metadata, advancing the version, and running the commerce tests. Restart the service to load the new pack. A date change by itself is not a research refresh. Expired trend-sensitive rules stay excluded; stable guidance remains labeled as dated guidance.

The next evidence bottleneck is a consistent authorized PH commerce dataset and a fresh evaluation period. Browser-based visual QA, live-market trend retrieval, automatic account imports and independent conversion accuracy must not be inferred from passing API/unit checks.
