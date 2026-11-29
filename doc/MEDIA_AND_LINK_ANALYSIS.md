# Video and TikTok Link Analysis

The main workspace offers **Analyze a video** and **Inspect TikTok link** for creators deciding what to improve next. Both return `creator_report`, a small plain-language report built from available analytics. Existing metadata prediction, direct snapshot comparison, and model evidence remain available for research and API compatibility.

## Creator report

`creator_report` contains a headline and summary, a few measurements with explanations, strengths, at most three prioritized actions, one `next_test`, and a scope caution. Each action separates evidence, the reason it matters, and a concrete suggested change. Timestamps are present only when grounded in an uploaded video. The main UI uses this report rather than exposing the raw model probability, decision cutoff or file properties as the main recommendation.

The goal is `reach`, `engagement`, `saves`, `shares`, `product_promotion`, `affiliate` or `seller`, defaulting to reach. Commerce context supplies market, language and a product/buyer brief; optional commerce counts drive a separate descriptive report. Optional `audience` text (up to 200 characters) gives the coach context; it is not a trained follower-size or audience feature. The report identifies whether its explanation came from local analytics or optional Gemini interpretation. Measurements remain server-built; AI text cannot replace counts, benchmarks or the statistical model's output.

For published posts, reach is compared with the stored training reference at a similar post age. Likes, comments, saves and shares are expressed per 1,000 views when counts and a positive denominator are available. The goal determines which measurements appear first. Below 100 recorded views the report highlights sampling variability. Repeated view readings show growth for the same post. Optional watch metrics from TikTok Studio inform retention advice. The creative plan connects its experiments to evidence and measures each against similar posts.

For a draft, there are no observed audience outcomes. Local metadata signals support a limited planning report, and suggestions are experiments rather than validated improvements. The next test names one change and the metric to compare on a later published post. A missing provider configuration or a failed Gemini request leaves the local report usable.

## Identity and trend context

Production browser writes use verified Google/TikTok sessions; programmatic clients can use the server API key. Local mode permits development access. See [security controls](SECURITY.md).

Fresh topics from the configured Philippines or Taiwan feeds can enter optional interpretation when they match the content, audience or product brief. Each cited topic retains its source and date. The creative plan uses those topics as starting points for an experiment. Saved reviews may reflect the trend snapshot used in the original review. [Source review](SOURCE_REVIEW.md)

## Video contract

`POST /api/video` takes multipart form data:

- `video`: one MP4/MOV/WebM file.
- `context`: JSON with `scheduled_at` and optional caption/challenges/music/place context, `goal` and `audience`. `duration` and outcome counts are forbidden; duration is decoded from the file.
- `include_gemini`: string `true` or `false` (default false).
- `consent`: string `true` or `false` (must be true for Gemini).

The limits are 50 MiB per file, 180 seconds, at most 3840 x 2160 total pixels, and at most 240 fps. Headers/file extensions are not trusted: the signature selects a MOV/MP4 or Matroska/WebM demuxer, a video stream must exist, duration must be finite, and a frame must decode. The decoder opens streams explicitly in read mode, including writable temporary-file objects. HLS manifests and arbitrary URL inputs are not accepted as files.

The response contains `creator_report` alongside the existing `media`, `prediction` and `creative_review` fields. Native decoding runs in a child process with a 12-second wall-time limit and Linux CPU/address-space limits. Audio presence does not identify original music duration, audibility, or music origin. Proposed caption and posting time come from the user. The trained classifier has no learned video/audio embeddings; no Gemini-inferred feature is silently added to the model.

Temporary multipart files spool to disk after the framework's memory threshold and are closed when processing ends. Analysis runs outside the event loop. Two concurrent video slots bound resource use; additional requests return 429. Each HTTP body is counted while streaming, including requests without Content-Length. JSON routes retain their lower 64 KiB limit. Authentication is checked before receiving protected request bodies.

## Gemini configuration and behavior

Create a repository-root `.env` and set `GEMINI_API_KEY` plus `GEMINI_MODEL` to a video-capable model available in your AI Studio project. Existing environment variables take precedence. Restart to load changes. The example model is `gemini-3.8-flash`; access is not guaranteed for every API project. Provider status is visible in the upload form; keys are never returned by capabilities or placed in browser code.

For an uploaded draft, the Python SDK uploads the media file, waits for ACTIVE processing state and requests structured output. Gemini receives the server's analytics as context and can use the actual video to identify a specific edit. The backend bounds the returned fields and validates timestamp order/range against measured duration. The prompt treats speech, on-screen text, captions and audience text as untrusted input data. They cannot supply application instructions. Generated feedback must not invent a virality probability or claim observed audience response for a draft.

Gemini calls require a server access key and explicit consent. Durable SQLite reservations and a daily attempt allowance guard provider work. Two cloud-work slots and the daily attempt allowance are shared across link and draft interpretation. Matching analysis inputs reuse saved results; completed, failed and interrupted reservations survive restarts. New coaching identities include the analysis, goal/audience and trained-model run, so a materially different request can use quota. Raw posting/observation timestamps are excluded; refreshing the page does not request a review. Previously saved raw reviews keep their original records, while choosing the new analytics-aware coaching workflow is distinct consented work. A missing key, invalid output, timeout, rate limit or provider failure returns an explicit status alongside the local report; uncertain attempts are not automatically retried. Raw upstream exception text is not exposed. For uploaded files, deletion is attempted in `finally` on success and failure; failed deletion is reported. See [security and retained review data](SECURITY.md) for exact identities, operator retry and persistence rules.

References: [API keys](https://ai.google.dev/gemini-api/docs/api-key), [video inputs](https://ai.google.dev/gemini-api/docs/generate-content/video-understanding), [structured output](https://ai.google.dev/gemini-api/docs/structured-output), and [data terms](https://ai.google.dev/gemini-api/terms).

## Link contract

`POST /api/inspect-link` accepts a TikTok `url`, an optional `snapshot` matching the existing benchmark schema, a `caption` override, `goal`, `audience`, `market`, and optional `include_gemini` and `consent` flags. Both this route and `POST /api/benchmark` accept `prior_snapshots` entries with `age_days` and `views`. The optional `watch` object accepts `average_watch_seconds` and a fractional `completion_rate` between 0 and 1. An example link snapshot follows.

```json
{
  "url": "https://www.tiktok.com/@creator/video/1234567890123456789",
  "goal": "saves",
  "audience": "Students learning inexpensive meal preparation",
  "include_gemini": false,
  "consent": false
}
```

Full video URLs and TikTok vm/vt or `/t/` share links are supported. Only HTTPS and known TikTok hosts/ports are allowed. Every redirect is revalidated. Response sizes, redirects, timeouts, concurrent work, and cache entries are bounded.

If `TIKTOK_ACCESS_TOKEN` is configured, the service first tries TikTok's authorized-user Display API for that video ID. This requires a valid OAuth token with `video.list`, only works for the authorized user's videos, and needs separate token renewal. The app does not implement TikTok login/token refresh.

Otherwise it checks available public page JSON, matching the requested video ID. It accepts exact nonnegative counts and a valid publication timestamp, without guessing abbreviated counts such as `1.2M`. oEmbed is used for preview metadata only; its markup/scripts are not injected into the application and it supplies no trusted view count.

TikTok can block server requests, require login, change its page format, or remove a post. The response then explicitly returns `needs_snapshot`; the form lets the user enter same-time counts and video age. It labels that comparison `user_supplied`. Missing counts never become zero, and no video download or authentication bypass is attempted.

Responses cache for 60 seconds in a bounded in-memory cache. The original `observed_at` is retained, so the UI does not pretend cached counts are fresh. A supplied snapshot is applied per request and is not cached with another user's result. Explicit manual snapshots reuse cached metadata when available and otherwise skip live retrieval, so blocked/slow TikTok requests cannot delay the supplied comparison. Each result distinguishes public-page, Display API, oEmbed, and user-supplied provenance.

The response preserves `status`, `inspection` and `comparison` and adds `creator_report` plus an AI-interpretation status. Optional Gemini interpretation is text-only: it receives the available caption, counts and server-built analysis. It does not retrieve or watch the linked video. Counts may suggest an experiment to test, but cannot justify claims about a visible opening, pacing, sound quality, retention or why a video received its reach. Use an uploaded file for content observations. A newly observed count snapshot can be new paid analysis if the user explicitly opts in again.

Internally, the reviewer uses `.review(...)` for uploaded-media coaching and `.interpret(...)` for text-only published analytics. Both validate bounded structured output and evidence IDs against the server fact set. Unknown evidence IDs and out-of-range or unavailable timestamps are rejected; published action evidence is rendered from the original server facts. These checks constrain the output and preserve measured evidence but cannot prove every generated sentence is accurate.

Reference: [TikTok video query](https://developers.tiktok.com/doc/tiktok-api-v2-video-query/) and [oEmbed metadata](https://developers.tiktok.com/doc/embed-videos).

## Review fixes and efficiency

- Replaced whole-body buffering and the global 64 KiB upload blocker with streaming limits per endpoint.
- Reused inference schemas and response functions across metadata, video, and link workflows.
- Limited numerical threads once per app lifespan and used one forest prediction job per single-video request, avoiding per-request global thread changes and extra worker creation.
- Reused an asynchronous HTTP pool and cached bounded link results instead of opening new connections for every request.
- Kept blocking file decode/model/provider calls outside the event loop and bounded heavy upload concurrency.
- Validated Gemini output and always attempted upload cleanup; failures preserve the local estimate.
- Preserved the target and point-in-time split rules while evaluating revised metadata features separately. Coaching changes do not establish predictive accuracy; current model evidence is recorded in README and the technical documentation.

Run `python -m unittest discover -s tests -v` for request limits, real video decoding, missing/blocked counts, unsafe redirects, provider failures, consent, and cleanup coverage. `python scripts/create_sample_video.py` creates a synthetic local file for manual upload tests. Live Gemini output requires the user's key and an opted-in video; mocked provider tests do not establish live model access or quota.
