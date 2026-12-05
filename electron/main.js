const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const fs = require('fs');
const http = require('http');
const { spawn, execSync } = require('child_process');

// Prevent duplicate instances bouncing in the Dock
const gotSingleInstanceLock = app.requestSingleInstanceLock();
if (!gotSingleInstanceLock) {
  app.quit();
}

let mainWindow = null;
let backendProc = null;
let serverState = 'stopped'; // 'starting' | 'running' | 'stopped' | 'error'
let lastError = null;
let isQuitting = false;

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
  if (backendProc && (serverState === 'running' || serverState === 'starting')) {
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

  const childEnv = { ...process.env, FAAH_ELECTRON: '1', PYTHONUNBUFFERED: '1' };
  delete childEnv.ELECTRON_RUN_AS_NODE;

  backendProc = spawn(pythonBin, [appScript, '--no-browser'], {
    cwd: projectRoot,
    env: childEnv,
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
    if (!isQuitting && serverState !== 'stopped') {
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

function stopBackendSync() {
  serverState = 'stopped';
  lastError = null;
  if (backendProc) {
    const proc = backendProc;
    backendProc = null;
    try {
      proc.kill('SIGTERM');
    } catch (_) {}
  }
  killPort5050();
}

async function stopBackend() {
  stopBackendSync();
  await new Promise((r) => setTimeout(r, 250));
  broadcastState();
  return { state: serverState, error: null };
}

async function restartBackend() {
  await stopBackend();
  return startBackend();
}

function createWindow() {
  if (mainWindow && !mainWindow.isDestroyed()) {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
    mainWindow.focus();
    return;
  }

  mainWindow = new BrowserWindow({
    width: 360,
    height: 490,
    show: false,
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
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.show();
      mainWindow.focus();
    }
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

if (gotSingleInstanceLock) {
  app.on('second-instance', () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.show();
      mainWindow.focus();
    } else {
      createWindow();
    }
  });

  ipcMain.handle('server:start', () => startBackend());
  ipcMain.handle('server:stop', () => stopBackend());
  ipcMain.handle('server:restart', () => restartBackend());
  ipcMain.handle('server:status', () => ({ state: serverState, error: lastError }));

  app.whenReady().then(async () => {
    createWindow();
    await startBackend();
  });

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    } else if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.show();
      mainWindow.focus();
    }
  });

  app.on('before-quit', () => {
    isQuitting = true;
    stopBackendSync();
  });

  app.on('window-all-closed', () => {
    app.quit();
  });
}
