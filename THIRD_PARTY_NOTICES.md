# Third-Party Notices

This repository contains original application code and data derived from
third-party projects. The GNU General Public License version 3 applies to the
original project code. Third-party components remain subject to their own
licenses and attribution requirements.

## Rime Wubi

- Project: `rime/rime-wubi`
- URL: https://github.com/rime/rime-wubi
- License: GNU Lesser General Public License v3.0
- Used for: Wubi 86 code tables and derived data in `data/codes86.js`
- License copy: `licenses/LGPL-3.0.txt`

## WindInput

- Project: `huanfeng/WindInput`
- URL: https://github.com/huanfeng/WindInput
- License: GNU General Public License v3.0
- Used for: `wubi86_chaizi.txt`-derived character splitting data,
  `data/splits86.js`, the generated `data/wubi86-pyside.json`, and
  `assets/HeiTiZiGen.ttf`
- License copy: `LICENSE`

No separate file-level license was identified for the upstream splitting data
or font. They are distributed here as part of the WindInput-derived dataset,
with the repository-level GPL-3.0 license retained.

## 98五笔资源库

- Project: `yanhuacuo/98wubi-tables`
- URL: https://github.com/yanhuacuo/98wubi-tables
- License: The Unlicense / public domain
- Used for: `data/wubi98-pyside.json`, generated from
  `Wubi98-Unicode15.1.txt` and cross-checked against `GB18030-27533.txt`
- Pinned commit: `6b8b6fb9d3c34e0d5e3b17211e1f1c100e7eb697`

The generated snapshot is loaded when the Wubi 98 scheme is selected. See
`docs/wubi98-data.md` for source checksums, generation instructions, and the
private-use code point range.

### Wubi 98 root font

- File: `assets/98WB-1.otf`
- Internal font name: `98WB-1`
- Reference URL:
  https://github.com/sdcb/wubi98-viewer/blob/main/data-src/98wb.otf
- SHA-256:
  `55eae64c47724f22236205810758c5d5c7852bd7ec95c442f627a5ed1b030b39`
- Used for: rendering Wubi 98 private-use root glyphs

No separate license record was found in the font metadata or the 98 Wubi font
support package. Review the font distribution terms before a public binary
release.

## PySide6 / Qt

- Project: Qt for Python
- URL: https://github.com/qtproject/pyside-pyside-setup
- License options: LGPL-3.0-only, GPL-2.0-only, GPL-3.0-only, or a Qt
  commercial license, depending on the distribution and use case
- Used for: the Python desktop application runtime

PySide6 and Qt are not vendored in this repository. Users install them through
their selected distribution channel and must comply with the applicable Qt
license.

## Electron

- Project: Electron
- URL: https://github.com/electron/electron
- License: MIT
- Used for: the optional Electron implementation in `main.js`, `preload.js`,
  and `src/`

Electron and npm dependencies are not vendored in the public source tree.

## Distribution Notes

- Keep `LICENSE`, this notice file, and `licenses/LGPL-3.0.txt` with source and
  binary distributions.
- Provide the corresponding source code when distributing GPL-covered builds.
- Do not remove upstream attribution when regenerating data.
- If upstream projects change their licensing or provide file-specific terms,
  update this notice and the bundled license copies accordingly.
