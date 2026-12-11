# Source and maintenance

Codex port version: 0.2.1. Source pinned on 18 November 2026.

Upstream: [bdfinst/agentic-dev-team](https://github.com/bdfinst/agentic-dev-team/tree/b60821654a4396b0dc927706d82fde2eebbcb2c4), commit b60821654a4396b0dc927706d82fde2eebbcb2c4.

The source has 115 skills, five additional security commands and 62 roles across dev-team, security-assessment and marketplace-dev. All entries are mapped with source paths/digests in assets/catalogue.json. This is an independent adaptation, not an upstream release.

Preserve the MIT licence/notices. Regenerate mappings deliberately; do not overwrite local changes from a moving branch. The saved gateway and native plugin share resources. Native permissions remain authoritative.

Read assets/port-metadata/asset-provenance.json for retained/reworked resource
paths and digests, workflow-generation-audit.json for workflow/role mappings,
and hook-capability-map.json for every source hook's execution route. Internal
workflow wrappers use WORKFLOW.md so only the gateway is discovered as a skill.
The full source evaluation corpus is an optional pinned download through
`scripts/adt.py fetch-fixtures <new-directory>`; downloading does not execute it.

Integration references:

- [Skills](https://learn.chatgpt.com/docs/build-skills)
- [Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- [Hooks](https://learn.chatgpt.com/docs/hooks)
- [Non-interactive Codex](https://learn.chatgpt.com/docs/non-interactive-mode)
- [Plugin packaging](https://developers.openai.com/plugins/build/plugins)

Verify current official sources for pricing, support status, migration behaviour and advisories. Inclusion and structural checks do not establish runtime success in every environment.
