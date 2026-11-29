---
name: protect-privacy-and-terms
description: Implement or review Reach Lab data collection, provider sharing, retention and deletion, privacy choices, tracking, public privacy notices, and terms of use.
---

# Protect privacy and terms

Compare the implemented data flow and deployed configuration against [the privacy notice](../../../web/privacy.html), [terms](../../../web/terms.html), [security controls](../../../doc/SECURITY.md), and [deployment runbook](../../../doc/DEPLOYMENT.md). Treat public copy as a claim to verify. Use the [NIST Privacy Framework](https://www.nist.gov/privacy-framework) to structure material data-flow reviews.

## Minimize and control personal data

- For each affected field or event, identify its purpose, whether it is required, who can access it, what leaves the service, where it persists, and how long it is needed. Include browser storage, uploads, reports, OAuth, provider payloads, review caches, proxy/app logs, and backups as relevant. Collect the least data needed. Keep permissions narrow and protect stored and transmitted data. Treat keyed identifiers as pseudonymous data.
- Keep local analysis available without optional Gemini sharing. Use separate, unchecked, purpose-specific consent beside the action that sends the data. Name Google and the actual categories sent in each mode, including the uploaded file for draft review and relevant analytics and briefs for a link review. Retain only the minimum evidence of a user's choice needed for the feature. Verify current provider terms for the actual API tier before claiming anything about processing, reuse, location, or deletion.
- Define the owner, duration, and disposition for temporary files, account sessions, security and review records, telemetry, and backups. Preserve existing session revocation and temporary upload cleanup. For access, correction, or deletion requests, verify identity and scope, apply the approved process, and account for provider and backup copies. A retention change must account for durable billing reservations. Keep any minimal deduplication record only as permitted by the applicable retention decision, or design another control that prevents silent repeat billing.

## Make public language match actual operation

- Keep privacy and terms easy to find and read. The privacy notice should name the actual operator and working contact and describe the purposes, material data categories, recipients, applicable legal basis and rights, retention criteria, cookies, and optional choices. Verify the live rendering source for configured fields. Avoid promises about deletion timelines, tracking, anonymization, or provider processing without implementation and operational evidence.
- Keep terms tied to actual product behavior. Address acceptable use and abuse limits, rights and permissions for submitted media, third-party services, estimates and AI limitations, and relevant commercial-content responsibilities. Include billing, cancellation, refunds, eligibility, or dispute clauses when relevant and based on operator decisions and verified requirements. Avoid implying guaranteed reach or sales, affiliation, automated publishing, or product-claim verification.
- Identify the operator, target markets, enabled providers, and actual business model before drafting release-ready wording. User-selected analysis market alone does not establish jurisdiction. Verify current obligations through official regulators, statutes, and provider terms. Record missing deployment facts as open issues for operator and qualified legal review. Treat an effective date and published approval as facts that need confirmation.

## Verify policy and product together

Trace a representative request with mock providers across collection, processing, storage, and response. Compare local, opted-in draft, and opted-in link flows when affected. Check affected notice links, consent defaults, public wording, provider payloads, and redacted logs. For lifecycle changes, verify cleanup and any deletion or retention behavior actually implemented. State what the code implements and which policy decisions remain open.
