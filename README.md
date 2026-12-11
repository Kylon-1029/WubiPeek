# WubiPeek · 五笔速览

一个轻量级 Windows 五笔速查浮层：默认按 **Alt+F2** 唤起，支持五笔 86/98 编码切换，输入汉字即时查看五笔全码、字根拆解和键盘顺序高亮；按 **Esc** 隐藏到系统托盘。

![WubiPeek 界面预览](docs/screenshot.png)

## 运行要求

WubiPeek 基于 Python 和 PySide6，支持 Windows：

- Windows 10/11 64 位
- Python 3.10 或更高版本
- PySide6 6.8 或更高版本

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

Windows 下也可以直接双击 `run_pyside.vbs`，由 `pythonw` 无控制台启动。脚本使用普通窗口状态，确保设置窗口可以正常打开，但不会创建命令行窗口。

## 打包 Windows 可执行程序

安装构建依赖：

```powershell
python -m pip install -r requirements-build.txt
```

生成单文件程序、发布 ZIP 和 SHA-256 校验文件：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-release.ps1
```

产物位于：

```text
dist/WubiPeek.exe
dist/WubiPeek-1.0.1-windows-x64.zip
dist/SHA256SUMS.txt
```

发布 ZIP 已包含程序、README、许可证和第三方声明。可执行程序未做代码签名，Windows 可能显示 SmartScreen 提示。

## 使用

| 操作 | 说明 |
| --- | --- |
| Alt+F2（可修改） | 全局唤起 / 隐藏浮层 |
| Esc | 隐藏浮层到系统托盘 |
| 右上角 X | 隐藏到系统托盘，不退出应用 |
| 右键托盘图标 | 显示、隐藏、打开设置或退出 |
| Ctrl+Alt+Q | 退出应用 |
| 直接输入 | 唤起后搜索框自动聚焦，可直接输入汉字 |
| 右上角版本按钮 | 在五笔 86 和 98 版之间切换，并记住选择 |
| 输入汉字 | 显示五笔全码、字根拆解和键盘顺序高亮 |
| 悬停键帽 | 查看该键完整口诀与字根组 |

- 搜索只取输入中的第一个汉字，多字输入会在结果中注明。
- 未收录的汉字会明确提示，不会猜测拆解。
- 86 和 98 版都显示完整字根字形、全码与拆解；两套字根字形分别使用项目内置字体显示。
- 托盘右键菜单中的“设置…”可以手动更换显隐快捷键。新快捷键需包含 `Ctrl`、`Alt` 或 `Win`，并会保存到当前用户配置。
- 如果快捷键已被其他程序占用，应用会保留原来可用的快捷键并提示更换。普通启动时若 `Alt+F2` 注册失败，会自动打开快捷键设置；开机静默启动时则显示托盘通知。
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
- 98 版编码与拆解：来自 `yanhuacuo/98wubi-tables`，覆盖 **99753 个单字**，并与 GB18030 单字全码表逐字核对；详见 `docs/wubi98-data.md`。

## 项目结构

```text
pyside_app.py                  PySide6 主程序
pyside_app.pyw                 无控制台启动入口
run_pyside.vbs                 Windows 静默启动脚本
requirements-pyside.txt        Python 运行依赖
data/wubi86-pyside.json        PySide6 直接读取的数据快照
data/wubi98-pyside.json        Wubi 98 编码与拆解快照
scripts/import-wubi98.py       Wubi 98 数据生成脚本
assets/HeiTiZiGen.ttf          字根私用区字符显示字体
assets/98WB-1.otf              Wubi 98 字根私用区字符显示字体
tests/test_pyside_app.py       自动化测试
LICENSE                        GPL-3.0-only 许可证
THIRD_PARTY_NOTICES.md         第三方数据声明
```

## 许可证与第三方数据

本项目原创源代码采用 **GNU General Public License v3.0 only**
（`GPL-3.0-only`）发布，完整文本见 `LICENSE`。

项目包含来自 Rime Wubi 和 WindInput 的派生数据。第三方组件仍分别受其原始许可证约束：

- Rime Wubi：LGPL-3.0，许可证副本见 `licenses/LGPL-3.0.txt`。
- WindInput 拆字数据与 `HeiTiZiGen.ttf`：上游仓库标注 GPL-3.0。
- PySide6/Qt 是运行时依赖，不随源码仓库内置。

完整来源、用途和分发注意事项见 `THIRD_PARTY_NOTICES.md`。
