"""Design follow-up. Offline by default. Never overwrite or retry a measured attempt."""
import argparse
import csv
import json
import subprocess
import tempfile
import time
from pathlib import Path

import trial
import design_inputs
from report import row
from trial import CLI, CLI_HASH, HERE, TEMP, digest, p, pilot

ORDER = 'DEFKLMPQ'
RESULTS = TEMP / 'design-merge-04072-followup'
RESEARCH = HERE.parents[2] / 'research/orchestrator-iterations'


def fingerprint(files):
    return digest(json.dumps({k: digest(v) for k, v in files.items()}, sort_keys=True).encode())


def prepare(task, reference):
    prompt = (HERE / 'prompts' / f'{task}.txt').read_text(encoding='utf8').strip().encode()
    old = trial.inputs('Merge-04-07.2', task)
    files = design_inputs.inputs(task)
    def app(bundle):
        return {k: v for k, v in bundle.items() if not k.startswith('.opencode/')}
    p.require(app(old) == app(files) and app(files), 'different application projection')
    p.require(fingerprint(old) == reference['inputs'] and reference['settled'] == 'True', 'reference drift')
    meter = pilot.file_sha(pilot.copilot.PLUGIN / 'index.ts')
    p.require(pilot.file_sha(CLI) == CLI_HASH == reference['runtime'] and meter == reference['meter']
              and digest(prompt) == reference['prompt'], 'runtime, meter or prompt drift')
    limits = dict(usd=5, calls=16 if task in 'DE' else 36, seconds=110 if task in 'DEP' else 200)
    sources = [Path(__file__), Path(design_inputs.__file__), Path(trial.__file__), Path(pilot.__file__)]
    plan = dict(arm='design', task=task, limits=limits, cli=CLI_HASH, meter=meter,
                runner=fingerprint({f.name: f.read_bytes() for f in sources}),
                prompt=digest(prompt), inputs=fingerprint(files), application=fingerprint(app(files)))
    return plan, files, prompt


def smoke(files):
    """Exercise actual Design -> Luna Worker dispatch locally before any native attempt."""
    deadline = time.monotonic() + 55
    ledger = p.Ledger(deadline)
    seen = set()

    def script(payload, event):
        users, system = p.request_context(payload)
        role = 'luna-worker' if 'offline-child' in users[0] else 'design'
        names = {tool['name'] for tool in payload['tools']}
        p.require(event['model'] == p.EXPECTED[role] and {'read', 'grep', 'glob'} <= names,
                  'model or file tool mismatch')
        p.require(not names.intersection({'shell', 'bash', 'webfetch', 'websearch', 'browser_cli'}),
                  'unexpected execution or network surface')
        if role not in seen:
            print(role, sorted(names), 'goal skill:', '<id>goal-oriented-design</id>' in system)
            seen.add(role)
            if role == 'design':
                p.require('subagent' in names and '<id>goal-oriented-design</id>' in system, 'missing route')
                return p.response_events(event, arguments=dict(agent='luna-worker', description='Offline dispatch',
                                                                prompt='offline-child'))
        if role == 'luna-worker':
            return p.response_events(event, text='child-complete')
        return p.response_events(event, text='root-complete' if 'child-complete' in '\n'.join(users[1:]) else 'waiting')

    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        home = Path(tmp)
        cwd = home / 'app'
        pilot.write_new_tree(cwd, ((k, v.replace(b'github-copilot/', (p.FAKE + '/').encode())
                                    if k.startswith('.opencode/agents/') or k == pilot.CONFIG else v)
                                   for k, v in files.items()))
        p.guard_parents(cwd)
        with p.relay(ledger, script) as (base, token, errors):
            env = p.private_environment(home / 'home', p.overlay_for(base, token))
            proc = p.cli_call(CLI, ['run', '--standalone', '--format', 'json', '--title', 'Offline',
                                    '--agent', 'design', 'offline-root'], cwd, env, deadline, [])
            if errors:
                raise errors[0]
            p.require(proc.returncode == 0 and b'root-complete' in proc.stdout and len(seen) == 2
                      and not ledger.report()['unsettled_calls'] and not ledger.rejections, 'mock failed')


def measured(plan, files, prompt):
    task, limits = plan['task'], plan['limits']
    out = RESULTS / f'design-{task}'
    out.mkdir()
    (out / 'plan.json').write_text(json.dumps(plan))
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        home = Path(tmp)
        cwd = home / 'app'
        pilot.write_new_tree(cwd, files.items())
        p.guard_parents(cwd)
        env = p.private_environment(home)
        del env['OPENCODE_MODELS_PATH'], env['OPENCODE_DISABLE_MODELS_FETCH']
        trace = out / 'meter.jsonl'
        env = pilot.native_config(CLI, cwd, env, trace, limits, time.time_ns() // 1000000, {})
        cmd = [CLI, 'run', '--standalone', '--format', 'json', '--archived', '--model', pilot.MODEL,
               '--agent', 'design', '--title', 'Development']
        began = time.monotonic()
        with (out / 'events.jsonl').open('xb') as stream, subprocess.Popen(
                cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=stream, stderr=subprocess.DEVNULL) as proc:
            try:
                proc.stdin.write(prompt)
                proc.stdin.close()
                while proc.poll() is None:
                    elapsed = time.monotonic() - began
                    if elapsed > limits['seconds'] + (90 if task == 'P' else 0) or (
                            elapsed > 10 and not pilot.meter_header(trace)):
                        break
                    time.sleep(.1)
            finally:
                if proc.poll() is None:
                    pilot.kill_tree(proc, env)
        end = time.monotonic()
        ledger = pilot.meter_evidence(trace)
        result = dict(seconds=round(end-start, 3), cli_seconds=round(end-began, 3), exit=proc.returncode,
                      ledger=ledger)
        record = out / 'result.json'
        record.write_text(json.dumps(result))
        result['sessions'] = trial.evidence(env, cwd, ledger)
        result['changes'] = sorted(k for k in pilot.inventory(cwd) | set(files)
                                   if not (cwd/k).is_file() or files.get(k) != (cwd/k).read_bytes())
        for k in result['changes']:
            if (cwd/k).is_file():
                dest = out / 'candidate' / k
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes((cwd/k).read_bytes())
        record.write_text(json.dumps(result))
        summary = row(out)
        print(task, summary['requests'], summary['known_usd'], summary['stops'], summary['settled'], flush=True)
        p.require(summary['settled'] and summary['hierarchy'].startswith('root>design')
                  and not set(ledger['admission_rejections']) - {'time_limit', 'dollar_limit', 'call_limit'}
                  and (not proc.returncode or ledger['admission_rejections']), 'accounting or infrastructure block')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    p.guard_managed()
    with (RESEARCH / 'merge-trials.csv').open(newline='') as f:
        refs = {r['task']: r for r in csv.DictReader(f) if r['arm'] == 'Merge-04-07.2'}
    plans = {t: prepare(t, refs[t])[0] for t in ORDER}
    print('Plan SHA256:', digest(json.dumps(plans, sort_keys=True).encode()), flush=True)
    smoke(design_inputs.inputs('D'))
    if args.live:
        RESULTS.mkdir()
        (RESULTS / 'schedule.json').write_text(json.dumps(plans))
        for task in ORDER:
            attempt = prepare(task, refs[task])
            p.require(attempt[0] == plans[task], 'plan changed')
            measured(*attempt)


if __name__ == '__main__':
    main()
