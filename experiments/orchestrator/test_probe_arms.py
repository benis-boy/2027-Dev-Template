"""Offline unit checks; opt in to a real native binary with --smoke ABS_BINARY ABS_TEMP."""

import copy
import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr
from http.client import HTTPConnection
from io import StringIO
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import probe_arms as p


SMOKE = None
GUIDANCE = 'A synthetic local project with no work to perform.'


def workspace(root, arm, depth=None, *, extra_files=None):
    roles = p.ROLES[arm] | {arm}
    config = dict(default_agent=arm, model=f'{p.NATIVE}/{p.SOL}',
                  agents={key: {'disabled': True} for key in ('build', 'plan', 'general', 'explore')},
                  permissions=[dict(action='*', resource='*', effect='allow')])
    if depth is not None:
        config['experimental'] = {'subagent_depth': depth}
    files = {'AGENTS.md': (GUIDANCE + '\r\n').encode(), p.CONFIG: json.dumps(config).encode(),
             'src/dummy.txt': b'Synthetic file\r\n'} | (extra_files or {})
    for role in roles:
        rules = []
        if arm == 'orchestrator':
            allowed = {'orchestrator': sorted(p.ROLES[arm]), 'worker': ['scout'], 'verifier': ['scout']}.get(role, [])
            rules = ['permissions:', '  - action: subagent', '    resource: "*"', '    effect: deny']
            for entry in allowed:
                rules += ['  - action: subagent', f'    resource: {entry}', '    effect: allow']
        mode = 'primary' if role == arm else 'subagent'
        model = p.EXPECTED.get(role, p.SOL)
        files[f'.opencode/agents/{role}.md'] = '\n'.join([
            '---', f'description: Synthetic {role} role', f'mode: {mode}', f'model: {p.NATIVE}/{model}',
            *rules, '---', f'Only the {role} context belongs here.', '',
        ]).encode()
    for relative, data in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    # Independent oracle from the authored fixture, never from a later scan of
    # the candidate or from the production fingerprint implementation.
    canonical = ''.join(f'{hashlib.sha256(files[name]).hexdigest()}  {name}\n' for name in sorted(files))
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def fake_payload(script, role, *, child_id=None, background=False, links=(), browser=False):
    users = [(p.CHILD_PREFIX if role != script.chain[0] else '') + script.prompts[role]]
    roles = p.ROLES.get(role, {'scout'} if role in ('worker', 'verifier') else
                        p.DESIGN_ROLES if role == 'luna-worker' else set())
    tools = [{'type': 'function', 'name': 'skill'}]
    if browser:
        tools.append(dict(type='function', name='browser_cli'))
    if roles:
        keys = ['agent', 'description', 'prompt']
        tools.append(dict(type='function', name='subagent', description='\n'.join(f'- {a}: fake' for a in roles),
                          parameters=dict(type='object', required=keys,
                                          properties={a: {'type': 'string'}
                                                      for a in keys + ['model', 'sessionID']})))
    if child_id:
        child = next(child for child, parent in script.parents.items() if parent == role)
        links = [(child, child_id, background)]
    for child, sid, done in links:
        if done:
            users.append(f'<background-result kind="subagent" sessionID="{sid}" state="completed" '
                         f'description="Check synthetic delegation">\n{script.done[child]}\n</background-result>')
    items = [dict(type='message', role='user', content=[dict(type='input_text', text=text)]) for text in users]
    items.extend(dict(type='function_call_output', call_id=script.calls[child],
                      output=f'The subagent is working in the background (sessionID: {sid}).')
                 for child, sid, _ in links)
    return dict(model=p.EXPECTED[role], stream=True, input=items, tools=tools,
                instructions=script.contexts[role] + '\n' + GUIDANCE)


def http(base, token, body, path='/v1/responses', method='POST'):
    conn = HTTPConnection('127.0.0.1', int(base.split(':')[-1].split('/')[0]), timeout=5)
    try:
        conn.request(method, path, json.dumps(body), {'Authorization': f'Bearer {token}'})
        result = conn.getresponse()
        return result.status, result.read()
    finally:
        conn.close()


class ProbeTests(unittest.TestCase):
    def test_isolated_settings_and_provider_reject_ambient_or_remote_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake = p.overlay_for('http://127.0.0.1:12345/v1', 'fake-only-token')
            ambient = {'GITHUB_TOKEN': 'HOST_SECRET', 'OPENCODE_CONFIG_CONTENT': 'HOST_SECRET',
                       'HTTP_PROXY': 'https://ambient.invalid', 'HOME': 'HOST_SECRET',
                       'PATH': 'HOST_SECRET', 'OPENCODE_DISABLE_MODELS_FETCH': '0'}
            with patch.dict(os.environ, ambient):
                env = p.private_environment(root / 'private', fake)
            self.assertNotIn('GITHUB_TOKEN', env)
            self.assertNotIn('HOST_SECRET', repr(env))
            self.assertNotIn('ambient.invalid', repr(env))
            self.assertEqual(env['HTTP_PROXY'], 'http://127.0.0.1:12345')
            self.assertEqual(env['NO_PROXY'], '127.0.0.1')
            self.assertEqual(Path(env['HOME']), root / 'private')
            self.assertEqual(Path(env['OPENCODE_MODELS_PATH']).read_bytes(), b'{}')
            self.assertEqual(env['OPENCODE_DISABLE_MODELS_FETCH'], '1')
            self.assertEqual(list(fake['providers']), [p.FAKE])
            for action in ('provider.use', 'integration.use'):
                self.assertEqual([(rule['resource'], rule['effect']) for rule in fake['policies']
                                  if rule['action'] == action], [('*', 'deny'), (p.FAKE, 'allow')])
            for endpoint in ('https://127.0.0.1:12345/v1', 'http://example.invalid:12345/v1',
                             'http://127.0.0.1:12345/v1?redirect=x', 'http://127.0.0.1:99999/v1'):
                with self.subTest(endpoint=endpoint), self.assertRaises(p.ProbeError):
                    p.overlay_for(endpoint, 'fake')
            app = root / 'app'
            app.mkdir()
            (root / 'oPeNcOdE.JsOn').write_text('should not be parsed', encoding='utf-8')
            with self.assertRaisesRegex(p.ProbeError, 'ambient'):
                p.guard_parents(app)
            with patch.object(p, 'absent', return_value=False), self.assertRaisesRegex(p.ProbeError, 'managed'):
                p.guard_managed()

    def test_copy_preserves_permissions_and_depth_but_rejects_leaks_or_override_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / 'assembled'
            expected = workspace(app, 'orchestrator', 2)
            source = (app / p.CONFIG).read_bytes()
            contexts, _, browser, depth, verified = p.copy_input(app, root / 'copy', 'orchestrator',
                                                                expected_sha256=expected)
            self.assertEqual(verified, expected)
            clone = json.loads((root / 'copy' / p.CONFIG).read_bytes())
            self.assertEqual(depth, 2)
            self.assertEqual(clone['experimental']['subagent_depth'], 2)
            self.assertEqual(clone['permissions'], json.loads(source)['permissions'])
            self.assertEqual(clone['model'], f'{p.FAKE}/{p.SOL}')
            self.assertEqual((app / p.CONFIG).read_bytes(), source)
            self.assertEqual(set(contexts), {'orchestrator', 'worker', 'scout', 'verifier'})
            self.assertFalse(browser)
            self.assertTrue(p.allowed_path('tests/fixture/data.json'))
            self.assertFalse(p.allowed_path('nested/Experiments/Fixture/baseline.json'))
            for relative in ('tasks/leak.txt', '.opencode/plugins/other.ts', '.claude/CLAUDE.md', 'auth.json',
                             '.opencode/opencode.jsonc'):
                with self.subTest(relative=relative):
                    trap = app / relative
                    trap.parent.mkdir(parents=True, exist_ok=True)
                    trap.write_text('must not be staged', encoding='utf-8')
                    with self.assertRaises(p.ProbeError):
                        p.copy_input(app, root / 'rejected', 'orchestrator', expected_sha256=expected)
                    self.assertFalse((root / 'rejected' / relative).exists())
                    trap.unlink()
                    if trap.parent not in (app, app / '.opencode'):
                        trap.parent.rmdir()
            with self.assertRaisesRegex(p.ProbeError, 'unexpected assembly lead'):
                p.copy_input(app, root / 'wrong-arm', 'design', expected_sha256=expected)
            for injected in ('providers', 'plugins', 'instructions', 'policies', 'mcp'):
                with self.subTest(injected=injected), self.assertRaises(p.ProbeError):
                    p.read_config(json.dumps(json.loads(source) | {injected: {}}).encode(), 'orchestrator')

    def test_probe_verifies_full_frozen_input_before_remapping_or_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            app, binary = root / 'assembled', root / 'unused.exe'
            binary.touch()
            expected = workspace(app, 'orchestrator', 2)
            mutations = [('.opencode/agents/worker.md', 'hint'), ('AGENTS.md', 'hint'),
                         ('src/extra.txt', 'extra'), ('src/dummy.txt', 'missing'), ('src/dummy.txt', 'misplaced')]
            with (patch.object(p, 'guard_managed'), patch.object(p, 'guard_parents'),
                  patch.object(p, 'relay', side_effect=p.ProbeError('test stopped before runtime')) as relay,
                  patch.object(p, 'cli_call') as cli):
                report = p.probe(app, 'orchestrator', binary, root, True, expected_sha256=expected)
                self.assertEqual(report['arm'], 'orchestrator')
                self.assertEqual(report['input_sha256'], expected)
                self.assertEqual(report['error'], 'test stopped before runtime')
                relay.assert_called_once()
                relay.reset_mock()
                for relative, change in mutations:
                    with self.subTest(relative=relative, change=change):
                        path = app / relative
                        original = path.read_bytes() if path.exists() else None
                        if change == 'missing':
                            path.unlink()
                        elif change == 'misplaced':
                            moved = path.with_name('renamed.txt')
                            path.rename(moved)
                        else:
                            path.write_bytes((original or b'') + b'\nUNAUTHORIZED SYNTHETIC HINT\n')
                        with patch.object(p, 'read_config') as parse_config, patch.object(p, 'read_agent') as parse_agent:
                            report = p.probe(app, 'orchestrator', binary, root, True, expected_sha256=expected)
                        self.assertEqual(report['error'], 'assembly fingerprint mismatch')
                        self.assertNotIn('input_sha256', report)
                        self.assertNotIn('UNAUTHORIZED SYNTHETIC HINT', json.dumps(report))
                        self.assertEqual(report['relay']['calls'], 0)
                        parse_config.assert_not_called()
                        parse_agent.assert_not_called()
                        if change == 'misplaced':
                            moved.rename(path)
                        elif original is None:
                            path.unlink()
                        else:
                            path.write_bytes(original)
                relay.assert_not_called()
                cli.assert_not_called()

    def test_expected_digest_is_mandatory_at_cli_and_internal_entry(self):
        args = ['probe_arms.py', 'design', 'unused', '--opencode', 'unused.exe', '--temp-root', 'unused']
        with patch.object(sys, 'argv', args), redirect_stderr(StringIO()) as stderr:
            with self.assertRaises(SystemExit) as missing:
                p.main()
            self.assertEqual(missing.exception.code, 2)
            self.assertIn('--expected-sha256', stderr.getvalue())
        with patch.object(p, 'guard_managed') as guard:
            for value in (None, '', '0' * 63, 'A' * 64, 'z' * 64, '0' * 64 + '\n'):
                with self.subTest(value=value), self.assertRaisesRegex(p.ProbeError, '64 lowercase hexadecimal'):
                    p.probe(None, 'design', None, None, expected_sha256=value)
            guard.assert_not_called()

    def test_only_exact_successful_pinned_version_starts_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            app, binary = root / 'assembled', root / 'unused.exe'
            binary.touch()
            expected = workspace(app, 'design')
            transcripts = [(0, b'opencode v2.5.1\r\n', True), (0, b'2.5.1\n', True),
                           (0, b'opencode v2.5.2\n', False), (0, b'opencode v2.5.1 extra\n', False),
                           (0, b'warning\nopencode v2.5.1\n', False), (1, b'2.5.1\n', False)]
            for code, stdout, admitted in transcripts:
                with (self.subTest(code=code, stdout=stdout), patch.object(p, 'guard_managed'),
                      patch.object(p, 'guard_parents'), patch.object(p.subprocess, 'run', side_effect=[
                          CompletedProcess([], code, stdout, b''),
                          CompletedProcess([], 3, b'', b'test stopped at run boundary'),
                      ]) as spawn):
                    result = p.probe(app, 'design', binary, root, expected_sha256=expected)
                    phases = [call.args[0][1] for call in spawn.call_args_list]
                    self.assertEqual(phases, ['--version', 'run'] if admitted else ['--version'])
                    self.assertEqual(result['error'], 'OpenCode run failed (output withheld)' if admitted
                                     else 'installed OpenCode does not match pinned 2.5.1')
                    expected_exits = [{'phase': '--version', 'exit_code': code}]
                    if admitted:
                        expected_exits.append({'phase': 'run', 'exit_code': 3})
                    self.assertEqual(result['cli_exit_codes'], expected_exits)

    def test_browser_advertisement_requires_plugin_and_authorized_role(self):
        for arm, role, plugin, advertised in (
            ('design', 'design', True, True),
            ('design', 'luna-worker', True, True),
            ('orchestrator', 'orchestrator', True, False),
            ('orchestrator', 'worker', True, False),
            ('orchestrator', 'scout', True, False),
            ('orchestrator', 'verifier', True, True),
            ('orchestrator', 'verifier', False, False),
        ):
            with self.subTest(role=role, plugin=plugin):
                script = p.Script(arm, role == 'scout', {role: 'unique role context'}, GUIDANCE, plugin,
                                  handoff=role == 'verifier')
                if role != arm:
                    script.calls[role] = 'call_fixture'
                payload = fake_payload(script, role)
                browser = {'type': 'function', 'name': 'browser_cli'}
                if not advertised:
                    payload['tools'].append(browser)
                row = {'id': 1, 'model': p.EXPECTED[role]}
                with self.assertRaisesRegex(p.ProbeError, 'unexpected browser tool availability'):
                    script(payload, row)
                if advertised:
                    payload['tools'].append(browser)
                else:
                    payload['tools'].remove(browser)
                script(payload, row)
                self.assertIs(script.surfaces[role]['browser_cli'], advertised)

    def test_linked_requests_and_absent_usage_share_one_ledger(self):
        script = p.Script('orchestrator', True, {role: f'unique {role} context' for role in p.EXPECTED},
                          GUIDANCE, False)
        ledger = p.Ledger(time.monotonic() + 15)

        def responder(payload, row):
            events = script(payload, row)
            if row['role'] == 'scout':
                events[-1]['response'].pop('usage')
            return events

        with p.relay(ledger, responder) as (base, token, _):
            lead = fake_payload(script, 'orchestrator')
            status, body = http(base, token, lead)
            self.assertEqual(status, 200)
            self.assertIn(b'function_call_arguments.delta', body)
            self.assertIn(b'worker', body)
            self.assertEqual(http(base, token, fake_payload(script, 'worker'))[0], 200)
            self.assertEqual(http(base, token, fake_payload(script, 'scout'))[0], 400)
            self.assertEqual(http(base, token, lead)[0], 400)
        state = ledger.report()
        self.assertEqual([r['role'] for r in state['requests']], script.chain)
        self.assertEqual([r['model'] for r in state['requests']], [p.SOL, p.SOL, p.LUNA])
        self.assertEqual((state['calls'], state['known_tokens'], state['unsettled_calls'], state['rejected_calls']),
                         (3, 98, 1, 1))
        self.assertEqual(state['reserved_tokens'], p.RESERVATION)
        self.assertNotIn('tokens', state['requests'][-1])

    def test_relay_does_not_proxy_or_admit_unapproved_requests(self):
        for variant in ('wrong token', 'proxy', 'connect', 'hosted tool', 'remote model', 'stored response'):
            with self.subTest(variant=variant):
                ledger = p.Ledger(time.monotonic() + 5)
                script = unittest.mock.Mock(side_effect=AssertionError('unexpected dispatch'))
                with p.relay(ledger, script) as (base, token, _):
                    payload = dict(model=p.SOL, stream=True, input=[])
                    path, method = '/v1/responses', 'POST'
                    if variant == 'wrong token': token = 'not-the-probe-token'
                    if variant == 'proxy': path = 'http://remote.invalid/v1/responses'
                    if variant == 'connect': path, method = 'remote.invalid:443', 'CONNECT'
                    if variant == 'hosted tool': payload['tools'] = [{'type': 'web_search'}]
                    if variant == 'remote model': payload['model'] = 'other-model'
                    if variant == 'stored response': payload['store'] = True
                    status, body = http(base, token, payload, path, method)
                    self.assertGreaterEqual(status, 400)
                    self.assertNotIn(b'remote.invalid', body)
                script.assert_not_called()
                self.assertEqual(ledger.report()['calls'], 0)

    def test_proof_rejects_wrong_dispatch_result_or_session_parent(self):
        script = p.Script('design', False, {'design': 'lead context', 'luna-worker': 'worker context'},
                          GUIDANCE, False)
        lead = fake_payload(script, 'design')
        bad = copy.deepcopy(lead)
        bad['tools'][-1]['parameters']['required'] += ['model']
        with self.assertRaisesRegex(p.ProbeError, 'schema'):
            script(bad, {'id': 1, 'model': p.SOL})
        script(lead, {'id': 1, 'model': p.SOL})
        script(fake_payload(script, 'luna-worker'), {'id': 2, 'model': p.SOL})
        linked = fake_payload(script, 'design', child_id='ses_child', background=True)
        bad = copy.deepcopy(linked)
        bad['input'][-1]['call_id'] = 'wrong-call'
        with self.assertRaisesRegex(p.ProbeError, 'missing linked tool result'):
            script(bad, {'id': 3, 'model': p.SOL})
        script(linked, {'id': 3, 'model': p.SOL})
        exported = {'info': {'id': 'ses_child', 'parentID': 'ses_root'}, 'messages': [dict(
            type='assistant', agent='luna-worker', model={'providerID': p.FAKE, 'id': p.SOL},
            content=[dict(type='text', text=script.done['luna-worker'])])]}
        self.assertEqual(p.decode_export(exported, 'ses_child', 'ses_root', 'luna-worker', script)['parent_id'],
                         'ses_root')
        with self.assertRaisesRegex(p.ProbeError, 'parentage'):
            p.decode_export(exported, 'ses_child', 'ses_other', 'luna-worker', script)

    def test_intermediate_nested_notice_requires_linked_final_completion(self):
        script = p.Script('orchestrator', True, {role: f'unique {role} context' for role in p.EXPECTED},
                          GUIDANCE, False)

        def respond(role, index, **kwargs):
            return script(fake_payload(script, role, **kwargs), {'id': index, 'model': p.EXPECTED[role]})

        respond('orchestrator', 1)
        respond('worker', 2)
        respond('worker', 3, child_id='ses_scout')
        pending = dict(type='message', role='user', content=[dict(type='input_text', text=(
            '<background-result kind="subagent" sessionID="ses_worker" state="running" '
            'description="Check synthetic delegation">\nSynthetic child started.\n\n'
            'Background work still running:\n- subagent (scout, sessionID: ses_scout): '
            'Check synthetic delegation\n</background-result>'))])
        lead = fake_payload(script, 'orchestrator', child_id='ses_worker')
        lead['input'].insert(1, pending)
        script(lead, {'id': 4, 'model': p.SOL})
        self.assertNotIn('orchestrator', script.completed)
        respond('scout', 5)
        respond('worker', 6, child_id='ses_scout', background=True)
        final = fake_payload(script, 'orchestrator', child_id='ses_worker', background=True)
        final['input'].insert(1, pending)
        wrong = copy.deepcopy(final)
        wrong['input'][1]['content'][0]['text'] = pending['content'][0]['text'].replace('ses_scout', 'ses_other')
        with self.assertRaisesRegex(p.ProbeError, 'nested job changed session'):
            script(wrong, {'id': 7, 'model': p.SOL})
        script(final, {'id': 7, 'model': p.SOL})
        self.assertEqual(script.completed, set(script.chain))

    def test_handoff_probe_reports_sequential_siblings_and_shared_ledger(self):
        files = {p.PLUGIN: b'fixture plugin, never executed', 'scripts/playwright-cli.cjs': b'fixture runner'}
        pins = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
        worker = ('worker', 'ses_worker', True)
        verifier = ('verifier', 'ses_verifier', True)
        scripts = []
        real_relay = p.relay

        def capture_relay(ledger, script):
            scripts.append(script)
            return real_relay(ledger, script)

        def fake_run(args, *, env, **_):
            script = scripts[-1]
            if args[1] == '--version':
                return CompletedProcess(args, 0, b'opencode v2.5.1\n', b'')
            if args[1] == 'run':
                provider = json.loads(env['OPENCODE_CONFIG_CONTENT'])['providers'][p.FAKE]['settings']

                def ask(role, *links):
                    status, body = http(provider['baseURL'], provider['apiKey'], fake_payload(
                        script, role, links=links, browser=role == 'verifier'))
                    self.assertEqual(status, 200)
                    terminal = json.loads(body.decode().split('data: ')[-1])['response']['output'][0]
                    if terminal['type'] == 'function_call':
                        arguments = json.loads(terminal['arguments'])
                        self.assertEqual(set(arguments), {'agent', 'description', 'prompt'})
                        return arguments['agent']
                    return terminal['content'][0]['text']

                self.assertEqual(ask('orchestrator'), 'worker')
                self.assertEqual(ask('orchestrator', (*worker[:2], False)), p.WAITING)
                self.assertEqual(ask('worker'), script.done['worker'])
                self.assertEqual(ask('orchestrator', worker), 'verifier')
                self.assertEqual(ask('orchestrator', worker, (*verifier[:2], False)), p.WAITING)
                self.assertEqual(ask('verifier'), script.done['verifier'])
                self.assertEqual(ask('orchestrator', worker, verifier), script.done['orchestrator'])
                return CompletedProcess(args, 0, b'{"type":"text","sessionID":"ses_root"}\n', b'')

            self.assertEqual(args[1:4], ['session', 'export', '--standalone'])
            role, parent, model = {'ses_root': ('orchestrator', None, p.SOL),
                                   'ses_worker': ('worker', 'ses_root', p.SOL),
                                   'ses_verifier': ('verifier', verifier_parent, p.LUNA)}[args[-1]]
            content = [dict(type='text', text=script.done[role])]
            if role == 'orchestrator':
                for child, sid, _ in (worker, verifier):
                    content.append(dict(type='tool', name='subagent', id=script.calls[child], state=dict(
                        status='completed', metadata={'sessionID': sid}, input={'agent': child})))
            exported = dict(info=dict(id=args[-1], parentID=parent), messages=[dict(
                type='assistant', agent=role, model={'providerID': p.FAKE, 'id': model}, content=content)])
            return CompletedProcess(args, 0, json.dumps(exported).encode(), b'')

        with (tempfile.TemporaryDirectory() as directory, patch.object(p, 'PLUGIN_FILES', pins),
              patch.object(p, 'guard_managed'), patch.object(p, 'guard_parents'),
              patch.object(p, 'relay', side_effect=capture_relay), patch.object(p.subprocess, 'run', side_effect=fake_run)):
            root = Path(directory).resolve()
            binary, app = root / 'unused.exe', root / 'assembled'
            binary.touch()
            digest = workspace(app, 'orchestrator', 2, extra_files=files)
            verifier_parent = 'ses_root'
            result = p.probe(app, 'orchestrator', binary, root, expected_sha256=digest, handoff=True)
            self.assertNotIn('error', result)
            self.assertEqual(result['input_sha256'], digest)
            self.assertTrue(result['handoff'])
            self.assertEqual(result['sessions'][0]['delegated_session_ids'], ['ses_worker', 'ses_verifier'])
            self.assertEqual([(r['role'], r['parent_id'], r['browser_cli']) for r in result['sessions']],
                             [('orchestrator', None, False), ('worker', 'ses_root', False),
                              ('verifier', 'ses_root', True)])
            relay = result['relay']
            self.assertEqual((relay['calls'], relay['known_tokens'], relay['unsettled_calls']), (7, 343, 0))
            self.assertEqual([(r['role'], r['model']) for r in relay['requests']], [
                ('orchestrator', p.SOL), ('orchestrator', p.SOL), ('worker', p.SOL), ('orchestrator', p.SOL),
                ('orchestrator', p.SOL), ('verifier', p.LUNA), ('orchestrator', p.SOL),
            ])
            verifier_parent = 'ses_worker'
            rejected = p.probe(app, 'orchestrator', binary, root, expected_sha256=digest, handoff=True)
            self.assertEqual(rejected['error'], 'verifier: exported parentage does not match delegation result')
            self.assertNotIn('sessions', rejected)

    def test_handoff_requires_worker_completion_and_is_a_separate_challenger_mode(self):
        script = p.Script('orchestrator', False, {r: f'unique {r} context' for r in p.EXPECTED}, GUIDANCE,
                          True, handoff=True)
        script(fake_payload(script, 'orchestrator'), {'id': 1, 'model': p.SOL})
        with self.assertRaisesRegex(p.ProbeError, 'request before dispatch'):
            script(fake_payload(script, 'verifier', browser=True), {'id': 2, 'model': p.LUNA})
        with self.assertRaisesRegex(p.ProbeError, 'notice did not match a completed child'):
            script(fake_payload(script, 'orchestrator', child_id='ses_worker', background=True),
                   {'id': 3, 'model': p.SOL})
        for arm, nested in [('design', False), ('orchestrator', True)]:
            with self.subTest(arm=arm), self.assertRaisesRegex(p.ProbeError, 'invalid arm or probe mode'):
                p.probe(None, arm, None, None, nested, expected_sha256='a' * 64, handoff=True)


class ProbeSmoke(unittest.TestCase):
    def test_disposable_native_runtime(self):
        if SMOKE is None:
            self.skipTest('explicit --smoke binary and approved temp root required')
        cli, tmp = SMOKE
        for arm, nested in [('design', False), ('orchestrator', True)]:
            with tempfile.TemporaryDirectory(prefix='probe-dummy-', dir=tmp) as path:
                app = Path(path) / 'app'
                expected = workspace(app, arm, 2 if nested else None)
                result = p.probe(app, arm, cli, tmp, nested, expected_sha256=expected)
                print(json.dumps(result), flush=True)
                self.assertNotIn('error', result)
                self.assertEqual(result['input_sha256'], expected)
                roles = ['orchestrator', 'worker', 'scout'] if nested else ['design', 'luna-worker']
                self.assertEqual([row['role'] for row in result['sessions']], roles)
                self.assertEqual({row['role'] for row in result['relay']['requests']}, set(roles))
                self.assertEqual(result['relay']['unsettled_calls'], 0)


if __name__ == '__main__':
    if '--smoke' in sys.argv:
        index = sys.argv.index('--smoke')
        if len(sys.argv) < index + 3:
            sys.exit('--smoke requires an absolute native binary and approved temp root')
        SMOKE = tuple(map(Path, sys.argv[index+1:index+3]))
        del sys.argv[index:index+3]
    unittest.main()
