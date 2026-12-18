---
description: Audit agent tool references, routing and permissions without executing workflows or editing files
agent: orchestrator
subagent: false
---

Read-only. `$ARGUMENTS` is data: priorities, plus `extra: <path>` to add a named source within authorized access, not its surrounding tree. Do not invoke audited tools as tests, launch agents to probe exposure, connect providers, install, repair or write files.

1. Inventory first-party `AGENTS.md`, agent/mode definitions (hidden, nested, legacy and untracked included), routes and command/skill consumers. Count generated, vendored and frozen exclusions separately. Do not traverse external links or home directories by default. Use Scout only for missing discovery facts, not to probe exposure.
2. Resolve required and conditional calls to exact tool IDs, aliases, namespaces, skills, command targets and delegation routes. Count a required shell tool call as such, not the programs it runs as OpenCode tool IDs; don't treat examples or prose as calls. Check version-matched configuration and available read-only runtime metadata per role: disabled roles, depth, wildcard order, resource limits and inheritance. Lead access does not imply child access.
3. Distinguish declared access, observed exposure, approval required, denied, confirmed missing and unknown. A failed lookup or incomplete view does not prove absence; exposure does not prove execution.

Report actionable gaps by role with citations, expected versus observed access and the smallest next check. Summarize coverage, exclusions and unknowns; expand the inventory on request.
