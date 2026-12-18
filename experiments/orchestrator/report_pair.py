"""Report an explicitly supplied, frozen pilot schedule as JSON (no inference).

  python experiments/orchestrator/report_pair.py --decisions DECISIONS.json PAIR_DIR [PAIR_DIR ...]

DECISIONS.json is an external, trusted record, never trial input:
  {"cohort": {"arms": ..., "app_sha256": ..., "runtime": ..., "model": ...,
              "meter": ..., "limits": ...},
   "pairs": [{"task_sha256": SHA, "order": ["design", "orchestrator"],
              "rubric_sha256": SHA, "decisions": {"design": {
                "result_sha256": SHA, "acceptance": "pass", "reason": "<brief evidence>",
                "correction_seconds": 0, "evaluation_seconds": 2.5,
                "quality": {"score": 4, "reason": "<separate advisory rationale>"}
              }}}]}

Freeze the cohort values (same shape as plan.json), task/order schedule and
rubric hashes before running. Supply every scheduled pair in list order; repeated
tasks must use the same rubric and distinct attempts. Bind decisions to the SHA-256
of each started arm's exact result.json bytes. Acceptance is pass/fail/blocked/
invalid; omit an arm decision if ungraded or not started. Optional quality is
separately assessed, 1–5 or null (unscored). Reasons are operator-vetted, brief,
and safe to display: no prompts, answers, secrets, logs or private rubric text.
Passes require the captured answer and candidate file tree to match the result's
digests. Evaluate and report a quiescent output; legacy/unverifiable artifacts
still contribute observed spend but cannot support passes.
Record nonoverlapping wall-clock correction and independent acceptance intervals
outside the pilot clock; use null when unknown, 0 only for a measured/no-op phase.
The correction interval must not hide additional model calls. Mark excluded,
off-ledger or otherwise invalid evidence invalid, never pass/fail. The reporter
does not authenticate the freeze, evaluator, deliverable or native meter coverage.

Matched denominators exclude whole pairs without two valid dispositions. Spend
and observed time still include excluded attempts. Accounting fields describe only
the supplied ledgers. No batch cost per accept is reported with incomplete matching,
incomplete accounting or zero accepts. Exit 0 means a report was produced, not an
acceptance, ranking, promotion decision or proof of evaluator independence.
"""

import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from stage_inputs import plain, plain_directory_chain, safe_component

ARMS = ('design', 'orchestrator')
COHORT = ('arms', 'app_sha256', 'runtime', 'model', 'meter', 'limits')
CAPS = {'call_limit', 'dollar_limit', 'time_limit'}
STOPS = CAPS | {'interrupted'}
REJECTIONS = CAPS | {'unsupported_request', 'unsettled_request', 'unobserved_request',
                     'unsupported_transport', 'unexpected_output_usage'}
STOP_REASONS = STOPS | REJECTIONS | {'meter_not_ready', 'incomplete_meter_evidence',
                                     'cli_not_clean', 'evidence_io_error'}
ANSWER_STATES = {'captured', 'missing', 'truncated', 'withheld', 'artifact_io_error'}
TOKENS = ('input_tokens', 'cached_input_tokens', 'cache_write_tokens', 'output_tokens')
NANO = 1_000_000_000
# Allow 2 ms for rounded pilot elapsed time and the meter's millisecond clock anchor.
TIME_LIMIT_TOLERANCE_SECONDS = .002
ANSWER_FILE, MAX_ANSWER_BYTES = 'answer.txt', 16 * 1024
MAX_CANDIDATE_ENTRIES, MAX_CANDIDATE_BYTES = 10_000, 256 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, keys, label):
    require(isinstance(obj, dict) and obj.keys() == set(keys), f'invalid {label} fields')


def digest(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def fingerprint(records):
    return hashlib.sha256(''.join(f'{value}  {path}\n' for path, value in sorted(records.items())).encode()).hexdigest()


def bounded_file_digest(path, limit):
    initial = plain(path, stat.S_ISREG, 'artifact')
    require(initial.st_nlink == 1 and initial.st_size <= limit, 'linked or oversized artifact')

    def unchanged(before, after):
        return stat.S_ISREG(after.st_mode) and after.st_nlink == 1 and os.path.samestat(before, after) and (
            before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)

    def open_readonly(name, flags):
        return os.open(name, flags | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))

    sha = hashlib.sha256()
    with open(path, 'rb', opener=open_readonly) as stream:
        opened = os.fstat(stream.fileno())
        # Windows lstat and fstat can report different ctime values for one file.
        require(unchanged(initial, opened), 'artifact changed before reading')
        remaining = initial.st_size
        while remaining:
            chunk = stream.read(min(remaining, 1024 * 1024))
            require(chunk, 'artifact shrank while reading')
            sha.update(chunk)
            remaining -= len(chunk)
        extra = stream.read(1)
        ended = os.fstat(stream.fileno())
        require(not extra and unchanged(opened, ended) and opened.st_ctime_ns == ended.st_ctime_ns,
                'artifact changed while reading')
    final = plain(path, stat.S_ISREG, 'artifact')
    require(unchanged(initial, final) and initial.st_ctime_ns == final.st_ctime_ns, 'artifact changed after reading')
    return sha.hexdigest(), initial.st_size


def candidate_fingerprint(root):
    """Hash relative file names and bytes, not directory metadata or permissions."""
    plain_directory_chain(root, 'candidate directory')
    entries, remaining, paths, records, pending = 0, MAX_CANDIDATE_BYTES, set(), {}, [root]
    while pending:
        folder = pending.pop()
        plain(folder, stat.S_ISDIR, 'candidate directory')
        with os.scandir(folder) as scan:
            for entry in scan:
                entries += 1
                require(entries <= MAX_CANDIDATE_ENTRIES and safe_component(entry.name), 'invalid candidate inventory')
                path = folder / entry.name
                relative = path.relative_to(root).as_posix()
                key = relative.casefold()
                require(key not in paths, 'case-colliding candidate entries')
                paths.add(key)
                info = plain(path, lambda mode: stat.S_ISDIR(mode) or stat.S_ISREG(mode), 'candidate entry')
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                else:
                    records[relative], size = bounded_file_digest(path, remaining)
                    remaining -= size
    return fingerprint(records)


def answer_integrity(folder, answer):
    if (answer['status'] != 'captured' or answer.get('file') != ANSWER_FILE or not digest(answer.get('sha256'))
            or type(answer.get('bytes')) is not int or not 0 < answer['bytes'] <= MAX_ANSWER_BYTES):
        return 'unbound'
    try:
        plain_directory_chain(folder, 'answer parent')
        actual = bounded_file_digest(folder / ANSWER_FILE, MAX_ANSWER_BYTES)
    except (OSError, ValueError):
        return 'unverifiable'
    return 'verified' if actual == (answer['sha256'], answer['bytes']) else 'mismatch'


def candidate_integrity(folder, expected):
    if not digest(expected):
        return 'unbound'
    try:
        actual = candidate_fingerprint(folder / 'candidate')
    except (OSError, ValueError):
        return 'unverifiable'
    return 'verified' if actual == expected else 'mismatch'


def session(value):
    return isinstance(value, str) and re.fullmatch(r'ses_[a-zA-Z0-9]+', value) is not None


def number(value, maximum=2**53 - 1):
    return type(value) in (int, float) and 0 <= value <= maximum


def count(value):
    return type(value) is int and value >= 0


def text(value):
    return isinstance(value, str) and 0 < len(value) <= 400 and value.strip() and value.isprintable()


def read_json(path):
    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items), 'duplicate JSON key')
        return obj

    payload = path.read_bytes()
    try:
        obj = json.loads(payload, object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError('unreadable JSON evidence') from None
    return obj, hashlib.sha256(payload).hexdigest()


def artifact(folder, relative):
    path = folder / relative
    require(path.resolve() == path and path.is_file(), 'missing or redirected pilot artifact')
    return read_json(path)


def validate_cohort(cohort):
    fields(cohort, COHORT, 'cohort')
    fields(cohort['arms'], ARMS, 'arm digests')
    require(all(map(digest, cohort['arms'].values())) and len(set(cohort['arms'].values())) == 2
            and digest(cohort['app_sha256']), 'invalid frozen assembly identity')
    runtime, meter, limits = (cohort[k] for k in ('runtime', 'meter', 'limits'))
    fields(runtime, ('version', 'architecture', 'sha256'), 'runtime')
    fields(meter, ('backend', 'plugin_sha256', 'dollar_policy', 'hard_billing_cap'), 'meter identity')
    fields(limits, ('usd', 'calls', 'seconds'), 'limits')
    require(digest(runtime['sha256']) and text(runtime['version']) and text(runtime['architecture']),
            'invalid runtime identity')
    require(meter['backend'] == 'native_copilot' and digest(meter['plugin_sha256'])
            and meter['dollar_policy'] == 'stop_at_settled_usage' and meter['hard_billing_cap'] is False,
            'invalid pilot meter identity')
    require(isinstance(cohort['model'], str) and re.fullmatch(r'github-copilot/[a-zA-Z0-9._-]+', cohort['model']),
            'invalid pilot model identity')
    require(number(limits['usd']) and limits['usd'] > 0 and type(limits['calls']) is int and limits['calls'] > 0
            and number(limits['seconds']) and limits['seconds'] > 0, 'invalid pilot limits')


def accounting(result, cohort, sessions, root):
    meter = result['meter']
    complete, unknown = result['metering_complete'], result['unknown_terminal_calls']
    require(type(complete) is bool and (unknown is None or count(unknown)), 'invalid coverage flags')
    if meter is None:
        return ('contradictory' if complete or unknown is not None else 'incomplete', None, None, None)
    rows = meter['requests']
    rejections = meter['admission_rejections']
    require(isinstance(rows, list) and isinstance(rejections, dict) and rejections.keys() <= REJECTIONS
            and all(count(n) and n > 0 for n in rejections.values())
            and type(meter['ready']) is bool and type(meter['intact']) is bool, 'invalid meter ledger')
    observed, settled, nanos = set(), 0, 0
    lead_model = cohort['model'].split('/')[1]
    lead_matches = True
    for index, row in enumerate(rows, 1):
        require(type(row['id']) is int and row['id'] == index and session(row['session_id'])
                and row['provider'] == 'github-copilot' and text(row['model']), 'invalid meter request identity')
        observed.add(row['session_id'])
        if row['session_id'] == root and row['model'] != lead_model:
            lead_matches = False
        if row['status'] == 'settled':
            require(all(count(row[key]) for key in TOKENS) and number(row['usage_usd'], (2**53 - 1) / NANO),
                    'invalid meter settlement')
            settled += 1
            nanos += round(row['usage_usd'] * NANO)
        else:
            require(row['status'] == 'unsettled' and not (set(TOKENS) | {'usage_usd'}) & row.keys(),
                    'invalid unsettled request')
    unsettled = len(rows) - settled
    known = meter['known_usage_usd']
    summaries = all(count(meter[key]) and meter[key] == n for key, n in
                    (('calls', len(rows)), ('settled_terminal_calls', settled), ('observed_unsettled_calls', unsettled)))
    summaries &= (number(known) and known == nanos / NANO) if settled else known is None
    possible_coverage = (meter['ready'] and meter['intact'] and root in observed and sessions <= observed
                         and result['malformed_cli_lines'] == 0 and lead_matches
                         and len(rows) <= cohort['limits']['calls'] and rejections.keys() <= CAPS)
    caps_valid = (('call_limit' not in rejections or len(rows) == cohort['limits']['calls'])
                  and ('dollar_limit' not in rejections or nanos >= round(cohort['limits']['usd'] * NANO)))
    consistent = (summaries and caps_valid and observed <= sessions and (root is None or root in sessions)
                  and (unknown is None or (possible_coverage and unknown == unsettled))
                  and complete == (unknown == 0))
    state = 'contradictory' if not consistent else 'complete' if complete else 'incomplete'
    return state, len(rows), nanos if settled else None, unsettled


def timing(result, decision, accepted):
    elapsed, phase = result['elapsed_seconds'], result['phase_seconds']
    prep, cli = phase['preparation'], phase['cli']
    require(number(elapsed) and number(prep) and (cli is None or number(cli))
            and abs(prep + (0 if cli is None else cli) - elapsed) <= .00101, 'inconsistent pilot timing')
    require(cli is not None or (result['cli_exit_code'] is None and not result['metering_complete']),
            'pilot CLI phase missing for observed execution')
    correction, evaluation = (decision.get(key) for key in ('correction_seconds', 'evaluation_seconds'))
    terminal = None if correction is None or evaluation is None else round(elapsed + correction + evaluation, 9)
    return dict(preparation_seconds=prep, cli_seconds=cli, pilot_seconds=elapsed, correction_seconds=correction,
                evaluation_seconds=evaluation, terminal_seconds=terminal, acceptance_seconds=terminal if accepted else None)


def attempt(folder, arm, status, decision, cohort, seen_results, seen_sessions):
    if status == 'not_started':
        arm_folder = folder / arm
        require(decision is None and not arm_folder.exists() and not arm_folder.is_symlink(),
                'not_started arm has attempt evidence or a decision')
        return dict(status=status, stop_reason=None, task_result='not_started', eligible=False,
                    timing=None, accounting='not_started', calls=None, observed_unsettled_calls=None,
                    unknown_terminal_calls=None,
                    known_usage_usd=None, quality={'score': None, 'reason': 'Arm did not start.'}), False, None

    result, sha = artifact(folder, Path(arm) / 'result.json')
    require(sha not in seen_results, 'duplicate attempt result')
    seen_results.add(sha)
    require(result['arm'] == arm and result['status'] == status and result['acceptance'] == 'not_evaluated',
            'pilot result identity or acceptance disagrees with contract')
    stop, exit_code = result['stop_reason'], result['cli_exit_code']
    runner_error = isinstance(stop, str) and re.fullmatch(r'runner_error:[a-zA-Z0-9_]+', stop)
    require(stop is None or stop in STOP_REASONS or runner_error, 'invalid execution stop reason')
    require(exit_code is None or type(exit_code) is int, 'invalid execution exit code')
    require((status == 'completed_ungraded' and stop is None and exit_code == 0)
            or (status == 'stopped' and stop in STOPS) or (status == 'failed' and stop is not None),
            'execution status/stop mismatch')
    root, ids = result.get('root_session_id'), result['session_ids']
    require((root is None or session(root)) and isinstance(ids, list) and all(map(session, ids))
            and len(ids) == len(set(ids)), 'invalid session evidence')
    all_ids = set(ids) | ({root} if root else set())
    require(seen_sessions.isdisjoint(all_ids), 'session reused across attempts')
    seen_sessions.update(all_ids)
    if result['meter'] is not None:
        require(count(result['malformed_cli_lines']), 'invalid CLI evidence count')
    state, calls, nanos, unsettled = accounting(result, cohort, set(ids), root)
    rejections = (result['meter'] or {}).get('admission_rejections', {})
    early_time_limit = ((stop == 'time_limit' or 'time_limit' in rejections)
                        and result['elapsed_seconds'] < cohort['limits']['seconds'] - TIME_LIMIT_TOLERANCE_SECONDS)
    if ((status == 'completed_ungraded' and (state != 'complete' or rejections))
            or (status == 'stopped' and stop in {'dollar_limit', 'call_limit'} and stop not in rejections)
            or early_time_limit):
        state = 'contradictory'
    artifact_metadata = result.get('answer', {'status': 'missing'})
    answer = artifact_metadata['status']
    require(answer in ANSWER_STATES, 'invalid deliverable status')

    grade = 'ungraded'
    reason = None
    quality = dict(score=None, reason='No independent advisory score supplied.')
    if decision is not None:
        keys = {'result_sha256', 'acceptance', 'reason', 'correction_seconds', 'evaluation_seconds'}
        require(isinstance(decision, dict) and keys <= decision.keys() <= keys | {'quality'}, 'invalid decision fields')
        require(decision['result_sha256'] == sha, 'decision bound to another attempt')
        grade, reason = decision['acceptance'], decision['reason']
        require(grade in {'pass', 'fail', 'blocked', 'invalid'} and text(reason), 'invalid independent disposition')
        require(all(decision[key] is None or number(decision[key])
                    for key in ('correction_seconds', 'evaluation_seconds')), 'invalid external timing')
        if 'quality' in decision:
            quality = decision['quality']
            fields(quality, ('score', 'reason'), 'advisory quality')
            score = quality['score']
            require((score is None or (type(score) is int and 1 <= score <= 5)) and text(quality['reason']),
                    'invalid advisory quality')
    artifacts = None
    if grade == 'pass':
        artifacts = dict(answer=answer_integrity(folder / arm, artifact_metadata),
                         candidate=candidate_integrity(folder / arm, result.get('candidate_sha256')))
    eligible = (grade in {'pass', 'fail'} and state == 'complete' and stop != 'interrupted'
                and (status != 'failed' or (stop == 'cli_not_clean' and grade == 'fail'))
                and (grade != 'pass' or all(value == 'verified' for value in artifacts.values())))
    report = dict(status=status, stop_reason='runner_error' if runner_error else stop, answer_status=answer,
                  artifact_integrity=artifacts, task_result=grade, task_reason=reason, eligible=eligible, quality=quality,
                  timing=timing(result, decision or {}, eligible and grade == 'pass'), accounting=state,
                  calls=calls, known_usage_usd=nanos / NANO if nanos is not None else None,
                  observed_unsettled_calls=unsettled,
                  unknown_terminal_calls=None if state == 'contradictory' else result['unknown_terminal_calls'])
    abort = not result['metering_complete'] or status == 'failed' or stop == 'interrupted'
    return report, abort, nanos


def summarize(attempts, matched, spend):
    accepted = sum(a['task_result'] == 'pass' for a in matched)
    known = sum(n for n in spend if n is not None) / NANO if any(n is not None for n in spend) else None
    unknown = sum(a['accounting'] in {'contradictory', 'incomplete'} for a in attempts)
    pilots = [a['timing']['pilot_seconds'] for a in attempts if a['timing'] is not None]
    terminals = [a['timing']['terminal_seconds'] for a in attempts if a['timing'] is not None
                 and a['timing']['terminal_seconds'] is not None]
    return dict(accepted=accepted, matched_denominator=len(matched), scheduled=len(attempts),
                started=len(pilots), pilot_seconds=round(sum(pilots), 9) if pilots else None,
                timed_dispositions=len(terminals),
                observed_terminal_seconds=round(sum(terminals), 9) if terminals else None,
                terminal_seconds=round(sum(terminals), 9) if len(terminals) == len(attempts) else None,
                observed_calls=sum(a['calls'] for a in attempts if a['calls'] is not None),
                metered_attempts=sum(a['calls'] is not None for a in attempts),
                known_usage_usd=known, unknown_usage_attempts=unknown,
                cost_per_accept_usd=known / accepted if accepted and len(attempts) == len(matched) and not unknown else None)


def report_pairs(decisions_path, folders):
    external, _ = read_json(decisions_path)
    fields(external, ('cohort', 'pairs'), 'decision record')
    cohort, schedule = external['cohort'], external['pairs']
    validate_cohort(cohort)
    require(isinstance(schedule, list) and len(schedule) == len(folders) and folders, 'incomplete scheduled pair coverage')
    folders = [folder.resolve(strict=True) for folder in folders]
    require(len(set(folders)) == len(folders), 'duplicate pair directory')
    require(not any(decisions_path.resolve().is_relative_to(folder) for folder in folders),
            'decision record must be external to pilot output')

    pairs, spend, rubrics, results, sessions = [], {arm: [] for arm in ARMS}, {}, set(), set()
    for folder, entry in zip(folders, schedule):
        fields(entry, ('task_sha256', 'order', 'rubric_sha256', 'decisions'), 'scheduled pair')
        task, order, rubric, grades = (entry[k] for k in ('task_sha256', 'order', 'rubric_sha256', 'decisions'))
        require(digest(task) and digest(rubric) and (order == list(ARMS) or order == list(reversed(ARMS)))
                and isinstance(grades, dict) and grades.keys() <= set(ARMS), 'invalid scheduled pair')
        require(rubrics.setdefault(task, rubric) == rubric, 'rubric changed for a repeated task')
        plan, _ = artifact(folder, 'plan.json')
        observed_cohort = {k: plan[k] for k in COHORT}
        validate_cohort(observed_cohort)
        require(observed_cohort == cohort, 'pilot does not match frozen cohort')
        require(plan['task_sha256'] == task and plan['order'] == order, 'pilot task or order disagrees with schedule')
        statuses, _ = artifact(folder, 'pair.json')
        fields(statuses, ARMS, 'pilot pair')
        arms, abort = {}, False
        for arm in order:
            status = statuses[arm]
            require(status in {'completed_ungraded', 'stopped', 'failed', 'not_started'}
                    and (status == 'not_started') == abort, 'pilot order/status disagrees with stop gate')
            require(arm not in grades or grades[arm] is not None, 'null arm decision; omit ungraded arms')
            arms[arm], abort, nanos = attempt(folder, arm, status, grades.get(arm), cohort, results, sessions)
            spend[arm].append(nanos)
        pairs.append(dict(task_sha256=task, order=order, matched=all(a['eligible'] for a in arms.values()), arms=arms))

    aggregates = {arm: summarize([p['arms'][arm] for p in pairs],
                                 [p['arms'][arm] for p in pairs if p['matched']], spend[arm]) for arm in ARMS}
    return dict(matched_coverage_complete=all(p['matched'] for p in pairs), pairs=pairs, arms=aggregates)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--decisions', required=True, type=Path)
    parser.add_argument('pair_dirs', nargs='+', type=Path)
    args = parser.parse_args(argv)
    try:
        report = report_pairs(args.decisions, args.pair_dirs)
    except ValueError as exc:
        parser.exit(1, f'report refused: {exc}\n')
    except (OSError, KeyError, TypeError, AttributeError, RecursionError):
        parser.exit(1, 'report refused: missing, unreadable or malformed evidence\n')
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
