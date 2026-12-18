"""Offline pilot checks. No native binary execution, account access, or inference."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pilot
from assemble_arm import PROJECT, assemble_arm
from stage_inputs import CONFIG, CONTROL_ROOT
from test_stage_inputs import tree, write


def part_event(kind, session='ses_lead', message='msg_final', **fields):
    return dict(type=kind, sessionID=session, part=dict(type=kind.replace('_', '-'), sessionID=session,
                                                        messageID=message, **fields))


def dispatch(agent, metadata, status='completed', tool='subagent'):
    event = part_event('tool_use', tool=tool, state=dict(
        status=status, input=dict(agent=agent, prompt='PRIVATE-DELEGATE-PROMPT', description='PRIVATE-DESCRIPTION',
                                  sessionID='ses_fromInputOnly'),
        metadata=metadata, output='PRIVATE-TOOL-OUTPUT', error='PRIVATE-ERROR'))
    event['part']['type'] = 'tool'
    return event


class PilotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Offline fixtures use the shell's approved temp directory, not the live runtime base.
        temp = tempfile.TemporaryDirectory(prefix='pilot-test-')
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.prompt = '  Return an acknowledgment.\r\nDo not edit files.\r\n'
        cls.task = cls.root / 'task.txt'
        cls.task.write_bytes(cls.prompt.encode('utf-8'))
        cls.cli = cls.root / 'not-a-runnable-opencode.exe'
        cls.cli.write_bytes(b'Not an executable')
        cls.args = ['--opencode', str(cls.cli), '--task', str(cls.task)]
        for arm in ('design', 'orchestrator'):
            path = cls.root / arm
            digest = assemble_arm(PROJECT, arm, path)
            cls.args += [f'--{arm}', str(path), f'--{arm}-sha256', digest]

    def setUp(self):
        self.enterContext(patch.object(pilot, 'ROOT', self.root))
        self.enterContext(patch.object(pilot, 'BINARY_SHA', pilot.file_sha(self.cli)))
        self.sub_run = self.enterContext(patch.object(pilot.subprocess, 'run', side_effect=AssertionError('subprocess')))
        self.sub_popen = self.enterContext(patch.object(pilot.subprocess, 'Popen', side_effect=AssertionError('process')))

    def call(self, output, *extra, args=None):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = pilot.main([*(self.args if args is None else args), '--output', str(output), *extra])
        return code, json.loads(stdout.getvalue())

    def test_default_cli_verifies_real_arms_without_auth_or_output(self):
        output = self.root / 'dry'
        with patch.object(pilot.copilot, 'connect', side_effect=AssertionError('auth')) as auth:
            code, plan = self.call(output)
        self.assertEqual(code, 0)
        self.assertEqual(plan['limits'], {'usd': 2.50, 'calls': 20, 'seconds': 180})
        self.assertEqual(plan['model'], 'github-copilot/gpt-6.2-sol')
        self.assertEqual(plan['task_sha256'], pilot.sha(self.prompt.encode()))
        self.assertEqual(set(plan['arms']), {'design', 'orchestrator'})
        self.assertEqual(plan['order'], ['design', 'orchestrator'])
        self.assertEqual(plan['meter']['dollar_policy'], 'stop_at_settled_usage')
        self.assertIs(plan['meter']['hard_billing_cap'], False)
        self.assertNotIn('Return an acknowledgment', json.dumps(plan))
        self.assertFalse(output.exists())
        auth.assert_not_called()
        self.sub_run.assert_not_called()
        self.sub_popen.assert_not_called()

        raw = self.root / 'raw'
        raw_sha = assemble_arm(PROJECT, 'design', raw, raw_design=True)
        args = self.args.copy()
        for flag, value in (('--design', str(raw)), ('--design-sha256', raw_sha)):
            args[args.index(flag) + 1] = value
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as failure:
            self.call(output, args=args)
        self.assertEqual(failure.exception.code, 1)
        self.assertIn('not the selected canonical assembly', stderr.getvalue())

    def test_expected_records_reject_absent_or_tampered_control_with_exact_live_copy(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            project = Path(temp)
            manifest = 'experiments/orchestrator/control.sha256'
            write(project, manifest, (PROJECT / manifest).read_bytes())
            control = tree(PROJECT / CONTROL_ROOT)
            for path, data in control.items():
                write(project, path, data)
            with patch.object(pilot, 'PROJECT', project):
                with self.assertRaises(FileNotFoundError):
                    pilot.expected_records()
                for path, data in control.items():
                    write(project / CONTROL_ROOT, path, data)
                write(project / CONTROL_ROOT, CONFIG, b'{"default_agent":"orchestrator"}')
                with self.assertRaisesRegex(ValueError, 'control SHA-256 mismatch'):
                    pilot.expected_records()

    def test_opt_in_plumbing_and_incomplete_terminal_accounting(self):
        for first, second in (('orchestrator', 'design'), ('design', 'orchestrator')):
            with self.subTest(first=first):
                self.check_opt_in_plumbing_and_incomplete_terminal_accounting(first, second)

    def check_opt_in_plumbing_and_incomplete_terminal_accounting(self, first, second):
        order = ('--first', first)
        _, plan = self.call(self.root / 'plan-only', *order)
        self.assertEqual(plan['order'], [first, second])
        self.assertEqual(plan['limits'], {'usd': 2.50, 'calls': 20, 'seconds': 180})
        connected = []

        def fake_connect(cli, cwd, env, config, trace, limits, max_input, max_output, started_ms):
            connected.append(cwd)
            self.assertEqual(limits, plan['limits'])
            self.assertEqual(cwd.parent.name, first)
            self.assertFalse((cwd / self.task.name).exists())
            home = Path(env['HOME'])
            self.assertFalse(home.is_relative_to(cwd.parent.parent))
            self.assertTrue(trace.is_relative_to(home))
            return config | {'plugins': [{'package': (home / 'meter').as_uri(), 'options': limits.copy()}]}

        def fake_run(command, cwd, env, events, trace, deadline):
            self.assertEqual(command[-2:], ['--', self.prompt])
            self.assertIn('--standalone', command)
            settings = json.loads(env['OPENCODE_CONFIG_CONTENT'])
            self.assertEqual(len(settings['plugins']), 1)
            self.assertEqual(settings['plugins'][0]['options'], plan['limits'])
            self.assertGreater(deadline - pilot.time.monotonic(), 175)
            self.assertLessEqual(deadline - pilot.time.monotonic(), 180)
            (cwd / 'synthetic-repair.txt').write_bytes(b'candidate edit')
            trace.write_text(''.join(json.dumps(row) + '\n' for row in [
                dict(event='initialized', pid=1), dict(event='ready'),
                dict(event='admitted', id=1, session_id='ses_lead', model='gpt-6.2-sol', provider='github-copilot'),
                dict(event='settled', id=1, input_tokens=100, cached_input_tokens=0, cache_write_tokens=0,
                     output_tokens=30, usage_usd=0.0005),
                dict(event='admitted', id=2, session_id='ses_child', model='gpt-6-luna', provider='github-copilot'),
            ]), encoding='utf-8')
            events.write_text(''.join(json.dumps(event) + '\n' for event in [
                part_event('text', message='msg_progress', text='Earlier progress only.'),
                part_event('text', text='The source lookup '),
                part_event('text', session='ses_child', text='Child answer'),
                part_event('text', session='ses_child', text='Mislabeled child text') | {'sessionID': 'ses_lead'},
                 dispatch('worker' if first == 'orchestrator' else 'luna-worker',
                          {'metadata': {'sessionID': 'ses_child', 'status': 'running'}, 'rawInput': 'PRIVATE-RAW'}),
                part_event('reasoning', text='Hidden reasoning'),
                part_event('background_wait', text='Wait notice'),
                part_event('text', text='points to the relevant branch.'),
                part_event('step_finish', reason='stop'),
            ]), encoding='utf-8')
            return 0, None

        output = self.root / f'fake-live-{first}'
        candidate_digest = pilot.candidate_fingerprint

        def capture(cwd):
            if first == 'design':
                raise PermissionError('synthetic unreadable candidate')
            return candidate_digest(cwd)

        with patch.object(pilot.copilot, 'connect', side_effect=fake_connect), patch.object(
                pilot, 'run_native', side_effect=fake_run), patch.object(pilot, 'candidate_fingerprint', side_effect=capture):
            code, pair = self.call(output, *order, '--live')
        self.assertEqual(code, 1)
        self.assertEqual(pair, {first: 'failed', second: 'not_started'})
        self.assertEqual(connected, [output / first / 'candidate'])
        self.assertEqual(json.loads((output / 'plan.json').read_bytes()), plan)
        result = json.loads((output / first / 'result.json').read_bytes())
        self.assertEqual(result['meter']['calls'], 2)
        self.assertEqual(result['meter']['settled_terminal_calls'], 1)
        self.assertEqual(result['meter']['known_usage_usd'], 0.0005)
        self.assertEqual(result['unknown_terminal_calls'], 1)
        self.assertEqual(result['session_ids'], ['ses_child', 'ses_lead'])
        self.assertFalse(result['metering_complete'])
        self.assertEqual(result['acceptance'], 'not_evaluated')
        self.assertEqual(result['role_handoffs'], dict(dispatches=[dict(
            parent_session_id='ses_lead', requested_agent='worker' if first == 'orchestrator' else 'luna-worker',
            tool_status='completed', child_session_id='ses_child', child_evidence='metered')],
            unattributed_metered_session_ids=[]))
        self.assertNotIn('PRIVATE-', json.dumps(result))
        self.assertNotIn('ses_fromInputOnly', json.dumps(result))
        answer = b'The source lookup points to the relevant branch.'
        self.assertEqual((output / first / 'answer.txt').read_bytes(), answer)
        self.assertEqual(result['answer'], dict(status='captured', file='answer.txt', bytes=len(answer),
                                                sha256=pilot.sha(answer)))
        if first == 'design':
            self.assertIsNone(result['candidate_sha256'])  # The assertions above still require the observed spend.
        else:
            records = pilot.expected_records()[1][first] | {'synthetic-repair.txt': pilot.sha(b'candidate edit')}
            self.assertEqual(result['candidate_sha256'], pilot.fingerprint(records))
            self.assertNotEqual(result['candidate_sha256'], plan['arms'][first])
        self.assertFalse((output / first / 'candidate/answer.txt').exists())
        self.assertFalse(list(output.rglob('cli.jsonl')))
        self.assertFalse(list(self.root.glob('pilot-private-*')))
        self.sub_run.assert_not_called()
        self.sub_popen.assert_not_called()

    def test_missing_readiness_is_not_zero_usage_or_success(self):
        result = pilot.disposition('design', self.root / 'no-trace', [], 0, 0, None)
        self.assertEqual(result['status'], 'failed')
        self.assertIsNone(result['meter']['known_usage_usd'])
        self.assertIsNone(result['unknown_terminal_calls'])
        self.assertEqual(result['stop_reason'], 'incomplete_meter_evidence')

    def test_role_handoffs_keep_missing_ambiguous_and_unattributed_evidence_separate(self):
        observed = {'ses_lead', 'ses_first', 'ses_second', 'ses_unknown', 'ses_hidden'}
        records = [
            dispatch('worker', {}, status='error'),
            dispatch('verifier', {'sessionID': 'ses_first', 'metadata': {'sessionID': 'ses_second'}}),
            dispatch('PRIVATE-UNLISTED-AGENT', {'metadata': {'sessionID': 'ses_unknown'}}),
            dispatch('scout', {'sessionID': 'ses_unmetered', 'metadata': {'sessionID': 'ses_unmetered'}}),
            dispatch('worker', {'sessionID': 'ses_lead'}),
            dispatch('worker', {'sessionID': 'ses_legacy'}, tool='task'),
        ]
        summary, linked = pilot.delegation_evidence('orchestrator', records, 'ses_lead', observed)
        self.assertEqual([(row['requested_agent'], row['tool_status'], row['child_session_id'], row['child_evidence'])
                          for row in summary['dispatches']], [
            ('worker', 'error', None, 'missing'),
            ('verifier', 'completed', None, 'ambiguous'),
            (None, 'completed', 'ses_unknown', 'metered'),
            ('scout', 'completed', 'ses_unmetered', 'unmetered'),
            ('worker', 'completed', None, 'ambiguous'),
        ])
        self.assertEqual(summary['unattributed_metered_session_ids'],
                         ['ses_first', 'ses_hidden', 'ses_second', 'ses_unknown'])
        self.assertEqual(linked, {'ses_first', 'ses_second', 'ses_unknown', 'ses_unmetered', 'ses_lead', 'ses_legacy'})
        self.assertNotIn('PRIVATE-', json.dumps(summary))

    def test_no_observed_handoff_and_unmetered_wrapped_child_leave_acceptance_separate(self):
        trace = self.root / 'settled-lead.jsonl'
        trace.write_text(''.join(json.dumps(event) + '\n' for event in [
            dict(event='initialized', pid=1), dict(event='ready'),
            dict(event='admitted', id=1, session_id='ses_lead', model='gpt-6.2-sol', provider='github-copilot'),
            dict(event='settled', id=1, input_tokens=100, cached_input_tokens=0, cache_write_tokens=0,
                 output_tokens=30, usage_usd=0.0005),
        ]), encoding='utf-8')
        records = [part_event('step_finish', reason='stop')]
        result = pilot.disposition('orchestrator', trace, records, 0, 0, None)
        self.assertEqual(result['role_handoffs'], dict(dispatches=[], unattributed_metered_session_ids=[]))
        self.assertEqual(result['status'], 'completed_ungraded')
        self.assertTrue(result['metering_complete'])
        self.assertEqual(result['acceptance'], 'not_evaluated')
        result = pilot.disposition('orchestrator', trace, [*records, dispatch(
            'worker', {'metadata': {'sessionID': 'ses_child'}})], 0, 0, None)
        self.assertEqual(result['role_handoffs']['dispatches'][0]['child_evidence'], 'unmetered')
        self.assertEqual(result['session_ids'], ['ses_child', 'ses_lead'])
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['metering_complete'])
        self.assertIsNone(result['unknown_terminal_calls'])
        self.assertEqual(result['meter']['known_usage_usd'], 0.0005)
        self.assertEqual(result['acceptance'], 'not_evaluated')

    def test_answer_metadata_distinguishes_missing_withheld_and_truncated(self):
        folder = self.root / 'answer-bounds'
        folder.mkdir()
        file = folder / 'answer.txt'

        def capture(events):
            return pilot.write_answer(folder, events, 'ses_lead', self.prompt)

        records = [part_event('text', session='ses_child', text='Not the root answer')]
        result = pilot.disposition('design', self.root / 'no-trace', records, 0, 1, 'time_limit')
        self.assertEqual((result['status'], result['stop_reason']), ('stopped', 'time_limit'))
        self.assertEqual(capture(records), {'status': 'missing'})
        for text in ('Authorization: Bearer synthetic-test-value', self.prompt.strip(),
                     '<background-result>Child notice</background-result>'):
            with self.subTest(text=text):
                self.assertEqual(capture([part_event('text', text=text)]), {'status': 'withheld'})
                self.assertFalse(file.exists())
        text = 'a' * (16 * 1024 - 1) + 'é beyond the cutoff'
        expected = b'a' * (16 * 1024 - 1)
        self.assertEqual(capture([part_event('text', text=text)]),
                         dict(status='truncated', file='answer.txt', bytes=len(expected), sha256=pilot.sha(expected)))
        self.assertEqual(file.read_bytes(), expected)


if __name__ == '__main__':
    unittest.main()
