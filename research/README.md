# Orchestrator research

Start with [the paper](PAPER.md) for the Design comparison, the Merge-04-07.2 results and the limits of the evidence. For installation use [install.md](../install.md), not a benchmark arm. The [inherited template notice](template-license.txt) applies to the upstream materials.

## Evidence by study

- **Application goals:** [What should survive a refactor?](goals.md) A design paper on durable claims, real-application evidence, skill access, agent responsibilities and theoretical cost trade-offs. Not a benchmark result.
- **Direct Design vs. Merge-04-07.2 follow-up:** [protocol and grading](orchestrator-iterations/design-followup.md), [Design telemetry](orchestrator-iterations/design-trials.csv) and [recorded merge telemetry](orchestrator-iterations/merge-trials.csv). Eight new Design attempts, no .2 reruns.
- **Design and the original challenger:** [landscape review](harness-research.md), [design rationale](design-rationale.md), [comparison protocol](../experiments/orchestrator/README.md) and [development exercises](../experiments/orchestrator/development/README.md). The exercises are not a results ledger.
- **17 December 2026:** [baseline and metering preflight](orchestrator-iterations/README.md), [supervised iterations](orchestrator-iterations/live.md), [behavior](orchestrator-iterations/rubric.md) and [engineering](orchestrator-iterations/engineering.md) criteria, [trials](orchestrator-iterations/trials.csv), [grades](orchestrator-iterations/grades.csv) and [accounting](orchestrator-iterations/ledger.csv).
- **18 December 2026:** [merge hypotheses and adjudication](orchestrator-iterations/merge.md), [trials](orchestrator-iterations/merge-trials.csv) and [accounting](orchestrator-iterations/merge-cost.csv). Historical decisions refer to the catalog at trial time. Recompute the comparison with `python research/compare.py` from the project root.
- **Retired exploratory work:** Freehand [metrics](freehand/METRICS.md) and [review rubric](freehand/process-rubric.md); [website pilot protocol](homepage/PROTOCOL.md). These describe methods, not additional scores for the current lead.

The public archive uses a generic website description. The application, its project guidance, private support files, raw sessions and full candidate outputs are not included. Keep these research notes, grades and operator data outside trial environments.
