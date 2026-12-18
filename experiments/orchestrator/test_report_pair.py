"""Synthetic offline checks; no live output, provider, or evaluator is used."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import report_pair


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj), encoding='utf-8')


def read(path):
    return json.loads(path.read_bytes())


class ReportPairTest(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory(prefix='report-pair-test-'))
        self.root = Path(temp)
        self.decisions = self.root / 'decisions.json'
        self.folders = []
        self.cohort = dict(arms={arm: sha(arm) for arm in report_pair.ARMS}, app_sha256=sha('app'),
                           runtime=dict(version='2.5.1', architecture='windows-x64', sha256=sha('runtime')),
                           model='github-copilot/gpt-6.2-sol', limits=dict(usd=2.5, calls=20, seconds=180),
                           meter=dict(backend='native_copilot', plugin_sha256=sha('meter'),
                                      dollar_policy='stop_at_settled_usage', hard_billing_cap=False))
        self.schedule = []

    def add_pair(self, *grades, order=report_pair.ARMS, first_stop=None, unsettled=False, task=None):
        i = len(self.folders)
        folder = self.root / f'pair{i}'
        folder.mkdir()
        self.folders.append(folder)
        task = sha(f'task{i}') if task is None else task
        entry = dict(task_sha256=task, rubric_sha256=sha('rubric'), order=list(order), decisions={})
        self.schedule.append(entry)
        write(folder / 'plan.json', self.cohort | dict(task_sha256=task, order=list(order)))
        statuses = {}
        for j, (arm, grade) in enumerate(zip(order, grades)):
            if grade == 'not_started':
                statuses[arm] = grade
                continue
            stop = first_stop if j == 0 else None
            elapsed = self.cohort['limits']['seconds'] if stop == 'time_limit' else 3
            partial = unsettled and j == 0
            status = 'stopped' if stop else 'failed' if partial else 'completed_ungraded'
            statuses[arm] = status
            lead, child = f'ses_lead{i}{j}', f'ses_child{i}{j}'
            rows = [dict(id=k, session_id=s, model=m, provider='github-copilot', status='settled',
                         input_tokens=10, output_tokens=5, cached_input_tokens=3, cache_write_tokens=0, usage_usd=cost)
                    for k, s, m, cost in ((1, lead, 'gpt-6.2-sol', .125), (2, child, 'gpt-6-luna', .375))]
            if partial:
                rows[1] = {k: rows[1][k] for k in ('id', 'session_id', 'model', 'provider')} | {'status': 'unsettled'}
            if stop == 'call_limit':
                rows.extend(rows[0] | dict(id=k, usage_usd=.03125)
                            for k in range(3, self.cohort['limits']['calls'] + 1))
            elif stop == 'dollar_limit':
                rows[0]['usage_usd'] = self.cohort['limits']['usd'] - rows[1]['usage_usd']
            rejections = {stop: 1} if stop in {'call_limit', 'dollar_limit'} else {}
            meter = dict(ready=True, intact=True, requests=rows, admission_rejections=rejections, calls=len(rows),
                         settled_terminal_calls=len(rows) - int(partial), observed_unsettled_calls=int(partial),
                         known_usage_usd=sum(r.get('usage_usd', 0) for r in rows))
            arm_folder = folder / arm
            (arm_folder / 'candidate').mkdir(parents=True)
            (arm_folder / 'candidate' / 'example.txt').write_bytes(b'PRIVATE_CANDIDATE')
            (arm_folder / 'answer.txt').write_bytes(b'PRIVATE_ANSWER')
            expected_candidate = sha(f'{sha("PRIVATE_CANDIDATE")}  example.txt\n')
            result = dict(arm=arm, status=status, acceptance='not_evaluated', cli_exit_code=1 if stop else 0,
                          stop_reason=stop or ('incomplete_meter_evidence' if partial else None),
                          metering_complete=not partial, unknown_terminal_calls=int(partial), root_session_id=lead,
                          session_ids=[lead, child], malformed_cli_lines=0, meter=meter, elapsed_seconds=elapsed,
                          phase_seconds=dict(preparation=1, cli=elapsed - 1),
                          answer=dict(status='captured', file='answer.txt', bytes=len(b'PRIVATE_ANSWER'),
                                      sha256=sha('PRIVATE_ANSWER')),
                          candidate_sha256=expected_candidate,
                          role_handoffs={'ignored': 'PRIVATE_TRACE_MARKER'})
            path = arm_folder / 'result.json'
            write(path, result)
            if grade is not None:
                entry['decisions'][arm] = dict(result_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                               acceptance=grade, reason='Independent evidence summary.',
                                               correction_seconds=4, evaluation_seconds=5,
                                               quality=dict(score=4, reason='Evidence supports a minor caveat.'))
        write(folder / 'pair.json', statuses)
        return folder

    def run_cli(self, *folders, refused=None):
        write(self.decisions, dict(cohort=self.cohort, pairs=self.schedule))
        args = ['--decisions', str(self.decisions), *(str(f) for f in (folders or self.folders))]
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            if refused is None:
                self.assertEqual(report_pair.main(args), 0)
            else:
                with self.assertRaises(SystemExit) as error:
                    report_pair.main(args)
                self.assertEqual(error.exception.code, 1)
                self.assertIn(refused, stderr.getvalue())
                self.assertEqual(stdout.getvalue(), '')
                return
        self.assertEqual(stderr.getvalue(), '')
        return json.loads(stdout.getvalue())

    def alter_result(self, folder, arm, change, *, bind=True):
        path = folder / arm / 'result.json'
        result = read(path)
        change(result)
        write(path, result)
        decisions = self.schedule[self.folders.index(folder)]['decisions']
        if bind and arm in decisions:
            decisions[arm]['result_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()

    def test_matched_tasks_include_failures_children_and_terminal_clock(self):
        self.add_pair('pass', 'fail', first_stop='call_limit')
        self.add_pair('fail', 'pass', order=('orchestrator', 'design'))
        report = self.run_cli()
        self.assertTrue(report['matched_coverage_complete'])
        self.assertTrue(all(p['matched'] for p in report['pairs']))
        for arm, accepts, calls, known, cost in (('design', 2, 22, 1.5625, .78125), ('orchestrator', 0, 4, 1.0, None)):
            totals = report['arms'][arm]
            self.assertEqual((totals['accepted'], totals['matched_denominator']), (accepts, 2))
            self.assertEqual((totals['observed_calls'], totals['known_usage_usd']), (calls, known))
            self.assertEqual((totals['pilot_seconds'], totals['terminal_seconds']), (6, 24))
            self.assertEqual(totals['cost_per_accept_usd'], cost)
        arms = report['pairs'][0]['arms']
        self.assertEqual((arms['design']['status'], arms['design']['stop_reason']), ('stopped', 'call_limit'))
        self.assertEqual(arms['design']['artifact_integrity'], dict(answer='verified', candidate='verified'))
        self.assertEqual(arms['design']['timing'], dict(preparation_seconds=1, cli_seconds=2, pilot_seconds=3,
                                                       correction_seconds=4, evaluation_seconds=5,
                                                       terminal_seconds=12, acceptance_seconds=12))
        self.assertEqual(arms['orchestrator']['task_result'], 'fail')
        self.assertEqual(arms['orchestrator']['quality']['score'], 4)
        self.assertIsNone(arms['orchestrator']['timing']['acceptance_seconds'])
        dumped = json.dumps(report)
        for private in ('PRIVATE_TRACE_MARKER', 'PRIVATE_ANSWER', 'PRIVATE_CANDIDATE', 'ses_lead',
                        'cached_input_tokens', 'result_sha256', 'answer.txt', 'example.txt'):
            self.assertNotIn(private, dumped)

    def test_failed_attempt_spend_is_divided_by_accepts_not_attempts(self):
        self.add_pair('pass', 'fail')
        self.add_pair('fail', 'pass')
        report = self.run_cli()
        for arm in report['arms'].values():
            self.assertEqual((arm['accepted'], arm['matched_denominator']), (1, 2))
            self.assertEqual(arm['cost_per_accept_usd'], 1.0)

    def test_partial_spend_survives_blocked_stop_and_not_started_arm(self):
        self.add_pair('pass', 'pass')
        self.add_pair('blocked', 'not_started', first_stop='time_limit', unsettled=True)
        report = self.run_cli()
        pair = report['pairs'][1]
        self.assertFalse(report['matched_coverage_complete'])
        self.assertFalse(pair['matched'])
        lead, absent = (pair['arms'][a] for a in report_pair.ARMS)
        self.assertEqual((lead['status'], lead['task_result'], lead['accounting']), ('stopped', 'blocked', 'incomplete'))
        self.assertEqual((lead['calls'], lead['known_usage_usd'], lead['unknown_terminal_calls']), (2, .125, 1))
        self.assertEqual((absent['status'], absent['accounting']), ('not_started', 'not_started'))
        self.assertIsNone(absent['timing'])
        self.assertIsNone(absent['known_usage_usd'])
        self.assertEqual(report['arms']['design']['known_usage_usd'], .625)
        self.assertEqual(report['arms']['design']['unknown_usage_attempts'], 1)
        for arm in report['arms'].values():
            self.assertEqual((arm['accepted'], arm['matched_denominator'], arm['scheduled']), (1, 1, 2))
            self.assertIsNone(arm['cost_per_accept_usd'])

    def test_ungraded_and_invalid_pairs_cannot_silently_shrink_cohort(self):
        self.add_pair('pass', None)
        self.add_pair('invalid', 'pass')
        report = self.run_cli()
        for arm in report['arms'].values():
            self.assertEqual((arm['accepted'], arm['matched_denominator'], arm['known_usage_usd']), (0, 0, 1.0))
            self.assertIsNone(arm['cost_per_accept_usd'])
        ungraded = report['pairs'][0]['arms']['orchestrator']
        self.assertEqual(ungraded['task_result'], 'ungraded')
        self.assertIsNone(ungraded['quality']['score'])
        self.assertIsNone(ungraded['timing']['terminal_seconds'])
        self.run_cli(self.folders[0], refused='incomplete scheduled pair coverage')

    def test_unknown_external_time_is_not_fabricated(self):
        self.add_pair('pass', 'pass')
        self.schedule[0]['decisions']['design']['correction_seconds'] = None
        report = self.run_cli()
        self.assertTrue(report['pairs'][0]['matched'])  # timing is not the evaluator's verdict
        design = report['pairs'][0]['arms']['design']
        self.assertIsNone(design['timing']['acceptance_seconds'])
        self.assertEqual(design['timing']['evaluation_seconds'], 5)
        totals = report['arms']['design']
        self.assertEqual((totals['pilot_seconds'], totals['timed_dispositions']), (3, 0))
        self.assertIsNone(totals['terminal_seconds'])

    def test_missing_meter_is_unknown_not_zero(self):
        folder = self.add_pair('blocked', 'not_started', unsettled=True)
        self.alter_result(folder, 'design', lambda r: r.update(meter=None, unknown_terminal_calls=None,
                                                               stop_reason='evidence_io_error', session_ids=[],
                                                               root_session_id=None))
        report = self.run_cli()
        arm = report['pairs'][0]['arms']['design']
        self.assertEqual(arm['accounting'], 'incomplete')
        self.assertIsNone(arm['known_usage_usd'])
        self.assertIsNone(arm['calls'])
        self.assertIsNone(arm['unknown_terminal_calls'])
        totals = report['arms']['design']
        self.assertEqual((totals['unknown_usage_attempts'], totals['metered_attempts']), (1, 0))
        self.assertIsNone(totals['known_usage_usd'])

    def test_contradictory_summaries_keep_settlements_without_scoring(self):
        folder = self.add_pair('pass', 'pass')
        for change in (lambda r: r['meter'].update(known_usage_usd=9),
                       lambda r: r['meter'].update(calls=1),
                       lambda r: r.update(session_ids=[r['root_session_id']]),
                       lambda r: r.update(unknown_terminal_calls=1),
                       lambda r: r['meter'].update(admission_rejections={'call_limit': 1}),
                       lambda r: r['meter'].update(intact=False)):
            with self.subTest(change=change):
                path = folder / 'design' / 'result.json'
                original = path.read_bytes()
                self.alter_result(folder, 'design', change)
                report = self.run_cli()
                self.assertFalse(report['pairs'][0]['matched'])
                design = report['pairs'][0]['arms']['design']
                self.assertEqual((design['accounting'], design['known_usage_usd'], design['calls']),
                                 ('contradictory', .5, 2))
                self.assertIsNone(design['timing']['acceptance_seconds'])
                self.assertIsNone(report['arms']['design']['cost_per_accept_usd'])
                path.write_bytes(original)

    def test_incomplete_answer_and_interruption_cannot_win(self):
        first = self.add_pair('pass', 'fail')
        self.alter_result(first, 'design', lambda r: r['answer'].update(status='truncated'))
        self.add_pair('pass', 'not_started', first_stop='interrupted')
        report = self.run_cli()
        for pair in report['pairs']:
            self.assertFalse(pair['matched'])
            self.assertIsNone(pair['arms']['design']['timing']['acceptance_seconds'])
        self.assertEqual(report['arms']['design']['accepted'], 0)

    def assert_spend_without_pass(self, answer, candidate):
        report = self.run_cli()
        self.assertFalse(report['pairs'][0]['matched'])
        arm = report['pairs'][0]['arms']['design']
        self.assertEqual(arm['artifact_integrity'], dict(answer=answer, candidate=candidate))
        self.assertEqual((arm['task_result'], arm['known_usage_usd'], arm['accounting']), ('pass', .5, 'complete'))
        self.assertFalse(arm['eligible'])
        self.assertIsNone(arm['timing']['acceptance_seconds'])
        totals = report['arms']['design']
        self.assertEqual((totals['accepted'], totals['known_usage_usd']), (0, .5))
        self.assertIsNone(totals['cost_per_accept_usd'])

    def test_missing_and_same_size_replaced_answer_cannot_win(self):
        folder = self.add_pair('pass', 'pass')
        answer = folder / 'design' / 'answer.txt'
        original = answer.read_bytes()
        answer.unlink()
        self.assert_spend_without_pass('unverifiable', 'verified')
        answer.write_bytes(b'?' * len(original))
        self.assert_spend_without_pass('mismatch', 'verified')
        answer.write_bytes(original)
        self.assertTrue(self.run_cli()['matched_coverage_complete'])

    def test_changed_candidate_and_legacy_binding_cannot_win(self):
        folder = self.add_pair('pass', 'pass')
        candidate = folder / 'design' / 'candidate' / 'example.txt'
        original = candidate.read_bytes()
        candidate.write_bytes(b'?' * len(original))
        self.assert_spend_without_pass('verified', 'mismatch')
        candidate.parent.rename(candidate.parent.with_name('removed'))
        self.assert_spend_without_pass('verified', 'unverifiable')
        candidate.parent.with_name('removed').rename(candidate.parent)
        candidate.write_bytes(original)
        self.alter_result(folder, 'design', lambda r: r['answer'].pop('sha256'))
        self.assert_spend_without_pass('unbound', 'verified')
        self.alter_result(folder, 'design', lambda r: r.pop('candidate_sha256'))
        self.assert_spend_without_pass('unbound', 'unbound')

    def test_hard_linked_answer_and_candidate_cannot_win(self):
        folder = self.add_pair('pass', 'pass')
        os.link(folder / 'design' / 'answer.txt', self.root / 'linked-answer.txt')
        os.link(folder / 'design' / 'candidate' / 'example.txt', self.root / 'linked-file.txt')
        self.assert_spend_without_pass('unverifiable', 'unverifiable')

    def test_candidate_bounds_cannot_hide_known_spend(self):
        self.add_pair('pass', 'pass')
        for bound in ('MAX_CANDIDATE_BYTES', 'MAX_CANDIDATE_ENTRIES'):
            with self.subTest(bound=bound), patch.object(report_pair, bound, 0):
                self.assert_spend_without_pass('verified', 'unverifiable')

    def test_impossible_caps_keep_known_spend_without_counting_passes(self):
        call = self.add_pair('pass', 'pass', first_stop='call_limit')
        dollar = self.add_pair('pass', 'pass', first_stop='dollar_limit')
        watchdog = self.add_pair('pass', 'pass', first_stop='time_limit')
        meter = self.add_pair('pass', 'pass', first_stop='time_limit')

        def elapsed(result, seconds):
            result.update(elapsed_seconds=seconds, phase_seconds=dict(preparation=1, cli=seconds - 1))

        def meter_boundary(result):
            result['meter']['admission_rejections']['time_limit'] = 1
            elapsed(result, 179.999)  # Within the allowance for meter/runner clock precision.

        self.alter_result(meter, 'design', meter_boundary)
        self.assertTrue(self.run_cli()['matched_coverage_complete'])

        # A different recorded stop can mask a meter timeout, but cannot excuse it.
        self.alter_result(call, 'design', lambda r: r['meter']['admission_rejections'].update(time_limit=1))
        masked = self.run_cli()['pairs'][0]['arms']['design']
        self.assertEqual((masked['accounting'], masked['known_usage_usd']), ('contradictory', 1.0625))
        self.assertIsNone(masked['timing']['acceptance_seconds'])
        self.alter_result(call, 'design', lambda r: r['meter']['admission_rejections'].pop('time_limit'))

        def shorten(result):
            meter = result['meter']
            meter.update(requests=meter['requests'][:2], calls=2, settled_terminal_calls=2, known_usage_usd=.5)

        def lower_spend(result):
            result['meter']['requests'][0]['usage_usd'] = .125
            result['meter']['known_usage_usd'] = .5

        self.alter_result(call, 'design', shorten)
        self.alter_result(dollar, 'design', lower_spend)
        self.alter_result(watchdog, 'design', lambda r: elapsed(r, 3))
        self.alter_result(meter, 'design', lambda r: elapsed(r, 179.997))
        report = self.run_cli()
        for pair in report['pairs']:
            self.assertFalse(pair['matched'])
            arm = pair['arms']['design']
            self.assertEqual((arm['accounting'], arm['known_usage_usd']), ('contradictory', .5))
            self.assertIsNone(arm['timing']['acceptance_seconds'])
        self.assertEqual(report['arms']['design']['known_usage_usd'], 2.0)
        self.assertIsNone(report['arms']['design']['cost_per_accept_usd'])

    def test_refuses_frozen_cohort_task_order_and_decision_mismatches(self):
        folder = self.add_pair('pass', 'pass')
        path = folder / 'plan.json'
        valid = read(path)
        for key, value in (('arms', valid['arms'] | {'design': sha('new control')}),
                           ('arms', valid['arms'] | {'orchestrator': sha('new challenger')}),
                           ('app_sha256', sha('other app')), ('model', 'github-copilot/other'),
                           ('runtime', valid['runtime'] | {'sha256': sha('other runtime')}),
                           ('meter', valid['meter'] | {'plugin_sha256': sha('other meter')}),
                           ('limits', valid['limits'] | {'usd': 1}),
                           ('task_sha256', sha('other task')), ('order', list(reversed(report_pair.ARMS)))):
            with self.subTest(key=key, value=value):
                write(path, valid | {key: value})
                self.run_cli(refused='disagrees with schedule' if key in {'task_sha256', 'order'} else 'frozen cohort')
        write(path, valid)
        self.alter_result(folder, 'design', lambda r: r.update(elapsed_seconds=3.001), bind=False)
        self.run_cli(refused='decision bound to another attempt')

    def test_refuses_duplicate_attempts_and_rubric_drift_on_repeats(self):
        task = sha('repeated task')
        first = self.add_pair('pass', 'pass', task=task)
        second = self.add_pair('pass', 'pass', task=task)
        self.assertEqual(self.run_cli()['arms']['design']['matched_denominator'], 2)
        self.run_cli(first, first / '.', refused='duplicate pair directory')
        self.schedule[1]['rubric_sha256'] = sha('different rubric')
        self.run_cli(refused='rubric changed')
        self.schedule[1]['rubric_sha256'] = sha('rubric')
        copied = read(first / 'design' / 'result.json')
        self.alter_result(second, 'design', lambda r: r.update(copied))
        self.run_cli(refused='duplicate attempt result')
        self.alter_result(second, 'design', lambda r: r.update(elapsed_seconds=3.001))
        self.run_cli(refused='session reused across attempts')

    def test_refuses_hidden_attempt_duplicate_request_and_conflated_grade(self):
        folder = self.add_pair('blocked', 'not_started', first_stop='interrupted')
        (folder / 'orchestrator').mkdir()
        self.run_cli(refused='not_started arm has attempt evidence')
        (folder / 'orchestrator').rmdir()
        decision = self.schedule[0]['decisions']['design']
        decision['quality']['score'] = True
        self.run_cli(refused='invalid advisory quality')
        decision['quality']['score'] = 5
        self.alter_result(folder, 'design', lambda r: r.update(acceptance='pass'))
        self.run_cli(refused='pilot result identity or acceptance')
        self.alter_result(folder, 'design', lambda r: r.update(acceptance='not_evaluated'))
        self.alter_result(folder, 'design', lambda r: r['meter']['requests'][1].update(id=1))
        self.run_cli(refused='invalid meter request identity')


if __name__ == '__main__':
    unittest.main()
