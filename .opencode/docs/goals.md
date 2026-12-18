# Engineering harness goals

## Confirmed fact

**`catalog.default` — Starting agent.** Given the live project configuration without an overriding selection, when OpenCode resolves the default agent, then it selects Orchestrator.

## Approved outcomes

**G0 — Steerable engineering and informed harness choice.** Developers can direct the work, judge the result and compare approaches by quality, time through acceptance and cost per accepted outcome.

### G1 — Intended, behavior-preserving delivery

**G1.1 — Respect intent and corrections**

- Given a reported symptom without a repair request, when the agent responds, then it diagnoses from evidence without editing. Given a clear repair request, it carries out the repair without asking for redundant approval.
- Given a material correction during work, when the result is delivered, then it reflects the correction, including in delegated work. Evidence for superseded behavior is not presented as proof of the corrected result.

**G1.2 — Verify the delivered result**

- Given a change that passes local checks but breaks an adjacent workflow, when the integrated result is evaluated, then the regression is reported rather than hidden by the local passes.
- Given an obvious minor defect within authorized final repair scope, when Verifier fixes it, then the result is rechecked and reported as author evidence. Required independent checks cover the repaired state. Read-only validation leaves the candidate untouched; complex or ambiguous repairs return to the owner.

### G2 — Comparable, interpretable harness evidence

**G2.1 — Keep comparisons fair**

- Given a paired comparison, when the two candidates are evaluated, then they receive frozen inputs and equivalent operating conditions. Independent evaluation material remains outside both candidates' reach.
- Given invalid or externally blocked observations, when results are scored, then those observations remain distinct from each other and from scored failures.

**G2.2 — Account for unsuccessful work**

- Given attempts that include failures and delegated work, when results are compared, then the report shows accepted outcomes, time through independent acceptance and cost per accept including all attempts and delegates.
- Given missing usage, when costs are reported, then the unknown is explicit rather than zero. With no accepts, cost per accept is undefined.

### G3 — Reusable project guidance

**`adoption.preserve` — Adopt without taking over the project**

- Given a destination with its own guidance, settings and goal records, when the harness is installed, then those assets remain project-owned. An unresolved ownership conflict stops replacement before publication.
- Given an unchanged installation, when it is refreshed, then no files are rewritten and no product decisions are revisited. Installing files alone is not reported as activating the harness.

**`goals.focus` — Use goal context only when needed**

- Given a clear bounded task, when Orchestrator delegates it, then delegation alone triggers neither a goal review nor a Claim Brief.
- Given a material ambiguity that requires goal context, when Orchestrator assigns work, then it reconciles the relevant claims or asks the owner for the missing decision. Each recipient receives only the context needed for its assignment and can consult a missing criterion directly. Only Orchestrator can load the goal-management skill.

**`goals.stability` — Preserve meaning across discovery**

- Given existing requirements and tests, when discovery previews a goal set, then it distinguishes confirmed facts, approved outcomes and proposals. A passing test alone cannot promote a proposal to policy. A preview leaves the project untouched.
- Given an unchanged product promise, when tests move or run again, then the goal's ID and wording stay unchanged. A missing or mocked application boundary is not reported as verified.

## Acceptance standard

Each leaf outcome requires automated checks for distinct failure modes, including at least one end-to-end check through the real harness and all required service boundaries. A manual walkthrough, scripted substitute or development comparison alone does not establish acceptance. Require applicable successful results and no known material regression. An explicit exception applies only to its approved scope and is not a pass. Parent outcomes depend on all essential children.
