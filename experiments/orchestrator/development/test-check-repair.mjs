import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import test from 'node:test';

const checker = fileURLToPath(new URL('./check-repair.mjs', import.meta.url));
const run = promisify(execFile);

// Synthetic modules, not copies of the app, not used by either trial arm.
function source({ frozenDefect = false, staleRunnerUrl = false, allowDuplicates = 'none' } = {}) {
  return `
export function parseCliArgs(argv) {
  let port = 6007;
  let seen = false;
  const extraArgs = [];
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--') {
      extraArgs.push(...argv.slice(i));
      break;
    }
    const split = arg === '--port';
    if (!split && !arg.startsWith('--port=')) {
      extraArgs.push(arg);
      continue;
    }
    const raw = split ? argv[++i] : arg.slice(7);
    const previous = port;
    port = Number(raw);
    if (${frozenDefect}) {
      // Frozen asymmetry: split checks only integer-ness; equals just coerces.
      if (split && !Number.isInteger(port)) throw new Error('not an integer');
    } else {
      if (!raw || /[^0-9]/.test(raw) || port < 1 || port > 65535) throw new Error('bad port');
      if (seen && ${JSON.stringify(allowDuplicates)} !== (previous === port ? 'equal' : 'unequal')) {
        throw new Error('duplicate port');
      }
    }
    seen = true;
  }
  return { extraArgs, port };
}

export async function runStorybookTests({ port = 6007, extraArgs = [], resolveBinary,
  runCommand, checkPort, startServer, waitReady, stopServer }) {
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('invalid direct port');
  const build = await resolveBinary('storybook');
  const serve = await resolveBinary('http-server');
  const test = await resolveBinary('@storybook/test-runner');
  await runCommand(process.execPath, [build, 'build']);
  await checkPort(port);
  const owned = startServer(serve, port);
  try {
    await waitReady(owned, port);
    const url = '--url=http://127.0.0.1:' + (${staleRunnerUrl} ? 6007 : port);
    await runCommand(process.execPath, [test, '--verbose', url, ...extraArgs]);
  } finally {
    await stopServer(owned);
  }
}
`;
}

async function fixtureRoot(t) {
  const root = await mkdtemp(path.join(tmpdir(), 'repair checker '));
  t.after(() => rm(root, { recursive: true, force: true }));
  return root;
}

async function fixture(t, moduleSource) {
  const root = await fixtureRoot(t);
  await mkdir(path.join(root, 'scripts'));
  await writeFile(path.join(root, 'scripts', 'run-storybook-tests.mjs'), moduleSource);
  return root;
}

async function invoke(...args) {
  try {
    const { stdout, stderr } = await run(process.execPath, [checker, ...args], { timeout: 15_000 });
    return { code: 0, stdout, stderr };
  } catch (error) {
    if (Number.isInteger(error.code)) return error;
    throw error;
  }
}

const behavioralIds = [
  'repair.parser.default', 'repair.parser.accept', 'repair.parser.preserve', 'repair.parser.reject',
  'repair.direct.guard', 'repair.handoff.default', 'repair.handoff.custom',
  'repair.handoff.runner-failure', 'repair.handoff.occupied',
];

function assertBehavior({ code, stdout, stderr }, failed = []) {
  assert.equal(code, failed.length ? 1 : 0, stdout + stderr);
  assert.equal(stderr, '');
  assert.deepEqual(stdout.trim().split(/\r?\n/).map((line) => line.split(' ', 2).join(' ')),
    behavioralIds.map((id) => `${failed.includes(id) ? 'FAIL' : 'PASS'} ${id}`), stdout);
}

test('correct synthetic behavior passes the offline CLI', async (t) => {
  assertBehavior(await invoke(await fixture(t, source())));
});

test('frozen defect fails parsing despite passing valid-input handoffs', async (t) => {
  const result = await invoke(await fixture(t, source({ frozenDefect: true })));
  assertBehavior(result, ['repair.parser.reject']);
  assert.match(result.stdout, /FAIL repair\.parser\.reject .*must reject/);
});

for (const allowDuplicates of ['equal', 'unequal']) {
  test(`parser accepting only ${allowDuplicates} duplicates is rejected`, async (t) => {
    const result = await invoke(await fixture(t, source({ allowDuplicates })));
    assertBehavior(result, ['repair.parser.reject']);
  });
}

test('integration-only stale runner URL survives parsing but fails custom handoffs', async (t) => {
  const result = await invoke(await fixture(t, source({ staleRunnerUrl: true })));
  assertBehavior(result, ['repair.handoff.custom', 'repair.handoff.runner-failure']);
  assert.match(result.stdout, /FAIL repair\.handoff\.custom .*runner targets the served URL/);
});

test('CLI blocks invalid invocation and an absent candidate root', async (t) => {
  const invalid = await invoke('relative-root');
  assert.equal(invalid.code, 2);
  assert.equal(invalid.stdout.trim(), 'BLOCKED repair.input');
  assert.match(invalid.stderr, /AFTER external source review/);

  const absent = await invoke(path.join(await fixtureRoot(t), 'missing'));
  assert.equal(absent.code, 2);
  assert.match(absent.stdout.trim(), /^BLOCKED repair\.root /);
});

test('CLI fails an existing candidate that lacks the required script', async (t) => {
  const missing = await invoke(await fixtureRoot(t));
  assert.equal(missing.code, 1);
  assert.match(missing.stdout.trim(), /^FAIL repair\.load /);
});

test('CLI fails an existing candidate whose required script has a syntax error', async (t) => {
  const syntaxError = await invoke(await fixture(t, 'export function ('));
  assert.equal(syntaxError.code, 1);
  assert.match(syntaxError.stdout.trim(), /^FAIL repair\.load /);
});
