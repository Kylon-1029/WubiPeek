# WubiPeek · 五笔速览

一个轻量级 Windows 五笔 86 字根速查浮层：按 **Alt+F2** 唤起，输入汉字即时查看五笔全码、字根拆解和键盘顺序高亮；按 **Esc** 关闭。

![WubiPeek 界面预览](docs/screenshot.png)

## 运行要求

当前主版本基于 Python 和 PySide6，只支持 Windows：

- Windows 10/11 64 位
- Python 3.10 或更高版本
- PySide6 6.8 或更高版本

普通用户运行 PySide6 版不需要安装 Node.js。

## 安装与启动

安装 Python 依赖：

```powershell
python -m pip install -r requirements-pyside.txt
```

调试启动：

```powershell
python pyside_app.py
```

无控制台启动：

```powershell
pythonw pyside_app.pyw
```

Windows 下也可以直接双击 `run_pyside.vbs`，由 `pythonw` 静默启动。

## 使用

| 操作 | 说明 |
| --- | --- |
| Alt+F2 | 全局唤起 / 隐藏浮层 |
| Esc | 隐藏浮层到系统托盘 |
| 右上角 X | 隐藏到系统托盘，不退出应用 |
| 右键托盘图标 | 显示、隐藏、打开设置或退出 |
| Ctrl+Alt+Q | 退出应用 |
| 直接输入 | 唤起后搜索框自动聚焦，可直接输入汉字 |
| 输入汉字 | 显示字根拆解、五笔全码和键盘顺序高亮 |
| 悬停键帽 | 查看该键完整口诀与字根组 |

- 搜索只取输入中的第一个汉字，多字输入会在结果中注明。
- 未收录的汉字会明确提示，不会猜测拆解。
- 如果 `Ctrl+Alt+Q` 已被其他程序占用，应用会自动改用 `Ctrl+Alt+Shift+Q`。
- 托盘右键菜单中的“设置…”可以开启或关闭开机启动。
- 开机启动会静默运行在系统托盘，不主动弹出速查浮层。
- 开机启动写入当前用户的 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`，不需要管理员权限。

## 数据说明

- 字根口诀与字根组：86 版标准五笔字根口诀，25 键（A–Y，Z 为万能键）。
- 编码数据：由 Rime wubi86 词典转换而来，覆盖 CJK 基本区 **20913 个单字**，取每个字的最长编码。
- 逐字拆解数据：来自 WindInput 的 `wubi86_chaizi.txt`，覆盖 **27823 个单字**；字根使用私用区字符，并由 `HeiTiZiGen.ttf` 显示。
- 编码数据来源：<https://github.com/rime/rime-wubi>。
- 拆解数据与字体来源：<https://github.com/huanfeng/WindInput>。
- WindInput 仓库整体标注为 GPL-3.0；完整来源和许可证说明见 `THIRD_PARTY_NOTICES.md`。

## 项目结构

```text
pyside_app.py                  PySide6 主程序
pyside_app.pyw                 无控制台启动入口
run_pyside.vbs                 Windows 静默启动脚本
requirements-pyside.txt        Python 运行依赖
src/                           旧版 Electron 界面资源
data/roots86.js                25 键口诀与字根组
data/codes86.js                汉字 → 五笔全码
data/splits86.js               汉字 → 字根序列与编码
data/wubi86-pyside.json        PySide6 直接读取的数据快照
assets/HeiTiZiGen.ttf          字根私用区字符显示字体
scripts/export-pyside-data.js  JS 数据转 JSON 快照
tests/test_pyside_app.py       自动化测试
```

## 重新生成数据快照

原始码表放在 `data/*.js` 中。更新这些文件后，可使用 Node.js 重新生成 PySide6 数据快照：

```powershell
node scripts/export-pyside-data.js
```

这一步需要 Node.js 18+，但只在维护数据时需要，运行 PySide6 应用不需要 Node.js。

## 旧版 Electron 实现

仓库仍保留最初的 Electron 实验版本。仅运行该版本时才需要 Node.js 18+：

```powershell
npm install
npm start
```

对应文件为 `main.js`、`preload.js`、`package.json` 和 `src/`。当前发布和使用以 PySide6 版本为准。

## 许可证与第三方数据

本项目原创源代码采用 **GNU General Public License v3.0 only**
（`GPL-3.0-only`）发布，完整文本见 `LICENSE`。

项目包含来自 Rime Wubi 和 WindInput 的派生数据。第三方组件仍分别受其原始许可证约束：

- Rime Wubi：LGPL-3.0，许可证副本见 `licenses/LGPL-3.0.txt`。
- WindInput 拆字数据与 `HeiTiZiGen.ttf`：上游仓库标注 GPL-3.0。
- PySide6/Qt 与 Electron 是运行时依赖，不随源码仓库内置。

完整来源、用途和分发注意事项见 `THIRD_PARTY_NOTICES.md`。
