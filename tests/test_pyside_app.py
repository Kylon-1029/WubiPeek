# SPDX-License-Identifier: GPL-3.0-only

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QApplication, QLabel


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pyside_app import (  # noqa: E402
    STARTUP_RUN_KEY,
    STARTUP_VALUE_NAME,
    StartupManager,
    WubiData,
    WubiOverlay,
    build_startup_command,
)


class FakeKey:
    def __init__(self) -> None:
        self.closed = False


class FakeRegistry:
    HKEY_CURRENT_USER = object()
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self) -> None:
        self.key = FakeKey()
        self.exists = False
        self.values: dict[str, str] = {}

    def OpenKey(self, _root, _path, _reserved, _access) -> FakeKey:  # noqa: N802
        if not self.exists:
            raise FileNotFoundError
        return self.key

    def CreateKeyEx(self, _root, _path, _reserved, _access) -> FakeKey:  # noqa: N802
        self.exists = True
        return self.key

    def QueryValueEx(self, _key, name: str):  # noqa: N802
        if name not in self.values:
            raise FileNotFoundError
        return self.values[name], self.REG_SZ

    def SetValueEx(self, _key, name: str, _reserved, _kind, value: str) -> None:  # noqa: N802
        self.values[name] = value

    def DeleteValue(self, _key, name: str) -> None:  # noqa: N802
        if name not in self.values:
            raise FileNotFoundError
        del self.values[name]

    def CloseKey(self, _key) -> None:  # noqa: N802
        pass


class StartupManagerTests(unittest.TestCase):
    def test_command_for_source_and_packaged_modes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            project_root = Path(temp_dir)
            bin_dir = project_root / "bin"
            bin_dir.mkdir()
            python = bin_dir / "python.exe"
            pythonw = bin_dir / "pythonw.exe"
            python.touch()
            pythonw.touch()

            source_command = build_startup_command(
                project_root,
                python,
                frozen=False,
            )
            self.assertIn("pythonw.exe", source_command)
            self.assertIn("pyside_app.py", source_command)
            self.assertIn("--startup", source_command)

            exe_path = project_root / "WubiPeek.exe"
            packaged_command = build_startup_command(
                project_root,
                exe_path,
                frozen=True,
            )
            self.assertIn("WubiPeek.exe", packaged_command)
            self.assertIn("--startup", packaged_command)

    def test_fake_registry_enable_and_disable(self) -> None:
        registry = FakeRegistry()
        manager = StartupManager(PROJECT_ROOT, registry=registry)

        self.assertFalse(manager.is_enabled())
        manager.set_enabled(True)
        self.assertTrue(manager.is_enabled())
        self.assertIn(STARTUP_VALUE_NAME, registry.values)
        self.assertIn("pyside_app.py", registry.values[STARTUP_VALUE_NAME])
        self.assertEqual(STARTUP_RUN_KEY, r"Software\Microsoft\Windows\CurrentVersion\Run")

        manager.set_enabled(False)
        self.assertFalse(manager.is_enabled())


class WubiDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = WubiData(PROJECT_ROOT)

    def test_dataset_sizes(self) -> None:
        self.assertEqual(len(self.data.roots), 25)
        self.assertEqual(len(self.data.codes), 20913)
        self.assertEqual(len(self.data.splits), 27823)

    def test_lookup_split_character(self) -> None:
        result = self.data.lookup("你")
        self.assertEqual(result.character, "你")
        self.assertEqual(result.code, "wqiy")
        self.assertEqual(len(result.roots or ()), 4)

    def test_lookup_first_han_character(self) -> None:
        result = self.data.lookup("  A想B键 ")
        self.assertEqual(result.character, "想")
        self.assertEqual(result.code, "shnu")
        self.assertIn("仅取第一个字", result.note)

    def test_invalid_input(self) -> None:
        with self.assertRaises(ValueError):
            self.data.lookup("abc")


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.data = WubiData(PROJECT_ROOT)

    def setUp(self) -> None:
        self.window = WubiOverlay(
            self.data,
            PROJECT_ROOT,
            enable_hotkeys=False,
            enable_tray=False,
        )

    def tearDown(self) -> None:
        self.window.quitting = True
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_search_highlights_code_order(self) -> None:
        self.window.set_query("你")
        self.assertEqual(self.window.search_input.text(), "你")
        self.assertEqual(
            sorted(
                letter
                for letter, card in self.window.key_cards.items()
                if card.property("hit")
            ),
            ["I", "Q", "W", "Y"],
        )
        self.assertEqual(self.window.key_cards["W"].badge.text(), "1")
        self.assertEqual(self.window.key_cards["Q"].badge.text(), "2")
        glyphs = self.window.result_panel.findChildren(QLabel, "splitGlyph")
        self.assertEqual(len(glyphs), 4)
        self.assertTrue(all(QFontInfo(label.font()).exactMatch() for label in glyphs))

    def test_clear_returns_to_idle(self) -> None:
        self.window.set_query("你")
        self.window.clear_search()
        self.assertEqual(self.window.search_input.text(), "")
        self.assertFalse(
            any(card.property("hit") for card in self.window.key_cards.values())
        )

    def test_top_right_button_hides_to_tray(self) -> None:
        self.assertEqual(self.window.hide_button.toolTip(), "隐藏到托盘（Esc）")
        with patch.object(self.window, "hide_overlay") as hide_overlay:
            self.window.hide_button.click()
            hide_overlay.assert_called_once_with()

