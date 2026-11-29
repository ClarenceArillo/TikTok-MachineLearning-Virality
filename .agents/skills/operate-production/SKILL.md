---
name: operate-production
description: Design or review Reach Lab service architecture, HTTPS and proxy deployment, volumetric DDoS mitigation, scaling, reliability, observability, dependency updates, or release and rollback workflows.
---

# Operate production

Start with [the deployment runbook](../../../doc/DEPLOYMENT.md), [security controls](../../../doc/SECURITY.md), and [verification](../../../doc/VERIFICATION.md). Compare changes across [Compose](../../../deploy/compose.yaml), [Nginx](../../../deploy/nginx.conf), and the [Dockerfile](../../../Dockerfile) when the hosting contract changes.

## Keep the topology and controls coherent

- Keep the browser and API same-origin. For public service, terminate HTTPS at a trusted edge or proxy and restrict origin reachability to the required upstream. Trust forwarding data only from explicit proxy hops. Verify the original scheme, host/port, and real client IP reach the app correctly. Preserve a private app port and restrict internal telemetry and operator tools. The loopback Compose HTTP listener is for private development.
- Plan edge/provider mitigation for volumetric DDoS and proxy controls for connection, request, and body pressure before traffic reaches Python. Keep application limits for client fairness, endpoint cost, concurrency, and provider budget. Align proxy and app body limits and timeouts with the route types. Reserve enough headroom for legitimate uploads and opted-in review while bounding temp space, CPU, memory, and queued work. Account for users on shared IPs and service-wide abuse. Confirm the host and edge can absorb expected traffic. Application throttling cannot protect a saturated link.
- Run the supported single-worker SQLite topology with a persistent private volume for both security and identity state. Before adding workers or replicas, establish coordinated limits and shared transactional counters, job claims, budgets, results, OAuth transactions, and sessions including revocation. Verify concurrent review deduplication and sign-in callbacks and logout across different replicas. Check old-state compatibility and rollback before moving traffic. Preserve completed and uncertain review records during deploys, backup restores, and retention work.
- Keep request and response contracts in the API, auth in the identity/security path, business rules in shared modules, and provider work behind the existing integration boundary. Reuse those boundaries when adding features. Keep offline training separate from serving. Deploy a matching trusted model artifact, preprocessing, and metadata. Preserve liveness for process health and readiness for a loaded compatible artifact. Model-dependent routes should fail clearly when unavailable.

## Operate and verify changes

- Maintain least-privilege non-root containers, read-only roots with bounded writable temporary space, restricted persistent paths, and resource limits. Keep secrets outside image layers and source control. Use reproducible dependency and image inputs for release, review security advisories, and retain a verified rollback build. Review CI test and dependency-audit results for affected changes.
- Use redacted logs and low-cardinality telemetry. Track request latency and status, rate-limited requests, rejected origins/auth, provider attempts and uncertain work, disk, and resource saturation. Alert on sustained degradation or quota spikes with a named response. Keep user content and secrets out of labels, event fields, and exported diagnostics.
- Verify config without printing interpolated secrets. For releases, check readiness and model run ID, anonymous and authenticated behavior, trusted origin and forwarding, configured limits, and persistence across restart in an authorized environment. Use provider mocks and bounded local tests for cost and concurrency checks. Test affected migrations with private disposable state and verify restoration and rollback. Report observed results and any pending host, edge, or provider checks.
