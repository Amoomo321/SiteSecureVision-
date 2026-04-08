
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QListWidget, QFrame, QListWidgetItem, QPushButton,
    QDialog, QLineEdit, QMessageBox, QComboBox, QCheckBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QSizePolicy
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import QImage, QPixmap, QPainter, QColor, QFont, QIcon
from path_utils import get_resource_path
from desktop_ui.widgets.custom_controls import CustomComboBox, CustomIconLabel
import requests
import time
from datetime import datetime, timezone

BACKEND_URL = "http://127.0.0.1:5000"

class OCRScreen(QWidget):
    """
    Dedicated screen for License Plate Recognition (ALPR)
    - Real-time plate detection
    - Character recognition history from database
    - Entry/Exit tracking
    """
    def __init__(self):
        super().__init__()
        self.current_camera_id = None
        self.cameras = []
        self.video_thread = None
        self._seen_ids = set()  # DB log IDs already shown in table

        self.setup_ui()
        self.load_cameras()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        # Header
        header = QHBoxLayout()
        title = QLabel("📄 Number Plate Recognition (OCR)")
        title.setStyleSheet("font-size: 24px; font-weight: 700; color: #1f2937;")
        header.addWidget(title)
        header.addStretch()

        self.btn_refresh = QPushButton(" Refresh")
        self.btn_refresh.setIcon(QIcon(get_resource_path("desktop_ui/assets/images/reload.png")))
        self.btn_refresh.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                font-weight: 600;
                padding: 10px 20px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover { background-color: #2563eb; }
        """)
        self.btn_refresh.clicked.connect(self.load_cameras)
        header.addWidget(self.btn_refresh)

        main_layout.addLayout(header)

        # Body
        body = QHBoxLayout()
        body.setSpacing(20)

        # Left: Camera Selection & History
        left_panel = QVBoxLayout()
        left_panel.setContentsMargins(0, 0, 0, 0)

        cam_group = QFrame()
        cam_group.setStyleSheet("background: white; border-radius: 12px; border: 1px solid #e5e7eb;")
        cam_layout = QVBoxLayout(cam_group)
        cam_layout.setContentsMargins(15, 15, 15, 15)
        cam_layout.setSpacing(10)

        lbl_cam = QLabel("SYSTEM CAMERA")
        lbl_cam.setStyleSheet("font-size: 11px; font-weight: 700; color: #6b7280; letter-spacing: 0.5px;")
        cam_layout.addWidget(lbl_cam)

        self.cam_combo = CustomComboBox()
        self.cam_combo.currentIndexChanged.connect(self.on_camera_changed)
        cam_layout.addWidget(self.cam_combo)
        left_panel.addWidget(cam_group)

        # History Table
        history_group = QFrame()
        history_group.setStyleSheet("""
            QFrame {
                background: white;
                border-radius: 12px;
                border: 1px solid #d1d1d6;
            }
        """)
        history_layout = QVBoxLayout(history_group)
        history_layout.setContentsMargins(20, 20, 20, 20)
        history_layout.setSpacing(0)

        # 5 columns: #, Timestamp, Vehicle No., Entry/Exit, Preview
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["#", "Timestamp", "Vehicle No.", "Entry/Exit", "Preview"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(40)  # Same row height as violations page

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)  # #
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)  # Timestamp
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)  # Vehicle No. — full plate visible
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)             # Entry/Exit — narrow
        self.table.setColumnWidth(3, 80)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)             # Preview — compact
        self.table.setColumnWidth(4, 70)

        self.table.setStyleSheet("""
            QTableWidget {
                border: none;
                gridline-color: #e5e5ea;
                font-size: 13px;
                outline: none;
            }
            QTableWidget::item {
                padding: 2px;
                border-bottom: 1px solid #f0f0f0;
            }
            QTableWidget::item:focus {
                border: none;
                outline: none;
            }
            QTableWidget::item:selected {
                background-color: #f3f4f6;
                color: #111827;
                outline: none;
            }
            QHeaderView::section {
                background: #f9fafb;
                padding: 10px;
                border: none;
                border-bottom: 2px solid #e5e5ea;
                font-weight: 600;
                font-size: 13px;
            }
        """)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setAlternatingRowColors(False)
        self.table.itemClicked.connect(self.on_row_clicked)
        history_layout.addWidget(self.table)

        left_panel.addWidget(history_group, 1)
        body.addLayout(left_panel, 1)

        # Right: Video Feed
        video_group = QFrame()
        video_group.setStyleSheet("background: #111827; border-radius: 12px; border: 1px solid #374151;")
        video_group.setFixedSize(800, 540)
        video_layout = QVBoxLayout(video_group)
        video_layout.setContentsMargins(0, 0, 0, 0)

        self.video_label = QLabel("Select a camera to start monitoring")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.video_label.setStyleSheet("""
            color: #9ca3af;
            font-size: 16px;
            background-color: #0f172a;
            border-radius: 12px;
        """)
        video_layout.addWidget(self.video_label)

        body.addWidget(video_group)
        main_layout.addLayout(body)

        # Poll DB for plate logs every 3 seconds
        self.db_timer = QTimer(self)
        self.db_timer.timeout.connect(self.refresh_plate_logs)
        self.db_timer.start(3000)

    def load_cameras(self):
        try:
            r = requests.get(f"{BACKEND_URL}/api/cameras?status=active", timeout=3)
            if r.status_code == 200:
                resp = r.json()
                cameras = resp.get("data", resp) if isinstance(resp, dict) else resp
                self.cameras = cameras if isinstance(cameras, list) else []

                prev = self.cam_combo.currentData()
                self.cam_combo.blockSignals(True)
                self.cam_combo.clear()
                for cam in self.cameras:
                    self.cam_combo.addItem(cam.get("name", cam["camera_id"]), cam["camera_id"])
                if prev:
                    idx = self.cam_combo.findData(prev)
                    if idx >= 0:
                        self.cam_combo.setCurrentIndex(idx)
                self.cam_combo.blockSignals(False)
        except Exception as e:
            print(f"❌ Failed to load cameras: {e}")

    def _set_ocr_camera(self, camera_id):
        """Tell the backend which camera to use for OCR processing."""
        try:
            requests.post(
                f"{BACKEND_URL}/api/ocr/camera",
                json={'camera_id': camera_id},
                timeout=2
            )
            print(f"📷 OCR camera set to: {camera_id or 'None'}")
        except Exception as e:
            print(f"⚠️ Failed to set OCR camera: {e}")

    def on_camera_changed(self, index):
        if index < 0: return
        camera_id = self.cam_combo.currentData()
        self.current_camera_id = camera_id

        # Tell backend to focus OCR on this camera only
        self._set_ocr_camera(camera_id)

        # Stop existing stream
        if self.video_thread:
            self.video_thread.stop()
            self.video_thread.wait()

        # Start new stream (Use RAW stream to ensure real-time performance without UI lag)
        from desktop_ui.all_cameras import MJPEGStreamThread
        stream_url = f"{BACKEND_URL}/api/stream/{camera_id}?width=960&raw=true"
        self.video_thread = MJPEGStreamThread(stream_url)
        self.video_thread.frame_ready.connect(self.update_frame)
        self.video_thread.start()

        self.video_label.setText(f"Connecting to: {self.cam_combo.currentText()}...")
        # Clear table and seen IDs when switching camera
        self.table.setRowCount(0)
        self._seen_ids.clear()

    def refresh_plate_logs(self):
        """Poll the database for new plate detection entries."""
        try:
            params = {'limit': 100}
            if self.current_camera_id:
                params['camera_id'] = self.current_camera_id

            r = requests.get(f"{BACKEND_URL}/api/ocr/plates", params=params, timeout=2)
            if r.status_code == 200:
                resp = r.json()
                if resp.get("success"):
                    plates = resp.get("data", [])
                    self._update_table(plates)
        except Exception as e:
            print(f"❌ OCR DB poll error: {e}")

    def _update_table(self, plates):
        """Populate table from DB entries. Only adds new rows for unseen log IDs."""
        new_entries = [p for p in plates if p.get('id') and p['id'] not in self._seen_ids]
        if not new_entries:
            return

        for plate in reversed(new_entries):  # Oldest first so newest ends up at top
            log_id = plate.get('id', '')
            plate_num = plate.get('plate_number', '')
            if not plate_num:
                continue

            timestamp = plate.get('timestamp', '')
            try:
                dt = datetime.fromisoformat(timestamp)
                # ✅ FIX: Timestamps are stored in UTC (naive string from backend).
                # Treat as UTC and convert to local system time for correct display.
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                dt_local = dt.astimezone()  # Convert to local time (IST)
                ts_str = dt_local.strftime("%d/%m %H:%M:%S")
            except:
                ts_str = timestamp

            entry_exit = plate.get('entry_exit', 'Entry')
            confidence = plate.get('confidence', 0)

            self.table.insertRow(0)

            # Col 0: serial # — will be renumbered below
            num_item = QTableWidgetItem("")
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(0, 0, num_item)

            # Col 1: Timestamp
            ts_item = QTableWidgetItem(ts_str)
            ts_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(0, 1, ts_item)

            # Col 2: Vehicle No.
            plate_item = QTableWidgetItem(plate_num)
            plate_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            plate_item.setFont(QFont("Monospace", 10, QFont.Weight.Bold))
            plate_item.setData(Qt.ItemDataRole.UserRole, log_id)
            self.table.setItem(0, 2, plate_item)

            # Col 3: Entry / Exit
            ee_container = QWidget()
            ee_layout = QHBoxLayout(ee_container)
            ee_layout.setContentsMargins(0, 0, 0, 0)
            ee_layout.setSpacing(0)
            ee_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            if entry_exit == "Exit":
                # Show exit.png icon
                exit_icon_path = get_resource_path("desktop_ui/assets/images/exit.png")
                exit_pixmap = QPixmap(exit_icon_path).scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                icon_lbl = QLabel()
                icon_lbl.setPixmap(exit_pixmap)
                icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                icon_lbl.setToolTip("Exit")
                ee_layout.addWidget(icon_lbl)
            else:
                # Show enter.png icon
                enter_icon_path = get_resource_path("desktop_ui/assets/images/enter.png")
                enter_pixmap = QPixmap(enter_icon_path).scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                icon_lbl = QLabel()
                icon_lbl.setPixmap(enter_pixmap)
                icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                icon_lbl.setToolTip("Entry")
                ee_layout.addWidget(icon_lbl)

            self.table.setCellWidget(0, 3, ee_container)

            # Col 4: Preview icon button
            snapshot_url = plate.get('snapshot_url', '')
            preview_container = QWidget()
            preview_layout = QHBoxLayout(preview_container)
            preview_layout.setContentsMargins(0, 0, 0, 0)
            preview_layout.setSpacing(0)
            preview_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_preview = CustomIconLabel("visibility", "View Plate Snapshot", color="#4b5563", hover_color="#2563eb")
            icon_preview.clicked.connect(lambda url=snapshot_url: self._show_preview(url))
            preview_layout.addWidget(icon_preview)
            self.table.setCellWidget(0, 4, preview_container)

            self._seen_ids.add(log_id)

            # Keep only last 100 entries
            if self.table.rowCount() > 100:
                self.table.removeRow(100)

        # Re-number ALL rows after inserts
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                item.setText(str(row + 1))

    def _show_preview(self, url):
        """Open the snapshot image in a full preview dialog."""
        if not url:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(self, "No Image", "No snapshot recorded for this plate detection.")
            return
        from desktop_ui.violations_report_screen import ViolationPreviewDialog
        dlg = ViolationPreviewDialog(url, self)
        dlg.setWindowTitle("Plate Snapshot Preview")
        dlg.exec()

    def on_row_clicked(self, item):
        # Row click does nothing extra — use the Preview icon instead
        pass

    def update_frame(self, image):
        target_size = self.video_label.size()
        pixmap = QPixmap.fromImage(image).scaled(
            target_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation
        )
        self.video_label.setPixmap(pixmap)

    def showEvent(self, event):
        """Ensure the OCR camera is registered when this screen is shown."""
        super().showEvent(event)
        if self.current_camera_id:
            self._set_ocr_camera(self.current_camera_id)

    def closeEvent(self, event):
        if self.video_thread:
            self.video_thread.stop()
        event.accept()
