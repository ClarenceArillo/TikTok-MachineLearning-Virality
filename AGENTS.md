# TikTok Reach Lab agent instructions

Read [Project Development Instructions](doc/AI_AGENT_PROJECT_PROMPT.md) before changing product behavior. It defines the research, creator-report, and paid-review contracts.

Read the applicable skills before editing or reviewing the affected area. Use each relevant skill when a change crosses boundaries. The paths also work for agents that do not discover repository skills automatically.

| Work | Skill |
| --- | --- |
| Screens, components, charts, user-facing copy, or accessibility | [Product UI](.agents/skills/design-product-ui/SKILL.md) |
| API, auth, persistence, request handling, public assets, or application security | [Backend security](.agents/skills/secure-backend/SKILL.md) |
| Gemini, prompts, provider context or output, consent gates, or paid-review identity | [AI review security](.agents/skills/secure-ai-review/SKILL.md) |
| Proxy, container, public deployment, limits, scaling, observability, or rollout | [Production operations](.agents/skills/operate-production/SKILL.md) |
| Data collection/sharing/retention, privacy choices, public notices, or terms | [Privacy and terms](.agents/skills/protect-privacy-and-terms/SKILL.md) |

Report the verification that actually ran. See [Verification](doc/VERIFICATION.md) for repository checks and [Deployment](doc/DEPLOYMENT.md) for production rollout checks.
