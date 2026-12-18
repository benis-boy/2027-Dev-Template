"""Local fake Responses only. Exercise concurrent Workers and a nested Scout."""
import json
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

from catalog import HERE, digest, frozen

sys.path.insert(0, str(HERE.parent))
import probe_arms as p

CLI_HASH = '721a50a74930e6a51b15b149e53d610bf3e6f85bad5f7db87ad357852f30a463'


def run(cli, tmp, files=None):
    p.require(cli.is_absolute() and digest(cli.read_bytes()) == CLI_HASH, 'expected local 2.6.1')
    deadline = time.monotonic() + 55
    ledger = p.Ledger(deadline)
    barrier = threading.Barrier(2)
    overlap = threading.Event()
    deliveries = set()
    surfaces = {}
    children = {'root': ['one', 'two'], 'one': ['leaf']}
    roles = dict(root='orchestrator', one='worker', two='worker', leaf='scout')

    def script(payload, row):
        users, system = p.request_context(payload)
        name = users[0].split('offline-unit-')[-1].strip()
        p.require(name in roles, 'unrecognized mock prompt')
        row['role'] = name
        p.require(row['model'] == p.EXPECTED[roles[name]], 'model mismatch')
        tools = {t['name']: t for t in payload['tools']}
        first = name not in surfaces
        surfaces[name] = dict(children=re.findall(r'^- ([a-z0-9-]+):', tools.get('subagent', {}).get('description', ''), re.M),
                              skills=re.findall(r'<id>([a-z-]+)</id>', system),
                              tools=sorted(tools))
        if first and name in ('one', 'two'):
            try:
                barrier.wait(4)
                overlap.set()
            except threading.BrokenBarrierError:
                pass
        sent = sum(item.get('type') == 'function_call_output' for item in payload['input'])
        jobs = children.get(name, [])
        if sent < len(jobs):
            child = jobs[sent]
            return p.response_events(row, arguments=dict(agent=roles[child], description='Offline dispatch test',
                                                         prompt='offline-unit-' + child))
        for child in jobs:
            if 'finished-' + child in '\n'.join(users[1:]):
                deliveries.add((name, child))
        complete = all((name, child) in deliveries for child in jobs)
        return p.response_events(row, text=('finished-' if complete else 'waiting-') + name)

    p.guard_managed()
    with tempfile.TemporaryDirectory(dir=tmp) as d:
        cwd = Path(d) / 'app'
        cwd.mkdir()
        p.guard_parents(cwd)
        for path, data in (files or frozen()).items():
            dest = cwd / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path.startswith('.opencode/agents/') or path.endswith('/opencode.json'):
                data = data.replace(b'github-copilot/', (p.FAKE + '/').encode())
            dest.write_bytes(data)
        with p.relay(ledger, script) as (base, token, errors):
            env = p.private_environment(Path(d) / 'home', p.overlay_for(base, token))
            result = p.cli_call(cli, ['run', '--standalone', '--format', 'json', '--title', 'Offline',
                                      '--agent', 'orchestrator', 'offline-unit-root'], cwd, env, deadline, [])
            print(json.dumps(dict(surfaces=surfaces, overlap=overlap.is_set(), deliveries=sorted(deliveries),
                                  calls=[r.get('role') for r in ledger.rows], exit=result.returncode,
                                  terminal=b'finished-root' in result.stdout, rejected=ledger.rejections,
                                  pending=ledger.report()['unsettled_calls'])))
            if errors:
                raise errors[0]
            p.require(result.returncode == 0 and b'finished-root' in result.stdout and len(deliveries) == 3
                      and overlap.is_set() and not ledger.report()['unsettled_calls'] and not ledger.rejections,
                      'incomplete mock run')


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
