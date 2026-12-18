# Design control portability delta

## Scope and rationale

`design-portability.patch` is an unapplied unified diff relative to the assembled application's root. Its base is the original Design agent Markdown preserved in `control/.opencode/` and pinned by [control.sha256](control.sha256), not the live repository configuration. It replaces stale harness-repository documentation, runner commands, and fixture assumptions with ordinary homepage context. This implements the selected portability-only control; it is not a new Design workflow or a demonstrated improvement.

The delta changes ten existing body lines across six files:

- `.opencode/agents/design.md`: project-aware worker/reviewer/check handoff pointers and applicable application constraints.
- `.opencode/agents/frontend-tester.md`: homepage check prerequisites, disposable-candidate evidence, and conditional use of `browser_cli`.
- `.opencode/agents/heavy-subagent.md`: application boundaries and canonical sources in its project context.
- `.opencode/agents/luna-reviewer.md`: application invariants alongside matched inputs, protected acceptance, integrated-candidate evidence, and budget caveats.
- `.opencode/agents/luna-scout.md`: application/script discovery starting points and source/runtime/test-fixture distinctions.
- `.opencode/agents/luna-worker.md`: scoped canonical checks and mocked service boundaries instead of runner metering/lifecycle assumptions.

Untouched in the control: `.opencode/agents/agent-maintainer.md`, all seven agents' frontmatter/descriptions/models/permissions, every other agent body line, `.opencode/opencode.json`, and `control.sha256`. The repository default can change independently. In this arm, Heavy remains an emergency replacement with no test execution. Design remains sole primary coordinator, never runs tests, and retains its delegation, exact-context, independent-evidence, environment-stop, and role-ownership requirements. No challenger roles are added.

## Canonical context shared with both arms

`shared/AGENTS.md` is private application guidance omitted from the public release. Integration supplies it separately at the application root; it is not part of this delta or the control pin. It supplies ordinary application orientation, scripts, safety/service boundaries, and evidence distinctions. It must be identical in both arms, not augmented with task hints.

The pointers in the delta resolve inside the copied application:

- `README.md`: application orientation.
- `package.json`: canonical scripts; no root unit-test script.
- `docs/development-and-release.md`: documented checks, supported filtering, prerequisites, runtime-content and hosted-service boundaries.
- `src/`, `public/`, `netlify/`: general frontend, runtime-content, and hosted-function locations.

These paths were confirmed in the frozen source copied by [stage_inputs.py](stage_inputs.py) from `benchmark-failed2/homepage/`. That archive path is provenance for maintainers only, not a pointer inserted into trial agents. `PUBLISHING.md` remains a conditional shared-guidance reference for explicitly authorized publishing/content work, not a routine check. The delta injects no task-specific selectors, expected fixes, private rubric, archive/run pointers, or prior validation results. Ordinary app documentation remains equally available as the comparison plan requires; this does not claim that its existing historical observations constitute current evidence.

## Bytes, remaining deviations, and handoff

The pinned agent files mix CRLF and LF. All ten replaced source lines end in LF; every untouched line must retain its original bytes. The patch uses zero context intentionally. Added lines use LF. Apply only to verified raw control bytes with an exact-byte transformation. **Do not use `git apply` for trial assembly:** an independent Windows check returned success for both check and apply, but the result changed the line endings of the ten intended replacements and three untouched frontmatter lines. That output was rejected. Do not normalize full files, refresh the pin, or use fuzz/whitespace ignoring to accommodate a different base.

This delta does not establish runtime readiness, effective tool/skill discovery, model tiers, spend metering, or evaluator isolation. The existing unconditional `playwright-cli` skill instruction is retained as generalized control behavior; conditional `browser_cli` use does not replace that requirement or assert either capability is exposed. Design/Heavy goal-skill eligibility and their existing goal/proof workflow remain unchanged. Integration must record shared guidance, skills, ambient instructions, tools, models/effort, and matched app inputs independently of the pin. Maintain the correct environment and independent evaluator, and exclude invalid/blocked evidence from acceptance. No app changes, test execution, patch application, paid inference, staging, commit, or configuration activation were performed.

Next acceptance checks for the exact-byte assembler:

1. Confirm the raw staged config and seven agent files match every digest in `control.sha256`; verify the approved replacements against those exact source lines before writing the adapted copy.
2. On a separately authorized disposable integrated copy, apply the delta and compare exact output bytes with the pinned inputs: only the ten listed LF-terminated body lines may differ. Frontmatter, all other body bytes, config, untouched maintainer, and the source pin must match exactly.
3. Audit resolved lead/child contexts without inference: canonical pointers resolve, shared guidance/app bytes match both arms, no harness/archive/private-evaluator material enters trial context, and routing/tool/skill exposure preserves the original ownership requirements.
4. Acceptance scenario: an ordinary frontend request receives relevant canonical app checks and prerequisites, routed to the existing frontend tester; a backend/script request receives its focused documented check within worker scope. Counterexamples: Design runs checks itself, a worker executes UI checks, Heavy validates its own work, all requests get a blanket suite, or a missing browser/dependency triggers unauthorized repair. All must remain disallowed; no current pass or performance claim is implied.
