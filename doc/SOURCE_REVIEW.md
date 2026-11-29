# Source review, 27 November 2026

This decision supersedes candidate recommendations in COMMERCE_RESEARCH.md. VideoAVE and MicroLens were removed from the active registry because attribute extraction and recommendation interactions do not supply PH commerce outcomes. KuaiSearch is publisher research for a different platform/search task; its audited demo has zero purchase positives. It is excluded from active recommendations. Its three downloaded files were moved to ignored `dataset/excluded/kuaisearch_demo/` for reversible archival, and the downloader refuses to reacquire the demo. Its original audit is retained for provenance.

Active discovery uses the official Google Trends RSS export for the Philippines and Taiwan. Results describe Google search interest as approximate volume buckets. The matching process uses these topics in coaching when the brief and region fit. First-party impressions, clicks, attributed orders, refunds and commission remain the relevant measurements for commerce. [Google Trends Help](https://support.google.com/trends/answer/3076011?hl=en)

The existing TikTok-10M shard is third-party historical research data. Its source cards label licensing as `other`. Commercial-use rights, a cryptographic match to the publisher and Philippine representativeness remain unverified. The November experiment used the local shard and a reused 2025 holdout. [Dataset mirror](https://huggingface.co/datasets/SFYuki/TikTok-10M), [Dataset Company card](https://huggingface.co/datasets/The-data-company/TikTok-10M)

TikTok for Business Discovery can supply country-filtered seven-day hashtag rankings with approved advertiser credentials. Creative Center provides a source for creators to check current examples and sound permissions. Curiosity and practical utility inform hook and engagement hypotheses. TikTok's Creative Codes inform experiment design. [TikTok Discovery API](https://business-api.tiktok.com/portal/docs?id=1825119032526849), [TikTok Creative Codes](https://ads.tiktok.com/business/en-US/creative-codes), [Curiosity research](https://www.cmu.edu/dietrich/sds/docs/loewenstein/PsychofCuriosity.pdf), [Sharing research](https://journals.sagepub.com/doi/10.1509/jmr.10.0353)

## Runtime behavior

The server checks each configured source every 600 seconds and retains up to 18 recent volume bucket readings for each current Google topic. The dashboard polls the cache while the Trends tab is visible. Feed failures are shown per source. Matching uses recent topics from fresh feeds and applies a 48-hour publication limit to Google topics. The server limits response size and matches against creator briefs locally.

Gemini runs after an explicit consented submission. Feed changes preserve saved review identities, so repeat submissions can return advice based on an earlier trend reading. Use the feeds as topic discovery and measure editing or sales effects with a creator experiment.
