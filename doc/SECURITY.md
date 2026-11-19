# Security and API Cost Controls

The trends reader polls only the fixed Google Trends PH RSS URL every ten minutes, with timeouts, no redirects, a 512 KiB decoded-response limit, rejected DTD/entity declarations and safe text rendering. It sends no captions, analytics, credentials or audience briefs to Google Trends. One server task coalesces fetching; browsers read cached snapshots. Failed/stale feeds are excluded from new AI context. External topics are untrusted, cited search-interest context and cannot establish TikTok popularity or creative lift. Trend updates never start Gemini or invalidate an existing paid review reservation. See [current source review](SOURCE_REVIEW.md).

This project uses several layers of protection. Request validation and application limits reduce abuse of expensive work; the reverse proxy limits connections and traffic before Python receives it. Internet-scale DDoS protection requires a capable hosting provider or edge service, firewall rules, and monitoring. An application process cannot stop an attack that already saturates its host or network link.

## Requests that can consume Gemini quota

Loading the home page, refreshing the browser, reading capabilities/model evidence, starting the app, and running local metadata or snapshot analysis do not call Gemini. Provider work requires an explicit video or link submission with both `include_gemini` and `consent` enabled. Link consent covers sending the available caption, statistics and analysis; video consent also covers sending the uploaded media.

Gemini review also requires a configured server access key, including on a developer's machine. A blank key is accepted only for local loopback development requests to non-provider workflows. Docker bridge addresses are not loopback clients, so set the server key when using the container. Production requires a key of at least 32 characters and explicit allowed hosts.

Completed results are stored in the private SQLite state file and reused for matching requests, including after application restarts. Coaching request identities separate uploaded-video reviews from text-only link interpretations:

- **Draft:** file SHA256, exact caption, provider model, hashed server-key principal, coaching version/kind, stable analytics facts, qualitative historical signal, goal/audience and trained-model run ID. Raw posting timestamps and raw model probability are excluded. A changed default date alone does not become new work; a changed meaningful model signal can.
- **Link:** video ID (or validated URL), exact retrieved caption, computed facts including the actual counts and age band, goal/audience, trained-model run ID, provider model, coaching version/kind and principal. Observation timestamps are excluded. New recorded counts can make the explicitly resubmitted analysis new work.

Renaming the same uploaded video does not make its bytes new. Changing relevant content, measured counts, coaching context, model, prompt version or application access key can create a different request. No identity change starts provider work without an explicit opted-in submission.

Previously stored raw-video reviews retain their original identities and reservations. Their original key uses video bytes, caption, model, prompt version and access-key identity, with posting time excluded. The new analytics-aware coaching request is a different workflow and can consume quota when explicitly selected; an old raw review is not silently rerun or overwritten to produce it. Retaining both kinds of records matters when managing retries and budgets.

The cache principal is a keyed pseudonym derived from the authenticated provider and account subject, using `VIRALITY_API_KEY` as the secret key. The raw provider subject is not stored. Separate Google/TikTok accounts therefore do not reuse each other's cached review text. The daily Gemini call cap remains service-wide to protect the operator's provider budget. API-key clients sharing one key share its cache scope; rotating the key changes account pseudonyms and can make a later explicit submission new work. Account sign-in is not a saved workspace or role/permission system.

Review records do not automatically expire in a way that causes a new provider charge. Deleting the security database or evicting a stored result removes that protection for that request; a later explicit submission can be new work. Keep the state volume across restarts and deployments. At the hard-coded cap of 5,000 review entries, new reviews fail closed rather than silently evicting billed results. This cap is not an environment setting. The cache stores review text and identifiers/hashes, not the uploaded video. Treat it as private application data and apply appropriate access and retention controls.

Only one process may claim a particular new review. Duplicate concurrent requests receive the existing state instead of starting another provider call. A daily application-wide call budget also limits new attempts. A provider request can fail after Google has processed or billed it, so uncertain/failed attempts are recorded and are not automatically sent again. A retry must never silently create another paid request. Review the recorded state and provider usage before an administrator deliberately clears an uncertain record.

The application budget counts provider attempts; it is not a guaranteed currency or exact token cap. Video length, selected model, and output size still affect provider usage. Configure the API project's own quota/billing controls as a second boundary.

## Default request limits

Commerce coaching adds product briefs, market/language, supplied commerce counts, the server decision and the dated strategy policy to meaningful request context. Those inputs can change the cache identity on an explicitly opted-in resubmission. Updating sources or restarting the app never starts a provider request. Commercial consent text includes product briefs and sales counts. The local `/api/commerce-report`, strategy and dataset endpoints do not call a provider. Do not add automatic browsing/AI refreshes or evict old reservations as a shortcut to updating advice.

| Control | Default |
| --- | ---: |
| API requests per client | 60 per minute |
| Requests across the service, excluding health checks | 600 per minute |
| Video submissions per client | 6 per hour |
| Link inspections per client | 10 per minute |
| New Gemini attempts across the application | 10 per UTC day |
| Concurrent video jobs | 2 |
| Concurrent Gemini jobs, shared by link and draft | 2 |
| Concurrent link jobs | 8 |
| JSON request body | 64 KiB |
| Video file | 50 MiB |
| Video multipart request, including overhead | 50 MiB + 64 KiB |
| Uploaded video duration | 180 seconds |

Application limit responses use HTTP 429 and Retry-After. Limits are enforced before expensive work. Authentication is checked before protected request bodies are consumed. Separate IP/client and service-wide limits matter because attackers can rotate IP addresses, and multiple legitimate users can share one public address.

The configurable limits are `API_RATE_LIMIT_PER_MINUTE`, `API_GLOBAL_LIMIT_PER_MINUTE`, `VIDEO_RATE_LIMIT_PER_HOUR`, `LINK_RATE_LIMIT_PER_MINUTE`, and `GEMINI_DAILY_CALL_LIMIT`. The default state file is `state/security.sqlite3`; configure `SECURITY_STATE_PATH` for a durable, private location. Do not place it under `web/`, expose it through a file server, or commit it to Git.

## Authentication and trusted client addresses

To inspect local counters without making any provider request, run `python -m src.security_state`. The command loads the root `.env` and uses its `SECURITY_STATE_PATH`. If a failed/interrupted attempt genuinely needs another provider try, first check provider usage, then an operator can run `python -m src.security_state --forget-review REVIEW_ID`. The review ID is shown with the result. Clearing it is an explicit authorization for the next opted-in submission to make new provider work; it does not refund or reset the daily attempt counter. Keep this an operator CLI operation, not an unauthenticated web endpoint.

Implementation references: [OWASP SQL query parameterization](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html), [OWASP prompt-injection boundaries](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html), and [OWASP API resource-consumption risk](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/). These are design references; the repository's tests and deployment checks establish only the specific behavior recorded in VERIFICATION.md.

Production mode requires `APP_ENV=production`, a 32-character-or-longer `VIRALITY_API_KEY`, an HTTPS `PUBLIC_BASE_URL`, registered Google and TikTok OAuth clients, `CONTROLLER_NAME`, a monitored `PRIVACY_CONTACT_EMAIL`, and explicit allowed hosts. OAuth credentials remain server-side and are never returned by the capabilities endpoint. Exact provider callback paths are `/auth/callback/google` and `/auth/callback/tiktok`.

Google uses authorization code, PKCE S256, a random state and nonce, exact redirect URI matching, and Google-auth signature/issuer/audience/expiry validation. TikTok's current web Login Kit flow uses a random state bound to a short-lived HttpOnly/SameSite=Lax browser cookie, exact configured redirect URI and a server-side code exchange. The app requests only `user.info.basic`, checks the resulting `open_id`, then discards that identifier and access token. OAuth state is one-time, provider-bound, browser-bound and expires after ten minutes. Provider error text and callback codes are not rendered or written to app logs. OAuth callback responses are non-cacheable with `Referrer-Policy: no-referrer`.

Successful sign-in issues a random, opaque session. The browser cookie is HttpOnly, SameSite=Lax, Secure in production, host-only and path `/` (`__Host-` prefixed in production); the server stores only a hash of the session token, a server-keyed pseudonymous account ID, provider name and timestamps. The pseudonym separates cached advice by account without retaining a provider subject. Sessions expire after 12 hours and logout revokes the current token. Provider account IDs, email, profile data, access tokens and passwords are not stored. A production dashboard requires this session. Write APIs accept the verified session or the server API key; rate limiting and the service-wide Gemini attempt budget remain shared application controls. Local development is intentionally local-only and does not require provider credentials.

The landing, login and policy pages are public. `/assets` serves an allowlist of browser resources and the design-system reference only; it does not expose the dashboard HTML. The app and API are same-origin, have CSP/frame protections, and reject cross-origin unsafe methods. The server's public privacy notice needs to match the actual operator, retention and legal basis. Application code cannot establish legal compliance by itself; operators must review the applicable privacy, consumer, advertising, platform, processor-contract and data-subject request requirements for their jurisdiction and business model.

Use the real connection address for rate limiting. Do not trust arbitrary incoming X-Forwarded-For headers. The supplied Compose deployment permits forwarded headers only from its Nginx address, `172.30.0.2`, and does not publish the app's port. Nginx replaces incoming forwarding headers with its own connection information. If a separate trusted edge is added, configure that exact edge's addresses in Nginx's real-IP module and verify the client identity chain. Never use `--forwarded-allow-ips='*'` on an exposed app.

## Injection and untrusted input

| Threat | Application boundary |
| --- | --- |
| SQL injection | SQLite statements use parameter placeholders for all user-derived values; table names and SQL structure are fixed by code. No endpoint accepts SQL or a database path. |
| Server-side request forgery | Link inspection accepts only HTTPS TikTok video/share URLs and validates every redirect against an exact host allowlist. It does not download an arbitrary user URL or follow an unvalidated redirect. |
| Command injection | Media is passed as a file stream to a selected PyAV demuxer. User text is not composed into shell commands. |
| Unsafe file uploads | File signature, duration, dimensions, decoded video track, file count, and request size are checked. Decode runs in a bounded subprocess with a 12-second wall timeout and Linux process resource limits. Temporary files are closed after processing; filenames do not become storage paths. |
| Browser script injection | Provider/caption text is rendered through DOM text nodes rather than injected HTML. A restrictive Content Security Policy and MIME protections add another boundary. |
| Prompt injection | Video text, audio, captions and audience descriptions are explicitly untrusted content. The reviewer has no shell, database, web browsing or account tools. JSON and timestamp validation constrain output. Server-built measurements remain authoritative, and AI suggestions never change the trained model score or execute application actions. |
| Model artifact execution | joblib artifacts are loaded only from a trusted deployment path; there is no artifact-upload endpoint. A model pickle from an untrusted source can execute code. |

Prompt instructions and schema checks cannot prove that an LLM will ignore every malicious instruction. A video can still mislead a content reviewer or produce inaccurate observations. Treat review text as advisory and validate any important recommendation. The server never executes review text as code or SQL.

## Hardened container and proxy deployment

`deploy/compose.yaml` provides one app worker and a non-root Nginx proxy. Both use read-only root filesystems, dropped Linux capabilities, no-new-privileges, PID/memory/CPU bounds, and writable temporary filesystems. The app alone mounts the persistent security-state volume. The public app port is not exposed; the proxy binds only to `127.0.0.1:8080` on the host.

The proxy adds per-IP/global request and connection limits, request header/body timeouts, bounded header sizes, and body limits aligned with Python. Its access log excludes query strings, request bodies, and authorization headers. Live provider credentials must never be placed in URLs.

The supplied proxy listener is a private HTTP demonstration. Unsafe browser requests must have the same scheme and host:port as the effective application origin. For access outside the host, terminate TLS directly in Nginx, or configure a trusted HTTPS edge with an explicitly verified forwarding chain. The default Nginx configuration deliberately replaces forwarded scheme with its own `$scheme`; placing an HTTPS edge in front of its HTTP listener without adjusting verified scheme forwarding makes browser requests fail the strict origin check. Preserve a same-origin UI/API deployment. Do not publish plain HTTP or expose the Python port as a shortcut. See [deployment instructions](DEPLOYMENT.md).

## State, backups, and scaling

Run a single app worker with the supplied SQLite state. Retain and back up the state volume with file permissions limited to the service account. SQLite statements and atomic claims support local request coordination; this deployment does not claim to be a distributed queue or a horizontally scaled database service.

Before adding replicas, move rate counters, durable job claims, budget reservations, and results into a shared transactional service designed for that deployment. Independent state files per replica would multiply budgets and duplicate provider work. Provider-side usage quotas remain necessary even with shared state.

Monitor 401/403/413/429/5xx counts, request latency, new Gemini reservations, incomplete/uncertain jobs, disk space, and outbound-provider failures. Do not log raw keys, videos, captions, provider response bodies, or database contents. Patch runtime/container dependencies regularly, retain a verified image digest for rollback, and retest the relevant security boundaries after upgrades.

References: [Google OpenID Connect verification](https://developers.google.com/identity/openid-connect/openid-connect), [TikTok Login Kit for web](https://developers.tiktok.com/docs/en/login-kit-web), [OAuth 2.0 Security BCP RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), [Philippine DPA implementing rules](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-%202012/), [Philippine Consumer Act](https://lawphil.net/statutes/repacts/ra1992/ra_7394_1992.html), [TikTok commercial-content disclosure](https://ads.tiktok.com/resources/help/article/about-the-content-disclosure-setting-for-creators?lang=en), [Nginx request limiting](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html), [unprivileged Nginx image](https://github.com/nginx/docker-nginx-unprivileged), and [Gemini data handling](https://ai.google.dev/gemini-api/terms).
