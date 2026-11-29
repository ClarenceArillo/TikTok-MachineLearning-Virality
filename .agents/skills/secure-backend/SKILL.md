---
name: secure-backend
description: Implement or defensively review Reach Lab API routes, authentication, sessions, SQL and storage, input handling, public assets, error responses, and application-layer abuse controls.
---

# Secure backend

Read [Security and API Cost Controls](../../../doc/SECURITY.md) and inspect the affected path in [the API](../../../src/api.py), [identity](../../../src/identity.py), [request limits](../../../src/http_limits.py), [security](../../../src/security.py), and [durable state](../../../src/security_state.py) as relevant. Trace who can reach the entry point, what data is untrusted, what privilege or expense follows, and what leaves the service. Reuse the existing boundary that owns the control.

## Enforce authorization and disclosure at the server

- Classify new routes and fields as public, authenticated, or operator-only. Require server-side authentication and resource-level authorization on every protected operation, including reads and cached results. A valid session establishes identity. Verify ownership before using a supplied resource ID. Keep local loopback exceptions confined to the documented development mode. Preserve production's fail-closed configuration.
- Keep the same-origin browser API and protection for unsafe methods. Preserve provider-specific OAuth state binding, single use and expiry, exact callbacks, and existing PKCE, nonce, and token validation where applicable. Preserve opaque sessions, secure production cookie attributes, expiration and revocation. Treat CORS and UI visibility as separate from access control.
- Explicitly allowlist browser assets and public response fields. Keep FastAPI docs and schema routes, debug tracebacks, admin or training endpoints, diagnostic tools, internal metrics, and private source maps off the public surface. Use the existing operator CLI for administrative actions. Public evidence may include documented aggregates and approved health/capability fields. Review both direct routes and static aliases when adding a file.
- Keep provider and service keys, OAuth credentials, raw IDs, private data, model artifacts, and state files out of browser bundles and public paths. Supply secrets through deployment configuration. Use only placeholders in `.env.example`. Return stable, user-actionable errors and keep operator setup details in private diagnostics. Keep validation errors, provider failures, and application/proxy logs free of secrets, request bodies, tokens, callback URLs with query parameters, and private paths. Prevent shared caching of authenticated or account-specific responses.

## Validate before doing work

- Use typed schemas with bounded ranges, lengths, collections, and supported fields. Bind user-derived SQL values as parameters. Choose any dynamic identifiers or ordering from a code-owned allowlist. Keep SQL, command arguments, filesystem paths, HTML, and URLs in their dedicated safe APIs. Render untrusted display strings with DOM text APIs. Keep CSP and framing controls in place.
- Restrict outbound fetches to the documented HTTPS destinations, with exact hosts and each redirect checked before fetching. Keep network timeouts and response limits. Where a new integration can resolve or reach user-influenced destinations, constrain egress to prevent access to internal or metadata services. Preserve the media boundary: enforce upload and decode budgets, validate actual content, process it in an isolated bounded worker, and clean up temporary files on all paths. Load joblib artifacts only from the trusted deployment source.
- Reject unauthenticated requests before consuming protected bodies. Bound body bytes even for streamed or chunked uploads, then apply per-client and service-wide rates, tighter endpoint quotas, concurrency limits, and timeouts before costly work. Use only verified identity or connection metadata for rate-limit keys. Keep 429 responses usable with `Retry-After`. Keep state-changing operations consistent across concurrent requests, timeouts, and restarts.

## Verify changed boundaries

Use [OWASP ASVS](https://asvs.owasp.org/) for relevant controls and [OWASP API resource-consumption guidance](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/) for expensive endpoints. Exercise the normal success path and the denial cases affected by the change with local fixtures and mocked integrations. For example, verify an anonymous or different account cannot read a private result, test configured request limits at their boundary, and confirm production diagnostics and private static files are unavailable. Inspect public responses and captured logs for prohibited fields with fake credentials and data. Run the relevant existing tests and use `python -m unittest discover -s tests -v` for changes spanning application boundaries.
