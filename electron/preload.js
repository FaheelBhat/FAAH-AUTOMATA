const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('faahAPI', {
  startServer: () => ipcRenderer.invoke('server:start'),
  stopServer: () => ipcRenderer.invoke('server:stop'),
  restartServer: () => ipcRenderer.invoke('server:restart'),
  getServerStatus: () => ipcRenderer.invoke('server:status'),
  onServerStateChange: (callback) => {
    ipcRenderer.on('server:state', (_event, state) => callback(state));
  },
});
