"""
SiteSecureVision — First-Run Setup / Configuration Screen
==========================================================
Displayed the very first time the application is launched
(before the main window).  Collects:
  • Authorised MAC address
  • List of IP cameras (RTSP URLs + auto-generated IDs / names)

On completion it:
  1.  Writes ``sitesecurevision.lic`` via ``license_manager``
  2.  Bulk-inserts cameras into the MongoDB database
  3.  Emits ``setup_complete`` so the launcher can proceed
"""

from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

import requests
from PyQt6.QtCore import Qt, pyqtSignal, QThread, QPropertyAnimation, QEasingCurve, QSize
from PyQt6.QtGui import (
    QColor, QFont, QFontDatabase, QIcon, QLinearGradient,
    QPainter, QPixmap, QPen, QBrush, QGuiApplication
)
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy,
    QSpacerItem, QStackedWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QHeaderView, QGraphicsDropShadowEffect,
    QDialog
)

sys.path.insert(0, str(Path(__file__).parent.parent))
from license_manager import save_cameras  # noqa: E402

BACKEND_URL = "http://127.0.0.1:5000"

# ─────────────────────────────────────────────────────────────────────────────
# Palette & helpers
# ─────────────────────────────────────────────────────────────────────────────
P_BG        = "#0f172a"   # main dark navy
P_CARD      = "#1e293b"   # card surface
P_BORDER    = "#334155"   # subtle borders
P_ACCENT    = "#6366f1"   # indigo accent
P_ACCENT2   = "#818cf8"   # lighter indigo
P_GREEN     = "#22c55e"
P_RED       = "#ef4444"
P_TEXT      = "#f1f5f9"
P_MUTED     = "#94a3b8"
P_INPUT_BG  = "#0f172a"
P_INPUT_BD  = "#475569"

STEP_STYLE = f"""
    QWidget {{
        background: {P_BG};
        color: {P_TEXT};
        font-family: 'Inter', 'Segoe UI', sans-serif;
    }}
    QLineEdit {{
        background: {P_INPUT_BG};
        color: {P_TEXT};
        border: 1.5px solid {P_INPUT_BD};
        border-radius: 8px;
        padding: 10px 14px;
        font-size: 13px;
    }}
    QLineEdit:focus {{
        border: 1.5px solid {P_ACCENT};
    }}
    QTableWidget {{
        background: {P_CARD};
        color: {P_TEXT};
        border: 1px solid {P_BORDER};
        border-radius: 8px;
        gridline-color: {P_BORDER};
        font-size: 13px;
    }}
    QTableWidget::item {{
        padding: 6px 10px;
    }}
    QHeaderView::section {{
        background: #1a2540;
        color: {P_MUTED};
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        padding: 8px 10px;
        border: none;
        border-bottom: 1px solid {P_BORDER};
    }}
    QScrollBar:vertical {{
        background: {P_CARD};
        width: 6px;
        border-radius: 3px;
    }}
    QScrollBar::handle:vertical {{
        background: {P_BORDER};
        border-radius: 3px;
    }}
"""

_BTN_PRIMARY = f"""
    QPushButton {{
        background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {P_ACCENT}, stop:1 #8b5cf6);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 12px 28px;
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton:hover {{
        background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #4f46e5, stop:1 #7c3aed);
    }}
    QPushButton:pressed {{
        background: #3730a3;
    }}
    QPushButton:disabled {{
        background: {P_BORDER};
        color: {P_MUTED};
    }}
"""

_BTN_GHOST = f"""
    QPushButton {{
        background: transparent;
        color: {P_MUTED};
        border: 1.5px solid {P_BORDER};
        border-radius: 10px;
        padding: 12px 28px;
        font-size: 14px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        border-color: {P_ACCENT2};
        color: {P_TEXT};
    }}
"""

_BTN_ICON = f"""
    QPushButton {{
        background: {P_CARD};
        color: {P_TEXT};
        border: 1px solid {P_BORDER};
        border-radius: 8px;
        padding: 7px 14px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background: {P_ACCENT};
        border-color: {P_ACCENT};
        color: white;
    }}
"""

_BTN_DANGER = f"""
    QPushButton {{
        background: transparent;
        color: {P_RED};
        border: 1px solid {P_RED};
        border-radius: 8px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background: {P_RED};
        color: white;
    }}
"""


def _label(text: str, size: int = 13, bold: bool = False,
           color: str = P_TEXT, parent=None) -> QLabel:
    lbl = QLabel(text, parent)
    lbl.setStyleSheet(
        f"font-size: {size}px; font-weight: {'700' if bold else '400'}; color: {color};"
        "background: transparent; border: none;"
    )
    return lbl


def _shadow(widget, radius: int = 20, color: str = "#000000", alpha: int = 80):
    eff = QGraphicsDropShadowEffect(widget)
    c = QColor(color)
    c.setAlpha(alpha)
    eff.setColor(c)
    eff.setBlurRadius(radius)
    eff.setOffset(0, 4)
    widget.setGraphicsEffect(eff)


def _primary_btn(text: str, parent=None) -> QPushButton:
    btn = QPushButton(text, parent)
    btn.setStyleSheet(_BTN_PRIMARY)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setFixedHeight(46)
    return btn


def _ghost_btn(text: str, parent=None) -> QPushButton:
    btn = QPushButton(text, parent)
    btn.setStyleSheet(_BTN_GHOST)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setFixedHeight(46)
    return btn


# ─────────────────────────────────────────────────────────────────────────────
# Step 1 — MAC Address
# ─────────────────────────────────────────────────────────────────────────────

class StepLicense(QWidget):
    """
    Step 1 (SECURE): Ask the user to provide a vendor-issued .lic file.
    The app can NO LONGER generate its own licence — only verify one.
    """

    next_clicked = pyqtSignal()   # emits when a valid .lic has been copied into place

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addStretch(1)

        # Card
        card = QFrame()
        card.setFixedWidth(560)
        card.setStyleSheet(f"""
            QFrame {{
                background: {P_CARD};
                border-radius: 20px;
                border: 1px solid {P_BORDER};
            }}
        """)
        _shadow(card, 40, "#000000", 120)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(48, 44, 48, 44)
        cl.setSpacing(18)

        # Icon badge
        badge = QLabel("🔐")
        badge.setStyleSheet(
            f"font-size: 42px; background: {P_ACCENT}22; border: 1px solid {P_ACCENT}55;"
            "border-radius: 16px; padding: 12px 16px;"
        )
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedWidth(76)
        badge_row = QHBoxLayout()
        badge_row.addWidget(badge)
        badge_row.addStretch()
        cl.addLayout(badge_row)

        cl.addWidget(_label("Licence Activation", 22, True))
        cl.addWidget(_label(
            "SiteSecureVision requires a valid licence file issued by Invisible Fiction.\n"
            "If you have purchased a licence, you will have received a "
            "sitesecurevision.lic file via email.",
            13, color=P_MUTED
        ))

        # ── MAC display (so customer can send it to vendor) ────────────────
        mac_card = QFrame()
        mac_card.setStyleSheet(
            f"background: #0f172a; border: 1px solid {P_BORDER}; border-radius: 10px;"
        )
        mac_layout = QVBoxLayout(mac_card)
        mac_layout.setContentsMargins(16, 12, 16, 12)
        mac_layout.setSpacing(4)
        mac_layout.addWidget(_label("Your machine's MAC address (send this to Invisible Fiction):", 11, color=P_MUTED))
        from license_manager import _get_current_mac  # local import
        detected_mac = _get_current_mac() or "Could not detect — run: getmac /fo csv /nh"
        
        self.mac_display = QLineEdit(detected_mac)
        self.mac_display.setReadOnly(True)
        self.mac_display.setStyleSheet(
            f"background: transparent; color: {P_TEXT}; border: none; "
            "font-family: monospace; font-size: 13px; font-weight: 600;"
        )
        mac_layout.addWidget(self.mac_display)
        cl.addWidget(mac_card)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"border: none; border-top: 1px solid {P_BORDER};")
        cl.addWidget(sep)

        cl.addWidget(_label("Select your sitesecurevision.lic file:", 13, True))

        # File picker row
        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setPlaceholderText("Click Browse to select your .lic file…")
        self.file_path_edit.setReadOnly(True)
        file_row.addWidget(self.file_path_edit, 1)

        browse_btn = QPushButton("📂  Browse…")
        browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_btn.setStyleSheet(_BTN_ICON)
        browse_btn.setFixedHeight(40)
        browse_btn.clicked.connect(self._browse)
        file_row.addWidget(browse_btn)
        cl.addLayout(file_row)

        self.status_lbl = _label("", 12, color=P_RED)
        cl.addWidget(self.status_lbl)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"border: none; border-top: 1px solid {P_BORDER};")
        cl.addWidget(sep2)

        self.next_btn = _primary_btn("Activate  →")
        self.next_btn.clicked.connect(self._activate)
        cl.addWidget(self.next_btn)

        cl.addWidget(_label(
            "Don't have a licence? Contact: info@invisiblefiction.com",
            11, color=P_MUTED
        ))

        # Centre card
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(card)
        row.addStretch()
        root.addLayout(row)
        root.addStretch(1)

        self._selected_lic_path = None

    def _browse(self):
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Licence File", "", "Licence Files (*.lic);;All Files (*)"
        )
        if path:
            self._selected_lic_path = path
            self.file_path_edit.setText(path)
            self.status_lbl.setText("")

    def _activate(self):
        """Copy the selected .lic file into the app directory and validate it."""
        if not self._selected_lic_path:
            self.status_lbl.setStyleSheet(f"color: {P_RED}; font-size: 12px;")
            self.status_lbl.setText("❌  Please select your licence file first.")
            return

        import shutil
        import os
        from license_manager import CONFIG_FILE, validate_license

        try:
            # Overwrite if exists
            if str(CONFIG_FILE) != self._selected_lic_path:
                shutil.copy2(self._selected_lic_path, str(CONFIG_FILE))
        except Exception as e:
            self.status_lbl.setStyleSheet(f"color: {P_RED}; font-size: 12px;")
            self.status_lbl.setText(f"❌  Could not copy licence file: {e}")
            return

        ok, msg = validate_license()
        if ok:
            self.status_lbl.setStyleSheet(f"color: {P_GREEN}; font-size: 12px;")
            self.status_lbl.setText(f"✅  {msg}")
            # Ensure UI updates before emitting
            QApplication.processEvents()
            self.next_clicked.emit()
        else:
            # Remove the invalid .lic so we don't leave a corrupt file
            try:
                CONFIG_FILE.unlink(missing_ok=True)
            except Exception:
                pass
            self.status_lbl.setStyleSheet(f"color: {P_RED}; font-size: 12px;")
            self.status_lbl.setText(f"❌  {msg}")


# ─────────────────────────────────────────────────────────────────────────────
# Step 2 — Camera RTSP List
# ─────────────────────────────────────────────────────────────────────────────

class StepCameras(QWidget):
    """Step 2: add IP cameras (RTSP links)."""

    back_clicked = pyqtSignal()
    finish_clicked = pyqtSignal(list)   # emits list[dict]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []   # {camera_id, name, rtsp_url}
        self._build()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(60, 40, 60, 40)
        root.setSpacing(20)

        # ── Header ────────────────────────────────────────────────────────
        hdr = QHBoxLayout()
        hdr.setSpacing(16)

        badge = QLabel("📷")
        badge.setStyleSheet(
            f"font-size: 36px; background: {P_ACCENT}22; border: 1px solid {P_ACCENT}55;"
            "border-radius: 14px; padding: 10px 14px;"
        )
        hdr.addWidget(badge)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title_col.addWidget(_label("Camera Setup", 22, True))
        title_col.addWidget(_label(
            "Add every IP camera by entering its RTSP stream URL.  "
            "A camera ID is assigned automatically — the end user can "
            "rename cameras from the Camera Management screen.",
            12, color=P_MUTED
        ))
        hdr.addLayout(title_col, 1)
        root.addLayout(hdr)

        # ── Add-a-camera row ──────────────────────────────────────────────
        add_card = QFrame()
        add_card.setStyleSheet(f"""
            QFrame {{
                background: {P_CARD};
                border-radius: 12px;
                border: 1px solid {P_BORDER};
            }}
        """)
        add_layout = QVBoxLayout(add_card)
        add_layout.setContentsMargins(20, 16, 20, 16)
        add_layout.setSpacing(10)

        add_layout.addWidget(_label("Add Camera", 13, True, P_MUTED))

        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.rtsp_input = QLineEdit()
        self.rtsp_input.setPlaceholderText("rtsp://username:password@192.168.1.100:554/stream")
        self.rtsp_input.returnPressed.connect(self._add_row)
        row1.addWidget(self.rtsp_input, 3)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Camera label  (optional)")
        self.name_input.returnPressed.connect(self._add_row)
        row1.addWidget(self.name_input, 2)

        add_btn = QPushButton("＋  Add")
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.setStyleSheet(_BTN_ICON)
        add_btn.setFixedHeight(40)
        add_btn.clicked.connect(self._add_row)
        row1.addWidget(add_btn)

        add_layout.addLayout(row1)

        # Bulk import hint
        bulk_row = QHBoxLayout()
        bulk_hint = _label('Tip: Paste multiple RTSP URLs — one per line — and click "Paste Multiple"', 11, color=P_MUTED)
        bulk_row.addWidget(bulk_hint)
        bulk_paste_btn = QPushButton("Paste Multiple…")
        bulk_paste_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        bulk_paste_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {P_ACCENT2};
                border: none; font-size: 11px; font-weight: 600;
                text-decoration: underline; padding: 0;
            }}
        """)
        bulk_paste_btn.clicked.connect(self._bulk_paste)
        bulk_row.addWidget(bulk_paste_btn)
        bulk_row.addStretch()
        add_layout.addLayout(bulk_row)

        root.addWidget(add_card)

        # ── Table ─────────────────────────────────────────────────────────
        table_header = QHBoxLayout()
        table_header.addWidget(_label("Camera List", 13, True))
        table_header.addStretch()
        self.count_lbl = _label("0 cameras", 12, color=P_MUTED)
        table_header.addWidget(self.count_lbl)
        root.addLayout(table_header)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["#", "Camera ID", "Name / Label", "RTSP URL"])
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        root.addWidget(self.table, 1)

        # ── Footer buttons ────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"border: none; border-top: 1px solid {P_BORDER};")
        root.addWidget(sep)

        footer = QHBoxLayout()
        footer.setSpacing(12)

        back_btn = _ghost_btn("←  Back")
        back_btn.clicked.connect(self.back_clicked.emit)
        footer.addWidget(back_btn)

        footer.addStretch()

        self.skip_btn = _ghost_btn("Skip (add cameras later)")
        self.skip_btn.clicked.connect(lambda: self.finish_clicked.emit([]))
        footer.addWidget(self.skip_btn)

        self.finish_btn = _primary_btn("✅  Save & Launch App")
        self.finish_btn.clicked.connect(self._finish)
        footer.addWidget(self.finish_btn)

        root.addLayout(footer)

    # ── Logic ─────────────────────────────────────────────────────────────

    def _next_camera_id(self) -> str:
        return f"CAM{len(self._rows) + 1:03d}"

    def _add_row(self, rtsp: str = "", name: str = ""):
        rtsp = rtsp.strip() or self.rtsp_input.text().strip()
        name = name.strip() or self.name_input.text().strip()

        if not rtsp:
            return

        camera_id = self._next_camera_id()
        label = name or f"Camera {len(self._rows) + 1}"

        row_data = {
            "camera_id": camera_id,
            "name": label,
            "rtsp_url": rtsp
        }
        self._rows.append(row_data)
        self._refresh_table()

        self.rtsp_input.clear()
        self.name_input.clear()
        self.rtsp_input.setFocus()

    def _bulk_paste(self):
        """Open a text area dialog for pasting many URLs at once."""
        dlg = _BulkPasteDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            urls = dlg.get_urls()
            for url in urls:
                if url:
                    self._add_row(url, "")

    def _remove_row(self, index: int):
        if 0 <= index < len(self._rows):
            self._rows.pop(index)
            # Re-number camera IDs sequentially
            for i, r in enumerate(self._rows):
                r["camera_id"] = f"CAM{i + 1:03d}"
            self._refresh_table()

    def _refresh_table(self):
        self.table.setRowCount(0)
        self.table.setRowCount(len(self._rows))
        self.table.verticalHeader().setDefaultSectionSize(36)

        for i, r in enumerate(self._rows):
            # #
            num = QTableWidgetItem(str(i + 1))
            num.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 0, num)
            # ID
            self.table.setItem(i, 1, QTableWidgetItem(r["camera_id"]))
            # Name
            self.table.setItem(i, 2, QTableWidgetItem(r["name"]))
            # RTSP
            self.table.setItem(i, 3, QTableWidgetItem(r["rtsp_url"]))

            # Remove button in last position (inject into column 3's cell via widget)
            # We'll add a remove button widget in a 5th column
        self._add_remove_buttons()

        self.count_lbl.setText(
            f"{len(self._rows)} camera{'s' if len(self._rows) != 1 else ''}"
        )

    def _add_remove_buttons(self):
        """Inject a remove button widget in each row (column 4)."""
        if self.table.columnCount() < 5:
            self.table.setColumnCount(5)
            self.table.setHorizontalHeaderItem(4, QTableWidgetItem(""))
            self.table.horizontalHeader().setSectionResizeMode(
                4, QHeaderView.ResizeMode.ResizeToContents
            )

        for i in range(len(self._rows)):
            container = QWidget()
            h = QHBoxLayout(container)
            h.setContentsMargins(4, 2, 4, 2)
            h.setAlignment(Qt.AlignmentFlag.AlignCenter)

            btn = QPushButton("✕")
            btn.setFixedSize(28, 28)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {P_RED};
                    border: 1px solid {P_RED}66;
                    border-radius: 6px;
                    font-size: 12px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background: {P_RED};
                    color: white;
                    border-color: {P_RED};
                }}
            """)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, idx=i: self._remove_row(idx))
            h.addWidget(btn)
            self.table.setCellWidget(i, 4, container)

    def _finish(self):
        self.finish_clicked.emit(list(self._rows))


# ─────────────────────────────────────────────────────────────────────────────
# Bulk-paste dialog
# ─────────────────────────────────────────────────────────────────────────────

class _BulkPasteDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Paste Multiple RTSP URLs")
        self.setModal(True)
        self.setFixedSize(580, 360)
        self.setStyleSheet(f"""
            QDialog {{ background: {P_BG}; }}
            QLabel {{ color: {P_TEXT}; background: transparent; border: none; }}
            QTextEdit {{
                background: {P_INPUT_BG};
                color: {P_TEXT};
                border: 1.5px solid {P_INPUT_BD};
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
            }}
        """)
        from PyQt6.QtWidgets import QTextEdit
        self._text_edit = QTextEdit()
        self._text_edit.setPlaceholderText(
            "Paste one RTSP URL per line:\n\n"
            "rtsp://user:pass@192.168.1.10:554/stream1\n"
            "rtsp://user:pass@192.168.1.11:554/stream1\n"
            "..."
        )
        ok_btn = _primary_btn("Add All")
        ok_btn.clicked.connect(self.accept)
        cancel = _ghost_btn("Cancel")
        cancel.clicked.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(cancel)
        btn_row.addWidget(ok_btn)

        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 20)
        v.setSpacing(12)
        v.addWidget(_label("Paste RTSP URLs — one per line", 14, True))
        v.addWidget(self._text_edit, 1)
        v.addLayout(btn_row)

    def get_urls(self) -> list[str]:
        raw = self._text_edit.toPlainText()
        return [l.strip() for l in raw.splitlines() if l.strip()]


# ─────────────────────────────────────────────────────────────────────────────
# Progress / Saving Screen
# ─────────────────────────────────────────────────────────────────────────────

class StepSaving(QWidget):
    done = pyqtSignal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spinner = QLabel("⏳")
        self.spinner.setStyleSheet("font-size: 64px; background: transparent; border: none;")
        self.spinner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl = _label("Saving configuration…", 16, color=P_MUTED)
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.spinner)
        v.addSpacing(12)
        v.addWidget(self.status_lbl)

    def set_message(self, msg: str, ok: bool = True):
        icon = "✅" if ok else "❌"
        self.spinner.setText(icon)
        self.status_lbl.setText(msg)
        self.status_lbl.setStyleSheet(
            f"font-size: 15px; color: {P_GREEN if ok else P_RED};"
            "background: transparent; border: none;"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar step indicator
# ─────────────────────────────────────────────────────────────────────────────

class _StepBar(QFrame):
    def __init__(self, steps: list[str], parent=None):
        super().__init__(parent)
        self._steps = steps
        self._current = 0
        self.setFixedWidth(220)
        self.setStyleSheet(f"background: {P_CARD}; border-right: 1px solid {P_BORDER};")
        self._build()

    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 40, 20, 24)
        v.setSpacing(6)

        # App name
        app_lbl = QLabel("SiteSecureVision")
        app_lbl.setStyleSheet(
            f"font-size: 15px; font-weight: 700; color: {P_TEXT};"
            "background: transparent; border: none; letter-spacing: -0.3px;"
        )
        v.addWidget(app_lbl)
        sub_lbl = QLabel("Setup Wizard")
        sub_lbl.setStyleSheet(
            f"font-size: 11px; color: {P_MUTED}; background: transparent; border: none; margin-bottom: 28px;"
        )
        v.addWidget(sub_lbl)
        v.addSpacing(28)

        self._indicators: list[QLabel] = []
        for i, step in enumerate(self._steps):
            row = QHBoxLayout()
            row.setSpacing(12)

            num = QLabel(str(i + 1))
            num.setFixedSize(28, 28)
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            num.setObjectName(f"step_num_{i}")
            self._set_num_style(num, i, 0)
            row.addWidget(num)

            lbl = QLabel(step)
            lbl.setObjectName(f"step_lbl_{i}")
            self._set_lbl_style(lbl, i, 0)
            row.addWidget(lbl)
            row.addStretch()
            v.addLayout(row)

            if i < len(self._steps) - 1:
                line = QFrame()
                line.setFrameShape(QFrame.Shape.VLine)
                line.setFixedHeight(22)
                line.setStyleSheet(f"border: none; border-left: 2px solid {P_BORDER}; margin-left: 13px;")
                v.addWidget(line)

            self._indicators.append((num, lbl))

        v.addStretch()
        v.addWidget(_label("Invisible Fiction", 10, color=P_MUTED))

    @staticmethod
    def _set_num_style(lbl, idx, current):
        if idx < current:
            lbl.setStyleSheet(
                f"background: {P_GREEN}; color: white; border-radius: 14px; font-size: 12px; font-weight: 700;"
            )
            lbl.setText("✓")
        elif idx == current:
            lbl.setStyleSheet(
                f"background: {P_ACCENT}; color: white; border-radius: 14px; font-size: 12px; font-weight: 700;"
            )
        else:
            lbl.setStyleSheet(
                f"background: {P_BORDER}; color: {P_MUTED}; border-radius: 14px; font-size: 12px; font-weight: 600;"
            )

    @staticmethod
    def _set_lbl_style(lbl, idx, current):
        if idx == current:
            lbl.setStyleSheet(
                f"font-size: 13px; font-weight: 700; color: {P_TEXT}; background: transparent; border: none;"
            )
        elif idx < current:
            lbl.setStyleSheet(
                f"font-size: 13px; font-weight: 600; color: {P_GREEN}; background: transparent; border: none;"
            )
        else:
            lbl.setStyleSheet(
                f"font-size: 13px; font-weight: 400; color: {P_MUTED}; background: transparent; border: none;"
            )

    def set_step(self, step: int):
        self._current = step
        for i, (num, lbl) in enumerate(self._indicators):
            if i < step:
                num.setText("✓")
            else:
                num.setText(str(i + 1))
            self._set_num_style(num, i, step)
            self._set_lbl_style(lbl, i, step)


# ─────────────────────────────────────────────────────────────────────────────
# Background worker — camera registration
# ─────────────────────────────────────────────────────────────────────────────



class _CameraRegisterWorker(QThread):
    """
    Posts each camera to the backend API in a background thread.
    Emits ``finished(list)`` where the list contains IDs of cameras
    that could not be registered.
    """
    finished = pyqtSignal(list)

    def __init__(self, cameras: list, parent=None):
        super().__init__(parent)
        self._cameras = cameras

    def run(self):
        failed = []
        for cam in self._cameras:
            try:
                r = requests.post(
                    f"{BACKEND_URL}/api/cameras/register",
                    json={
                        "camera_id": cam["camera_id"],
                        "name":      cam["name"],
                        "rtsp_url":  cam["rtsp_url"],
                        "zone":      "default",
                        "status":    "active",
                    },
                    timeout=5,
                )
                result = r.json()
                if not result.get("success"):
                    print(f"⚠  Camera {cam['camera_id']}: {result.get('error')}")
            except Exception as exc:
                print(f"⚠  Could not register {cam['camera_id']}: {exc}")
                failed.append(cam["camera_id"])
        self.finished.emit(failed)


# ─────────────────────────────────────────────────────────────────────────────
# Main Setup Window
# ─────────────────────────────────────────────────────────────────────────────

class SetupConfigWindow(QWidget):
    """
    Full-screen setup wizard displayed on first run.
    Emits ``setup_complete`` when done.
    """

    setup_complete = pyqtSignal()

    _STEPS = ["Licence", "Cameras", "Saving"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SiteSecureVision — Initial Setup")
        self.setMinimumSize(1000, 680)
        self.setStyleSheet(f"background: {P_BG};")
        self._cameras: list[dict] = []
        self._build()

    def _build(self):
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Sidebar
        self._sidebar = _StepBar(self._STEPS)
        outer.addWidget(self._sidebar)

        # Content area
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(STEP_STYLE)
        outer.addWidget(self._stack, 1)

        # Pages
        self._step_mac = StepLicense()
        self._step_mac.next_clicked.connect(self._on_license_done)
        self._stack.addWidget(self._step_mac)   # index 0

        self._step_cams = StepCameras()
        self._step_cams.back_clicked.connect(lambda: self._go_to(0))
        self._step_cams.finish_clicked.connect(self._on_cameras_done)
        self._stack.addWidget(self._step_cams)   # index 1

        self._step_saving = StepSaving()
        self._stack.addWidget(self._step_saving)  # index 2

        self._go_to(0)

    def _go_to(self, index: int):
        self._stack.setCurrentIndex(index)
        self._sidebar.set_step(index)

    def _on_license_done(self):
        self._go_to(1)

    def _on_cameras_done(self, cameras: list):
        self._cameras = cameras
        self._go_to(2)
        # Schedule _save after the stack has painted the saving screen
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(80, self._save)

    def _save(self):
        """Write config file and register cameras using a background thread."""
        from PyQt6.QtCore import QTimer, QThread
        from PyQt6.QtWidgets import QApplication

        self._step_saving.set_message("Saving camera configuration\u2026", True)
        QApplication.processEvents()  # force repaint before blocking calls

        # 1. Write the cameras to config.json (licence already handled in Step 1)
        ok = save_cameras(self._cameras)
        if not ok:
            self._step_saving.set_message("\u274c Failed to save configuration!", False)
            return

        # 2. Register cameras in a background thread
        self._step_saving.set_message("Registering cameras in database\u2026", True)
        QApplication.processEvents()

        self._worker = _CameraRegisterWorker(self._cameras)
        self._worker.finished.connect(self._on_save_done)
        self._worker.start()

    def _on_save_done(self, failed_ids: list):
        from PyQt6.QtCore import QTimer
        if failed_ids:
            self._step_saving.set_message(
                f"\u26a0\ufe0f  Config saved. Could not register {len(failed_ids)} camera(s) \u2014 "
                "add them later from Camera Management.", True
            )
        else:
            n = len(self._cameras)
            cam_txt = f"{n} camera{'s' if n != 1 else ''}" if n else "no cameras (add later)"
            self._step_saving.set_message(
                f"\u2705  Setup complete!  Registered {cam_txt}.\n"
                "Launching SiteSecureVision\u2026", True
            )
        QTimer.singleShot(2200, self.setup_complete.emit)


# ─────────────────────────────────────────────────────────────────────────────
# Standalone test
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = SetupConfigWindow()
    win.showMaximized()
    win.setup_complete.connect(lambda: print("Setup done!"))
    sys.exit(app.exec())
