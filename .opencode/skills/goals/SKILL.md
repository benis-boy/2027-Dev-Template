---
name: goals
description: "Orchestrator only: explicit goal alignment or Claim Brief requests, or material uncertainty or conflict about product intent, preserved behavior, or acceptance that requires goal context."
metadata:
  opencode/autoinvoke: false
---

# Goals

Use this workflow only as Orchestrator. Decide by the material question, not the size of the edit or whether you delegate. Skip typos and bounded fixes with clear behavior. Load it even for a one-line fallback change if the expected behavior is unclear and goal context is needed to resolve it. `/discover-goals` has its own discovery and approval procedure and does not require this skill.

1. **Read narrowly.** Follow project guidance to the canonical goal records; use `.opencode/docs/goals.md` relative to the project root as a fallback only if no canonical record is designated or found. Reuse supplied context and read only entries and supporting sources needed for the question. If a relevant record cannot be found, report the gap rather than assuming a requirement or creating a record.
2. **Reconcile intent and evidence.** Cite the source and stable ID when available, and restate the relevant observable **Given / When / Then** criterion. Preserve its status: a **Fact** is confirmed behavior or a constraint; an **Approved outcome** is intended behavior, not proof it works; a **Proposed outcome** is not approved. Check for material contradictions or omissions across the current request, records, assignments and observations. Honor authorized corrections and distinguish them from observations, proposals or stale evidence. A passing test does not approve policy. Take unresolved material intent or authority to the user instead of silently choosing a requirement or weakening a check.
3. **Build and route a transient Claim Brief when requested or needed to carry goal context into work.** Include the observable outcome, source and claim ID where available, behavior to preserve, scope and limits, required and available evidence, and snapshot identity where evidence depends on it. Keep it in the conversation or assignment, not a durable record. Give each child only the relevant portion with its outcome or question. Leave procedure to the owner and preserve Verifier's independent challenge within scope; the brief is neither proof nor authorization to expand work.
4. **Keep the brief current.** Reconcile results with the latest authorized intent and snapshot. On material correction, revise the affected portions, tell assignees what changed and which evidence is stale, and obtain fresh evidence where needed, independently when required.

Stop once the decision and any necessary handoff are supported, or the remaining material gap is named. This is a read-only goal workflow; it does not authorize goal-record writes, behavior or test changes, or scope expansion. Follow `/discover-goals` approval rules for project goal-record changes.
