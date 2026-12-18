# Local Orchestrator self-comparison

Historical environment only: these scripts depend on the private website fixture and support modules omitted from the public release. The archive captures the catalog **at baseline freeze**, not the current checkout. A comparison to today's live files should show drift; do not refresh the archive.

This is a separate series, not a modification of the historical Design comparison. [Research](../../../research/orchestrator-iterations/live.md) and [rubrics](../../../research/orchestrator-iterations/rubric.md) are operator-only. Do not run a trial in the repository. Never copy this directory into a trial. The lead performing research is not loaded from `variants/`.

`O-Current.zip` is the exact live catalog snapshot including root guidance. Variant directories hold **complete replacement files relative to that baseline**, not cumulative patches. The paid execution surface is narrower: all arms omit host operator instructions, remove project-specific tails, and start with deny-by-default local tool permissions and unchanged per-role grants. Empty Git projects have no existing ignore rules, remotes, deployment scripts or production integration. Never use real credentials as fixture values. The native runner uses the existing account connection mechanism, separate from the project. Access policies are not an OS sandbox.

From this directory, Windows, in the documented local environment:

```powershell
python -B catalog.py                     # compare working files to archive
python -B test_series.py -v              # no inference; synthetic metering and overlay checks
python -B trial.py 00 E                  # dry fingerprint only
python -B report.py                      # local private traces -> CSV on stdout
python -B score.py                       # join reviewed grades, refresh public trial metrics
```

`smoke.py ABS_NATIVE_EXE ABS_CLEAN_TEMP` uses the local fake provider on the archived catalog. `smoke.run(trial.CLI,trial.TEMP,trial.inputs('03','C'))` exercises a projected arm. The probe forces dispatch, and overlaps two fake responses with a barrier. Actual overlap in report.py instead measures the union of intervals with two or more distinct Workers' model requests in progress; no credit for launches or idle sessions. `test_series.py` exercises a triple overlap, serial work, missing settlement and missing child linkage.

`trial.py` reuses historical private environment construction, native plugin and input validation. A paid attempt requires `--live`. `batch.py --maintenance ID ...` reconciles the current supervisor, explicitly named research/assessment sessions and every local plan. For authorized use only, `--live ARM-TASK ...` on the batch command launches sequentially after each balance check. Include all research sessions, including prior supervisors on resumption. **No hard cap**: this is operator accounting for this particular series, not service-side enforcement. Do not run concurrent batches, overwrite attempts or launch into a different results root to circumvent the ledger. Always reconcile old totals across hosts first. Costs are token-meter estimates, not provider invoices. Session exports can include sensitive material: only summary numbers leave `cost.py`. Do not publish the private results folder.

`check.mjs TASK [CANDIDATE_ROOT] [--scale]` runs inspected candidate utility code under Node 22.14 with types stripped. Omitting the candidate is a negative control. G/J erase the type-only dataModel import and K substitutes the original SourceTypes array; this is not an app build, type check or browser test. Inspect the actual diff before executing it, use a disposable environment, and pass `--scale` only after checking complexity. K and H require separate integration review. Scores use all relevant completed lead messages, not just the last background completion acknowledgment. The local private plans include original runner hashes; the current script incorporates later changes, so do not claim byte-identical replay of earlier runner versions.
