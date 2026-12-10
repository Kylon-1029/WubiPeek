# SPDX-License-Identifier: GPL-3.0-only

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QFontInfo
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pyside_app import (  # noqa: E402
    HOTKEY_TOGGLE_ID,
    STARTUP_RUN_KEY,
    STARTUP_VALUE_NAME,
    SettingsDialog,
    StartupManager,
    ShortcutSettings,
    WubiData,
    WindowsHotkeyManager,
    WubiOverlay,
    build_startup_command,
    normalize_toggle_shortcut,
    shortcut_to_win_hotkey,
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


class FakeUser32:
    def __init__(self) -> None:
        self.registered: dict[int, tuple[int, int]] = {}
        self.blocked: set[tuple[int, int]] = set()

    def RegisterHotKey(self, _hwnd, hotkey_id, modifiers, virtual_key):  # noqa: N802
        key = (modifiers, virtual_key)
        if key in self.blocked or key in self.registered.values():
            return 0
        self.registered[hotkey_id] = key
        return 1

    def UnregisterHotKey(self, _hwnd, hotkey_id):  # noqa: N802
        self.registered.pop(hotkey_id, None)
        return 1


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


class ShortcutTests(unittest.TestCase):
    def test_normalizes_valid_shortcut_and_rejects_reserved_or_bare_key(self) -> None:
        self.assertEqual(
            normalize_toggle_shortcut("Ctrl+Alt+F3"),
            "Ctrl+Alt+F3",
        )
        with self.assertRaises(ValueError):
            normalize_toggle_shortcut("F2")
        with self.assertRaises(ValueError):
            normalize_toggle_shortcut("Ctrl+Alt+Q")
        with self.assertRaises(ValueError):
            normalize_toggle_shortcut("Alt+F2, Alt+F3")

    def test_shortcut_settings_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_path = Path(temp_dir) / "settings.ini"
            settings = QSettings(
                str(settings_path),
                QSettings.Format.IniFormat,
            )
            shortcuts = ShortcutSettings(settings)
            self.assertEqual(shortcuts.toggle_shortcut(), "Alt+F2")
            self.assertEqual(
                shortcuts.set_toggle_shortcut("Ctrl+Alt+F3"),
                "Ctrl+Alt+F3",
            )

            reloaded = ShortcutSettings(
                QSettings(str(settings_path), QSettings.Format.IniFormat)
            )
            self.assertEqual(reloaded.toggle_shortcut(), "Ctrl+Alt+F3")
            self.assertEqual(reloaded.scheme(), "86")
            self.assertEqual(reloaded.set_scheme("98"), "98")
            self.assertEqual(
                ShortcutSettings(
                    QSettings(str(settings_path), QSettings.Format.IniFormat)
                ).scheme(),
                "98",
            )

    def test_maps_qt_shortcut_to_windows_hotkey(self) -> None:
        binding = shortcut_to_win_hotkey("Alt+F2")
        self.assertEqual(binding.modifiers, 0x0001)
        self.assertEqual(binding.virtual_key, 0x71)


class SettingsDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_escape_closes_dialog_from_shortcut_editor(self) -> None:
        dialog = SettingsDialog(
            StartupManager(PROJECT_ROOT, registry=FakeRegistry()),
            "Alt+F5",
            lambda shortcut: (True, f"已设置为 {shortcut}"),
        )
        dialog.show()
        dialog.shortcut_edit.setFocus()
        QTest.qWait(50)

        QTest.keyClick(dialog.shortcut_edit, Qt.Key.Key_Escape)
        self.app.processEvents()

        self.assertFalse(dialog.isVisible())
        dialog.deleteLater()


class WindowsHotkeyManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.user32 = FakeUser32()
        self.manager = WindowsHotkeyManager(
            1,
            toggle_callback=lambda: None,
            quit_callback=lambda: None,
            user32=self.user32,
        )

    def tearDown(self) -> None:
        self.manager.unregister()
        self.app.processEvents()

    def test_switches_shortcut_after_successful_registration(self) -> None:
        self.assertFalse(self.manager.register("Alt+F2"))
        self.assertTrue(self.manager.toggle_registered)

        success, message = self.manager.set_toggle_shortcut("Ctrl+Alt+F3")

        self.assertTrue(success)
        self.assertIn("Ctrl+Alt+F3", message)
        self.assertEqual(self.manager.toggle_accelerator, "Ctrl+Alt+F3")
        binding = shortcut_to_win_hotkey("Ctrl+Alt+F3")
        self.assertEqual(
            self.user32.registered[HOTKEY_TOGGLE_ID],
            (binding.modifiers, binding.virtual_key),
        )

    def test_recovers_when_default_shortcut_is_unavailable(self) -> None:
        blocked = shortcut_to_win_hotkey("Alt+F2")
        self.user32.blocked.add((blocked.modifiers, blocked.virtual_key))

        self.assertIn("Alt+F2", self.manager.register("Alt+F2"))
        self.assertFalse(self.manager.toggle_registered)

        success, _ = self.manager.set_toggle_shortcut("Ctrl+Alt+F3")

        self.assertTrue(success)
        self.assertTrue(self.manager.toggle_registered)
        self.assertEqual(self.manager.toggle_accelerator, "Ctrl+Alt+F3")

    def test_keeps_previous_shortcut_when_new_one_is_occupied(self) -> None:
        self.manager.register("Alt+F2")
        blocked = shortcut_to_win_hotkey("Ctrl+Alt+F3")
        self.user32.blocked.add((blocked.modifiers, blocked.virtual_key))

        success, message = self.manager.set_toggle_shortcut("Ctrl+Alt+F3")

        self.assertFalse(success)
        self.assertIn("Alt+F2", message)
        self.assertEqual(self.manager.toggle_accelerator, "Alt+F2")
        self.assertTrue(self.manager.toggle_registered)
        old_binding = shortcut_to_win_hotkey("Alt+F2")
        self.assertEqual(
            self.user32.registered[HOTKEY_TOGGLE_ID],
            (old_binding.modifiers, old_binding.virtual_key),
        )


class WubiDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = WubiData(PROJECT_ROOT, "86")
        cls.data98 = WubiData(PROJECT_ROOT, "98")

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

    def test_wubi98_dataset_and_lookup(self) -> None:
        self.assertEqual(self.data98.scheme, "98")
        self.assertEqual(len(self.data98.roots), 25)
        self.assertEqual(len(self.data98.codes), 99753)
        self.assertEqual(len(self.data98.splits), 99753)

        result = self.data98.lookup("我")
        self.assertEqual(result.code, "trny")
        self.assertEqual(len(result.roots or ()), 4)


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.data = WubiData(PROJECT_ROOT)

    def setUp(self) -> None:
        self.settings_dir = tempfile.TemporaryDirectory()
        self.shortcut_settings = ShortcutSettings(
            QSettings(
                str(Path(self.settings_dir.name) / "settings.ini"),
                QSettings.Format.IniFormat,
            )
        )
        self.window = WubiOverlay(
            self.data,
            PROJECT_ROOT,
            enable_hotkeys=False,
            enable_tray=False,
            shortcut_settings=self.shortcut_settings,
        )

    def tearDown(self) -> None:
        if self.window.settings_dialog is not None:
            self.window.settings_dialog.reject()
            self.app.processEvents()
        self.window.quitting = True
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.settings_dir.cleanup()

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

    def test_switch_to_wubi98_updates_codes_and_persists_scheme(self) -> None:
        self.assertEqual(self.window.scheme, "86")
        self.assertTrue(self.window.set_scheme("98"))

        self.assertEqual(self.window.data.scheme, "98")
        self.assertEqual(self.window.scheme_button.text(), "98 版")
        self.assertIn("98 版", self.window.brand_sub_label.text())

        self.window.set_query("我")
        self.assertEqual(
            sorted(
                letter
                for letter, card in self.window.key_cards.items()
                if card.property("hit")
            ),
            ["N", "R", "T", "Y"],
        )
        glyphs = self.window.result_panel.findChildren(QLabel, "splitGlyph")
        self.assertEqual(len(glyphs), 4)
        self.assertTrue(
            all(QFontInfo(label.font()).exactMatch() for label in glyphs)
        )
        self.assertEqual(self.shortcut_settings.scheme(), "98")

    def test_escape_hides_visible_overlay(self) -> None:
        self.window.show_overlay()
        QTest.qWait(250)
        self.assertTrue(self.window.isVisible())

        QTest.keyClick(self.window.search_input, Qt.Key.Key_Escape)
        for _ in range(10):
            if not self.window.isVisible():
                break
            QTest.qWait(50)

        self.assertFalse(self.window.isVisible())

    def test_open_settings_shows_on_first_request(self) -> None:
        self.window.open_settings()
        QTest.qWait(50)

        dialog = self.window.settings_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.isVisible())

        self.window.open_settings()
        self.assertIs(self.window.settings_dialog, dialog)

        dialog.reject()
        self.app.processEvents()
        self.assertIsNone(self.window.settings_dialog)

    def test_tray_settings_action_shows_dialog_on_first_trigger(self) -> None:
        self.window._create_tray_menu()
        self.assertIsNotNone(self.window.settings_action)

        self.window.settings_action.trigger()
        self.app.processEvents()
        self.assertIsNone(self.window.settings_dialog)

        QTest.qWait(250)

        dialog = self.window.settings_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.isVisible())

    def test_top_right_button_hides_to_tray(self) -> None:
        self.assertEqual(self.window.hide_button.toolTip(), "隐藏到托盘（Esc）")
        with patch.object(self.window, "hide_overlay") as hide_overlay:
            self.window.hide_button.click()
            hide_overlay.assert_called_once_with()

