#!/usr/bin/env node
import { spawn } from 'node:child_process';
import net from 'node:net';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..');
const backendDir = path.join(rootDir, 'backend');
const frontendDir = path.join(rootDir, 'frontend');

function isPortOpen(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const socket = new net.Socket();
    socket.setTimeout(600);
    socket.once('connect', () => {
      socket.destroy();
      resolve(true);
    });
    socket.once('timeout', () => {
      socket.destroy();
      resolve(false);
    });
    socket.once('error', () => {
      resolve(false);
    });
    socket.connect(port, host);
  });
}

const children = [];

function shutdown() {
  for (const child of children) {
    if (!child.killed) {
      child.kill('SIGTERM');
    }
  }
  process.exit(0);
}

process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);

async function main() {
  const backendUp = await isPortOpen(8000);
  if (backendUp) {
    console.log('[CropCart] Backend already listening at http://127.0.0.1:8000');
  } else {
    console.log('[CropCart] Starting FastAPI backend on http://127.0.0.1:8000 ...');
    const backend = spawn(
      'python3',
      ['-m', 'uvicorn', 'app.main:app', '--reload', '--host', '127.0.0.1', '--port', '8000'],
      { cwd: backendDir, stdio: 'inherit' }
    );
    children.push(backend);
    backend.on('exit', (code) => {
      if (code !== null && code !== 0) {
        console.error(`[CropCart] Backend exited with code ${code}`);
      }
    });
  }

  const frontendUp = await isPortOpen(5173);
  if (frontendUp) {
    console.log('[CropCart] Frontend already listening at http://127.0.0.1:5173');
  } else {
    console.log('[CropCart] Starting Vite frontend on http://127.0.0.1:5173 ...');
    const npmBin =
      process.platform === 'win32' ? 'npm.cmd' : path.join(path.dirname(process.execPath), 'npm');
    const frontend = spawn(npmBin, ['run', 'dev'], {
      cwd: frontendDir,
      stdio: 'inherit',
    });
    children.push(frontend);
    frontend.on('exit', (code) => {
      if (code !== null && code !== 0) {
        console.error(`[CropCart] Frontend exited with code ${code}`);
      }
      shutdown();
    });
  }

  if (children.length === 0) {
    console.log('[CropCart] Both servers are already live:');
    console.log('  Web App : http://127.0.0.1:5173/');
    console.log('  API Docs: http://127.0.0.1:8000/docs');
  }
}

main();
