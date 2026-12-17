import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

const rootDir = resolve(import.meta.dirname, '..');
const backendOnly = process.argv.includes('--backend-only');

function detectPython() {
  const candidates = [
    resolve(rootDir, '.venv', 'Scripts', 'python.exe'),
    resolve(rootDir, '.venv', 'bin', 'python'),
    'py',
    'python',
    'python3',
  ];

  for (const cmd of candidates) {
    if (cmd.includes('\\') || cmd.includes('/')) {
      if (!existsSync(cmd)) continue;
    }
    const probe = spawnSync(cmd, ['-c', 'import fastapi, uvicorn, CoolProp'], {
      cwd: rootDir,
      stdio: 'ignore',
      windowsHide: true,
    });
    if (probe.status === 0) {
      return cmd;
    }
  }
  return null;
}

function prefixStream(stream, tag, writer) {
  let buf = '';
  stream.on('data', (chunk) => {
    buf += chunk.toString();
    const lines = buf.split(/\r?\n/);
    buf = lines.pop() ?? '';
    for (const line of lines) {
      if (line.length > 0) writer.write(`[${tag}] ${line}\n`);
    }
  });
  stream.on('end', () => {
    if (buf.length > 0) writer.write(`[${tag}] ${buf}\n`);
  });
}

function killTree(child) {
  if (!child || child.killed || child.exitCode !== null) return;
  if (process.platform === 'win32') {
    spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], {
      stdio: 'ignore',
      windowsHide: true,
    });
  } else {
    child.kill('SIGTERM');
  }
}

const pythonCmd = detectPython();
if (!pythonCmd) {
  console.error(
    '[api] Python dengan fastapi, uvicorn, dan CoolProp tidak ditemukan. '
    + 'Pastikan dependensi backend terpasang (pip install -r requirements.txt).'
  );
  process.exit(1);
}

const children = [];
let shuttingDown = false;

function shutdown(code = 0) {
  if (shuttingDown) return;
  shuttingDown = true;
  for (const ch of children) killTree(ch);
  process.exit(code);
}

process.on('SIGINT', () => shutdown(0));
process.on('SIGTERM', () => shutdown(0));
process.on('exit', () => {
  for (const ch of children) killTree(ch);
});

const apiProc = spawn(
  pythonCmd,
  ['-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '8000', '--reload'],
  { cwd: rootDir, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true }
);
children.push(apiProc);
prefixStream(apiProc.stdout, 'api', process.stdout);
prefixStream(apiProc.stderr, 'api', process.stderr);

apiProc.on('exit', (code) => {
  if (!shuttingDown) {
    console.error(`[api] berhenti (kode ${code ?? 0})`);
    shutdown(code ?? 1);
  }
});

if (!backendOnly) {
  const viteBin = resolve(rootDir, 'node_modules', 'vite', 'bin', 'vite.js');
  const webProc = spawn(
    process.execPath,
    [viteBin, '--config', 'frontend/vite.config.ts', '--host', '127.0.0.1', '--port', '5173'],
    { cwd: rootDir, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true }
  );
  children.push(webProc);
  prefixStream(webProc.stdout, 'web', process.stdout);
  prefixStream(webProc.stderr, 'web', process.stderr);

  webProc.on('exit', (code) => {
    if (!shuttingDown) {
      console.error(`[web] berhenti (kode ${code ?? 0})`);
      shutdown(code ?? 1);
    }
  });
}
