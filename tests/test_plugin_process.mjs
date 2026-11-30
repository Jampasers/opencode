import assert from 'node:assert/strict';
import { EventEmitter } from 'node:events';
import { PassThrough } from 'node:stream';
import test from 'node:test';
import { augment, createHooks } from '../plugins/cbm-augment-process.mjs';

function fakeChild({ stdout = '', code = 0, error, delay = 0, kill } = {}) {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  child.stdin = new PassThrough();
  child.kill = kill || (() => { child.emit('close', null, 'SIGTERM'); return true; });
  queueMicrotask(() => {
    if (error) return child.emit('error', error);
    setTimeout(() => {
      if (stdout) child.stdout.write(stdout);
      child.emit('close', code, null);
    }, delay);
  });
  return child;
}

test('augmentation accepts validated JSON context', async () => {
  const result = await augment({}, { spawnProcess: () => fakeChild({ stdout: JSON.stringify({ hookSpecificOutput: { additionalContext: 'graph context' } }) }) });
  assert.equal(result, 'graph context');
});

test('augmentation falls back on malformed, empty, or nonzero child output', async () => {
  for (const options of [{ stdout: '{bad' }, {}, { stdout: '{"hookSpecificOutput":{"additionalContext":"x"}}', code: 2 }]) {
    assert.equal(await augment({}, { spawnProcess: () => fakeChild(options) }), '');
  }
});

test('augmentation rejects non-string context and bounds the environment-derived timeout', async () => {
  const oldTimeout = process.env.CBM_AUGMENT_TIMEOUT_MS;
  const oldOutput = process.env.CBM_AUGMENT_MAX_STDOUT_BYTES;
  process.env.CBM_AUGMENT_TIMEOUT_MS = 'not-a-number';
  process.env.CBM_AUGMENT_MAX_STDOUT_BYTES = '999999999';
  try {
    const started = Date.now();
    const result = await augment({}, { spawnProcess: () => fakeChild({ stdout: '{"hookSpecificOutput":{"additionalContext":42}}' }) });
    assert.equal(result, '');
    assert.ok(Date.now() - started < 1000);
  } finally {
    if (oldTimeout === undefined) delete process.env.CBM_AUGMENT_TIMEOUT_MS;
    else process.env.CBM_AUGMENT_TIMEOUT_MS = oldTimeout;
    if (oldOutput === undefined) delete process.env.CBM_AUGMENT_MAX_STDOUT_BYTES;
    else process.env.CBM_AUGMENT_MAX_STDOUT_BYTES = oldOutput;
  }
});

test('augmentation bounds oversized output and terminates the child', async () => {
  let killed = false;
  const result = await augment({}, {
    maxStdoutBytes: 32,
    spawnProcess: () => fakeChild({ stdout: 'x'.repeat(10000), kill: () => { killed = true; return true; } }),
  });
  assert.equal(result, '');
  assert.equal(killed, true);
});

test('augmentation times out and terminates child process', async () => {
  let killed = false;
  const result = await augment({}, {
    timeoutMs: 10,
    spawnProcess: () => fakeChild({ delay: 100, kill: () => { killed = true; return true; } }),
  });
  assert.equal(result, '');
  assert.equal(killed, true);
});

test('augmentation handles synchronous spawn failure', async () => {
  assert.equal(await augment({}, { spawnProcess: () => { throw new Error('missing'); } }), '');
});

test('asynchronous spawn error settles without logging the error text', async () => {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stdin = new PassThrough();
  child.kill = () => true;
  const warnings = [];
  const warn = console.warn;
  console.warn = (message) => warnings.push(message);
  try {
    const result = await augment({}, { spawnProcess: () => { queueMicrotask(() => child.emit('error', new Error('private path'))); return child; } });
    assert.equal(result, '');
    assert.equal(warnings.some((message) => message.includes('private path')), false);
  } finally { console.warn = warn; }
});

test('stdout stream error terminates the child before falling back', async () => {
  let killed = false;
  const child = fakeChild({ delay: 1000, kill: () => { killed = true; return true; } });
  child.stdout.destroy(new Error('stream failed'));
  assert.equal(await augment({}, { spawnProcess: () => child }), '');
  assert.equal(killed, true);
});

test('stdin stream error terminates the child before falling back', async () => {
  let killed = false;
  const child = fakeChild({ delay: 1000, kill: () => { killed = true; return true; } });
  const end = child.stdin.end.bind(child.stdin);
  child.stdin.end = (...args) => { child.stdin.emit('error', new Error('broken pipe')); return end(...args); };
  assert.equal(await augment({}, { spawnProcess: () => child }), '');
  assert.equal(killed, true);
});

test('stdin error settles once and ignores later close', async () => {
  const child = fakeChild({ stdout: JSON.stringify({ hookSpecificOutput: { additionalContext: 'late' } }), delay: 5 });
  const end = child.stdin.end.bind(child.stdin);
  child.stdin.end = (...args) => { child.stdin.emit('error', new Error('broken pipe')); return end(...args); };
  assert.equal(await augment({}, { spawnProcess: () => child }), '');
});

test('exit then close yields context only after stdio closure', async () => {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  child.stdin = new PassThrough();
  child.kill = () => true;
  const resultPromise = augment({}, { timeoutMs: 50, spawnProcess: () => child });
  child.stdout.write(JSON.stringify({ hookSpecificOutput: { additionalContext: 'context' } }));
  child.emit('exit', 0, null);
  setTimeout(() => child.emit('close', 0, null), 5);
  assert.equal(await resultPromise, 'context');
});

test('Windows command shim uses sibling executable without shell', async () => {
  const calls = [];
  const spawnProcess = (bin, args, options) => {
    calls.push({ bin, args, options });
    return fakeChild({ stdout: '{"hookSpecificOutput":{"additionalContext":"ok"}}' });
  };
  assert.equal(await augment({}, {
    bin: 'C:\\trusted\\cbm.cmd',
    platform: 'win32',
    existsSync: (path) => path === 'C:\\trusted\\cbm.exe',
    spawnProcess,
  }), 'ok');
  assert.equal(calls[0].bin, 'C:\\trusted\\cbm.exe');
  assert.deepEqual(calls[0].args, ['hook-augment']);
  assert.equal(calls[0].options.shell, false);
});

test('Windows command shim without sibling executable is blocked before spawn', async () => {
  let spawned = false;
  assert.equal(await augment({}, {
    bin: 'C:\\untrusted\\custom.cmd',
    platform: 'win32',
    existsSync: () => false,
    spawnProcess: () => { spawned = true; return fakeChild(); },
  }), '');
  assert.equal(spawned, false);
});

test('Windows resolves a bare command to an existing exe on PATH', async () => {
  let spawnedBin;
  assert.equal(await augment({}, {
    bin: 'codebase-memory-mcp',
    platform: 'win32',
    pathEnv: 'C:\\tools',
    existsSync: (path) => path === 'C:\\tools\\codebase-memory-mcp.exe',
    spawnProcess: (bin) => { spawnedBin = bin; return fakeChild({ stdout: '{"hookSpecificOutput":{"additionalContext":"ok"}}' }); },
  }), 'ok');
  assert.equal(spawnedBin, 'C:\\tools\\codebase-memory-mcp.exe');
});

test('hooks preserve per-session start and compaction reinjection', async () => {
  const calls = [];
  const hooks = createHooks({ directory: 'repo' }, async (payload) => { calls.push(payload.hook_event_name); return 'context'; });
  const output = { output: 'tool output' };
  await hooks['tool.execute.after']({ sessionID: 'session-a', tool: 'grep', args: {} }, output);
  assert.deepEqual(calls, ['SessionStart', 'PreToolUse']);
  const compact = { context: [] };
  await hooks['experimental.session.compacting']({}, compact);
  assert.deepEqual(compact.context, ['context']);
});

test('distinct sessions receive independent session-start augmentation', async () => {
  const calls = [];
  const hooks = createHooks({ directory: 'repo' }, async (payload) => { calls.push(payload.hook_event_name); return ''; });
  for (const sessionID of ['one', 'two']) {
    await hooks['tool.execute.after']({ sessionID, tool: 'read', args: {} }, { output: '' });
  }
  assert.equal(calls.filter((name) => name === 'SessionStart').length, 2);
});
