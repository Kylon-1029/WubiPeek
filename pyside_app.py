# SPDX-License-Identifier: GPL-3.0-only

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import traceback
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

try:
    import winreg
except ImportError:
    winreg = None

from PySide6.QtCore import (
    QAbstractNativeEventFilter,
    QByteArray,
    QEvent,
    QLockFile,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    QStandardPaths,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QFont,
    QFontDatabase,
    QIcon,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


APP_NAME = "五笔字根速查"
TOGGLE_SHORTCUT = "Alt+F2"
QUIT_SHORTCUT = "Ctrl+Alt+Q"
STARTUP_VALUE_NAME = "WubiPeek"
STARTUP_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
ROWS = (
    ("Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"),
    ("A", "S", "D", "F", "G", "H", "J", "K", "L"),
    ("Z", "X", "C", "V", "B", "N", "M"),
)
ZONE_NAMES = {1: "横", 2: "竖", 3: "撇", 4: "捺", 5: "折"}
ZONE_COLORS = {
    1: "#e0a458",
    2: "#5bb8a0",
    3: "#8494de",
    4: "#ce83a3",
    5: "#a6be63",
}
CJK_RANGES = (
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0x20000, 0x2FA1F),
    (0x30000, 0x323AF),
)


def is_han(char: str) -> bool:
    codepoint = ord(char)
    return any(start <= codepoint <= end for start, end in CJK_RANGES)


@dataclass(frozen=True)
class SearchResult:
    character: str
    code: str
    roots: tuple[str, ...] | None
    note: str


class WubiData:
    def __init__(self, project_root: Path) -> None:
        data_path = project_root / "data" / "wubi86-pyside.json"
        with data_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        self.roots: dict[str, dict] = payload["roots"]
        self.codes: dict[str, str] = payload["codes"]
        self.splits: dict[str, dict] = payload["splits"]

    def lookup(self, text: str) -> SearchResult:
        raw = text.strip()
        if not raw:
            raise ValueError("请输入一个汉字")

        han_chars = [char for char in raw if is_han(char)]
        if not han_chars:
            raise ValueError("请输入一个汉字")

        character = han_chars[0]
        split = self.splits.get(character)
        code = split.get("c") if split else self.codes.get(character)
        if not code:
            raise LookupError(f"「{character}」暂未收录")

        note = f"仅取第一个字「{character}」" if len(han_chars) > 1 else ""
        roots = tuple(split.get("r", ())) if split else None
        return SearchResult(character, code.lower(), roots, note)


def build_startup_command(
    project_root: Path,
    executable: Path | None = None,
    *,
    frozen: bool | None = None,
) -> str:
    executable_path = executable or Path(sys.executable)
    is_frozen = (
        bool(getattr(sys, "frozen", False))
        if frozen is None
        else frozen
    )
    if is_frozen:
        arguments = [str(executable_path), "--startup"]
    else:
        pythonw_path = executable_path.with_name("pythonw.exe")
        launcher = pythonw_path if pythonw_path.exists() else executable_path
        arguments = [
            str(launcher),
            str(project_root / "pyside_app.py"),
            "--startup",
        ]
    return subprocess.list2cmdline(arguments)


class StartupManager:
    def __init__(
        self,
        project_root: Path,
        *,
        registry=None,
    ) -> None:
        self.project_root = project_root
        self.registry = winreg if registry is None else registry

    def _require_registry(self):  # type: ignore[no-untyped-def]
        if self.registry is None:
            raise RuntimeError("开机启动设置仅支持 Windows")
        return self.registry

    def is_enabled(self) -> bool:
        registry = self.registry
        if registry is None:
            return False
        try:
            key = registry.OpenKey(
                registry.HKEY_CURRENT_USER,
                STARTUP_RUN_KEY,
                0,
                registry.KEY_READ,
            )
        except FileNotFoundError:
            return False
        try:
            value, _ = registry.QueryValueEx(key, STARTUP_VALUE_NAME)
            return bool(value)
        except FileNotFoundError:
            return False
        finally:
            registry.CloseKey(key)

    def set_enabled(self, enabled: bool) -> None:
        registry = self._require_registry()
        key = registry.CreateKeyEx(
            registry.HKEY_CURRENT_USER,
            STARTUP_RUN_KEY,
            0,
            registry.KEY_SET_VALUE,
        )
        try:
            if enabled:
                command = build_startup_command(self.project_root)
                registry.SetValueEx(
                    key,
                    STARTUP_VALUE_NAME,
                    0,
                    registry.REG_SZ,
                    command,
                )
            else:
                try:
                    registry.DeleteValue(key, STARTUP_VALUE_NAME)
                except FileNotFoundError:
                    pass
        finally:
            registry.CloseKey(key)

    def command(self) -> str:
        return build_startup_command(self.project_root)


def clear_layout(layout: QVBoxLayout | QHBoxLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        child_layout = item.layout()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        elif child_layout is not None:
            clear_layout(child_layout)


def make_label(text: str = "", class_name: str = "", parent: QWidget | None = None) -> QLabel:
    label = QLabel(text, parent)
    if class_name:
        label.setObjectName(class_name)
    return label


def make_icon(kind: str, size: int = 18, color: str = "#a7b0be") -> QIcon:
    ratio = 2
    pixmap = QPixmap(size * ratio, size * ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.8 * ratio)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.scale(ratio, ratio)

    if kind == "search":
        painter.drawEllipse(3.2, 3.2, 8.2, 8.2)
        painter.drawLine(10.2, 10.2, 15.0, 15.0)
    elif kind == "close":
        painter.drawLine(4.2, 4.2, 13.8, 13.8)
        painter.drawLine(13.8, 4.2, 4.2, 13.8)
    elif kind == "hide":
        painter.drawLine(2.8, 9.0, 15.2, 9.0)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return QIcon(pixmap)


def make_app_icon(size: int = 64) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#f0a93b"))
    painter.drawRoundedRect(QRect(2, 2, size - 4, size - 4), 14, 14)
    painter.setPen(QColor("#1a1207"))
    font = QFont("Microsoft YaHei UI", 28, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(QRect(0, 1, size, size), Qt.AlignmentFlag.AlignCenter, "五")
    painter.end()
    return QIcon(pixmap)


def private_glyph_stylesheet(family: str, pixel_size: int) -> str:
    escaped_family = family.replace("\\", "\\\\").replace("'", "\\'")
    return (
        f"font-family: '{escaped_family}'; "
        f"font-size: {pixel_size}px; "
        "color: #e9edf3;"
    )


STYLE_SHEET = """
QWidget {
  color: #e9edf3;
  font-family: "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC";
  font-size: 12px;
}

QFrame#topBar, QFrame#resultPanel, QFrame#board {
  background-color: rgba(13, 16, 21, 238);
  border: 1px solid rgba(255, 255, 255, 22);
  border-radius: 14px;
}

QFrame#topBar {
  background-color: rgba(13, 16, 21, 246);
}

QFrame#searchBox {
  background-color: rgba(5, 8, 12, 235);
  border: 1px solid rgba(255, 255, 255, 24);
  border-radius: 10px;
}

QFrame#searchBox[focused="true"] {
  border: 1px solid rgba(240, 169, 59, 160);
  background-color: rgba(5, 8, 12, 250);
}

QLineEdit#searchInput {
  background: transparent;
  border: 0;
  padding: 0;
  color: #e9edf3;
  selection-background-color: rgba(240, 169, 59, 90);
  selection-color: #ffffff;
  font-size: 14px;
}

QLineEdit#searchInput::placeholder {
  color: #77828f;
}

QLabel#brandMark {
  min-width: 34px;
  max-width: 34px;
  min-height: 34px;
  max-height: 34px;
  border-radius: 9px;
  background-color: #f0a93b;
  color: #1a1207;
  font-size: 18px;
  font-weight: 700;
}

QLabel#brandTitle {
  color: #e9edf3;
  font-size: 15px;
  font-weight: 600;
}

QLabel#brandSub, QLabel#hintText, QLabel#metaText, QLabel#idleText {
  color: #77828f;
  font-size: 11px;
}

QLabel#shortcutWarning {
  color: #f0a93b;
  font-size: 11px;
}

QToolButton#iconButton {
  background: transparent;
  border: 1px solid rgba(255, 255, 255, 22);
  border-radius: 6px;
}

QToolButton#iconButton:hover {
  background-color: rgba(255, 255, 255, 12);
  border-color: rgba(255, 255, 255, 44);
}

QToolButton#iconButton:pressed {
  background-color: rgba(255, 255, 255, 20);
}

QFrame#keyCard {
  background-color: rgba(25, 30, 38, 252);
  border: 1px solid rgba(255, 255, 255, 22);
  border-radius: 9px;
}

QFrame#keyCard:hover {
  border-color: rgba(255, 255, 255, 52);
  background-color: rgba(31, 37, 46, 255);
}

QFrame#keyCard[hit="true"] {
  border-color: rgba(240, 169, 59, 220);
  background-color: rgba(54, 43, 25, 255);
}

QLabel#keyLetter {
  font-family: "Cascadia Mono", "Consolas";
  font-size: 18px;
  font-weight: 700;
}

QLabel#keyPosition, QLabel#keyRoots {
  color: #77828f;
  font-family: "Cascadia Mono", "Consolas";
  font-size: 9px;
}

QLabel#keyMnemonic {
  color: #bcc5d1;
  font-size: 10px;
  line-height: 1.25;
}

QLabel#keyZone {
  font-size: 9px;
  font-weight: 600;
}

QLabel#hitBadge {
  min-width: 20px;
  max-height: 18px;
  padding: 0 4px;
  border-radius: 9px;
  background-color: #f0a93b;
  color: #1a1207;
  font-family: "Cascadia Mono", "Consolas";
  font-size: 9px;
  font-weight: 700;
}

QLabel#zoneLegend {
  color: #77828f;
  font-size: 10px;
}

QFrame#codeCell {
  min-width: 38px;
  max-width: 48px;
  min-height: 42px;
  max-height: 48px;
  background-color: rgba(255, 255, 255, 13);
  border: 1px solid rgba(255, 255, 255, 24);
  border-radius: 7px;
}

QLabel#codeIndex {
  color: #77828f;
  font-family: "Cascadia Mono", "Consolas";
  font-size: 8px;
}

QLabel#codeLetter {
  color: #f0a93b;
  font-family: "Cascadia Mono", "Consolas";
  font-size: 17px;
  font-weight: 700;
}

QLabel#resultChar {
  color: #f4f7fb;
  font-size: 34px;
  font-weight: 600;
}

QLabel#resultNote {
  color: #f0a93b;
  font-size: 10px;
}

QFrame#splitItem, QFrame#codeStep {
  background-color: rgba(255, 255, 255, 10);
  border: 1px solid rgba(255, 255, 255, 18);
  border-radius: 7px;
}

QLabel#splitIndex, QLabel#stepIndex, QLabel#arrow {
  color: #77828f;
  font-family: "Cascadia Mono", "Consolas";
  font-size: 9px;
}

QLabel#splitKey, QLabel#stepKey {
  color: #f0a93b;
  font-family: "Cascadia Mono", "Consolas";
  font-size: 13px;
  font-weight: 700;
}

QLabel#splitZone, QLabel#stepRoots {
  color: #a7b0be;
  font-size: 10px;
}

QLabel#messageTitle {
  color: #e9edf3;
  font-size: 14px;
}

QLabel#messageSub {
  color: #77828f;
  font-size: 11px;
}

QToolTip {
  background-color: #090c11;
  color: #e9edf3;
  border: 1px solid rgba(255, 255, 255, 52);
  padding: 8px;
}

QMenu {
  background-color: #11151b;
  color: #e9edf3;
  border: 1px solid rgba(255, 255, 255, 28);
  padding: 5px;
}

QMenu::item {
  padding: 7px 24px 7px 12px;
  border-radius: 5px;
}

QMenu::item:selected {
  background-color: rgba(240, 169, 59, 36);
  color: #ffffff;
}

QDialog#settingsDialog {
  background-color: #11151b;
}

QLabel#settingsTitle {
  color: #f4f7fb;
  font-size: 18px;
  font-weight: 600;
}

QLabel#settingsDescription, QLabel#settingsPath, QLabel#settingsStatus {
  color: #8e98a6;
  font-size: 11px;
}

QLabel#settingsStatus {
  color: #f0a93b;
}

QCheckBox {
  color: #e9edf3;
  font-size: 13px;
  spacing: 9px;
}

QCheckBox::indicator {
  width: 17px;
  height: 17px;
  border: 1px solid rgba(255, 255, 255, 46);
  border-radius: 4px;
  background-color: rgba(255, 255, 255, 8);
}

QCheckBox::indicator:checked {
  border-color: #f0a93b;
  background-color: #f0a93b;
}

QDialogButtonBox QPushButton {
  min-width: 76px;
  padding: 6px 14px;
  border: 1px solid rgba(255, 255, 255, 36);
  border-radius: 6px;
  background-color: rgba(255, 255, 255, 8);
  color: #e9edf3;
}

QDialogButtonBox QPushButton:hover {
  border-color: rgba(240, 169, 59, 150);
  background-color: rgba(240, 169, 59, 26);
}
"""


class KeyCard(QFrame):
    def __init__(self, letter: str, root_data: dict | None, key_width: int) -> None:
        super().__init__()
        self.letter = letter
        self.root_data = root_data
        self.setObjectName("keyCard")
        self.setProperty("hit", False)
        self.setFixedWidth(key_width)
        self.setFixedHeight(118)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 7, 9, 7)
        layout.setSpacing(3)

        strip = QFrame()
        strip.setFixedHeight(2)
        strip.setStyleSheet(
            f"background-color: {ZONE_COLORS.get(root_data['zone']) if root_data else '#56606d'};"
            "border: 0; border-radius: 1px;"
        )
        layout.addWidget(strip)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(4)
        letter_label = make_label(letter, "keyLetter")
        letter_label.setStyleSheet(
            f"color: {ZONE_COLORS.get(root_data['zone']) if root_data else '#77828f'};"
        )
        head.addWidget(letter_label)
        head.addStretch(1)
        if root_data:
            position_label = make_label(f"{root_data['zone']}{root_data['pos']}", "keyPosition")
            head.addWidget(position_label)
        else:
            head.addWidget(make_label("万能", "keyPosition"))
        layout.addLayout(head)

        if root_data:
            mnemonic = make_label(root_data["mnemonic"], "keyMnemonic")
            mnemonic.setWordWrap(True)
            mnemonic.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
            )
            mnemonic.setMinimumHeight(48)
            mnemonic.setMaximumHeight(58)
            layout.addWidget(mnemonic)
            layout.addStretch(1)

            roots = root_data.get("roots", [])
            root_text = " ".join(roots[:4])
            if len(roots) > 4:
                root_text += " …"
            roots_label = make_label(root_text, "keyRoots")
            roots_label.setToolTip("字根组：" + " ".join(roots))
            layout.addWidget(roots_label)

            zone = ZONE_NAMES[root_data["zone"]]
            zone_label = make_label(zone, "keyZone")
            zone_label.setStyleSheet(f"color: {ZONE_COLORS[root_data['zone']]};")
            layout.addWidget(zone_label)
            tooltip = (
                f"<b>{letter}</b> · {zone}区 {root_data['zone']}{root_data['pos']}位"
                f"<br>{root_data['mnemonic']}"
                f"<br><span style='color:#a7b0be'>{' '.join(roots)}</span>"
            )
            self.setToolTip(tooltip)
        else:
            text = make_label("万能键 / 学习键", "keyMnemonic")
            text.setWordWrap(True)
            layout.addWidget(text)
            layout.addStretch(1)
            layout.addWidget(make_label("不属于字根", "keyRoots"))
            self.setToolTip("<b>Z</b><br>万能键或学习键，不属于五笔字根。")

        self.badge = make_label("", "hitBadge", self)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.hide()

    def set_hit(self, indices: Iterable[int]) -> None:
        values = tuple(indices)
        self.setProperty("hit", bool(values))
        self.badge.setText("·".join(str(index) for index in values))
        self.badge.setVisible(bool(values))
        if values:
            self.badge.adjustSize()
            self.badge.move(self.width() - self.badge.width() - 7, 7)
            self.badge.raise_()
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        if self.badge.isVisible():
            self.badge.adjustSize()
            self.badge.move(self.width() - self.badge.width() - 7, 7)


class ResultPanel(QFrame):
    def __init__(self, private_font_family: str) -> None:
        super().__init__()
        self.private_font_family = private_font_family
        self.setObjectName("resultPanel")
        self.setFixedHeight(114)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(15, 10, 15, 10)
        self.layout.setSpacing(8)
        self.show_idle()

    def _reset(self) -> None:
        clear_layout(self.layout)

    def show_idle(self) -> None:
        self._reset()
        text = make_label(
            "输入一个汉字，查看五笔全码、逐字根拆解与键盘顺序高亮。",
            "idleText",
        )
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout.addWidget(text)

    def show_message(self, title: str, subtitle: str = "") -> None:
        self._reset()
        self.layout.addStretch(1)
        title_label = make_label(title, "messageTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout.addWidget(title_label)
        if subtitle:
            subtitle_label = make_label(subtitle, "messageSub")
            subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.layout.addWidget(subtitle_label)
        self.layout.addStretch(1)

    def show_result(
        self,
        result: SearchResult,
        roots_data: dict[str, dict],
    ) -> None:
        self._reset()
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(14)
        top.addWidget(make_label(result.character, "resultChar"))

        code_row = QHBoxLayout()
        code_row.setContentsMargins(0, 0, 0, 0)
        code_row.setSpacing(6)
        for index, letter in enumerate(result.code, start=1):
            cell = QFrame()
            cell.setObjectName("codeCell")
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(4, 3, 4, 3)
            cell_layout.setSpacing(0)
            index_label = make_label(str(index), "codeIndex")
            index_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            code_label = make_label(letter.upper(), "codeLetter")
            code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cell_layout.addWidget(index_label)
            cell_layout.addWidget(code_label)
            code_row.addWidget(cell)
        top.addLayout(code_row)
        top.addStretch(1)

        meta = QVBoxLayout()
        meta.setContentsMargins(0, 0, 0, 0)
        meta.setSpacing(2)
        meta_label = make_label(f"编码 {len(result.code)} 码", "metaText")
        meta_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        meta.addWidget(meta_label)
        if result.note:
            note_label = make_label(result.note, "resultNote")
            note_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            meta.addWidget(note_label)
        top.addLayout(meta)
        self.layout.addLayout(top)

        if result.roots:
            self._add_split_steps(result, roots_data)
        else:
            self._add_code_steps(result, roots_data)

    def _add_split_steps(
        self,
        result: SearchResult,
        roots_data: dict[str, dict],
    ) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(7)
        roots = result.roots or ()
        for index, root in enumerate(roots):
            if index:
                row.addWidget(make_label("→", "arrow"))
            key = result.code[index].upper() if index < len(result.code) else ""
            data = roots_data.get(key)
            item = QFrame()
            item.setObjectName("splitItem")
            item_layout = QHBoxLayout(item)
            item_layout.setContentsMargins(8, 4, 8, 4)
            item_layout.setSpacing(6)
            item_layout.addWidget(make_label(str(index + 1), "splitIndex"))
            glyph = make_label(root, "splitGlyph")
            glyph.setStyleSheet(
                private_glyph_stylesheet(self.private_font_family, 22)
            )
            item_layout.addWidget(glyph)
            item_layout.addWidget(make_label(key, "splitKey"))
            if data:
                item_layout.addWidget(
                    make_label(
                        f"{ZONE_NAMES[data['zone']]}区 {data['zone']}{data['pos']}",
                        "splitZone",
                    )
                )
            row.addWidget(item)
        row.addStretch(1)
        self.layout.addLayout(row)

    def _add_code_steps(
        self,
        result: SearchResult,
        roots_data: dict[str, dict],
    ) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(7)
        for index, letter in enumerate(result.code, start=1):
            key = letter.upper()
            data = roots_data.get(key, {})
            item = QFrame()
            item.setObjectName("codeStep")
            item_layout = QHBoxLayout(item)
            item_layout.setContentsMargins(8, 4, 8, 4)
            item_layout.setSpacing(6)
            item_layout.addWidget(make_label(str(index), "stepIndex"))
            item_layout.addWidget(make_label(key, "stepKey"))
            if data:
                item_layout.addWidget(
                    make_label(
                        f"{ZONE_NAMES[data['zone']]}区 {data['zone']}{data['pos']}",
                        "splitZone",
                    )
                )
                item_layout.addWidget(
                    make_label(" ".join(data["roots"][:5]), "stepRoots")
                )
            row.addWidget(item)
        row.addStretch(1)
        self.layout.addLayout(row)


class SettingsDialog(QDialog):
    def __init__(self, startup_manager: StartupManager) -> None:
        super().__init__()
        self.startup_manager = startup_manager
        self.setObjectName("settingsDialog")
        self.setWindowTitle("WubiPeek 设置")
        self.setWindowIcon(make_app_icon())
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setStyleSheet(STYLE_SHEET)
        self.setFixedWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        layout.addWidget(make_label("WubiPeek 设置", "settingsTitle"))

        description = make_label(
            "开机后自动在系统托盘中静默启动，按 Alt+F2 随时唤起。",
            "settingsDescription",
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        self.startup_checkbox = QCheckBox("开机时自动启动")
        self.startup_checkbox.setChecked(startup_manager.is_enabled())
        self.startup_checkbox.stateChanged.connect(self._on_startup_changed)
        layout.addWidget(self.startup_checkbox)

        self.status_label = make_label("", "settingsStatus")
        layout.addWidget(self.status_label)

        command_label = make_label(
            "启动命令：" + startup_manager.command(),
            "settingsPath",
        )
        command_label.setWordWrap(True)
        command_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(command_label)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_button = buttons.button(QDialogButtonBox.StandardButton.Close)
        if close_button:
            close_button.setText("关闭")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._update_status()

    def _update_status(self) -> None:
        enabled = self.startup_checkbox.isChecked()
        self.status_label.setText("当前状态：已开启" if enabled else "当前状态：未开启")

    def _on_startup_changed(self, state: int) -> None:
        enabled = state == Qt.CheckState.Checked.value
        try:
            self.startup_manager.set_enabled(enabled)
        except (OSError, RuntimeError) as exc:
            self.startup_checkbox.blockSignals(True)
            self.startup_checkbox.setChecked(not enabled)
            self.startup_checkbox.blockSignals(False)
            QMessageBox.warning(
                self,
                APP_NAME,
                f"无法更新开机启动设置：\n{exc}",
            )
        self._update_status()


class WubiOverlay(QWidget):
    def __init__(
        self,
        data: WubiData,
        project_root: Path,
        *,
        enable_hotkeys: bool = True,
        enable_tray: bool = True,
    ) -> None:
        super().__init__()
        self.data = data
        self.project_root = project_root
        self.startup_manager = StartupManager(project_root)
        self.enable_hotkeys = enable_hotkeys and sys.platform.startswith("win")
        self.enable_tray = enable_tray
        self.quitting = False
        self.hide_when_faded = False
        self.key_cards: dict[str, KeyCard] = {}
        self.hotkey_manager: WindowsHotkeyManager | None = None
        self.tray_icon: QSystemTrayIcon | None = None
        self.quit_accelerator = QUIT_SHORTCUT

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(make_app_icon())
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setStyleSheet(STYLE_SHEET)

        screen = QApplication.primaryScreen()
        available = screen.availableGeometry()
        self.key_width = max(78, min(106, int((available.width() - 64) / 10.8)))
        window_width = min(1300, max(980, available.width() - 56))
        window_height = min(650, max(610, available.height() - 60))
        self.setFixedSize(window_width, window_height)

        self._build_ui()
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(150)
        self._fade.finished.connect(self._on_fade_finished)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(70)
        self._debounce.timeout.connect(self.run_search)

        QShortcut(QKeySequence("Escape"), self, activated=self.hide_overlay)
        QShortcut(QKeySequence("Ctrl+Alt+Q"), self, activated=self.quit_app)
        QShortcut(QKeySequence("Ctrl+Alt+Shift+Q"), self, activated=self.quit_app)

        self.winId()
        if self.enable_hotkeys:
            self.hotkey_manager = WindowsHotkeyManager(
                int(self.winId()),
                toggle_callback=self.toggle_overlay,
                quit_callback=self.quit_app,
            )
            failures = self.hotkey_manager.register()
            self.quit_accelerator = self.hotkey_manager.quit_accelerator
            if failures:
                self.shortcut_warning.setText(" · ".join(failures) + " 注册失败")
                self.shortcut_warning.show()
            elif self.quit_accelerator != QUIT_SHORTCUT:
                self.shortcut_warning.setText(
                    f"{QUIT_SHORTCUT} 被占用，改用 {self.quit_accelerator}"
                )
                self.shortcut_warning.show()
        if self.enable_tray:
            self._setup_tray()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 17)
        root.setSpacing(10)

        top_bar = QFrame()
        top_bar.setObjectName("topBar")
        top_bar.setFixedHeight(62)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(14, 9, 14, 9)
        top_layout.setSpacing(14)

        brand_mark = make_label("五", "brandMark")
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_layout.addWidget(brand_mark)

        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(1)
        brand_text.addWidget(make_label("五笔字根速查", "brandTitle"))
        brand_text.addWidget(make_label("86 版 · 字根 / 全码 / 拆解", "brandSub"))
        top_layout.addLayout(brand_text)

        self.search_box = QFrame()
        self.search_box.setObjectName("searchBox")
        self.search_box.setProperty("focused", False)
        self.search_box.setFixedHeight(42)
        self.search_box.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        search_layout = QHBoxLayout(self.search_box)
        search_layout.setContentsMargins(11, 0, 8, 0)
        search_layout.setSpacing(8)

        search_icon = QLabel()
        search_icon.setPixmap(make_icon("search", 16, "#77828f").pixmap(16, 16))
        search_icon.setFixedSize(16, 16)
        search_layout.addWidget(search_icon)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("输入一个汉字，查看五笔拆解")
        self.search_input.setMaxLength(12)
        self.search_input.setClearButtonEnabled(False)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        search_layout.addWidget(self.search_input, 1)

        self.clear_button = QToolButton()
        self.clear_button.setObjectName("iconButton")
        self.clear_button.setIcon(make_icon("close", 12, "#77828f"))
        self.clear_button.setIconSize(QSize(12, 12))
        self.clear_button.setFixedSize(25, 25)
        self.clear_button.setToolTip("清空搜索")
        self.clear_button.clicked.connect(self.clear_search)
        self.clear_button.hide()
        search_layout.addWidget(self.clear_button)
        top_layout.addWidget(self.search_box, 1)

        hint = QVBoxLayout()
        hint.setContentsMargins(0, 0, 0, 0)
        hint.setSpacing(0)
        hint_label = make_label(f"{TOGGLE_SHORTCUT} 显隐 · Esc 关闭", "hintText")
        hint_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        hint.addWidget(hint_label)
        self.shortcut_warning = make_label("", "shortcutWarning")
        self.shortcut_warning.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.shortcut_warning.hide()
        hint.addWidget(self.shortcut_warning)
        top_layout.addLayout(hint)

        self.hide_button = QToolButton()
        self.hide_button.setObjectName("iconButton")
        self.hide_button.setIcon(make_icon("close", 13, "#a7b0be"))
        self.hide_button.setIconSize(QSize(13, 13))
        self.hide_button.setFixedSize(27, 27)
        self.hide_button.setToolTip("隐藏到托盘（Esc）")
        self.hide_button.clicked.connect(self.hide_to_tray)
        top_layout.addWidget(self.hide_button)
        root.addWidget(top_bar)

        board = QFrame()
        board.setObjectName("board")
        board_layout = QVBoxLayout(board)
        board_layout.setContentsMargins(12, 11, 12, 9)
        board_layout.setSpacing(7)
        for row_letters in ROWS:
            row_widget = QWidget()
            row_widget.setFixedHeight(118)
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(7)
            row_layout.addStretch(1)
            for letter in row_letters:
                card = KeyCard(letter, self.data.roots.get(letter), self.key_width)
                self.key_cards[letter] = card
                row_layout.addWidget(card)
            row_layout.addStretch(1)
            board_layout.addWidget(row_widget)

        legend_row = QHBoxLayout()
        legend_row.setContentsMargins(5, 1, 5, 0)
        legend_row.setSpacing(12)
        legend_row.addStretch(1)
        for zone, name in ZONE_NAMES.items():
            legend = make_label(
                f"● {name}区 {zone}1–{zone}5",
                "zoneLegend",
            )
            legend.setStyleSheet(
                f"color: {ZONE_COLORS[zone]}; font-size: 10px;"
            )
            legend_row.addWidget(legend)
        legend_row.addStretch(1)
        board_layout.addLayout(legend_row)
        board.setFixedHeight(414)
        root.addWidget(board)

        font_id = QFontDatabase.addApplicationFont(
            str(self.project_root / "assets" / "HeiTiZiGen.ttf")
        )
        families = QFontDatabase.applicationFontFamilies(font_id)
        private_font_family = families[0] if families else "Microsoft YaHei UI"
        self.result_panel = ResultPanel(private_font_family)
        root.addWidget(self.result_panel)

        self.search_input.installEventFilter(self)

    def _setup_tray(self) -> None:
        self.tray_icon = QSystemTrayIcon(make_app_icon(), self)
        self.tray_icon.setToolTip(APP_NAME)
        menu = QMenu()
        show_action = QAction("显示速查", self)
        show_action.triggered.connect(self.show_overlay)
        hide_action = QAction("隐藏浮层", self)
        hide_action.triggered.connect(self.hide_overlay)
        settings_action = QAction("设置…", self)
        settings_action.triggered.connect(self.open_settings)
        quit_action = QAction(f"退出（{self.quit_accelerator}）", self)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(show_action)
        menu.addAction(hide_action)
        menu.addSeparator()
        menu.addAction(settings_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_overlay()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.startup_manager)
        dialog.exec()

    def eventFilter(self, watched, event) -> bool:  # type: ignore[no-untyped-def]
        if watched is self.search_input:
            if event.type() == QEvent.Type.FocusIn:
                self.search_box.setProperty("focused", True)
                self.search_box.style().unpolish(self.search_box)
                self.search_box.style().polish(self.search_box)
            elif event.type() == QEvent.Type.FocusOut:
                self.search_box.setProperty("focused", False)
                self.search_box.style().unpolish(self.search_box)
                self.search_box.style().polish(self.search_box)
        return super().eventFilter(watched, event)

    def _on_search_text_changed(self, text: str) -> None:
        self.clear_button.setVisible(bool(text.strip()))
        self._debounce.start()

    def clear_search(self) -> None:
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)
        self.clear_button.hide()
        self.reset_hits()
        self.result_panel.show_idle()
        self.search_input.setFocus()

    def reset_search(self) -> None:
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)
        self.clear_button.hide()
        self.reset_hits()
        self.result_panel.show_idle()

    def set_query(self, text: str) -> None:
        self.search_input.setText(text)
        self.run_search()

    def run_search(self) -> None:
        self._debounce.stop()
        raw = self.search_input.text()
        self.clear_button.setVisible(bool(raw.strip()))
        self.reset_hits()
        if not raw.strip():
            self.result_panel.show_idle()
            return
        try:
            result = self.data.lookup(raw)
        except ValueError:
            self.result_panel.show_message("请输入一个汉字", "例如：想、键、五、笔")
            return
        except LookupError as exc:
            self.result_panel.show_message(str(exc), "可换一个汉字再试")
            return

        self.highlight_code(result.code)
        self.result_panel.show_result(result, self.data.roots)

    def reset_hits(self) -> None:
        for card in self.key_cards.values():
            card.set_hit(())

    def highlight_code(self, code: str) -> None:
        positions: dict[str, list[int]] = {}
        for index, letter in enumerate(code, start=1):
            key = letter.upper()
            positions.setdefault(key, []).append(index)
        for key, indices in positions.items():
            card = self.key_cards.get(key)
            if card:
                card.set_hit(indices)

    def center_on_cursor(self) -> None:
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        x = area.x() + (area.width() - self.width()) // 2
        y = area.y() + (area.height() - self.height()) // 2
        self.move(x, y)

    def show_overlay(self) -> None:
        self.center_on_cursor()
        self.reset_search()
        self.hide_when_faded = False
        self._fade.stop()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        self.search_input.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

    def hide_overlay(self) -> None:
        if not self.isVisible():
            return
        self.hide_when_faded = True
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _on_fade_finished(self) -> None:
        if self.hide_when_faded:
            self.hide_when_faded = False
            self.hide()

    def toggle_overlay(self) -> None:
        if self.isVisible() and self.windowOpacity() > 0.01:
            self.hide_overlay()
        else:
            self.show_overlay()

    def hide_to_tray(self) -> None:
        self.hide_overlay()

    def quit_app(self) -> None:
        if self.quitting:
            return
        self.quitting = True
        if self.hotkey_manager:
            self.hotkey_manager.unregister()
        if self.tray_icon:
            self.tray_icon.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if self.quitting:
            event.accept()
        else:
            event.ignore()
            self.hide_overlay()


if sys.platform.startswith("win"):
    WM_HOTKEY = 0x0312
    MOD_ALT = 0x0001
    MOD_CONTROL = 0x0002
    MOD_SHIFT = 0x0004
    VK_F2 = 0x71
    VK_Q = 0x51
    HOTKEY_TOGGLE_ID = 0xB501
    HOTKEY_QUIT_ID = 0xB502
    HOTKEY_IDS = (HOTKEY_TOGGLE_ID, HOTKEY_QUIT_ID)

    class WindowsHotkeyFilter(QAbstractNativeEventFilter):
        def __init__(
            self,
            toggle_callback: Callable[[], None],
            quit_callback: Callable[[], None],
        ) -> None:
            super().__init__()
            self.toggle_callback = toggle_callback
            self.quit_callback = quit_callback

        def nativeEventFilter(
            self,
            event_type: QByteArray | bytes,
            message: int,
        ) -> tuple[bool, int]:
            try:
                msg = wintypes.MSG.from_address(int(message))
            except (TypeError, ValueError):
                return False, 0
            if msg.message != WM_HOTKEY:
                return False, 0
            if msg.wParam == HOTKEY_TOGGLE_ID:
                QTimer.singleShot(0, self.toggle_callback)
                return True, 0
            if msg.wParam == HOTKEY_QUIT_ID:
                QTimer.singleShot(0, self.quit_callback)
                return True, 0
            return False, 0


class WindowsHotkeyManager:
    def __init__(
        self,
        hwnd: int,
        toggle_callback: Callable[[], None],
        quit_callback: Callable[[], None],
    ) -> None:
        self.hwnd = hwnd
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.RegisterHotKey.argtypes = (
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT,
        )
        self.user32.RegisterHotKey.restype = wintypes.BOOL
        self.user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
        self.user32.UnregisterHotKey.restype = wintypes.BOOL
        self.event_filter = WindowsHotkeyFilter(toggle_callback, quit_callback)
        QApplication.instance().installNativeEventFilter(self.event_filter)
        self.registered: list[int] = []
        self.quit_accelerator = QUIT_SHORTCUT

    def register(self) -> list[str]:
        failures: list[str] = []
        if self.user32.RegisterHotKey(
            self.hwnd, HOTKEY_TOGGLE_ID, MOD_ALT, VK_F2
        ):
            self.registered.append(HOTKEY_TOGGLE_ID)
        else:
            failures.append(TOGGLE_SHORTCUT)

        if self.user32.RegisterHotKey(
            self.hwnd, HOTKEY_QUIT_ID, MOD_CONTROL | MOD_ALT, VK_Q
        ):
            self.registered.append(HOTKEY_QUIT_ID)
        elif self.user32.RegisterHotKey(
            self.hwnd,
            HOTKEY_QUIT_ID,
            MOD_CONTROL | MOD_ALT | MOD_SHIFT,
            VK_Q,
        ):
            self.registered.append(HOTKEY_QUIT_ID)
            self.quit_accelerator = "Ctrl+Alt+Shift+Q"
        else:
            failures.append(QUIT_SHORTCUT)
        return failures

    def unregister(self) -> None:
        for hotkey_id in self.registered:
            self.user32.UnregisterHotKey(self.hwnd, hotkey_id)
        self.registered.clear()
        app = QApplication.instance()
        if app:
            app.removeNativeEventFilter(self.event_filter)


def capture_screenshot(window: WubiOverlay, output: Path, query: str) -> None:
    window.show_overlay()
    if query:
        window.set_query(query)
    output.parent.mkdir(parents=True, exist_ok=True)
    QApplication.processEvents()
    pixmap = window.grab()
    if not pixmap.save(str(output)):
        raise RuntimeError(f"截图保存失败：{output}")
    print(f"Screenshot: {output}")
    window.quitting = True
    QApplication.quit()


def install_exception_logger(project_root: Path) -> None:
    def handle_exception(exc_type, exc_value, exc_traceback) -> None:  # type: ignore[no-untyped-def]
        log_path = project_root / "pyside_app-error.log"
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        log_path.write_text(text, encoding="utf-8")
        QMessageBox.critical(
            None,
            f"{APP_NAME}发生错误",
            f"错误信息已写入：\n{log_path}",
        )

    sys.excepthook = handle_exception


def main() -> int:
    parser = argparse.ArgumentParser(description="五笔 86 版字根速查（PySide6）")
    parser.add_argument("--screenshot", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--query", default="", help=argparse.SUPPRESS)
    parser.add_argument("--no-hotkeys", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--no-tray", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--startup", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    install_exception_logger(project_root)

    lock = None
    if not args.screenshot:
        lock_path = os.path.join(
            QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.TempLocation
            ),
            "wubi86-pyside.lock",
        )
        lock = QLockFile(lock_path)
        if not lock.tryLock(100):
            QMessageBox.information(
                None,
                APP_NAME,
                "应用已经在运行。\n可以按 Alt+F2 唤起，或从系统托盘打开。",
            )
            return 0

    try:
        data = WubiData(project_root)
    except Exception as exc:
        QMessageBox.critical(None, APP_NAME, f"码表加载失败：\n{exc}")
        return 1

    window = WubiOverlay(
        data,
        project_root,
        enable_hotkeys=not args.no_hotkeys and not args.screenshot,
        enable_tray=not args.no_tray and not args.screenshot,
    )
    app._wubi_lock = lock  # type: ignore[attr-defined]
    app._wubi_window = window  # type: ignore[attr-defined]

    if args.screenshot:
        QTimer.singleShot(
            180,
            lambda: capture_screenshot(window, args.screenshot, args.query),
        )
    elif not args.startup:
        QTimer.singleShot(220, window.show_overlay)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
