# SPDX-License-Identifier: GPL-3.0-only

from pathlib import Path

from PySide6.QtWidgets import QApplication


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = PROJECT_ROOT / "assets" / "WubiPeek.ico"


def main() -> int:
    import sys

    sys.path.insert(0, str(PROJECT_ROOT))
    from pyside_app import make_app_icon

    app = QApplication([])
    pixmap = make_app_icon().pixmap(256, 256)
    if pixmap.isNull():
        raise RuntimeError("无法生成应用图标")
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not pixmap.save(str(OUTPUT_PATH), "ICO"):
        raise RuntimeError(f"无法写入图标：{OUTPUT_PATH}")
    app.quit()
    print(OUTPUT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
