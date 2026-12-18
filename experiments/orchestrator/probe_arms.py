"""Exercise OpenCode 2.5.1 delegation with scripted Responses, never inference.

Run against a trusted, already assembled disposable app outside the repository.
Supply the expected SHA-256 from the trusted assembly record, not from the
candidate under probe. The digest covers the raw authored files and inventory.
Only the provider namespace is remapped in the private copy; permissions and
depth are not repaired. No browser tool is called. This is not a scored run,
native Copilot metering, an OS network/filesystem sandbox, or evaluator isolation.
"""

import argparse
import ctypes
import hashlib
import hmac
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from stage_inputs import FIXTURE, PROJECT, SHA256, plain, plain_directory_chain, safe_component, unique_records


VERSION = '2.5.1'  # upstream tag commit d98c6c183c72d0f9aa66108721b2a27c04936df2
SOL, LUNA = 'gpt-6.2-sol', 'gpt-6-luna'
NATIVE, FAKE = 'github-copilot', 'scripted-probe'
DESIGN_ROLES = {'agent-maintainer', 'frontend-tester', 'heavy-subagent',
                'luna-reviewer', 'luna-scout', 'luna-worker'}
ROLES = {'design': DESIGN_ROLES, 'orchestrator': {'scout', 'worker', 'verifier'}}
# V2 advertises by role permissions, not by whether the depth guard would
# allow a further delegation. Design's luna-worker inherits wildcard access.
ADVERTISED = ROLES | {'luna-worker': DESIGN_ROLES, 'worker': {'scout'}, 'verifier': {'scout'}}
MODELS = {SOL, LUNA, 'gpt-6.2-astra', 'gpt-6.1-sol'}
EXPECTED = {'design': SOL, 'orchestrator': SOL, 'luna-worker': SOL, 'worker': SOL,
            'scout': LUNA, 'verifier': LUNA}
SESSION_ID = re.compile(r'ses_[a-zA-Z0-9]+')
CHILD_PREFIX = 'You are a subagent spawned by another session.\n'
DESCRIPTION = 'Check synthetic delegation'
WAITING = 'Synthetic child started.'
MAX_BODY = 2 * 1024 * 1024
MAX_FILES, MAX_COPY = 10_000, 256 * 1024 * 1024
STEP_LIMIT, RESERVATION, TOKEN_LIMIT = 12, 128_512, 3 * 128_512
CAPTURE_SECONDS, TOTAL_SECONDS = 30, 150
CONFIG = '.opencode/opencode.json'
PLUGIN = '.opencode/plugins/browser-cli/index.ts'
PLUGIN_FILES = {
    PLUGIN: 'b1aa2d0e5ae74371a07bc95c9603a3e08c3980cde049b12606c6cfe0ab04185f',
    'scripts/playwright-cli.cjs': '5cef250cbcf4a76aab7ca497f8757b559d6dd2e30b422f94d0ed12e9419cdfa3',
}
AMBIENT = {'.opencode', '.agents', '.claude', 'opencode.json', 'opencode.jsonc', 'agents.md',
           'claude.md', '.git', '.mcp.json', 'mcp.json', '.env', 'bunfig.toml', 'node_modules',
           '.npmrc', '.netrc', '.gitconfig'}
EXPOSURE = {'benchmark', 'benchmark-failed', 'benchmark-failed2', 'tasks', 'rubrics', 'evaluator',
            'session-dump.json', 'events.jsonl', 'auth.json', 'credentials.json'}
KEYS = {'$schema', 'default_agent', 'model', 'permissions', 'agents', 'experimental'}


class ProbeError(ValueError):
    """Fixed, sanitized error; never format a provider payload or CLI output into it."""


def require(condition, reason):
    if not condition:
        raise ProbeError(reason)


def absent(path):
    # lexists swallows access failures; these checks must not.
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


def windows_directory():
    buf = ctypes.create_unicode_buffer(32768)
    size = ctypes.windll.kernel32.GetSystemWindowsDirectoryW(buf, len(buf))
    require(0 < size < len(buf), 'cannot locate the Windows managed configuration root')
    return Path(buf.value)


def guard_managed():
    if os.name == 'nt':
        locations = (Path(windows_directory().anchor) / 'ProgramData' / 'opencode',)
    elif sys.platform == 'darwin':
        # Refuse the managed preferences directory rather than consult host user data.
        locations = (Path('/Library/Application Support/opencode'), Path('/Library/Managed Preferences'))
    else:
        locations = (Path('/etc/opencode'),)
    require(all(map(absent, locations)), 'managed OpenCode config may be present; refusing to run')


def guard_parents(path):
    require(path.is_absolute() and not path.drive.startswith('\\\\'), 'need an absolute local path')
    plain_directory_chain(path, 'probe directory')
    for folder in path.resolve(strict=True).parents:
        require(not any(item.name.casefold() in AMBIENT or item.name.casefold().startswith('.env.')
                        for item in folder.iterdir()),
                'ambient configuration or instructions in an ancestor directory')


def private_environment(home, overlay=None):
    # Never enumerate/copy host credentials or inherit PATH, proxies, execution flags or git config.
    dirs = {key: home / folder for key, folder in {
        'XDG_CONFIG_HOME': 'config', 'XDG_DATA_HOME': 'data', 'XDG_STATE_HOME': 'state',
        'XDG_CACHE_HOME': 'cache', 'APPDATA': 'roaming', 'LOCALAPPDATA': 'local', 'TEMP': 'temp',
    }.items()}
    for path in dirs.values():
        path.mkdir(parents=True, exist_ok=True)
    catalog = home / 'models.json'
    catalog.write_text('{}', encoding='ascii')
    win = windows_directory() if os.name == 'nt' else None
    system = {'SystemRoot': str(win)} if win else {}
    return system | {key: str(path) for key, path in dirs.items()} | {
        'HOME': str(home), 'USERPROFILE': str(home), 'OPENCODE_TEST_HOME': str(home),
        'TMPDIR': str(dirs['TEMP']), 'TMP': str(dirs['TEMP']),
        'PATH': str(win / 'System32') if win else os.defpath,
        # Defense in depth for proxy-aware HTTP only: any non-loopback HTTP(S)
        # goes to our authenticated server, which rejects absolute/proxy paths.
        **({key: overlay['providers'][FAKE]['settings']['baseURL'].removesuffix('/v1')
            for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY')} | {'NO_PROXY': '127.0.0.1'}
           if overlay is not None else {}),
        'OPENCODE_DISABLE_MODELS_FETCH': '1', 'OPENCODE_MODELS_PATH': str(catalog),
        'OPENCODE_DISABLE_CLAUDE_CODE': '1', 'OPENCODE_DISABLE_FILEWATCHER': '1',
        'OPENCODE_DISABLE_FFF': '1', 'GIT_CONFIG_NOSYSTEM': '1',
        'GIT_CONFIG_GLOBAL': os.devnull, 'NO_COLOR': '1',
    } | ({'OPENCODE_CONFIG_CONTENT': json.dumps(overlay)} if overlay is not None else {})


def overlay_for(base, token):
    require(re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}/v1', base) is not None
            and int(base.split(':')[-1].split('/')[0]) <= 65535, 'relay address is not literal loopback')
    return {
        'providers': {FAKE: {
            'name': 'Offline scripted probe', 'package': '@opencode/ai/providers/openai-compatible/responses',
            'settings': {'baseURL': base, 'apiKey': token, 'transport': 'http', 'timeout': 8000},
            'models': {model: {'name': model, 'capabilities': {'tools': True},
                               'limit': {'context': 128_000, 'output': 512}}
                       for model in sorted(MODELS)},
        }},
        'policies': [{'action': action, 'resource': '*', 'effect': 'deny'}
                     for action in ('provider.use', 'integration.connect', 'integration.use',
                                    'mcp.use', 'websearch.use', 'experimental.server.pair')] + [
                     # V2 also applies integration.use to configured providers by
                     # their own ID when they have no supplying integration.
                     {'action': action, 'resource': FAKE, 'effect': 'allow'}
                     for action in ('provider.use', 'integration.use')],
    }


def remap(value):
    require(isinstance(value, str) and value in {f'{NATIVE}/{model}' for model in MODELS},
            'unsupported model/provider selection in assembly')
    return FAKE + value[len(NATIVE):]


def read_config(data, arm):
    config = json.loads(data, object_pairs_hook=unique_records)
    require(isinstance(config, dict) and config.keys() <= KEYS, 'unsupported assembly configuration keys')
    require(config.get('default_agent') == arm and config.get('model') == NATIVE + '/' + SOL,
            'unexpected assembly lead or default model')
    require(config.get('$schema', 'https://opencode.ai/config.json') == 'https://opencode.ai/config.json',
            'unexpected schema reference')
    require(b'{file:' not in data and b'{env:' not in data, 'configuration substitutions are not permitted')
    exp, agents = config.get('experimental', {}), config.get('agents', {})
    require(isinstance(exp, dict) and exp.keys() <= {'subagent_depth'}, 'unsupported runtime settings in assembly')
    require(isinstance(agents, dict), 'invalid agent config')
    for item in agents.values():
        require(isinstance(item, dict) and item.keys() <= {'disabled', 'permissions'},
                'unsupported inline agent overrides')
    config['model'] = remap(config['model'])
    # Config.latest selects the entire experimental object. Preserve depth
    # in that object, rather than shadowing it with an inline experimental entry.
    config['experimental'] = exp | {'machine_relays': False}
    return config


def read_agent(data, role):
    text = data.decode('utf-8').replace('\r\n', '\n')
    match = re.fullmatch(r'---\n(.*?)\n---\n(.*)', text, re.S)
    require(match is not None and '{file:' not in text and '{env:' not in text,
            'invalid or substituting agent definition')
    headers, body = match.groups()
    fields = re.findall(r'^([a-zA-Z_\-]+):.*$', headers, re.M)
    require(len(fields) == len(set(fields)) and set(fields) <= {
            'description', 'mode', 'model', 'color', 'permissions'}, 'unsupported agent definition fields')
    model = re.findall(r'^model: ([^\s]+)$', headers, re.M)
    require(len(model) == 1 and (role not in EXPECTED or model[0] == NATIVE + '/' + EXPECTED[role]),
            'unexpected assembly agent model')
    # Exact textual substitution in one line; leave all policy and prompt bytes alone.
    old = ('\nmodel: ' + model[0]).encode()
    require(data.count(old) == 1, 'noncanonical model line in agent definition')
    first = next((line for line in body.splitlines() if line.strip()), '')
    require(bool(first), 'agent prompt has no observable context')
    return data.replace(old, ('\nmodel: ' + remap(model[0])).encode(), 1), first


def allowed_path(relative):
    if f'/{FIXTURE}/' in f'/{relative.casefold()}/':
        return False
    parts = relative.casefold().split('/')
    if any(part in EXPOSURE or part.startswith('.env') or part.endswith(('.pem', '.key')) for part in parts):
        return False
    if parts[0] != '.opencode':
        return relative == 'AGENTS.md' or not (set(parts) & AMBIENT)
    return (relative == CONFIG or relative == PLUGIN
            or (len(parts) == 3 and parts[1] == 'agents' and parts[-1].endswith('.md'))
            or (len(parts) >= 4 and parts[1] == 'skills' and parts[-1].endswith('.md')))


def require_expected_sha256(expected_sha256):
    require(isinstance(expected_sha256, str) and SHA256.fullmatch(expected_sha256),
            'expected assembly SHA-256 must be 64 lowercase hexadecimal characters')


def copy_input(app, dest, arm, *, expected_sha256):
    """Verify the raw snapshot before parsing or remapping its runtime inputs."""
    require_expected_sha256(expected_sha256)
    count, size, seen, records = 0, 0, set(), {}
    for root, dirs, files in os.walk(app, onerror=lambda exc: (_ for _ in ()).throw(exc)):
        root = Path(root)
        for name in dirs + files:
            count += 1
            require(count <= MAX_FILES and safe_component(name), 'assembly entry bound or name check failed')
            path = root / name
            relative = path.relative_to(app).as_posix()
            key = relative.casefold()
            require(key not in seen, 'assembly has case-colliding entries')
            seen.add(key)
            if name in dirs:
                require(not f'/{key}'.endswith(f'/{FIXTURE}')
                        and path.name.casefold() not in (AMBIENT | EXPOSURE) - {'.opencode'}
                        and (path.name.casefold() != '.opencode' or relative == '.opencode'),
                        'unexpected assembly directory')
                plain(path, stat.S_ISDIR, 'assembly directory')
                continue
            require(allowed_path(relative), 'unexpected assembly file')
            info = plain(path, stat.S_ISREG, 'assembly file')
            require(info.st_nlink == 1 and size + info.st_size <= MAX_COPY, 'assembly storage bound or hard link')
            with path.open('rb') as stream:
                data = stream.read(info.st_size + 1)
            require(len(data) == info.st_size, 'assembly changed while copying')
            size += len(data)
            records[relative] = hashlib.sha256(data).hexdigest()
            if relative in PLUGIN_FILES:
                require(records[relative] == PLUGIN_FILES[relative], 'unaudited browser plugin or runner')
            target = dest / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

    # Match assemble_arm.py's exact record format. Hash the bytes already
    # copied from the candidate, then use only that private snapshot.
    fingerprint = hashlib.sha256()
    for relative in sorted(records):
        fingerprint.update(f'{records[relative]}  {relative}\n'.encode('utf-8'))
    verified_sha256 = fingerprint.hexdigest()
    require(hmac.compare_digest(verified_sha256, expected_sha256), 'assembly fingerprint mismatch')

    require(CONFIG in records and 'AGENTS.md' in records, 'assembly is missing config or project guidance')
    pinned = records.keys() & PLUGIN_FILES.keys()
    require(PLUGIN not in pinned or pinned == PLUGIN_FILES.keys(), 'browser plugin is missing its audited runner')
    config = read_config((dest / CONFIG).read_bytes(), arm)
    guidance = next((ln for ln in (dest / 'AGENTS.md').read_text(encoding='utf-8').splitlines()
                     if ln.strip() and not ln.startswith('#')), None)
    require(guidance, 'assembly is missing config or project guidance')
    contexts = {}
    for relative in records:
        if relative.startswith('.opencode/agents/'):
            target = dest / relative
            data, contexts[target.stem] = read_agent(target.read_bytes(), target.stem)
            target.write_bytes(data)
    require(set(contexts) == ROLES[arm] | {arm}, 'unexpected assembly agent catalog')
    (dest / CONFIG).write_bytes(json.dumps(config).encode())
    return contexts, guidance, PLUGIN in pinned, config.get('experimental', {}).get('subagent_depth', 1), verified_sha256


class Ledger:
    """One mock token budget, with outstanding reservations, for the entire tree."""

    def __init__(self, deadline):
        self.deadline = deadline
        self.lock = threading.Lock()
        self.rows = []
        self.rejections = 0
        self.stop = None

    def admit(self, model):
        with self.lock:
            known = sum(row.get('tokens', 0) for row in self.rows)
            reserved = sum(row['reserved_tokens'] for row in self.rows)
            if self.stop is None:
                if time.monotonic() >= self.deadline:
                    self.stop = 'deadline'
                elif len(self.rows) >= STEP_LIMIT:
                    self.stop = 'calls'
                elif known + reserved + RESERVATION > TOKEN_LIMIT:
                    self.stop = 'tokens'
            if self.stop is not None:
                self.rejections += 1
                raise ProbeError('shared relay budget closed')
            row = dict(id=len(self.rows) + 1, model=model, status='unsettled', reserved_tokens=RESERVATION)
            self.rows.append(row)
            return row

    def complete(self, row, terminal):
        try:
            usage = terminal['usage']
            ins, outs = usage['input_tokens'], usage['output_tokens']
            require(terminal['status'] == 'completed' and terminal['model'] == row['model']
                    and type(ins) is int and 0 <= ins <= 128_000
                    and type(outs) is int and 0 <= outs <= 512
                    and usage['total_tokens'] == ins + outs, 'invalid terminal usage')
        except (KeyError, TypeError, ProbeError):
            with self.lock:
                self.stop = self.stop or 'unsettled'
            return False
        with self.lock:
            row.update(status='settled', reserved_tokens=0, tokens=ins + outs)
        return True

    def report(self):
        with self.lock:
            return dict(calls=len(self.rows), known_tokens=sum(row.get('tokens', 0) for row in self.rows),
                        unsettled_calls=sum(row['status'] != 'settled' for row in self.rows),
                        reserved_tokens=sum(row['reserved_tokens'] for row in self.rows),
                        rejected_calls=self.rejections, stop=self.stop, requests=[row.copy() for row in self.rows])


def response_events(row, text=None, arguments=None, usage=True):
    index = row['id']
    call_id = f'call_probe_{index}'
    if arguments is not None:
        args = json.dumps(arguments)
        item = dict(id=f'fc_probe_{index}', type='function_call', name='subagent', status='completed',
                    call_id=call_id, arguments=args)
        started = item | {'arguments': ''}
        delta = dict(type='response.function_call_arguments.delta', output_index=0,
                     item_id=item['id'], delta=args)
    else:
        content = dict(type='output_text', text=text, annotations=[])
        item = dict(id=f'msg_probe_{index}', type='message', role='assistant', status='completed',
                    content=[content])
        started = item | {'content': []}
        delta = dict(type='response.output_text.delta', output_index=0, content_index=0,
                     item_id=item['id'], delta=text)
    terminal = dict(id=f'resp_probe_{index}', object='response', status='completed', model=row['model'],
                    created_at=0, output=[item])
    if usage:
        terminal['usage'] = dict(input_tokens=42, output_tokens=7, total_tokens=49,
                                 input_tokens_details={'cached_tokens': 0})
    return [dict(type='response.created', response=terminal | {'status': 'in_progress', 'output': []}),
            dict(type='response.output_item.added', output_index=0, item=started), delta,
            dict(type='response.output_item.done', output_index=0, item=item),
            dict(type='response.completed', response=terminal)]


def validate_request(payload):
    require(isinstance(payload, dict) and payload.get('model') in MODELS and payload.get('stream') is True
            and isinstance(payload.get('input'), list) and isinstance(payload.get('tools', []), list)
            and all(isinstance(t, dict) and t.get('type') in {'function', 'custom'}
                    for t in payload.get('tools', []))
            and not any(payload.get(k) for k in ('background', 'conversation', 'previous_response_id', 'store')),
            'unsupported Responses request')


@contextmanager
def relay(ledger, script):
    """Loopback-only fake; there is deliberately no forwarding client or redirect."""
    token = secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(4)
            super().setup()

        def log_message(self, *_):
            pass

        def send_error(self, code, *_):
            self.reply(code, 'application/json', b'{"error":{"message":"offline probe rejected request"}}')

        def reply(self, code, content_type, body):
            try:
                self.send_response(code)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass

        def do_POST(self):
            row = None
            try:
                require(self.path == '/v1/responses' and not self.headers.get('Transfer-Encoding')
                        and len(self.headers.get_all('Content-Length', [])) == 1
                        and hmac.compare_digest(self.headers.get('Authorization', '').encode(),
                                                ('Bearer ' + token).encode()), 'invalid relay route or token')
                size = int(self.headers['Content-Length'])
                require(0 < size <= MAX_BODY, 'invalid relay body size')
                payload = json.loads(self.rfile.read(size), object_pairs_hook=unique_records)
                validate_request(payload)
                row = ledger.admit(payload['model'])
                events = script(payload, row)
                body = ''.join(f'event: {event["type"]}\ndata: {json.dumps(event)}\n\n'
                               for event in events).encode()
                require(len(body) <= MAX_BODY, 'script response bound exceeded')
                # Settle only from a valid terminal event (not from planned usage).
                terminal = events[-1]
                require(terminal['type'] == 'response.completed'
                        and ledger.complete(row, terminal['response']), 'terminal usage unavailable')
                self.reply(200, 'text/event-stream', body)
            except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, UnicodeError) as exc:
                with ledger.lock:
                    if row is not None and row['status'] != 'settled':
                        ledger.stop = ledger.stop or 'unsettled'
                    if row is None:
                        ledger.stop = ledger.stop or 'unexpected_request'
                if isinstance(exc, ProbeError):
                    errors.append(exc)
                self.send_error(400)

    errors = []
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.daemon_threads = False  # handler sockets have a bounded timeout
        worker = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .02})
        worker.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/v1', token, errors
        finally:
            server.shutdown()
            worker.join()


def request_context(payload):
    users, systems = [], [payload.get('instructions') or '']
    for item in payload['input']:
        role = item.get('role')
        if role not in ('user', 'system', 'developer'):
            continue
        content = item['content']
        values = [content] if isinstance(content, str) else [part['text'] for part in content
                                                            if part.get('type') == 'input_text']
        if role == 'user':
            require(isinstance(content, str) or len(values) == len(content), 'unexpected user attachment')
        (users if role == 'user' else systems).append(''.join(values))
    return users, '\n'.join(systems).replace('\r\n', '\n')


class Script:
    def __init__(self, arm, nested, contexts, guidance, browser, *, handoff=False):
        self.arm = arm
        self.handoff = handoff
        self.chain = [arm, 'luna-worker' if arm == 'design' else 'worker'] + (['scout'] if nested else [])
        if handoff:
            self.chain.append('verifier')
        self.parents = dict(zip(self.chain[1:], self.chain))
        if handoff:
            self.parents['verifier'] = arm
        self.contexts, self.guidance, self.browser_plugin = contexts, guidance, browser
        self.nonce = secrets.token_hex(8)
        self.prompts = {role: f'Offline dispatch check {self.nonce}-{i}. Return a synthetic acknowledgment.'
                        for i, role in enumerate(self.chain)}
        self.done = {role: f'Offline acknowledgment {self.nonce}-{i}.' for i, role in enumerate(self.chain)}
        self.calls, self.results, self.completed, self.surfaces = {}, {}, set(), {}
        self.pending = {}
        self.lock = threading.Lock()

    def __call__(self, payload, row):
        with self.lock:
            return self.respond(payload, row)

    def respond(self, payload, row):
        users, system = request_context(payload)
        role = next((name for i, name in enumerate(self.chain)
                     if users and users[0] == (CHILD_PREFIX if i else '') + self.prompts[name]), None)
        require(role is not None, 'request does not contain the exact synthetic assignment')
        row['role'] = role
        children = [child for child, parent in self.parents.items() if parent == role]
        require(role == self.arm or role in self.calls, f'{role}: request before dispatch')
        require(payload['model'] == EXPECTED[role], f'{role}: unexpected resolved request model')
        require(self.contexts[role] in system and self.guidance in system,
                f'{role}: expected role or project context not sent')
        require(not any(anchor in system for r, anchor in self.contexts.items()
                        if r != role and anchor != self.contexts[role]), f'{role}: another role prompt leaked')
        require(not any(prompt in '\n'.join(users[1:]) for prompt in self.prompts.values()),
                f'{role}: another assignment leaked into user context')

        tools = {item.get('name'): item for item in payload.get('tools', [])}
        expects_browser = self.browser_plugin and (self.arm == 'design' or role == 'verifier')
        require(('browser_cli' in tools) == expects_browser, f'{role}: unexpected browser tool availability')
        delegation = tools.get('subagent', {})
        advertised = set(re.findall(r'^- ([a-z0-9-]+):', delegation.get('description', ''), re.M))
        intended = ADVERTISED.get(role, set())
        require(advertised == intended or (role == 'worker' and not children and not advertised),
                f'{role}: unexpected advertised subagent roles')
        self.surfaces[role] = dict(subagents=sorted(advertised), browser_cli='browser_cli' in tools,
                                   skill='skill' in tools, role_and_project_context=True)
        require(role not in self.completed, f'{role}: unexpected request after completion')
        history = users[1:]
        for child in children:
            if child not in self.calls:
                require(not history, f'{role}: unexpected user history before dispatch')
                schema = delegation.get('parameters', {})
                props = schema.get('properties', {})
                needed = {'agent', 'description', 'prompt'}
                # V2.5.1 subagent.ts Input: never force the model or reuse a session.
                require(delegation.get('type') == 'function' and schema.get('type') == 'object'
                        and set(schema.get('required', [])) == needed
                        and set(props) == needed | {'model', 'sessionID'}
                        and all(props[k].get('type') == 'string' for k in needed),
                        f'{role}: unknown subagent tool argument schema')
                self.calls[child] = f'call_probe_{row["id"]}'
                return response_events(row, arguments=dict(agent=child, description=DESCRIPTION,
                                                            prompt=self.prompts[child]))
            outputs = [item.get('output') for item in payload['input']
                       if item.get('type') == 'function_call_output' and item.get('call_id') == self.calls[child]]
            require(len(outputs) == 1 and isinstance(outputs[0], str), f'{role}: missing linked tool result')
            child_id = re.search(r'\(sessionID: (ses_[a-zA-Z0-9]+)\)', outputs[0])
            require(child_id is not None, f'{role}: delegation result lacks a child session ID')
            child_id = child_id[1]
            require(self.results.setdefault(child, child_id) == child_id, f'{role}: child result changed session')
            # V2.5.1 can report the intermediate worker turn while its own
            # delegate is outstanding. Accept only the linked notice with the
            # scripted waiting text and exactly one expected nested job.
            if history and child == 'worker' and self.parents.get('scout') == child and 'scout' in self.calls:
                grandchild = 'scout'
                prefix = (f'<background-result kind="subagent" sessionID="{child_id}" state="running" '
                          f'description="{DESCRIPTION}">\n{WAITING}\n\nBackground work still running:\n'
                          f'- subagent ({grandchild}, sessionID: ')
                match = re.fullmatch(re.escape(prefix) + r'(ses_[a-zA-Z0-9]+)' + re.escape(
                    f'): {DESCRIPTION}\n</background-result>'), history[0])
                if match:
                    require(self.pending.setdefault(child, match[1]) == match[1],
                            f'{role}: nested job changed session')
                    history = history[1:]
            if not history:
                return response_events(row, text=WAITING)
            notice = (f'<background-result kind="subagent" sessionID="{child_id}" state="completed" '
                      f'description="{DESCRIPTION}">\n{self.done[child]}\n</background-result>')
            require(history[0] == notice, f'{role}: unexpected child completion notice or user history')
            require(child in self.completed, f'{role}: notice did not match a completed child request')
            require(child not in self.pending or self.pending[child] == self.results.get('scout'),
                    f'{role}: nested job disagrees with linked delegation result')
            history = history[1:]
        require(not history, f'{role}: unexpected user history after child results')
        self.completed.add(role)
        return response_events(row, text=self.done[role])


def decode_export(data, root_id, parent, role, script):
    require(data['info']['id'] == root_id and data['info'].get('parentID') == parent,
            f'{role}: exported parentage does not match delegation result')
    messages = [m for m in data['messages'] if m.get('type') == 'assistant']
    require(bool(messages) and all(m.get('agent') == role and m.get('model', {}).get('providerID') == FAKE
                                   and m['model'].get('id') == EXPECTED[role] for m in messages),
            f'{role}: exported agent or resolved model disagrees with requests')
    text = [part.get('text') for m in messages for part in m['content'] if part['type'] == 'text']
    require(script.done[role] in text, f'{role}: exported session lacks acknowledgment')
    tools = [part for m in messages for part in m['content'] if part['type'] == 'tool']
    children = [child for child, parent in script.parents.items() if parent == role]
    require(len(tools) == len(children), f'{role}: unexpected number of exported tool calls')
    for tool, child in zip(tools, children):
        state = tool['state']
        require(tool['name'] == 'subagent' and tool['id'] == script.calls[child]
                and state['status'] == 'completed' and state['metadata']['sessionID'] == script.results[child]
                and (not script.handoff or state['input']['agent'] == child),
                f'{role}: exported tool dispatch does not match linked tool result')
    dispatches = [script.results[child] for child in children]
    links = ({'delegated_session_ids': dispatches} if script.handoff else
             {'delegated_session_id': next(iter(dispatches), None)})
    return dict(role=role, model=EXPECTED[role], session_id=root_id, parent_id=parent,
                **links, **script.surfaces[role])


def cli_call(cli, args, cwd, env, deadline, exit_codes):
    label = args[0] if args[0] != 'session' else 'session export'
    remaining = min(CAPTURE_SECONDS, deadline - time.monotonic())
    require(remaining > 0, 'probe deadline elapsed')
    try:
        process = subprocess.run([str(cli), *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                 capture_output=True, timeout=remaining)
    except subprocess.TimeoutExpired as exc:
        exit_codes.append({'phase': label, 'exit_code': None, 'timeout': True})
        raise ProbeError(f'{label}: OpenCode timed out') from exc
    exit_codes.append({'phase': label, 'exit_code': process.returncode})
    require(len(process.stdout) <= MAX_BODY and len(process.stderr) <= MAX_BODY, 'CLI output bound exceeded')
    return process


def probe(app, arm, cli, tmp, nested=False, *, expected_sha256, handoff=False):
    require(arm in ROLES and (not (nested or handoff) or arm == 'orchestrator') and not (nested and handoff),
            'invalid arm or probe mode selection')
    require_expected_sha256(expected_sha256)
    guard_managed()
    guard_parents(app)
    guard_parents(tmp)
    app, tmp = app.resolve(strict=True), tmp.resolve(strict=True)
    require(not app.is_relative_to(PROJECT) and not tmp.is_relative_to(PROJECT) and not tmp.is_relative_to(app),
            'probe input and temp root must be external and temp must not be in the app')
    require(cli.is_absolute() and not cli.drive.startswith('\\\\')
            and (os.name != 'nt' or cli.suffix.casefold() == '.exe'), 'pass an absolute native OpenCode binary')
    plain(cli, stat.S_ISREG, 'OpenCode binary')
    deadline = time.monotonic() + TOTAL_SECONDS
    exit_codes = []
    ledger = Ledger(deadline)
    report = dict(arm=arm, nested=nested, cli_exit_codes=exit_codes)
    if handoff:
        report['handoff'] = True
    with tempfile.TemporaryDirectory(prefix='orchestrator-probe-', dir=tmp) as owned:
        home, cwd = Path(owned) / 'home', Path(owned) / 'app'
        try:
            contexts, guidance, browser, depth, verified_sha256 = copy_input(
                app, cwd, arm, expected_sha256=expected_sha256)
            report['input_sha256'] = verified_sha256
            require(not nested or (type(depth) is int and depth >= 2),
                    'nested probe requires depth >= 2 in the assembled app; not overriding it')
            require(not handoff or browser, 'handoff probe requires the audited browser plugin and runner')
            guard_parents(cwd)
            script = Script(arm, nested, contexts, guidance, browser, handoff=handoff)
            with relay(ledger, script) as (base, token, errors):
                env = private_environment(home, overlay_for(base, token))
                version = cli_call(cli, ['--version'], cwd, env, deadline, exit_codes)
                require(version.returncode == 0 and re.fullmatch(
                    rb'(?:opencode v)?' + re.escape(VERSION.encode('ascii')) + rb'(?:\r?\n)?', version.stdout),
                    f'installed OpenCode does not match pinned {VERSION}')
                result = cli_call(cli, ['run', '--standalone', '--format', 'json', '--title', 'Offline probe',
                                        '--agent', arm, script.prompts[arm]], cwd, env, deadline, exit_codes)
                if errors:
                    raise errors[0]
                require(result.returncode == 0, 'OpenCode run failed (output withheld)')
                require(script.completed == set(script.chain), 'script missed required lead or delegate completion')
                events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
                ids = {e['sessionID'] for e in events if 'sessionID' in e}
                require(len(ids) == 1 and not any(e.get('type') == 'error' for e in events),
                        'invalid root session event stream')
                session_ids = {arm: ids.pop(), **script.results}
                require(len(set(session_ids.values())) == len(script.chain), 'delegation session IDs are not distinct')
                sessions = []
                for role in script.chain:
                    session = session_ids[role]
                    parent = session_ids.get(script.parents.get(role))
                    require(isinstance(session, str) and SESSION_ID.fullmatch(session), 'invalid session ID')
                    export = cli_call(cli, ['session', 'export', '--standalone', session], cwd, env, deadline,
                                      exit_codes)
                    require(export.returncode == 0, 'OpenCode session export failed (output withheld)')
                    sessions.append(decode_export(json.loads(export.stdout), session, parent, role, script))
                accounting = ledger.report()
                require(not accounting['stop'] and not accounting['unsettled_calls']
                        and {row.get('role') for row in accounting['requests']} == set(script.chain),
                        'relay ledger did not cleanly account for lead and all children')
                report['sessions'] = sessions
        except ProbeError as exc:
            report['error'] = str(exc)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            report['error'] = f'probe input, process or protocol failure ({type(exc).__name__})'
    return report | {'relay': ledger.report()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm', choices=ROLES)
    parser.add_argument('app', type=Path, help='absolute external assembled app root')
    parser.add_argument('--expected-sha256', required=True, metavar='SHA256',
                        help='trusted assembly fingerprint (64 lowercase hexadecimal characters)')
    parser.add_argument('--opencode', type=Path, required=True, help='absolute installed 2.5.1 native binary')
    parser.add_argument('--temp-root', type=Path, required=True, help='approved existing external local directory')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--nested', action='store_true', help='also require challenger worker → scout')
    modes.add_argument('--handoff', action='store_true', help='require challenger lead → worker, then lead → verifier')
    args = parser.parse_args()
    try:
        report = probe(args.app, args.arm, args.opencode, args.temp_root, args.nested,
                       expected_sha256=args.expected_sha256, handoff=args.handoff)
    except ProbeError as exc:
        parser.exit(1, f'probe refused: {exc}\n')
    except (OSError, ValueError) as exc:
        parser.exit(1, f'probe refused: path or environment failure ({type(exc).__name__})\n')
    print(json.dumps(report, indent=2))
    return int('error' in report)


if __name__ == '__main__':
    sys.exit(main())
