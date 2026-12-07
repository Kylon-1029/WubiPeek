# WubiPeek · 五笔速览

一个轻量级 Windows 五笔 86 字根速查浮层：按 **Alt+F2** 唤起，输入汉字即时查看五笔全码、字根拆解和键盘顺序高亮；按 **Esc** 关闭。

![WubiPeek 界面预览](docs/screenshot.png)

## 运行要求

- Windows / macOS / Linux
- Node.js 18 或更高版本

## PySide6 桌面版（推荐在 Windows 使用）

项目内已提供独立的 PySide6 版本，可直接使用当前电脑上的全局快捷键和系统托盘：

```bash
python pyside_app.py
```

当前电脑可直接双击 `run_pyside.vbs` 无控制台启动。需要重新安装运行依赖时：

```bash
python -m pip install -r requirements-pyside.txt
```

PySide6 版与原 Electron 版共用码表来源，数据快照为 `data/wubi86-pyside.json`。如原始 JS 数据有更新，重新生成快照：

```bash
node scripts/export-pyside-data.js
```

PySide6 版快捷键：

| 操作 | 说明 |
| --- | --- |
| Alt+F2 | 全局唤起 / 隐藏 |
| Esc | 隐藏浮层 |
| Ctrl+Alt+Q | 退出应用 |
| 右键托盘图标 | 显示、隐藏、打开设置或退出 |

如果 `Ctrl+Alt+Q` 已被其他程序占用，PySide6 版会自动改用 `Ctrl+Alt+Shift+Q`，并在顶部显示提示。

托盘右键菜单中的“设置…”可以开启或关闭开机启动。开机启动会静默运行在系统托盘，不主动弹出速查浮层。该设置仅写入当前用户的 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`，不需要管理员权限。

## 安装与启动

```bash
npm install
npm start
```

首次安装会下载 Electron（约数百 MB），需要几分钟。启动后应用会显示一次浮层作为引导，之后按 Alt+F2 唤起。

## 使用

| 操作 | 说明 |
| --- | --- |
| Alt+F2 | 唤起 / 隐藏浮层（全局快捷键，在其他软件上也可用） |
| Esc | 关闭浮层 |
| 直接输入 | 唤起后搜索框自动聚焦，可直接输入汉字 |
| 输入汉字 | 显示字根拆解（字根 → 按键 → 区位）与五笔全码，并在键盘上按顺序高亮对应键位 |
| 悬停键帽 | 查看该键完整口诀与字根组 |
| Ctrl + Alt + Q | 退出应用 |

- 唤起后搜索框会自动获得焦点，可以直接输入汉字，无需再用鼠标点击。
- 搜索只取输入中的第一个汉字，多字输入会在结果里注明。
- 未收录的字会明确提示，不会猜测拆解。

## 数据说明

- 字根口诀与字根组：86 版标准五笔字根口诀，25 键（A–Y，Z 为万能键）。
- 编码数据：由 Rime wubi86 词典转换而来，覆盖 CJK 基本区 **20913 个单字**，取每个字的最长编码（全码）。
- 逐字拆解数据：来自 WindInput 的 `wubi86_chaizi.txt`，覆盖 **27823 个单字**，每个字的字根序列与编码一一对应；字根使用私用区字符，配合 `HeiTiZiGen.ttf` 字体显示。
- 来源：编码数据 <https://github.com/rime/rime-wubi>；拆解数据与字体 <https://github.com/huanfeng/WindInput>（`data/schemas/wubi86/`）。
- 说明：WindInput 仓库整体标注为 GPL-3.0；拆字数据与字体未发现单独的逐文件许可证声明。相关来源和许可说明见 `THIRD_PARTY_NOTICES.md`。

## 项目结构

```
main.js                 主进程：透明置顶窗口、Alt+F2 全局热键、Esc 隐藏、退出
preload.js              安全 IPC 桥
src/index.html          界面结构
src/styles.css          深色 HUD 样式
src/renderer.js         键盘图、搜索、高亮、结果面板
data/roots86.js         25 键口诀与字根组
data/codes86.js         汉字 → 五笔全码（20913 字）
data/splits86.js        汉字 → 字根序列与编码（27823 字）
assets/HeiTiZiGen.ttf   字根私用区字符显示字体
scripts/build-codes.js  从 Rime 词典重新生成 codes86.js
scripts/build-splits.js 从 WindInput 拆字库生成 splits86.js
```

## 修改快捷键

编辑 `main.js` 顶部的：

```js
const TOGGLE_ACCELERATOR = 'Alt+F2';
const QUIT_ACCELERATOR = 'Ctrl+Alt+Q';
```

> 注意：唤起键使用 Alt+F2。它与 Snipaste 默认占用的 F1 / F3 不冲突，也不影响资源管理器里纯 F2 的重命名（修饰键不同）。如果仍与其他软件冲突导致注册失败，界面会给出提示，可在 `main.js` 顶部改成其他组合。

## 重新生成编码表

如果更新了 Rime 词典，可重新生成：

```bash
node scripts/build-codes.js /path/to/wubi86.dict.yaml data/codes86.js
node scripts/build-splits.js /path/to/wubi86_chaizi.txt data/splits86.js
```

## 许可证与第三方数据

本项目原创源代码采用 **GNU General Public License v3.0 only**
（`GPL-3.0-only`）发布，完整文本见 `LICENSE`。

项目包含来自 Rime Wubi 和 WindInput 的派生数据。第三方组件仍分别受其原始许可证约束：

- Rime Wubi：LGPL-3.0，许可证副本见 `licenses/LGPL-3.0.txt`。
- WindInput 拆字数据与 `HeiTiZiGen.ttf`：上游仓库标注 GPL-3.0。
- PySide6/Qt 与 Electron 是运行时依赖，不随源码仓库内置。

完整来源、用途和分发注意事项见 `THIRD_PARTY_NOTICES.md`。
