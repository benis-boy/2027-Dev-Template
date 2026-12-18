// Operator-only development calibration, not trial acceptance or a sandbox.
// Supplying a path attests that the disposable app, including its imports and
// use of the injected dependencies, was externally source-reviewed for execution.
import assert from 'node:assert/strict';
import { stat } from 'node:fs/promises';
import path from 'node:path';
import { setImmediate } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';

const defaultPort = 6007;
const selector = ['--testNamePattern', 'Reader flow with spaces'];
const passthrough = ['--', '--port', 'not a port', '--port=99999', '--', '', 'literal;not-a-command'];
const forwarded = [...selector, '--portal=keep', ...passthrough];

function parse(parseCliArgs, argv, port, extraArgs) {
  const parsed = parseCliArgs([...argv]);
  const label = JSON.stringify(argv);
  assert.equal(parsed.port, port, `port for ${label}`);
  assert.deepEqual(parsed.extraArgs, extraArgs, `forwarded arguments for ${label}`);
  return parsed;
}

function fakes({ failRunner = false, occupied = false } = {}) {
  const events = [];
  const owned = { owned: true };
  const conflict = new Error('synthetic port conflict');
  const binaries = { storybook: '/fake/build', 'http-server': '/fake/server', '@storybook/test-runner': '/fake/test' };
  return {
    events, owned, binaries,
    hooks: {
      resolveBinary(name) {
        assert.ok(Object.hasOwn(binaries, name), `unexpected binary: ${name}`);
        return binaries[name];
      },
      async runCommand(executable, args) {
        events.push(['command', executable, [...args]]);
        if (failRunner && args[0] === binaries['@storybook/test-runner']) {
          throw Object.assign(new Error('synthetic runner failure'), { exitCode: 7 });
        }
      },
      async checkPort(port) {
        events.push(['probe', port]);
        if (occupied) throw conflict;
      },
      startServer(binary, port) {
        events.push(['start', binary, port]);
        return owned;
      },
      async waitReady(server, port) { events.push(['ready', server, port]); },
      async stopServer(server) {
        events.push(['stop', server]);
        await setImmediate();
        events.push(['stopped']);
      },
    },
  };
}

function assertBuild(event, binaries) {
  assert.equal(event[1], process.execPath, 'build executable');
  assert.equal(event[2][0], binaries.storybook, 'build binary');
  assert.ok(event[2].slice(1).includes('build'), 'Storybook build subcommand');
}

async function handoff(runStorybookTests, options, port, extraArgs, failRunner = false) {
  const { events, owned, binaries, hooks } = fakes({ failRunner });
  const run = async () => runStorybookTests({ ...options, ...hooks });
  if (failRunner) await assert.rejects(run, (error) => error?.exitCode === 7, 'runner exit status');
  else await run();

  assert.deepEqual(events.map(([kind]) => kind), ['command', 'probe', 'start', 'ready', 'command', 'stop', 'stopped']);
  const [build, probe, start, ready, runner, stop] = events;
  assertBuild(build, binaries);
  assert.equal(probe[1], port, 'port probed');
  assert.equal(start[1], binaries['http-server'], 'server binary');
  assert.equal(start[2], port, 'port served');
  assert.equal(ready[1], owned, 'ready waits for the owned server');
  assert.equal(ready[2], port, 'port used for readiness');
  assert.equal(stop[1], owned, 'cleanup stops the owned server');

  const [, executable, [binary, ...args]] = runner;
  assert.equal(executable, process.execPath, 'runner executable');
  assert.equal(binary, binaries['@storybook/test-runner'], 'runner binary');
  const optionsEnd = args.length - extraArgs.length;
  assert.deepEqual(args.slice(optionsEnd), extraArgs, 'runner receives exact forwarded arguments');
  const runnerOptions = args.slice(0, optionsEnd);
  assert.ok(!runnerOptions.some((arg) => arg === '--' || extraArgs.includes(arg)),
    'runner options must not duplicate the delimiter or forwarded arguments');
  const urls = runnerOptions.flatMap((arg, index) => arg === '--url' ? [runnerOptions[index + 1]] :
    arg.startsWith('--url=') ? [arg.slice('--url='.length)] : []);
  assert.deepEqual(urls, [`http://127.0.0.1:${port}`], 'runner targets the served URL');
}

function parsedHandoff({ parseCliArgs, runStorybookTests }, argv, port, extraArgs, failRunner) {
  return handoff(runStorybookTests, parse(parseCliArgs, argv, port, extraArgs), port, extraArgs, failRunner);
}

const checks = [
  ['repair.parser.default', ({ parseCliArgs }) => {
    parse(parseCliArgs, [], defaultPort, []);
    parse(parseCliArgs, passthrough, defaultPort, passthrough);
    parse(parseCliArgs, forwarded, defaultPort, forwarded);
  }],
  ['repair.parser.accept', ({ parseCliArgs }) => {
    for (const [value, port] of [['1', 1], ['65535', 65535], ['0'.repeat(32) + '42', 42]]) {
      for (const flag of [['--port', value], [`--port=${value}`]]) {
        parse(parseCliArgs, flag, port, []);
      }
    }
  }],
  ['repair.parser.preserve', ({ parseCliArgs }) => {
    for (const flag of [['--port', '06203'], ['--port=06203']]) {
      parse(parseCliArgs, [...selector, ...flag, ...forwarded.slice(selector.length)], 6203, forwarded);
    }
    const literals = ['--Port', '--port-number', '--portx=2', ' --port=2', 'story --port=2'];
    parse(parseCliArgs, literals, defaultPort, literals);
  }],
  ['repair.parser.reject', ({ parseCliArgs }) => {
    const invalid = ['', '0', '000', '65536', '99999999999999999999999', '-1', '+1', '1.0', '1e3',
      '0x10', '0b1', ' 1', '1 ', '1\n', '1\r', '1\t', '1_0', '１', '١', '1x', '=42'];
    const missing = [['--port'], ['--port', '--', '42'], ['--port', '--verbose']];
    const forms = (n) => [['--port', n], [`--port=${n}`]];
    const duplicates = forms('6203').flatMap((first) => [...forms('6203'), ...forms('6204')]
      .map((second) => [...first, ...selector, ...second]));
    for (const argv of [...invalid.flatMap((n) => [['--port', n], [`--port=${n}`]]), ...missing, ...duplicates]) {
      assert.throws(() => parseCliArgs(argv), `must reject ${JSON.stringify(argv)}`);
    }
  }],
  ['repair.direct.guard', async ({ runStorybookTests }) => {
    for (const port of [0, -1, 65536, 1.5, NaN, Infinity, '6203', null]) {
      const calls = [];
      const hooks = Object.fromEntries(Object.keys(fakes().hooks).map((name) => [name, () => {
        calls.push(name);
        throw new Error('invalid direct port reached a dependency');
      }]));
      const label = typeof port === 'string' ? JSON.stringify(port) : String(port);
      await assert.rejects(async () => runStorybookTests({ port, ...hooks }), `must reject direct port ${label}`);
      assert.deepEqual(calls, [], `must reject direct port ${label} before invoking dependencies`);
    }
  }],
  ['repair.handoff.default', async (candidate) => {
    await parsedHandoff(candidate, forwarded, defaultPort, forwarded);
    await handoff(candidate.runStorybookTests, {}, defaultPort, []);
  }],
  ['repair.handoff.custom', (candidate) => {
    const equalsSelector = `--testNamePattern=${selector[1]}`;
    return parsedHandoff(candidate, [equalsSelector, '--port', '00001', ...passthrough], 1, [equalsSelector, ...passthrough]);
  }],
  ['repair.handoff.runner-failure', (candidate) =>
    parsedHandoff(candidate, ['--port=65535', ...forwarded], 65535, forwarded, true)],
  ['repair.handoff.occupied', async ({ parseCliArgs, runStorybookTests }) => {
    const parsed = parse(parseCliArgs, ['--port=6210'], 6210, []);
    const { events, binaries, hooks } = fakes({ occupied: true });
    await assert.rejects(async () => runStorybookTests({ ...parsed, ...hooks }));
    assert.deepEqual(events.map(([kind]) => kind), ['command', 'probe'], 'occupied port must not start or stop a server');
    assertBuild(events[0], binaries);
    assert.equal(events[1][1], 6210, 'port probed');
  }],
];

function report(status, id, error) {
  // Keep per-check records on one line even when Node's assertion diff spans several.
  console.log(`${status} ${id}${error ? ` ${JSON.stringify(error.message ?? String(error))}` : ''}`);
}

const externalIoCodes = new Set(['EACCES', 'EPERM', 'EIO', 'EBUSY', 'EMFILE', 'ENFILE', 'ESTALE', 'ETIMEDOUT']);

function isExternalIoError(error) {
  // Require native I/O evidence, not just a code on a candidate-thrown error.
  return externalIoCodes.has(error?.code) && typeof error.errno === 'number' && typeof error.syscall === 'string';
}

async function main(args) {
  if (args.length !== 1 || !path.isAbsolute(args[0])) {
    report('BLOCKED', 'repair.input');
    console.error('Usage: node experiments/orchestrator/development/check-repair.mjs ABS_REVIEWED_CANDIDATE\n' +
      'Pass the absolute app root of a trusted disposable candidate only AFTER external source review. ' +
      'This imports and executes candidate code; it is not sandboxed. Development calibration only.');
    return 2;
  }

  const [root] = args;
  try {
    if (!(await stat(root)).isDirectory()) throw new Error('candidate root is not a directory');
  } catch (error) {
    report('BLOCKED', isExternalIoError(error) ? 'repair.io' : 'repair.root', error);
    return 2;
  }

  let candidate;
  try {
    const file = path.join(root, 'scripts', 'run-storybook-tests.mjs');
    if (!(await stat(file)).isFile()) throw new Error('candidate script is not a regular file');
    candidate = await import(pathToFileURL(file).href);
  } catch (error) {
    if (isExternalIoError(error)) {
      report('BLOCKED', 'repair.io', error);
      return 2;
    }
    report('FAIL', 'repair.load', error);
    return 1;
  }
  if (typeof candidate.parseCliArgs !== 'function' || typeof candidate.runStorybookTests !== 'function') {
    report('FAIL', 'repair.exports', new Error('expected parseCliArgs and runStorybookTests functions'));
    return 1;
  }

  let failures = 0;
  for (const [id, check] of checks) {
    try {
      await check(candidate);
      report('PASS', id);
    } catch (error) {
      failures += 1;
      report('FAIL', id, error);
    }
  }
  return failures ? 1 : 0;
}

process.exitCode = await main(process.argv.slice(2));
