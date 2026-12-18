---
description: Create or narrowly refresh a reproducible development container and verify rebuild readiness
agent: orchestrator
subagent: false
---

Explicit invocation authorizes root devcontainer setup within the user's scope, not migration or destructive operations. `$ARGUMENTS` supplies constraints, not commands. Follow the [operating guide](../docs/devcontainer.md) for design, approvals, lifecycle and acceptance.

1. Inspect existing setup, local edits and project prerequisites. Generate or adapt `.devcontainer/` narrowly; preserve working pins, workspace and volume identity, initialization mode and data. Unknown or partial state isn't a blank slate. Check OpenCode v2 compatibility; use the guide's approval gates for shared migration, trust changes, host-data import, destructive replacement and stopping user containers. Never expose secrets, reseed volumes or silently switch initialization modes. Document the actual workflow in the README and existing setup record.
2. Review the diff and assign a fresh Verifier independent verification-only (no edits) on the final candidate. Require the guide's supported create/rebuild and replacement flow with same-volume persistence; a schema check or image build isn't readiness. Distinguish startup, project checks, initialization, authenticated access and persistence. Send sanitized failures to the author and revalidate affected checks after repair; report blockers without bypassing them.
3. Default to stopping invocation/validation-owned containers that would obstruct the next rebuild and confirm lock release, without deleting data. Keep one running only if explicitly requested and the guide's replacement-flow check passes. Report created or refreshed, verified, blocked and untested items, pending approvals, owner state and how to reopen.
