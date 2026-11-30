import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { win32 as winPath } from 'node:path';

const DEFAULT_TIMEOUT_MS = 1500;
const MAX_TIMEOUT_MS = 10000;
const DEFAULT_MAX_STDOUT_BYTES = 65536;
const MAX_STDOUT_BYTES = 262144;
const MAX_CONTEXT_CHARS = 12000;
const logTimes = new Map();

function diagnostic(message) {
  const now = Date.now();
  if (now - (logTimes.get(message) || 0) < 60000) return;
  logTimes.set(message, now);
  console.warn(`[codebase-memory-augment] ${message}`);
}

function positiveSetting(value, fallback, maximum) {
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? Math.min(Math.floor(number), maximum) : fallback;
}

function resolveExecutable(bin, platform, fileExists, pathEnv) {
  if (platform !== 'win32') return bin;
  const extension = winPath.extname(bin).toLowerCase();
  if (extension === '.exe') return bin;
  if (extension === '.cmd') {
    const executable = winPath.join(winPath.dirname(bin), `${winPath.basename(bin, extension)}.exe`);
    if (fileExists(executable)) return executable;
    throw new Error('Windows command shim has no sibling executable');
  }
  if (extension) throw new Error('unsupported Windows executable extension');
  const executable = `${bin}.exe`;
  for (const directory of (pathEnv || '').split(';')) {
    const candidate = winPath.join(directory || '.', executable);
    if (fileExists(candidate)) return candidate;
  }
  throw new Error('Windows executable not found');
}

function parseContext(output) {
  const parsed = JSON.parse(output);
  const context = parsed?.hookSpecificOutput?.additionalContext;
  return typeof context === 'string' ? context.slice(0, MAX_CONTEXT_CHARS) : '';
}

export function augment(payload, options = {}) {
  const timeoutMs = positiveSetting(options.timeoutMs ?? process.env.CBM_AUGMENT_TIMEOUT_MS, DEFAULT_TIMEOUT_MS, MAX_TIMEOUT_MS);
  const maxStdoutBytes = positiveSetting(options.maxStdoutBytes ?? process.env.CBM_AUGMENT_MAX_STDOUT_BYTES, DEFAULT_MAX_STDOUT_BYTES, MAX_STDOUT_BYTES);
  const spawnProcess = options.spawnProcess || ((bin, args, config) => spawn(bin, args, config));
  const requestedBin = options.bin || process.env.CBM_BIN || 'codebase-memory-mcp';
  const platform = options.platform || process.platform;
  let bin;
  try {
    bin = resolveExecutable(requestedBin, platform, options.existsSync || existsSync, options.pathEnv || process.env.PATH);
  } catch {
    diagnostic('Windows command shim unavailable');
    return Promise.resolve('');
  }
  return new Promise((resolve) => {
    let child;
    let settled = false;
    let out = '';
    let bytes = 0;
    const finish = (value, diagnosticMessage) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (diagnosticMessage) diagnostic(diagnosticMessage);
      resolve(value);
    };
    const timer = setTimeout(() => {
      try { child?.kill(); } catch {}
      finish('', 'child process timed out');
    }, timeoutMs);
    try {
      child = spawnProcess(bin, ['hook-augment'], {
        shell: false,
        stdio: ['pipe', 'pipe', 'ignore'],
        env: { ...process.env, CBM_LOG_LEVEL: 'error' },
        windowsHide: true,
      });
      child.stdout.on('error', () => {
        try { child.kill(); } catch {}
        finish('', 'child stdout failed');
      });
      child.stdout.on('data', (chunk) => {
        if (settled) return;
        bytes += chunk.length;
        if (bytes > maxStdoutBytes) {
          try { child.kill(); } catch {}
          finish('', 'stdout limit exceeded');
          return;
        }
        out += chunk.toString('utf8');
      });
      child.on('error', () => finish('', 'child process unavailable'));
      child.on('close', (code) => {
        if (settled) return;
        if (code !== 0) return finish('', 'child process returned nonzero exit status');
        try {
          finish(parseContext(out));
        } catch {
          finish('', 'child process returned invalid JSON');
        }
      });
      child.stdin.on('error', () => {
        try { child.kill(); } catch {}
        finish('', 'child stdin failed');
      });
      if (!settled) child.stdin.end(JSON.stringify(payload));
    } catch {
      finish('', 'child process could not start');
    }
  });
}

export function createHooks(ctx, augmentFn = augment) {
  const dir = ctx?.directory;
  const seen = new Set();
  const lifecycle = () => augmentFn({ hook_event_name: 'SessionStart', cwd: dir });
  return {
    'tool.execute.after': async (input, output) => {
      if (typeof output?.output !== 'string') return;
      const pieces = [];
      const sid = input?.sessionID;
      if (typeof sid === 'string' && !seen.has(sid)) {
        seen.add(sid);
        pieces.push(await lifecycle());
      }
      const args = input?.args ?? {};
      const search = input?.tool === 'grep' ? 'Grep' : input?.tool === 'glob' ? 'Glob' : null;
      if (search) {
        pieces.push(await augmentFn({ hook_event_name: 'PreToolUse', tool_name: search, tool_input: args, cwd: dir }));
      } else if (input?.tool === 'read') {
        const filePath = args.filePath ?? args.file_path ?? args.path;
        if (typeof filePath === 'string' && filePath) {
          pieces.push(await augmentFn({ hook_event_name: 'PostToolUse', tool_name: 'Read', tool_input: { file_path: filePath }, cwd: dir }));
        }
      }
      const extra = pieces.filter(Boolean).join('\n').slice(0, MAX_CONTEXT_CHARS);
      if (extra) output.output += `\n${extra}`;
    },
    'experimental.session.compacting': async (_input, output) => {
      const note = await lifecycle();
      if (note && Array.isArray(output?.context) && output.context.length < 100) {
        output.context.push(note.slice(0, MAX_CONTEXT_CHARS));
      }
    },
  };
}
