---
name: secure-ai-review
description: Implement or defensively review Gemini integration, prompts, media or retrieval context, model output validation, explicit provider consent, review caching, and paid-call controls in Reach Lab.
---

# Secure AI review

Read [the project prompt](../../../doc/AI_AGENT_PROJECT_PROMPT.md) and the paid-work and prompt-injection sections of [Security and API Cost Controls](../../../doc/SECURITY.md). Trace review inputs and outputs in [the API](../../../src/api.py), [coaching](../../../src/creator_coach.py), [media](../../../src/media.py), and [durable state](../../../src/security_state.py) as relevant.

## Keep the model advisory

- Treat captions, briefs, retrieved trends and metadata, provider responses, and content inside video, audio, or images as untrusted data. Build instructions on the server and serialize scoped context separately where the provider interface allows. Structure helps the model interpret input. Deterministic application checks enforce permissions and limit consequences. Keep credentials, private configuration, unrelated records, and unnecessary identifiers out of model context.
- Keep Gemini review free of shell, database, browser, account, publishing, and write tools. The server chooses destinations, permissions, context, and processing scope. Model output cannot schedule work, fetch a URL, select another account, run commands, or override decisions. Accept bounded structured output and validate it against the schema and server facts, including timestamp ranges and referenced source IDs where applicable. Display it as text through safe DOM APIs. Drop invalid output and retain the usable local report.
- Keep estimates and observed metrics server-built. Draft reviews can use actually submitted media. Link reviews receive the available caption, statistics, and scoped coaching context and have no access to the linked video's scenes or audio. Treat external trends as attributed signals and coaching as hypotheses. Preserve the distinction in output validation and user-facing copy.

## Keep consent, reuse, and budget durable

- Require an authorized explicit submission and affirmative consent server-side before any new Gemini call. Describe the recipient and data for the selected mode before submission. Keep optional review off by default and local analysis available. Page loads, background refreshes, retries triggered by the client lifecycle, and restarts never start paid work.
- Preserve atomic review claims, the durable daily attempt allowance, and existing principal scoping and cache identities. Keep equivalent submissions reusable across concurrent requests and restarts. Change identity only when material inputs such as context, mode, model, or prompt version change. Preserve legacy reservations and enforce account isolation before serving cached results.
- Treat ambiguous timeouts and failures as possibly billed. Record the attempt, keep the local report, and avoid automatic resubmission, including SDK retries that could repeat model generation. A user retry or status check must preserve and honor the unresolved reservation. Only the existing operator process may deliberately reset it after reviewing provider usage. Use application concurrency limits and provider-side quotas as additional spending controls.

## Verify with provider doubles

Check that missing consent, unauthorized requests, page loads, restarts, and independent trend refreshes produce zero calls. Check that competing identical submissions that are authorized and consented consume one reservation, separate accounts cannot reuse private responses, and uncertain attempts remain recorded without a repeat call. Capture simulated provider input to verify each mode's allowed data. Use synthetic untrusted content and simulated malformed or misleading output to check that the service keeps its authority, preserves measurements, and falls back safely. Use [OWASP's prompt-injection guidance](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) for the trust-boundary review.
