// SPDX-License-Identifier: GPL-3.0-only

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('overlay', {
  hide: () => ipcRenderer.send('overlay:hide'),
  quit: () => ipcRenderer.send('overlay:quit'),
  onShown: (callback) => ipcRenderer.on('overlay:shown', () => callback()),
  onHiding: (callback) => ipcRenderer.on('overlay:hiding', () => callback()),
  onShortcutFailed: (callback) =>
    ipcRenderer.on('overlay:shortcut-failed', (_event, accelerator) => callback(accelerator)),
  onQuitShortcutFailed: (callback) =>
    ipcRenderer.on('overlay:quit-shortcut-failed', (_event, accelerator) => callback(accelerator))
});
