const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const fs = require('fs');
const http = require('http');
const { spawn, execSync } = require('child_process');

let mainWindow = null;
let backendProc = null;
let serverState = 'stopped'; // 'starting' | 'running' | 'stopped' | 'error'
let lastError = null;

function resolveProjectRoot() {
  const candidates = [
    path.resolve(__dirname, '..'),
    '/Users/faheelbhat/key/Faah Autonomous',
  ];
  for (const dir of candidates) {
    if (fs.existsSync(path.join(dir, 'app.py')) && fs.existsSync(path.join(dir, 'venv', 'bin', 'python'))) {
      return dir;
    }
  }
  return candidates[1];
}

function broadcastState() {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send('server:state', {
      state: serverState,
      error: lastError,
    });
  }
}

function waitForBackendReady(retries = 25, delayMs = 250) {
  return new Promise((resolve) => {
    let attempts = 0;
    const check = () => {
      attempts += 1;
      const req = http.get('http://127.0.0.1:5050/pairing/status', (res) => {
        res.resume();
        if (res.statusCode === 200) {
          resolve(true);
        } else if (attempts < retries) {
          setTimeout(check, delayMs);
        } else {
          resolve(false);
        }
      });
      req.on('error', () => {
        if (attempts < retries) {
          setTimeout(check, delayMs);
        } else {
          resolve(false);
        }
      });
      req.setTimeout(1000, () => req.destroy());
    };
    check();
  });
}

function killPort5050() {
  try {
    execSync('kill -9 $(lsof -t -i :5050) 2>/dev/null || true', { stdio: 'ignore' });
  } catch (_) {}
}

async function startBackend() {
  if (backendProc && serverState === 'running') {
    return { state: serverState, error: null };
  }

  serverState = 'starting';
  lastError = null;
  broadcastState();

  // Ensure port 5050 is free before starting
  killPort5050();

  const projectRoot = resolveProjectRoot();
  const pythonBin = path.join(projectRoot, 'venv', 'bin', 'python');
  const appScript = path.join(projectRoot, 'app.py');

  backendProc = spawn(pythonBin, [appScript, '--no-browser'], {
    cwd: projectRoot,
    env: {
      ...process.env,
      FAAH_ELECTRON: '1',
      PYTHONUNBUFFERED: '1',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  backendProc.stderr.on('data', (chunk) => {
    const msg = chunk.toString();
    if (msg.includes('Traceback') || msg.includes('Address already in use')) {
      lastError = msg.slice(0, 300);
    }
  });

  backendProc.on('exit', () => {
    backendProc = null;
    if (serverState !== 'stopped') {
      serverState = 'stopped';
      broadcastState();
    }
  });

  const ready = await waitForBackendReady();
  if (ready) {
    serverState = 'running';
    lastError = null;
  } else {
    serverState = 'error';
    lastError = lastError || 'Backend did not respond on port 5050.';
  }
  broadcastState();
  return { state: serverState, error: lastError };
}

async function stopBackend() {
  serverState = 'stopped';
  lastError = null;
  if (backendProc) {
    const proc = backendProc;
    backendProc = null;
    try {
      proc.kill('SIGTERM');
    } catch (_) {}
    await new Promise((r) => setTimeout(r, 400));
    try {
      if (!proc.killed) proc.kill('SIGKILL');
    } catch (_) {}
  }
  killPort5050();
  broadcastState();
  return { state: serverState, error: null };
}

async function restartBackend() {
  await stopBackend();
  return startBackend();
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 360,
    height: 490,
    resizable: false,
    maximizable: false,
    backgroundColor: '#090d14',
    titleBarStyle: 'hiddenInset',
    title: 'Faah Automata',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.loadFile(path.join(__dirname, 'index.html'));
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
    mainWindow.focus();
  });
}

ipcMain.handle('server:start', () => startBackend());
ipcMain.handle('server:stop', () => stopBackend());
ipcMain.handle('server:restart', () => restartBackend());
ipcMain.handle('server:status', () => ({ state: serverState, error: lastError }));

app.whenReady().then(async () => {
  createWindow();
  await startBackend();
});

app.on('will-quit', async () => {
  await stopBackend();
});

app.on('window-all-closed', () => {
  app.quit();
});
