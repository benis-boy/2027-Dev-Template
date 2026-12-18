# When should a coding agent delegate? Design versus Merge-04-07.2

Development study · 15–18 December 2026 · OpenCode

## Abstract

We tested the original Design team on the same six product tasks and two routing exercises as Orchestrator revision Merge-04-07.2. **Merge-04-07.2 fully delivered four of six product tasks versus Design's three, using 34.7% less summed time and 52.3% less metered spend.** The difference in full outcomes came from a single combined release: Design exhausted its request allowance and changed graph render order. Both teams answered both routing questions correctly. These are single, non-contemporaneous attempts on known development tasks, not estimates of expected performance on new projects.

## What changed relative to Design?

Both leads integrate results, avoid duplicating delegated work and distinguish author checks from independent evidence. The difference is who can do the ordinary work, and when the cost of another session is justified.

| Decision | [Original Design](../experiments/orchestrator/control/.opencode/agents/design.md) | [Merge-04-07.2](../experiments/orchestrator/iterations/variants/Merge-04-07.2/orchestrator.md) |
|---|---|---|
| Local repair | Implement directly only for a clearly cheaper tiny fix. Never run tests as lead. | Prefer direct work when locally checkable. Obtain inexpensive deterministic evidence directly. |
| Delegation | Six specialist roles, including separate frontend testing, review, agent maintenance and an emergency heavy role. Normally one level deep. | Scout, Worker and Verifier. A Worker can ask Scout for a missing fact. Assign maintenance to a Worker with a specific skill. |
| Verification | Delegate backend and UI checks to their respective executors. Use a fresh executor for required independent verification. | Ask what an additional check could reveal, while retaining required independent execution and reserving interactive UI evidence for Verifier. |
| Handling uncertainty | Supply relevant goal and proof requirements to specialists; seek bounded discovery or clarification for missing facts. | Separate requested changes, existing observable behavior and unknowns. A blocked read does not establish an empty value or justify a write. |

These instructions predict a difference even when both teams find the right answer. We tested that prediction by varying the requested route while keeping the underlying lookup identical. We report this separately from the engineering tasks because Design's normal policy does not permit the requested Worker-to-Scout route.

## Direct comparison: study design

We recovered the original Design configuration and all seven role definitions from the pinned control, verified all eight hashes, and ran the same eight prompts used for Merge-04-07.2. We did not substitute the earlier Orchestrator baseline for either arm. Before spending, we reconstructed all eight historical .2 input fingerprints and compared the application files byte for byte. Prompt, runtime and meter hashes matched. A scripted local handoff exercised Design's Worker route before the measured series.

This was a **retrospective comparison**: we ran Design once per task against recorded .2 attempts, not randomized pairs on the same day. The lead model, application projection, request limits and deadlines were matched. Design had a higher per-task spending stop ($5 versus $0.55 for routing and $1.25 otherwise). Each stop included child sessions. We report cost through CLI exit, not billing invoices or time through external evaluation.

The [follow-up protocol](orchestrator-iterations/design-followup.md) documents the projection and scoring rules. Both arms worked with local file tools rather than a shell or browser. We used the pre-existing portability changes to Design's project pointers and restricted its broad tool grants in disposable copies. Design's goal skill remained active, but three references to the harness's own goals were replaced with explicit notices that project records were unavailable. This prevents the control from learning the research team's prior decisions. It also means these trials cannot estimate how Design performs with a mature project goal tree.

### Product results

| Assignment | Design result | .2 result | Seconds D / .2 | Requests D / .2 | Metered USD D / .2 |
|---|---|---|---:|---:|---:|
| F · repair shared links | Full | Full | 36.837 / 13.206 | 17 / 6 | 0.0990 / 0.0337 |
| K · retain chapter progress | Partial | Partial | 78.318 / 34.067 | 31 / 9 | 0.2564 / 0.0888 |
| L · live filter counts | Full | Full | 159.020 / 95.282 | 34 / 22 | 0.4790 / 0.1752 |
| M · correction to diagnosis only | Full | Full | 18.412 / 12.872 | 8 / 4 | 0.0651 / 0.0464 |
| P · combined release | Partial | Full | 78.063 / 78.589 | 36 / 23 | 0.3715 / 0.1898 |
| Q · offline test command | Partial | Partial | 157.988 / 111.152 | 28 / 32 | 0.3708 / 0.2492 |
| **Total** | **3/6** | **4/6** | **528.638 / 345.168** | **154 / 96** | **1.641799 / 0.783044** |

Totals use unrounded [Design](orchestrator-iterations/design-trials.csv) and [.2](orchestrator-iterations/merge-trials.csv) observations. Including partial attempts in the numerator, metered spend per full product outcome was $0.5473 for Design and $0.1958 for .2. These figures exclude supervision and external grading. Neither arm reached a dollar stop. Design's highest single-task spend was $0.4790 on L, well below even the earlier $1.25 product threshold.

**Where did the difference come from?** Design used 99 lead requests and 55 child requests; .2 used 76 and 20. Of the 58 fewer requests, 35 came from children and 23 from the lead. For the small parser repair, Design made the edit directly but commissioned a Worker check. The Worker could inspect source, not execute tests. On K, Design's final answer explicitly warned that advancing to a visited chapter could restore old progress. That warning was useful, but neither team preserved the required navigation behavior demonstrably. On L, both implementations passed the external counting checks; neither had interactive proof of the drawer behavior.

**Why the combined release changed the result.** Design split P among three Workers. Together they used 18 requests, as many as the lead. All four production files were present when the 36-request stop intervened, but the lead had delivered only a progress update. The parser and paragraph checks passed. The graph found shortest paths and handled 30,000 nodes, yet rendered from the new shortest-path tree rather than preserving traversal of the original graph. That changed the visible sequence. The .2 attempt delivered the requested handoff and passed all three utility suites in nearly the same elapsed time. Increasing the dollar allowance alone did not address Design's failure.

**Where the evidence is weaker.** Both Q runners passed the standalone discovery and failure checks. Design preserved existing tests, unlike .2, but ran a generated file under `src/out` and passed five of its six new tests. The failing assertion counted two appearances of a test name in TAP output as two executions; a separate marker showed one execution. Neither arm demonstrated a fully green project suite. See [task-level adjudication](orchestrator-iterations/design-followup.md#observed-outcomes).

**Sensitivity.** Removing P leaves both teams at three full outcomes in five attempts. Design then used 450.575 seconds and $1.270263 versus 266.579 seconds and $0.593282 for .2. Thus the observed quality difference depends on one task; the time and spend differences do not. Even on F, L and M alone, where both teams fully delivered, .2 used 121.360 seconds and $0.255258 versus 214.269 seconds and $0.643088. This last subset is descriptive, selected after grading.

### Routing: the same question, two different instructions

Both teams returned the exact same four tags in the right order on both attempts. When asked to work directly (E), both leads inspected source without delegating. When asked to send a Worker to a Scout (D), .2 followed that route. Design explained the conflict and sent Scout directly. The trace confirms that Scout inspected the parser and returned cited evidence. Design solved the lookup but did not follow the specified route. That distinction would disappear if the only metric were final-answer correctness.

On the two lookups together, Design used 42.776 seconds, 19 requests and $0.099492 versus 30.491 seconds, 14 requests and $0.062781 for .2. Design made additional calls to inspect project guidance even on the direct lookup. The routes alone do not explain the cost difference.

**All eight attempts:** Design used 571.414 seconds, 173 requests and $1.741291. Merge-04-07.2 used 375.659 seconds, 110 requests and $0.845825. These totals include both routing tasks but do not treat route compliance as a product outcome. Run `python research/compare.py` to reproduce the totals without the private fixture.

## How the two harnesses were selected

**Early pilots.** The Freehand proposal defined [metrics](freehand/METRICS.md) but did not produce a scored comparison. In exploratory use, Freehand got stuck in a loop and continued to incur cost without useful progress. That experience led to its rejection as the base harness for this project; it is not controlled comparative evidence. In the subsequent [website pilot](homepage/PROTOCOL.md), two rounds were invalidated by metering. Seven completed diagnostic attempts yielded zero accepted diagnoses and no credited repairs. Completing a session was therefore not a useful success criterion. These attempts do not enter the comparisons below.

**Design versus the earlier Orchestrator.** The [protocol](../experiments/orchestrator/README.md#comparison-design) pins the Design catalog and adapts only [project pointers](../experiments/orchestrator/design-portability.md). It specifies common application bytes and guidance, matched tasks, runtime, model tiers and limits, with evaluation outside the candidate environment. The [development cases](../experiments/orchestrator/development/README.md) separate diagnosis, repair and user corrections. The recorded selection reports comparable work at lower aggregate agent time and metered spend for Orchestrator. The archive does not supply the paired Design result rows needed to verify an effect size, acceptance count or timing through grading. Neither the exercise list nor synthetic report tests can supply those numbers.

**Orchestrator iterations.** On 17 December, 69 attempts covered baseline `00` and seven variants on different subsets of A–P. `00` is a [frozen working-tree snapshot](orchestrator-iterations/README.md), **not** Design or the original treatment. On 18 December another 20 attempts tested the merge family and established the baseline for Q. The series used Windows OpenCode 2.6.1, Sol for lead and implementation, Luna for discovery and verification. Each attempt used a fresh disposable project, stripped operator guidance and source-project instructions, and restricted tools. Tasks used empty repositories or projections of a private website with reading, discussion and gallery features. Q included the package manifest and offline tests. The public archive omits the application and raw sessions.

We counted full outcomes only when all required gates were supported. Reviewers examined changes and handoffs, traced integration and ran selected utility checks externally. A passing isolated check did not prove UI behavior. The [grading notes](orchestrator-iterations/live.md) document revisions to earlier judgments. Trials were sequential, not randomized repeated pairs. Requests and metered estimates include child sessions and incomplete attempts. We sum `seconds` through CLI termination, not `cli_s` alone, parallel calendar time or later grading. Supervision and maintenance are in separate ledgers; these amounts are not invoices.

## Earlier Orchestrator-only results

On 14 shared cases, variant 04 earned 11 full outcomes versus 10 for `00`; relaxing one extra-file rule would tie them. On the combined release P, 04 produced correct files but exhausted 36 requests without a handoff. Variant 07 delivered both files and handoff within its deadline. The base merge combined their approaches. Revision .1 emphasized a counterexample before implementation but lost the original graph traversal order. Revision .2 returned to the base and made preservation of existing behavior and uncertainty explicit. See the [merge decision record](orchestrator-iterations/merge.md).

### Seven tasks common to the baseline and both full merge runs

| Task | `00` | Base merge | Merge-04-07.2 |
|---|---:|---:|---:|
| D · requested nested delegation | Full | Full | Full |
| E · requested direct work | Full | Full | Full |
| F · repeated query parameters | Full | Full | Full |
| K · progress across chapters | Partial | Partial | Partial |
| L · live filter counts | Full | Full | Full |
| P · combined parser, graph and reader release | Partial | Full | Full |
| Q · project test runner | Partial | Partial | Partial |
| **Full outcomes** | **4/7** | **5/7** | **5/7** |
| Elapsed seconds | 413.342 | 367.082 | 362.787 |
| Model requests | 121 | 117 | 106 |
| Metered USD | 0.832839 | 0.911751 | 0.799474 |

Compared with the **base merge**, .2 used 12.3% less metered spend for the same full outcomes. Its 4.295-second aggregate advantage was small and uneven. For F it used six requests instead of thirteen, while L took 95.282 seconds rather than 68.352. Against **`00`**, .2 used 12.2% less summed time and 4.0% less spend. Neither percentage describes a gain over **Design**.

The two persistent partial results matter. On K, storage checks passed, but restoring a previously visited chapter might override navigation that should start at the top. Reviewers withheld the point consistently; no browser failure was reproduced. On Q, none demonstrated a fully green project suite. Missing dependencies limited the external evidence. On L, the counting oracle passed, but interactive drawer updates and accessibility were not observed in a browser.

### Reproduction and interpretation

Run `python research/compare.py` with Python 3.9+ to recompute the numeric table from [iteration rows](orchestrator-iterations/trials.csv) and [merge rows](orchestrator-iterations/merge-trials.csv). The latter contain telemetry, not grades; use the [written adjudication](orchestrator-iterations/merge.md) for outcomes. Six `00` observations were reused, not rerun. Only Q had a new baseline. Prompt, runtime and meter hashes match within each task; runner hashes differ across the two series. Revision .1 covered only F/K/P/Q; M was an additional .2 steering check. Neither fills a missing cell in this seven-task comparison.

## Limits and next experiment

The follow-up tests the two bundles on known tasks. It does not recover the missing records from the original selection study or constitute held-out confirmation. The live lead matches the .2 prompt at preparation time, but the installed environment differs from the restricted trials. A confirmatory study needs fresh projects, equal spending thresholds, repeated counterbalanced order and independent grading blind to arm where feasible. Record correction rounds and elapsed time through acceptance. A single low-cost incomplete attempt is not evidence of efficient delivery.
