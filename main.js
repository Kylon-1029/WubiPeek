// SPDX-License-Identifier: GPL-3.0-only

const { app, BrowserWindow, globalShortcut, ipcMain, screen } = require('electron');
const path = require('path');

const TOGGLE_ACCELERATOR = 'Alt+F2';
const QUIT_ACCELERATOR = 'Ctrl+Alt+Q';
const HIDE_ANIMATION_MS = 130;

let win = null;
let quitting = false;

function createWindow() {
  const workArea = screen.getPrimaryDisplay().workAreaSize;
  const width = Math.max(960, Math.min(1280, workArea.width - 32));
  const height = Math.max(560, Math.min(620, workArea.height - 32));

  win = new BrowserWindow({
    width,
    height,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    resizable: false,
    movable: false,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    show: false,
    hasShadow: false,
    roundedCorners: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      spellcheck: false
    }
  });

  win.setAlwaysOnTop(true, 'screen-saver');
  win.loadFile(path.join(__dirname, 'src', 'index.html'));

  win.on('close', (event) => {
    if (!quitting) {
      event.preventDefault();
      hideWindow();
    }
  });

  win.on('closed', () => {
    win = null;
  });
}

function centerOnCursor() {
  if (!win) return;
  const cursor = screen.getCursorScreenPoint();
  const display = screen.getDisplayNearestPoint(cursor);
  const area = display.workArea;
  const [w, h] = win.getSize();
  const x = Math.round(area.x + (area.width - w) / 2);
  const y = Math.round(area.y + (area.height - h) / 2);
  win.setPosition(x, y);
}

function showWindow() {
  if (!win) return;
  centerOnCursor();
  win.setAlwaysOnTop(true, 'screen-saver');
  if (win.isMinimized()) win.restore();
  win.show();
  win.focus();
  win.webContents.send('overlay:shown');
}

function hideWindow() {
  if (!win || !win.isVisible()) return;
  win.webContents.send('overlay:hiding');
  setTimeout(() => {
    if (win && win.isVisible()) win.hide();
  }, HIDE_ANIMATION_MS);
}

function toggleWindow() {
  if (!win) return;
  if (win.isVisible()) hideWindow();
  else showWindow();
}

ipcMain.on('overlay:hide', () => hideWindow());
ipcMain.on('overlay:quit', () => {
  quitting = true;
  app.quit();
});

app.whenReady().then(() => {
  createWindow();

  // 首次启动显示一次，让用户确认工具已就绪；之后用 Alt+F2 唤起
  win.webContents.once('did-finish-load', () => {
    setTimeout(showWindow, 250);
  });

  const toggleOk = globalShortcut.register(TOGGLE_ACCELERATOR, toggleWindow);
  const quitOk = globalShortcut.register(QUIT_ACCELERATOR, () => {
    quitting = true;
    app.quit();
  });

  if (!toggleOk) {
    win.webContents.once('did-finish-load', () => {
      win.webContents.send('overlay:shortcut-failed', TOGGLE_ACCELERATOR);
    });
  }
  if (!quitOk) {
    win.webContents.once('did-finish-load', () => {
      win.webContents.send('overlay:quit-shortcut-failed', QUIT_ACCELERATOR);
    });
  }
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
});

// 窗口只隐藏不销毁，应用常驻后台；退出走 Ctrl+Alt+Q
app.on('window-all-closed', () => {
  if (quitting) app.quit();
});
