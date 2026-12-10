# Wubi 98 Data Snapshot

`data/wubi98-pyside.json` is generated from the public-domain
[`yanhuacuo/98wubi-tables`](https://github.com/yanhuacuo/98wubi-tables)
dataset. The PySide application loads it when the scheme switch is set to
Wubi 98.

## Generate

```powershell
python scripts/import-wubi98.py
```

The importer downloads pinned upstream files and verifies their SHA-256 values
before writing the snapshot.

| Input | Pinned value |
| --- | --- |
| `Wubi98-Unicode15.1.txt` | `1d63352c5f6498af0890494af551d698cdca77c7dfc8f9b04178df87defb27f6` |
| `GB18030-27533.txt` | `79c9495006c5518a8e0d5c518862da86326c19b9233c913909767f39ce6e0f18` |
| Upstream commit | `6b8b6fb9d3c34e0d5e3b17211e1f1c100e7eb697` |

## Current Snapshot

- 101,729 source records
- 99,753 characters with full codes and root splits
- 27,535 GB-set characters cross-checked with zero full-code mismatches
- 25 keyboard keys with inferred root groups
- 363 private-use root glyphs in the range `U+F0000..U+F016F`

## Font

The 98 root glyphs use Supplementary Private Use Area-A code points in
`U+F0000..U+F016F`. They are rendered with `assets/98WB-1.otf`, a 12,974,184
byte font obtained from the 98 Wubi font-support package.

- SHA-256:
  `55eae64c47724f22236205810758c5d5c7852bd7ec95c442f627a5ed1b030b39`
- Internal font name: `98WB-1`
- Upstream reference:
  `https://github.com/sdcb/wubi98-viewer/blob/main/data-src/98wb.otf`

The font contains no explicit license record in its OpenType name table. The
distribution decision is documented separately in `THIRD_PARTY_NOTICES.md`.
