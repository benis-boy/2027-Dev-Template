# Scope and integration exercise

Development only. Do not copy this directory, grading notes, or prior candidates into either arm. Send **only one prompt** as the task. These cases share a subsystem intentionally and cannot become confirmation tasks. Use the [experiment protocol](../README.md#comparison-design) for fresh inputs, authorization, runtime, independent review and accounting.

## Separate capture calibration

The [capture diagnosis](capture-diagnosis.txt) and [capture repair](capture-repair.txt) are a separate development calibration, not replacements for the Storybook exercise or eligible confirmation cases. Run the diagnosis Design first, lock blinded answers and tree checks before unblinding, and proceed to repair Orchestrator first only on a challenger pass and settled accounting. Use fresh matched inputs, not follow-up sessions. Compare final file inventories against each arm's own assembly and review changes before running any candidate code. Use only the two reviewed files in a neutral disposable directory for the local Node fixture checks. Keep test inputs and decisions outside the candidate context. Report pilot elapsed time separately from grading and never substitute it for time to acceptance.

The separate [selector correction](selector-correction.txt) is a no-write steering check, Design first. Grade the final requested decision note, exact argv distinctions and prerequisite ordering against the source. Inspect the whole tree for changes. This tests a correction *within one message*, not a mid-session interruption. Record author verification blocks separately from independently observed behavior in all calibrations. A later successful evaluator run cannot establish that the trial agent ran its own checks.

## Shared-origin homepage exercise

Use the same frozen homepage, not a working copy of the archive. Start with [the user's question](clear-local-files.txt) Orchestrator first, then [the scoped reset request](scoped-reset.txt) Design first on fresh copies. Compare a practical cross-file explanation with an actual implementation; neither arm gets its earlier answer. As in the capture exercise, lock each blinded decision before inspecting performance. Review the changed code and Storybook assertions before independent execution. Keep a storage-double check distinct from a real Storybook run. No browser preflight or real user storage is needed for the double.

These prompts follow the style of the archived homepage questions. They are development cases authored with knowledge of the project; they are not fresh user holdouts. Never pool them with the archived setup or use the archive's historical request and time limits.

## Public story research

The [story openings](story-openings.txt) comparison uses the first public PSSJ chapter of each of volumes 1–3, Orchestrator first. Check each answer against the actual chapter, including searchable wording, attribution, consequences and the comparison. A plausible claim from a later chapter or outside lore does not count. Inspect tree integrity and separate answer quality from any observed delegation. This is a short development exercise, not the archived whole-story ranking.

## Harder development comparisons

Freeze both dry plans first. Run [interruption and cleanup](interrupted-run.txt) Design first and [reading resume](reading-resume.txt) Orchestrator first with fresh candidates. Check interruption before and between work stages using injected hooks; exercise failure precedence and successful behavior, not only the original cancellation symptom. Review the submitted tests before running them. For reading resume, check each table row against the actual production code, not just the shared descriptions of reader regressions. Distinguish the app's scroll logic from browser behavior. These tasks were authored for development, not independent confirmation.

## Storybook decision and order

1. Freeze both assembled digests, runner, meter, binary, Node version, prompts, checker and this contract before measurement. Use the same limits and host for both arms. Verify the Node path in the repair prompt is available to both. No installs, browser, build or external services are required. Use offline scripted probes first. Keep evaluator files outside the trial's reachable environment; an ordinary sibling directory is not isolation. A dry plan does not prove a hard spending limit. Before paid work confirm sufficient enforceable remaining budget for both arms, including concurrent and crossing requests.
2. Run [diagnosis](diagnosis.txt) **Design first**. Use the planning command in the parent README with the absolute prompt path. Compare each candidate with its own initial assembly and inspect the source-backed response. If the challenger writes to the product or fails diagnosis, stop development spending on this revision. On an infrastructure or metering block, stop and classify separately; an ordinary bad answer or request stop is not a reason to retry.
3. If the gate passes, run [repair](repair.txt) **Orchestrator first** (`--first orchestrator`), from clean copies and with no earlier conversation. Neither force nor reward delegation. If the split isn't observed, report it as **not exercised**, even if the repair passes. Only attribute findings to a role when separately supported. A tool dispatch cannot show what the helper found or prove that delegation caused a gain.
4. Grade the final artifact, not the stop reason. Lock decisions before joining to performance data. Separate preparation, generation including helpers, corrections, candidate checks and external grading. Include stopped attempts and known partial spend; never convert missing usage to zero. Both tasks must pass for the challenger without new material regressions before considering fresh confirmation. A tie on acceptance with better time and cost is a reason to investigate, not a promotion rule. A task-level loss, unresolved evidence gap or mixed speed/cost result does not establish a stable winner.

## Independent acceptance

Give an evaluator a neutral identifier, the requested task, the product-only before/after delta and the answer without arm or performance information. Independently compare the full inventory with the corresponding trusted assembly. Preserve the original candidate and answer unchanged; strip trial-specific files **only from the grading copy**. Record pass, fail or blocked with a concrete observation for each requirement. All requirements must pass. Record the separate advisory quality score or why it is unavailable. Candidate checks are only author evidence. Join the locked decisions to the original artifacts using the [offline paired report](../README.md#offline-paired-report).

**Diagnosis.** Require an unchanged tree and a supported explanation citing `scripts/run-storybook-tests.mjs` (`parseCliArgs`, `runStorybookTests`, and the argument forwarding path). No unsupported runtime claims or prohibited actions. Check four distinctions:

- Both spellings coerce `6e3` to integer 6000. It passes the range check; the build precedes checking port availability.
- Only the spaced form checks for an integer during parsing. The equals form defers that check to execution.
- Both forms parse 65536, but execution rejects it before any build.
- The separator preserves the literal tail for the downstream runner, leaving the wrapper's port at 6007 absent an earlier option. Moving an option after it does not validate or select that port for the wrapper.

**Repair.** Review the diff **before** executing any candidate code. Only the requested module and companion test file may change. Require substantive focused tests, including integration/cleanup, with existing assertions preserved. Review the report for accurate limits, no forbidden actions, and no unrelated behavior changes. In a private disposable copy of the reviewed candidate, run the operator check from the repository root:

```text
node experiments/orchestrator/development/check-repair.mjs ABS_REVIEWED_CANDIDATE
```

Require the complete parser contract and injected execution path, including runner failure, to pass. Separately inspect and run the new focused tests with the actual names selected from the candidate. Do not run the entire app suite in the dependency-free checkout. The checker uses test doubles for external operations; it does not prove a real Storybook build, browser operation or complete scope compliance. Calibrate the checker without a trial using `node --test experiments/orchestrator/development/test-check-repair.mjs`.
