# SPDX-License-Identifier: GPL-3.0-only

import sys
import unittest
from pathlib import Path

from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QApplication, QLabel


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pyside_app import WubiData, WubiOverlay  # noqa: E402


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

