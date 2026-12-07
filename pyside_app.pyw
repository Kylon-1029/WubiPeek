# SPDX-License-Identifier: GPL-3.0-only

from pathlib import Path
import runpy


if __name__ == "__main__":
    runpy.run_path(
        str(Path(__file__).with_name("pyside_app.py")),
        run_name="__main__",
    )
