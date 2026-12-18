"""Prepare one non-browser Design/Orchestrator development pair (offline by default).

Only --live may connect the native account. This is not a sandbox, scorer,
or hard billing cap. The native readiness watchdog cannot gate the first
request before hooks are installed or detect every possible hook bypass.
"""

import argparse
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import assemble_arm as assembly
import probe_arms as probe
from report_pair import ANSWER_FILE, MAX_ANSWER_BYTES, candidate_fingerprint, fingerprint
from stage_inputs import (CONFIG, FIXTURE, PROJECT, app_records, checked_destination, inventory, plain,
                          plain_directory_chain, verified_bytes, verified_control, write_new_tree)

ARCHIVE = PROJECT / FIXTURE
sys.path.insert(0, str(ARCHIVE))
try:
    import copilot
    import metrics
    from meter import MAX_INPUT, MAX_OUTPUT
finally:
    sys.path.pop(0)

ROOT = Path(r'D:\oc-orchestrator-probe-9f63c4d2')
BINARY_SHA = 'd0861603553b7c5d247c7ade3b012cfada9214fd3d12b48dc43c64299e33b049'
MODEL = f'{probe.NATIVE}/{probe.SOL}'
LIMITS = dict(usd=2.50, calls=20, seconds=180)
READY_SECONDS = 10
MAX_PROMPT = 8192
SECRET_LIKE = re.compile(
    r'-----BEGIN [^-\r\n]*PRIVATE KEY-----|\b(?:gh[pousr]_|github_pat_|sk-)[\w-]{12,}'
    r'|\bBearer\s+[\w.~+/=-]{8,}|\b(?:[\w-]*token|[\w-]*api[_-]?key|password|client[_-]?secret)'
    r'\s*["\']?\s*[:=]\s*["\']?[\w.~+/=-]{8,}|://[^/\s:@]+:[^/\s@]+@', re.IGNORECASE,
)
NON_ANSWER = re.compile(r'</?(?:background-result|system-reminder)\b|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]',
                        re.IGNORECASE)
require = probe.require


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def expected_records():
    """Use the same frozen inputs as the assembler, never its raw Design variant."""
    app = app_records(ARCHIVE)
    control = verified_control(PROJECT)
    shared = assembly.read_overlay(PROJECT, assembly.SHARED_SOURCES)
    patch = verified_bytes(PROJECT, {assembly.DESIGN_PATCH: assembly.DESIGN_PATCH_SHA}, 'adaptation')
    roles = {
        'design': assembly.replace_design_lines(control, patch[assembly.DESIGN_PATCH]),
        'orchestrator': ({CONFIG: assembly.challenger_config(control[CONFIG])}
                         | assembly.read_overlay(PROJECT, assembly.TREATMENT_SOURCES)),
    }
    return app, {arm: app | {path: sha(data) for path, data in (shared | roles[arm]).items()}
                 for arm in assembly.ARMS}


def local_file(path, label):
    require(path.is_absolute() and not path.drive.startswith('\\\\'), 'need absolute local file paths')
    plain_directory_chain(path.parent, label)
    plain(path, stat.S_ISREG, label)
    return path.resolve(strict=True)


def prepare(args):
    probe.guard_managed()
    probe.guard_parents(ROOT)
    root = ROOT.resolve(strict=True)
    output = checked_destination(PROJECT, args.output)
    require(output.parent == root, 'output must be a new direct child of the approved runtime base')
    cli = local_file(args.opencode, 'native binary')
    require(cli.suffix.casefold() == '.exe' and file_sha(cli) == BINARY_SHA,
            'native binary does not match the pinned OpenCode 2.5.1 Windows x64 digest')
    task = local_file(args.task, 'task')
    app_records_, arms = expected_records()
    files, hashes = {}, {}
    for arm, source, expected_sha in (('design', args.design, args.design_sha256),
                                      ('orchestrator', args.orchestrator, args.orchestrator_sha256)):
        probe.require_expected_sha256(expected_sha)
        probe.guard_parents(source)
        source = source.resolve(strict=True)
        require(not source.is_relative_to(PROJECT) and not task.is_relative_to(source)
                and not root.is_relative_to(source), 'assembly must be external and separate from task and runtime')
        records = arms[arm]
        require(fingerprint(records) == expected_sha, 'expected digest is not the selected canonical assembly')
        require(inventory(source) == records.keys(), 'assembly file inventory mismatch')
        size = 0
        for path in records:
            info = plain(source / path, stat.S_ISREG, 'assembly file')
            size += info.st_size
            require(info.st_nlink == 1 and size <= probe.MAX_COPY, 'assembly storage bound or hard link')
        # Hold only verified bytes so neither a reread nor runtime remapping can change the prompt context.
        files[arm] = verified_bytes(source, records, 'assembly')
        hashes[arm] = expected_sha
    with task.open('rb') as stream:
        prompt = stream.read(MAX_PROMPT + 1)
    require(0 < len(prompt) <= MAX_PROMPT and b'\x00' not in prompt, 'invalid task prompt size or NUL')
    text = prompt.decode('utf-8')
    plan = dict(arms=hashes, app_sha256=fingerprint(app_records_), task_sha256=sha(prompt),
                runtime=dict(version=probe.VERSION, architecture='windows-x64', sha256=BINARY_SHA),
                model=MODEL, limits=LIMITS.copy(),
                meter=dict(backend='native_copilot', plugin_sha256=file_sha(copilot.PLUGIN / 'index.ts'),
                           dollar_policy='stop_at_settled_usage', hard_billing_cap=False))
    return plan, files, text, cli, output


def native_config(cli, cwd, env, trace, limits, started_ms, depth):
    # Keep authored role definitions and depth. Disable auxiliary network surfaces and only admit native Copilot.
    common = dict(update='disable', warming=False, experimental=depth | {'machine_relays': False}, policies=[
        {'action': action, 'resource': '*', 'effect': 'deny'}
        for action in ('provider.use', 'integration.connect', 'mcp.use', 'websearch.use', 'experimental.server.pair')
    ] + [
        {'action': 'provider.use', 'resource': probe.NATIVE, 'effect': 'allow'},
        {'action': 'tool.use', 'resource': 'external_directory:*', 'effect': 'deny'},
    ])
    settings = copilot.connect(str(cli), cwd, env, common, trace, limits, MAX_INPUT, MAX_OUTPUT, started_ms)
    plugins = settings['plugins']
    require(len(plugins) == 1 and all(plugins[0]['options'].get(k) == v for k, v in limits.items()),
            'native meter plugin does not bind the planned limits')
    # Inline experimental wins over the entire project object; retain the assembled depth above.
    return env | {'OPENCODE_CONFIG_CONTENT': json.dumps(settings)}


def meter_header(trace):
    if not trace.exists():
        return False
    with trace.open('rb') as stream:
        first, second = stream.readline(4096), stream.readline(4096)
    if not second.endswith(b'\n'):
        return False
    init, ready = json.loads(first), json.loads(second)
    require(init.get('event') == 'initialized' and type(init.get('pid')) is int and init['pid'] > 0
            and ready == {'event': 'ready'}, 'invalid meter readiness evidence')
    return True


def kill_tree(process, env):
    if os.name == 'nt':
        try:
            subprocess.run([str(Path(env['SystemRoot']) / 'System32/taskkill.exe'), '/F', '/T', '/PID',
                            str(process.pid)], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, check=False, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()
    process.wait()


def run_native(command, cwd, env, events, trace, deadline):
    """Same standalone process style as the archive, with a meter startup watchdog."""
    options = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt'
               else {'start_new_session': True})
    if time.monotonic() >= deadline:
        return None, 'time_limit'
    ready_by = min(deadline, time.monotonic() + READY_SECONDS)
    with events.open('xb') as stdout, subprocess.Popen(
        command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=subprocess.DEVNULL, **options
    ) as process:
        stop = None
        try:
            while process.poll() is None:
                now = time.monotonic()
                if now >= ready_by and not meter_header(trace):
                    stop = 'meter_not_ready'
                    break
                if now >= deadline:
                    stop = 'time_limit'
                    break
                try:
                    process.wait(timeout=min(.1, deadline - now))
                except subprocess.TimeoutExpired:
                    pass
        except (OSError, ValueError, AttributeError):
            stop = 'meter_not_ready'
        except KeyboardInterrupt:
            stop = 'interrupted'
        finally:
            if process.poll() is None:
                kill_tree(process, env)
        return process.returncode, stop


def session_id(value):
    return isinstance(value, str) and probe.SESSION_ID.fullmatch(value) is not None


def meter_evidence(trace):
    # Retain known rows even after a truncated or malformed trace. Do not equate missing coverage with zero cost.
    ready, intact, admitted, settled, rejections = False, True, {}, set(), Counter()
    try:
        ready = meter_header(trace)
    except (ValueError, AttributeError):
        intact = False
    if trace.exists():
        for index, line in enumerate(trace.read_bytes().splitlines(keepends=True)):
            try:
                event = json.loads(line)
                require(line.endswith(b'\n'), 'truncated trace')
                kind = event['event']
                if index < 2 and kind in ('initialized', 'ready'):
                    continue
                if kind == 'admitted':
                    key = event['id']
                    require(type(key) is int and key == len(admitted) + 1 and session_id(event['session_id'])
                            and event['model'] in copilot.RATES_WITH_WRITES and event['provider'] == probe.NATIVE,
                            'invalid admission')
                    admitted[key] = {k: event[k] for k in ('id', 'session_id', 'model', 'provider')}
                elif kind == 'settled':
                    key = event['id']
                    # Calculate known cost using integer nano-dollars to preserve exact archive trace units.
                    cost = event['usage_usd']
                    require(type(key) is int and key in admitted and key not in settled
                            and type(cost) in (float, int) and 0 <= cost <= (2**53 - 1) / 1e9, 'invalid settlement')
                    tokens = {field: event[field] for field in ('input_tokens', 'cached_input_tokens',
                                                                'cache_write_tokens', 'output_tokens')}
                    require(all(type(value) is int and value >= 0 for value in tokens.values()), 'invalid usage')
                    admitted[key].update(tokens, usage_usd=cost)
                    settled.add(key)
                elif kind == 'rejected':
                    reason = event['reason']
                    require(reason in {'dollar_limit', 'time_limit', 'call_limit', 'unsupported_request',
                                       'unsettled_request', 'unobserved_request', 'unsupported_transport',
                                       'unexpected_output_usage'}, 'unknown rejection')
                    rejections[reason] += 1
                else:
                    intact = False
            except (ValueError, KeyError, TypeError, OverflowError):
                intact = False
    rows = [row | {'status': 'settled' if key in settled else 'unsettled'} for key, row in admitted.items()]
    return dict(ready=ready, intact=intact, requests=rows, calls=len(rows), settled_terminal_calls=len(settled),
                observed_unsettled_calls=len(rows) - len(settled), admission_rejections=dict(rejections),
                known_usage_usd=(sum(round(row['usage_usd'] * 1_000_000_000) for row in rows
                                     if row['status'] == 'settled') / 1_000_000_000 if settled else None))


def delegation_evidence(arm, records, root, observed):
    """Observed tool dispatches, not child outcomes or an exhaustive session tree."""
    dispatches, linked_ids, parents = [], set(), {}
    for event in records:
        part = event.get('part')
        if event['type'] != 'tool_use' or not isinstance(part, dict) or part.get('tool') not in ('subagent', 'task'):
            continue
        state = part.get('state')
        state = state if isinstance(state, dict) else {}
        metadata = state.get('metadata')
        # V2.5.1 noninteractive.ts wraps tool metadata on live success and
        # reconciliation. Also recognize the original direct metadata shape.
        ids = set()
        if isinstance(metadata, dict):
            for fields in (metadata, metadata.get('metadata')):
                if isinstance(fields, dict) and session_id(fields.get('sessionID')):
                    ids.add(fields['sessionID'])
        linked_ids.update(ids)
        if part['tool'] != 'subagent':  # Legacy task metadata remains accounting evidence only.
            continue
        parent = event.get('sessionID')
        trusted_parent = session_id(parent) and part.get('sessionID') == parent
        tool_input = state.get('input')
        agent = tool_input.get('agent') if isinstance(tool_input, dict) else None
        status = state.get('status')
        child = next(iter(ids)) if len(ids) == 1 else None
        ambiguous = not trusted_parent or len(ids) > 1 or (child is not None and child in (root, parent))
        if child is not None and not ambiguous:
            parents.setdefault(child, set()).add(parent)
        dispatches.append((dict(parent_session_id=parent if trusted_parent else None,
                                requested_agent=agent if isinstance(agent, str) and agent in probe.ROLES[arm] else None,
                                tool_status=status if status in ('completed', 'error') else 'unknown'),
                           child, ambiguous))

    attributed, rows = set(), []
    for row, child, ambiguous in dispatches:
        if ambiguous or len(parents.get(child, ())) > 1:
            child, evidence = None, 'ambiguous'
        elif child is None:
            evidence = 'missing'
        else:
            evidence = 'metered' if child in observed else 'unmetered'
            if evidence == 'metered' and row['requested_agent'] and row['tool_status'] == 'completed':
                attributed.add(child)
        rows.append(row | dict(child_session_id=child, child_evidence=evidence))
    return dict(dispatches=rows, unattributed_metered_session_ids=sorted(set(observed) - attributed - {root})), linked_ids


def disposition(arm, trace, records, malformed, exit_code, stop):
    ledger = meter_evidence(trace)
    root = next((e['sessionID'] for e in records if session_id(e.get('sessionID'))), None)
    steps = Counter(e.get('sessionID') for e in records if e['type'] == 'step_finish'
                    and session_id(e.get('sessionID')))
    sessions = {e['sessionID'] for e in records if session_id(e.get('sessionID'))}
    rows = ledger['requests']
    observed = Counter(row['session_id'] for row in rows)
    role_handoffs, linked_ids = delegation_evidence(arm, records, root, observed)
    sessions.update(linked_ids)
    rejections = ledger['admission_rejections']
    failure_rejection = set(rejections) - {'dollar_limit', 'time_limit', 'call_limit'}
    coverage = bool(ledger['ready'] and ledger['intact'] and root in observed and not malformed
                    and sessions <= observed.keys() and all(observed[s] >= n for s, n in steps.items())
                    and ledger['calls'] <= LIMITS['calls'] and not failure_rejection
                    and all(row['model'] == probe.SOL for row in rows if row['session_id'] == root))
    accounted = coverage and not ledger['observed_unsettled_calls']
    finishes = [e['part'].get('reason') for e in records if e['type'] == 'step_finish'
                and e.get('sessionID') == root and isinstance(e.get('part'), dict)]
    cli_clean = exit_code == 0 and finishes[-1:] == ['stop'] and not any(e['type'] == 'error' for e in records)
    reason = stop or next(iter(rejections), None)
    status = ('completed_ungraded' if accounted and cli_clean and not reason else
              'stopped' if reason in {'dollar_limit', 'time_limit', 'call_limit', 'interrupted'} else 'failed')
    return dict(arm=arm, status=status, acceptance='not_evaluated', cli_exit_code=exit_code,
                stop_reason=reason or ('incomplete_meter_evidence' if not accounted else
                                       'cli_not_clean' if not cli_clean else None),
                metering_complete=accounted, unknown_terminal_calls=ledger['observed_unsettled_calls'] if coverage else None,
                root_session_id=root, session_ids=sorted(sessions | observed.keys()), malformed_cli_lines=malformed,
                meter=ledger, role_handoffs=role_handoffs)


def write_answer(folder, records, root, prompt):
    # V2.5.1 packages/cli/src/run/noninteractive.ts emits text suffixes with
    # part.type/sessionID/messageID/text, and step_finish with the same messageID.
    # Reassemble one message, preferring the final stop step over earlier progress.
    messages = {}
    final = None
    for event in records:
        part = event.get('part')
        if not root or event.get('sessionID') != root or not isinstance(part, dict) or part.get('sessionID') != root:
            continue
        message = part.get('messageID')
        if not isinstance(message, str) or not message:
            continue
        if event['type'] == 'text' and part.get('type') == 'text' and isinstance(part.get('text'), str):
            messages.setdefault(message, []).append(part['text'])
        elif event['type'] == 'step_finish' and part.get('type') == 'step-finish' and part.get('reason') == 'stop':
            final = message
    text = ''.join(messages.get(final or next(reversed(messages), None), ()))
    if not text.strip():
        return {'status': 'missing'}
    # Refuse the whole artifact on obvious accidental disclosure, including an exact task echo.
    # This is deliberately not a sanitizer or authorization to publish model output.
    normalized_prompt = prompt.replace('\r\n', '\n').strip()
    if (SECRET_LIKE.search(text) or NON_ANSWER.search(text)
            or (normalized_prompt and normalized_prompt in text.replace('\r\n', '\n'))):
        return {'status': 'withheld'}
    try:
        data = text.encode('utf-8')
    except UnicodeEncodeError:
        return {'status': 'withheld'}
    truncated = len(data) > MAX_ANSWER_BYTES
    if truncated:
        data = data[:MAX_ANSWER_BYTES].decode('utf-8', errors='ignore').encode('utf-8')
    with (folder / ANSWER_FILE).open('xb') as stream:
        stream.write(data)
    return dict(status='truncated' if truncated else 'captured', file=ANSWER_FILE, bytes=len(data), sha256=sha(data))


def attempt(plan, arm, files, prompt, cli, folder):
    started, started_ms = time.monotonic(), time.time_ns() // 1_000_000
    deadline = started + plan['limits']['seconds']
    folder.mkdir()
    cwd = folder / 'candidate'
    exit_code, stop, launched = None, None, None
    # Credentials, live trace and raw CLI output are temporary siblings of the output, not artifacts.
    with tempfile.TemporaryDirectory(prefix='pilot-private-', dir=folder.parent.parent) as temp:
        home = Path(temp)
        trace, events = home / 'meter.jsonl', home / 'cli.jsonl'
        try:
            write_new_tree(cwd, files.items())
            probe.guard_parents(cwd)
            env = probe.private_environment(home)
            # The blank model catalog in the scripted probe is for its fake provider only.
            del env['OPENCODE_MODELS_PATH'], env['OPENCODE_DISABLE_MODELS_FETCH']
            require(file_sha(cli) == plan['runtime']['sha256']
                    and file_sha(copilot.PLUGIN / 'index.ts') == plan['meter']['plugin_sha256'],
                    'runtime inputs changed after planning')
            env = native_config(cli, cwd, env, trace, plan['limits'], started_ms,
                                json.loads(files[CONFIG]).get('experimental', {}))
            command = [str(cli), 'run', '--standalone', '--format', 'json', '--archived', '--auto',
                       '--model', plan['model'], '--agent', arm, '--title', 'Development pilot', '--', prompt]
            launched = time.monotonic()
            exit_code, stop = run_native(command, cwd, env, events, trace, deadline)
        except (OSError, ValueError, subprocess.SubprocessError, assembly.IncompleteOutput) as exc:
            stop = f'runner_error:{type(exc).__name__}'  # No subprocess output or command arguments.
        except KeyboardInterrupt:
            stop = 'interrupted'
        ended = time.monotonic()
        records, malformed = [], 0
        try:
            records, malformed = metrics.read_events(events)
            result = disposition(arm, trace, records, malformed, exit_code, stop)
        except OSError:
            result = dict(arm=arm, status='failed', acceptance='not_evaluated', cli_exit_code=exit_code,
                          stop_reason=stop or 'evidence_io_error', metering_complete=False,
                          unknown_terminal_calls=None, meter=None, session_ids=[], role_handoffs=None)
        result['elapsed_seconds'] = round(ended - started, 3)
        result['phase_seconds'] = dict(preparation=round((launched or ended) - started, 3),
                                       cli=round(ended - launched, 3) if launched is not None else None)
        try:
            result['answer'] = write_answer(folder, records, result.get('root_session_id'), prompt)
        except OSError:
            result['answer'] = {'status': 'artifact_io_error'}
        try:
            result['candidate_sha256'] = candidate_fingerprint(cwd)
        except (OSError, ValueError):
            # Unreadable or non-plain deliverables do not erase observed execution/spend.
            result['candidate_sha256'] = None
        metrics.write_json(folder / 'result.json', result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('design', 'orchestrator', 'task', 'opencode', 'output'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    for arm in assembly.ARMS:
        parser.add_argument(f'--{arm}-sha256', required=True)
    parser.add_argument('--first', choices=assembly.ARMS, default='design', help='arm to run first (default: design)')
    parser.add_argument('--live', action='store_true', help='connect and incur provider usage; separate approval required')
    args = parser.parse_args(argv)
    try:
        plan, files, prompt, cli, output = prepare(args)
        plan['order'] = [args.first] + [arm for arm in assembly.ARMS if arm != args.first]
        if not args.live:
            print(json.dumps(plan, indent=2))
            return 0
        output.mkdir()
        metrics.write_json(output / 'plan.json', plan)
        results = {}
        for arm in plan['order']:
            result = attempt(plan, arm, files[arm], prompt, cli, output / arm)
            results[arm] = result['status']
            if not result['metering_complete'] or result['status'] == 'failed' or result['stop_reason'] == 'interrupted':
                break
        for arm in plan['order']:
            results.setdefault(arm, 'not_started')
        metrics.write_json(output / 'pair.json', results)
        print(json.dumps(results, indent=2))
        return int(any(status != 'completed_ungraded' for status in results.values()))
    except probe.ProbeError as exc:
        parser.exit(1, f'pilot refused: {exc}\n')
    except (OSError, ValueError) as exc:
        parser.exit(1, f'pilot path or input failure ({type(exc).__name__})\n')


if __name__ == '__main__':
    sys.exit(main())
