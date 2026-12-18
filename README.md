# 2027 Dev Template

A reusable [OpenCode](https://opencode.ai/) setup for shipping changes without handing every task to another agent. To adopt it, ask an agent to follow the [installation guide](install.md) for your destination project and a trusted source revision. The live catalog is in [`.opencode/`](.opencode/); the [experiment archive](experiments/orchestrator/README.md) is not the installer.

## How Orchestrator works

- **One lead owns delivery.** Orchestrator handles locally checkable work directly, integrates the result, and preserves observable behavior the user didn't ask to change. A symptom alone calls for diagnosis, not edits.
- **Delegate when another agent can add something.** Scout finds missing facts without editing. Worker owns a bounded implementation and its focused checks. Verifier checks the integrated result where independent evidence or a distinct check matters, and is the only role that handles interactive UI evidence.
- **Check what users will actually observe.** A passing isolated check doesn't prove the integrated change works. Keep author checks separate from independent evidence, report what remains unverified, and stop repeating work when another attempt won't add evidence.

## What the research found

- **Selective delegation was cheaper in our development study.** Merge-04-07.2 fully delivered 4 of 6 product tasks versus Design's 3, with **34.7% less summed elapsed time** and **52.3% less metered spend**. The quality difference came from one task: Design exhausted its request allowance and changed visible graph order. These were single, retrospective attempts on known tasks, not held-out results or time through acceptance.
- **Several smaller changes added up.** Against the preceding base merge, .2 had the same 5 of 7 full outcomes with **12.3% less metered spend**. Both still fell short on reader progress and the offline test runner. The trials compare whole configurations; they don't isolate the effect of any single rule.
- **Why not Freehand?** In our exploratory use it got stuck in a loop and kept spending without useful progress. That was enough to reject it as the base harness: in my judgment it isn't ready for this workflow. This was an operational observation, not a scored comparison.

See the [paper](research/PAPER.md) and [research index](research/README.md) for methods, results, and limits. Run `python research/compare.py` to recompute the published totals without the private fixture.

Author: **B. Warnecke** · [MIT template notice](research/template-license.txt) · [Third-party notices](THIRD_PARTY_NOTICES.md)
