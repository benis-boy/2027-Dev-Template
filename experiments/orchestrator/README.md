# Design vs. Orchestrator (O-Current)

**Public archive, not the installer.** For new installations and migrations use [install.md](../../install.md). For results see the [paper](../../research/PAPER.md). Below, O-Current denotes the historical selection, not the current bytes of the live catalog. The private website, manifest, support modules (`experiments/fixture/`) and application guidance (`shared/AGENTS.md`) are deliberately excluded. The protocol and commands below document the original environment. Assembly, trial execution and tests importing those inputs require an authorized local copy; a public checkout alone cannot reproduce them. Do not replace missing inputs or regenerate pins.

**O-Current** is the repository default (`orchestrator`). The local development comparison found comparable delivered work with lower aggregate agent time and metered spend, not held-out confirmation or faster time through external grading. The comments and chapter-transition pilots predate this revision. See the [development exercises](development/README.md), [research index](../../research/README.md) or [standalone installer](#try-orchestrator-in-a-separate-opencode-project).

**O-Experimental** names future candidate revisions, not a second installed agent. Give each candidate separate inputs, a fingerprint and new results. Keep the original Design vs. Orchestrator records under their original arm names and hashes; O-Current is a label for the selected baseline, not a rescore or a claim that later edits were tested.

Keep three locations distinct: the live [agent catalog](../../.opencode/agents/) has repository-specific pointers; [control/](control/) holds the original Design inputs; [treatment/](treatment/) supplies the challenger for experiments and portable installs. Tailor the `## Project-specific` section to ordinary project entrypoints, not individual tasks. Do not insert expected fixes, grading criteria or task-selected shortcuts. Source and documentation available to both sides can still expose known issues; screen new tasks for overlap.

## Try Orchestrator in a separate OpenCode project

From this checkout, point the installer at an **existing, trusted external project** with no `.opencode`, `opencode.json` or `opencode.jsonc`. Use a clean working copy with no running OpenCode session or concurrent writer. Preview first:

```powershell
python experiments/orchestrator/install.py 'D:\work\my-project'
python experiments/orchestrator/install.py 'D:\work\my-project' --apply
```

Compare the two manifest hashes. The installer creates only `.opencode` in that project. It selects Orchestrator for new sessions, includes Scout, Worker, Verifier and their skill files, and leaves `AGENTS.md` alone. It does not install providers, browser tools, the benchmark's permissions or a spending meter. Check inherited settings and provider access separately. Start OpenCode in that directory in a **fresh** session and confirm Orchestrator and `github-copilot/gpt-6.2-sol` before sending work. Worker uses the same model; Scout and Verifier use `github-copilot/gpt-6-luna`.

For a first task, report a symptom and ask for a source-backed diagnosis; check the working tree before requesting a fix. Then ask for a scoped repair and specify what must keep working. Inspect the resulting diff and test evidence. To undo, close the session and remove only the files you verified against the install manifest; preserve later edits. Inspect any partial installation before cleanup. This installer is for other projects, not for upgrading this repository.

## The challenger

| Role | Decision boundary |
| --- | --- |
| [Orchestrator](treatment/.opencode/agents/orchestrator.md) | Owns intent, integration, and delivery. Handles cheap goals directly when a handoff would cost more than it saves. Delegates complex, self-contained outcomes and parallelizes only disjoint slices. |
| [Scout](treatment/.opencode/agents/scout.md) | Takes a rough lookup, searches nearby terms, files, tools, or documentation, and reports what it found, where, and what remains uncertain. Does not implement or execute validation. Workers may ask Scout to fill a gap. |
| [Worker](treatment/.opencode/agents/worker.md) | Owns a complex, self-contained implementation outcome, reviews its own work, and runs basic focused checks for that slice. Uses existing checks first and adds tests for consequential behavior or boundaries, not one test per function. Reports what was and wasn’t checked. |
| [Verifier](treatment/.opencode/agents/verifier.md) | Checks Worker output in the integrated candidate, looking for gaps the slice checks did not cover. Reproduction and read-only assignments produce evidence only. During final validation on repair work, it fixes and checks obvious in-scope issues and escalates serious or uncertain failures. Orchestrator reviews the change and evidence rather than rerunning the check. Neither replaces required independent verification. Verifier does not fix the environment or grade the benchmark. |

No Heavy role in the challenger. The [goal-alignment skill](treatment/.opencode/skills/goal-alignment/SKILL.md) reuses the destination's authorized goals and verification records when present; it does not invent new goals or need a long planning pass for a routine request. Keep the lead's shortcut map in its project-specific prompt: a short purpose and canonical entrypoint for each recurring tool or fact. OpenCode [agent Markdown](https://opencode.ai/docs/agents) provides the inline context; [references](https://opencode.ai/docs/references) can advertise aliases for external collections but do not grant access or inline the collections. Prefer checked-in local pointers over remote references in trials. Measure whether shortcuts actually reduce discovery calls, repeated retrieval, or elapsed time.

## Comparison design

The assembled challenger denies skill loading by default. The exceptions are declared in each role’s Markdown `permissions` header. All four roles may load `logic-instruction`; Orchestrator and Worker may also load `goal-alignment`. Verifier alone may load `playwright-cli` and use the standalone `browser_cli` tool. Orchestrator gets back observations and evidence rather than driving the browser itself. Workers still run established automated checks within their assignments. This is a tool permission and role boundary, not a sandbox for shell commands. The Design control keeps its original policy.

- **Control:** verify the frozen Design instructions, role assets, and configuration in `control/.opencode/` by content hash. The archive's setup named `baseline` is not this control. For scored trials, adapt only repository-specific pointers so Design gets correct homepage entrypoints. Preserve and report the exact portability diff; do not change Design's role boundaries or workflow. Run the same OpenCode build, lead model/effort, available tool implementations, app bytes, shared product guidance, task input, and budget in both arms. Use comparable helper model tiers. Keep benchmark operator guidance out of trial agent context. Never add the challenger to the frozen Design catalog.
- **Treatment:** Orchestrator plus its roles and goal-alignment skill. Role routing, prompts, and shortcut guidance are the intended difference. Use one fixed treatment across tasks; never insert task-specific hints, expected fixes, evaluator text, or paths selected because they reveal a task answer. Capture the effective lead and child contexts in a no-inference audit, including ambient instructions and skill/tool discovery. The two-arm result concerns the bundle, not causal credit for any feature. Use separately identified ablations after the primary comparison if needed.
- **Inputs:** stage the frozen website from the private fixture. Keep its manifest, overlays and supporting modules unchanged. The [retired studies](../../research/README.md) are excluded from scoring. Historically exposed tasks, if used at all, are development diagnostics, not confirmation data. The user supplies fresh confirmation tasks after both arms are frozen; prompts go to trial agents, and criteria go only to the independent evaluator. A controlled user correction can be a separate scenario if both arms receive an equivalent trigger. Keep ordinary product references and code equally available; audit shared instructions for researcher-added hints. Define any withholding as a common input variant before collecting scores.
- **Acceptance:** freeze paired tasks, independently maintained rubrics, runner, budget, and repeat/order plan before measured runs. No task rubric, judge input, historical trace, or arm identity in candidate materials. Keep evaluator inputs out of the model's reachable trial environment, not merely out of the working directory. Worktrees and agent permissions are not OS isolation. Score the actual integrated deliverable, blind to the arm where possible; use observable checks first and report pass/fail/blocked with evidence. Preflight the frozen app and require evaluator checks to distinguish accepted behavior from the targeted failure. Never treat a Verifier report as the independent result.
- **Quality and efficiency:** require nonzero acceptance, no observed task-level acceptance loss, and no known critical regression before considering promotion. Compare elapsed time through acceptance (including corrections and candidate checks) and all task-execution spend divided by accepts, including delegates and failed attempts. Count blocked/incomplete cases explicitly and report evaluator overhead separately. State missing or unsettled usage rather than substituting zero. Predeclare quantitative margins, aggregation, and how repeated pairs and noisy or missing results affect promotion; there is no approved numeric threshold yet. Aim to improve quality, time, and cost, and report trade-offs rather than allowing a fast failure to win.

**Known context overlap, for operators and evaluators only:** The homepage's existing product goal/proof records describe mobile reader behavior, known failures, and coverage gaps. Both arms get the same records as ordinary product context. Do not select confirmation tasks that repeat or can be answered from those documented failures and expected remedies, or from the archived prompts and rubrics. Check for overlap before locking the schedule; do not insert this audit or its specifics into either arm's prompts. Normal code or documentation lookup is still legitimate when the task is meant to measure discovery.

The current challenger treats a bare symptom as a request for diagnosis unless the user or established context calls for repair. Clear fixes proceed without another approval turn. After implementation, look for an adjacent failure the main fix could leave behind, reuse current evidence and stop speculative work when a required fact is unavailable. These are prompt-level hypotheses. Record a fresh assembly fingerprint; earlier results do not establish adherence or performance for this revision.

## Stage gates

1. **Offline:** verify copied app bytes and pinned control assets, then check assembled arms, task/evaluator isolation, and resolved agent and tool dispatch without inference. Establish that scripted lead and child requests reach one meter and that the intended boundaries are exercised. Historical checks do not substitute for present readiness.
2. **Environment:** use the verified OpenCode build and a fresh disposable location. The first pilot does not need a browser. Before browser tasks, prepare a locked browser seed and exercise the real tool and tests; use the archived protocol as a starting point for preflight, not as the new scoring contract. Separate known baseline failures from environment blockers and candidate regressions.
3. **Development batches:** decide after the scripted probes whether paid practice is justified. If authorized, start with the smallest tasks that can expose a meaningful failure before spending on larger ones. Use failures to improve the challenger, record all attempts, and never tune on confirmation results while still calling them held-out. Report exact input and treatment versions. A settled-dollar stop is not a hard billing cap.
4. **Confirmation:** lock both arms, run the predeclared paired schedule and independent acceptance, and publish the comparison locally. Any post-unblinding tuning requires a separately identified confirmation with fresh holdout evidence. Report losses or inconclusive results as such. Paid trials, paid judging, and external publication each require explicit authorization; this plan grants none.

## Stage inputs offline

From the project root on Windows, with the approved temporary directory already available:

```powershell
$destination = Join-Path (Join-Path $env:LOCALAPPDATA 'Temp\opencode') ('orchestrator-inputs-' + [guid]::NewGuid().ToString('N'))
python experiments/orchestrator/stage_inputs.py $destination
python experiments/orchestrator/test_stage_inputs.py -v
```

The stager will not overwrite a destination. It verifies the archive manifest before copying the homepage into `app/` and verifies `control.sha256` before copying Design's config and role definitions into `control-assets/`. These are separate inputs, not ready-to-run arms. The control pin does not include shared product guidance, skills, tooling, or ambient settings; those must be recorded and checked at integration. Do not refresh the pin in place to make a later comparison pass: identify a new control if Design changes. If a write fails after destination creation, staging and assembly report the incomplete output and leave it in place rather than risking deletion of unrelated data. Do not run or reuse that output; inspect it before any manual cleanup.

To assemble a single disposable arm, supply a new absolute destination under the approved temporary directory:

```powershell
python experiments/orchestrator/assemble_arm.py design (Join-Path $env:LOCALAPPDATA 'Temp\opencode\design-inputs')
python experiments/orchestrator/assemble_arm.py orchestrator (Join-Path $env:LOCALAPPDATA 'Temp\opencode\orchestrator-inputs')
python experiments/orchestrator/test_assemble_arm.py -v
```

The assembler emits one deterministic fingerprint for the selected arm. By default, Design receives the [approved exact-byte homepage pointer adaptation](design-portability.md). For provenance checks only, append `--raw-design` to the `design` command to retain untouched Design bytes; this prints `design-raw` and is not the scored control. The challenger explicitly enables depth 2 so a Worker can ask Scout; this is part of the treatment, not a change to Design. Assemble under a private disposable parent with no concurrent writers. Verify the actual checkout inventory against the expected arm before launching OpenCode; the assembly fingerprint alone does not establish that another process left the destination untouched. Assembly neither runs OpenCode nor isolates it from ambient settings, the other arm, or the host filesystem.

Orchestrator prompt edits do not require updating a hash fixture. Use the fresh assembly digest for the next run and keep prior digests in their run records. Do not copy an old challenger digest into a test or a launch command. `control.sha256` pins the separate, frozen Design control only.

## Runtime preflight

The scripted probe uses a local fake provider and dummy input. It requires the expected arm digest from a trusted assembly record, verifies the copied bytes before provider remapping, and reports the verified digest. Never take the expected digest from an untrusted trial checkout. The probe tests effective dispatch and common mock accounting, not real provider billing, browser behavior, or independent acceptance. Start with the generated synthetic fixture before using the assembled arms.

Pass an absolute path to the pinned Windows x64 OpenCode 2.5.1 executable. Do not assume that `opencode` on `PATH` still selects it. Use the same binary for both arms and verify its SHA-256: `d0861603553b7c5d247c7ade3b012cfada9214fd3d12b48dc43c64299e33b049`. This is a local identity, not an upstream signature verification.

For each arm, retain the fingerprint from assembly outside the app and pass it to the probe as `--expected-sha256`. For example:

```text
python experiments/orchestrator/probe_arms.py design ABS_APP --expected-sha256 TRUSTED_SHA --opencode ABS_BINARY --temp-root ABS_TEMP
python experiments/orchestrator/probe_arms.py orchestrator ABS_APP --expected-sha256 TRUSTED_SHA --opencode ABS_BINARY --temp-root ABS_TEMP --nested
python experiments/orchestrator/probe_arms.py orchestrator ABS_APP --expected-sha256 TRUSTED_SHA --opencode ABS_BINARY --temp-root ABS_TEMP --handoff
```

Use each arm's own app path and hash. `ABS_TEMP` must be an approved location without inherited OpenCode configuration. `--nested` checks Worker → Scout. In a separate invocation, `--handoff` scripts the lead to wait for Worker completion before sending a second assignment to Verifier. It checks distinct sibling sessions, models, context, advertised browser access and a shared mock ledger. Neither the choice to delegate nor the quality of the work is tested by scripted responses. Do not compare probe latency or tokens as trial results. Browser behavior and native accounting need separate evidence.

For offline checks, set the process's `TMPDIR`, `TEMP` and `TMP` to a clean approved disposable parent. Inherited instructions or config in a parent can invalidate the isolation check; do not bypass it. From the repository root:

```text
python -m unittest discover -s experiments/orchestrator -p "test_*.py" -v
node --test experiments/orchestrator/development/test-check-repair.mjs
```

These are supporting checks, not independent acceptance. To add the pinned-runtime smoke check:

```text
python experiments/orchestrator/test_probe_arms.py -v --smoke ABS_BINARY ABS_TEMP
```

## Planning a development pair

The [original non-browser task](pilot-task.txt) was a diagnosis-only pilot, Design first. Do not rerun it as confirmation. For the next revision use the [scope and integration exercise](development/README.md) and its two gated prompts instead. Keep the evaluator's acceptance criteria separate from both trial environments. If the first attempt has a metering or infrastructure block, stop before the second arm; do not treat an ordinary wrong answer or budget stop as an infrastructure block. Check admission, meter settlement, and the delivered artifact before deciding whether a second pair is worth running.

For future frozen Design vs. current Orchestrator pilots, both arms use a **$2.50 settled-usage stop per arm**, shared by the lead and all helpers, with the same 20-request and 180-second ceilings per arm. The thresholds sum to $5.00, not a hard billing cap: the crossing response and in-flight usage can take actual charges above it. The earlier comments pair used $0.50 per arm; the chapter-transition pair used $2.50. Do not pool those pairs. Stop the batch if accounting is missing or the run is otherwise invalid. Budget approval does not itself start a live run.

Plan one pair without starting OpenCode or touching the account:

```text
python experiments/orchestrator/pilot.py --design DESIGN_APP --design-sha256 DESIGN_SHA --orchestrator ORCHESTRATOR_APP --orchestrator-sha256 ORCHESTRATOR_SHA --task ABS_TASK_FILE --opencode ABS_BINARY --output NEW_OUTPUT
```

Use the approved clean runtime base for the fresh output. Add `--live` only for an explicitly authorized attempt. The first live pair also calibrates the native meter: the startup watchdog cannot prove a request never bypassed hooks, so inspect the request evidence before treating observed spend as complete. Record metering and execution status separately from independent acceptance; no paid judge is part of this pilot.

`result.json` includes `role_handoffs` for observable subagent calls. Read `requested_agent`, `tool_status` and `child_evidence` together: a metered dispatch is not evidence of a completed task, settled cost, or independent verification. The CLI can omit deeper calls; retain unattributed sessions in cost even when the role is unknown. Old results without this field do not prove no delegation.

## Reading the result

Compare matched attempts by task, not just aggregate averages. Keep three observations separate: what the agent delivered, why the evaluator accepted or rejected it, and why the execution stopped. A capped attempt with a valid deliverable can still pass; a quick but wrong answer cannot be counted as quick delivery. Record the end-to-end clock through independent acceptance, distinguishing preparation, agent execution (including delegates and any internal verification), correction, and external grading. Report time to terminal disposition and time to acceptance separately so failures are visible even when success-only timing is reported.

For every comparison, show **task result, elapsed time, metered usage, model requests, and Agent Maintainer quality (1–5)** for each attempt. After the runs, ask a fresh Agent Maintainer to judge the delivered answers or integrated changes against the same task and criteria, without arm labels, run order, or performance numbers wherever possible. Use **5** for complete, well-supported work, **4** for a correct result with a meaningful minor issue, **3** for useful but materially incomplete work, **2** for largely incorrect or misleading work, and **1** for failure to solve the core task. Record one evidence-backed reason per score; allow ties, and mark insufficient evidence as unscored with the reason. Keep the score advisory: it does not replace independent acceptance or turn a blocked run into a pass. Keep the grading inputs and outputs outside both trial contexts, and report evaluation overhead separately from agent execution.

For each arm, divide all known task-execution spend by the number accepted only when accounting is complete and there is at least one accept. With contradictory or missing usage, report known spend and missing coverage instead of a definitive cost per accept. With zero accepts, show spend and mark cost per accept undefined. Keep these records with the experiment artifacts rather than in agent prompts or the goal tree. Report tool discovery work, role handoffs, and verifier findings as explanations for measured results, not as proxies for acceptance or proof that a particular role caused the outcome.

### Offline paired report

```text
python experiments/orchestrator/report_pair.py --decisions DECISIONS.json PAIR_DIR [PAIR_DIR ...]
```

Keep the [minimal external decision record](report_pair.py) outside all trial outputs. Before running, freeze the plan's cohort fields, ordered tasks, arm orders and rubric hashes. For a gated exercise, declare the condition for opening each next pair in advance. After independent grading, join each decision to the hash of its exact `result.json`, without editing the original. Use `null` for unknown phase lengths, not zero. Only include brief, safe-to-display reasons. Pass the directories in schedule order. Do not pool different limits or treatment versions.

The pilot clock starts before candidate preparation and ends when the CLI returns or stops. Separately time evidence preparation (including artifact capture and hashing) and independent acceptance in `evaluation_seconds`. Count additional correction time in `correction_seconds` only if it is outside those clocks. Never hide extra inference in a timing field: off-ledger model work invalidates the comparison.

The reporter reads existing evidence without launching OpenCode or running candidate code. For a pass, it rechecks the captured answer against `answer.sha256` and the candidate's regular file paths and contents against `candidate_sha256`. Keep the originals unchanged and allow no concurrent writers. Permissions and empty directories are outside the fingerprint. Check `eligible` and `matched`, not just `task_result`: the original decision remains visible even when missing, changed or unbound legacy artifacts prevent a pass from counting. Do not backfill old results.

Incomplete pairs and unsuccessful attempts retain known spend. A missing cost per accept is not a free result. The operator must still ensure that no attempts were omitted, the evaluator saw the right final artifact, and the meter covered actual usage. A successful report command is not a win.
