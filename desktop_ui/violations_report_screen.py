
# ui/screens/violations_report_screen.py - ENHANCED VERSION
# ✅ Proper row numbering visible
# ✅ Better spacing and readability
# ✅ Track IDs for unknown persons

import csv, base64, os, requests
from math import ceil
from datetime import datetime, timezone
import pytz
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QHBoxLayout, QLineEdit, QPushButton, 
    QDialog, QTableWidget, QTableWidgetItem, QHeaderView, QFrame, 
    QFileDialog, QMessageBox, QComboBox, QDateEdit, QScrollArea, QTabWidget
)
from PyQt6.QtCore import Qt, QDate, QSize, QRectF
from PyQt6.QtGui import QPixmap, QPainter, QBrush, QPen, QColor, QFont, QIcon
from desktop_ui.widgets.custom_controls import CustomIconLabel, CustomComboBox
from path_utils import get_resource_path

# PDF Exports
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

BACKEND_URL = "http://127.0.0.1:5000"
PAGE_SIZE = 40
LOCAL_TZ = pytz.timezone("Asia/Kolkata")

def utc_to_local(ts: str) -> str:
    try:
        if ts.endswith("Z"):
            ts = ts.replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return ts



class ViolationPreviewDialog(QDialog):
    """Dialog to show violation snapshot image"""
    def __init__(self, image_url, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Violation Detail Preview")
        self.resize(900, 700)
        self.setStyleSheet("background-color: white;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # Image Display
        self.image_label = QLabel("Loading violation snapshot...")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setStyleSheet("""
            QLabel {
                background-color: #f8fafc;
                border: 2px dashed #cbd5e1;
                border-radius: 12px;
                color: #64748b;
                font-size: 14px;
            }
        """)
        layout.addWidget(self.image_label)

        # Footer
        footer = QHBoxLayout()
        
        btn_close = QPushButton("Close")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        btn_close.setFixedSize(120, 40)
        btn_close.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: white;
                border-radius: 8px;
                font-weight: 600;
                font-size: 13px;
                border: none;
            }
            QPushButton:hover { background-color: #334155; }
        """)
        
        footer.addStretch()
        footer.addWidget(btn_close)
        layout.addLayout(footer)

        # Load image
        self._load_image(image_url)

    def _load_image(self, url):
        if not url:
            self.image_label.setText("No snapshot available for this violation.")
            return

        try:
            # Construct full URL if relative
            if url.startswith("http"):
                full_url = url
            else:
                full_url = f"{BACKEND_URL}/{url.lstrip('/')}"

            print(f"DEBUG: Loading preview from {full_url}")
            response = requests.get(full_url, timeout=10)
            
            if response.status_code == 200:
                pixmap = QPixmap()
                pixmap.loadFromData(response.content)
                if not pixmap.isNull():
                    # Scale pixmap to fit maintaining aspect ratio
                    scaled_pix = pixmap.scaled(
                        self.width() - 60, 
                        self.height() - 120, 
                        Qt.AspectRatioMode.KeepAspectRatio, 
                        Qt.TransformationMode.SmoothTransformation
                    )
                    self.image_label.setPixmap(scaled_pix)
                    self.image_label.setStyleSheet("border: none; background-color: transparent;")
                else:
                    self.image_label.setText("⚠️ Failed to process image data.")
            else:
                self.image_label.setText(f"❌ Failed to load image (Error {response.status_code})")
        except Exception as e:
            self.image_label.setText(f"❌ Error: {str(e)}")


class ViolationsReportTab(QWidget):
    def __init__(self, vtype, camera_manager=None, parent=None):
        super().__init__(parent)
        self.violation_type = vtype 
        self.cm = camera_manager

        self.current_page = 1
        self.total_rows = 0
        self.search_text = ""
        self.selected_role = ""
        self._pagination_buttons = []

        self.camera_zones = {}
        self._load_camera_zones()

        self._build_ui()
        self._load_data()

    def _get_white_icon(self, relative_path):
        """Helper to load an icon and tint it white"""
        path = get_resource_path(relative_path)
        pixmap = QPixmap(path)
        if pixmap.isNull():
            print(f"DEBUG: Could not load icon at {path}")
            return QIcon()
        
        # Tint white
        painter = QPainter(pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), QColor("white"))
        painter.end()
        return QIcon(pixmap)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(25, 25, 25, 25)
        root.setSpacing(15)

        # SEARCH BAR + FILTERS
        top_bar = QVBoxLayout()
        top_bar.setSpacing(12)

        # Row 1: Search and Main Buttons
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by worker name, ID, track ID, or missing PPE...")
        self.search_input.textChanged.connect(self._on_search)
        self.search_input.setStyleSheet("""
            QLineEdit {
                padding: 8px;
                border-radius: 8px;
                border: 1px solid #d1d1d6;
                background: white;
                min-width: 350px;
                outline: none;
            }
            QLineEdit:focus {
                border: 1px solid #3b82f6;
                outline: none;
            }
        """)

        btn_refresh = QPushButton(" Refresh")
        btn_refresh.setIcon(QIcon(get_resource_path("desktop_ui/assets/images/reload.png")))
        btn_refresh.setIconSize(QSize(18, 18))
        btn_refresh.clicked.connect(self._refresh_data)
        
        btn_export = QPushButton(" Export PDF")
        btn_export.setIcon(self._get_white_icon("desktop_ui/assets/images/export.png"))
        btn_export.setIconSize(QSize(18, 18))
        btn_export.clicked.connect(self._export_pdf)
        
        self.btn_graph = QPushButton(" Graph")
        self.btn_graph.setIcon(self._get_white_icon("desktop_ui/assets/images/profit.png"))
        self.btn_graph.setIconSize(QSize(18, 18))
        self.btn_graph.clicked.connect(self._toggle_graph_view)

        for b in [btn_refresh, btn_export, self.btn_graph]:
            b.setStyleSheet("""
                QPushButton {
                    background: #3b82f6;
                    color: white;
                    padding: 10px 20px;
                    border-radius: 6px;
                    font-size: 13px;
                    font-weight: 600;
                    min-width: 120px;
                    border: none;
                }
                QPushButton:hover { background: #2563eb; }
                QPushButton:pressed { 
                    background: #1d4ed8; 
                    padding-top: 12px;
                    padding-bottom: 8px;
                }
            """)
            b.setCursor(Qt.CursorShape.PointingHandCursor)

        row1.addWidget(self.search_input)
        row1.addWidget(btn_refresh)
        row1.addWidget(btn_export)
        row1.addWidget(self.btn_graph)
        row1.addStretch()

        # Row 2: Advanced Filters (Role, Date Range)
        row2 = QHBoxLayout()
        row2.setSpacing(15)

        # Role Filter
        role_lyt = QHBoxLayout()
        role_label = QLabel("Role:")
        role_label.setStyleSheet("font-weight: 600; color: #444;")
        self.role_filter = CustomComboBox()
        self.role_filter.setMinimumWidth(180)
        self.role_filter.addItems(["All Roles", "Worker", "Visitor"])
        self.role_filter.currentTextChanged.connect(self._on_filter_changed)
        role_lyt.addWidget(role_label)
        role_lyt.addWidget(self.role_filter)

        # Date range
        date_lyt = QHBoxLayout()
        from_label = QLabel("From:")
        from_label.setStyleSheet("font-weight: 600; color: #444;")
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDate(QDate.currentDate().addDays(-7))
        self.date_from.dateChanged.connect(self._on_filter_changed)
        
        to_label = QLabel("To:")
        to_label.setStyleSheet("font-weight: 600; color: #444;")
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDate(QDate.currentDate())
        self.date_to.dateChanged.connect(self._on_filter_changed)

        date_lyt.addWidget(from_label)
        date_lyt.addWidget(self.date_from)
        date_lyt.addWidget(to_label)
        date_lyt.addWidget(self.date_to)

        row2.addLayout(role_lyt)
        row2.addLayout(date_lyt)
        row2.addStretch()

        top_bar.addLayout(row1)
        top_bar.addLayout(row2)
        root.addLayout(top_bar)

        # TABLE CARD
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background: white;
                border-radius: 12px;
                border: 1px solid #d1d1d6;
            }
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 20, 20, 20)

        # ✅ TABLE WITH BETTER STYLING
        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "#",     # 0
            "ID",    # 1
            "Name",  # 2
            "Role",  # 3
            "Missing PPE", # 4
            "Time",   # 5
            "Zone",   # 6
            "Camera", # 7
            "Preview" # 8
        ])

        # ✅ Better table styling
        self.table.setStyleSheet("""
            QTableWidget {
                border: none;
                gridline-color: #e5e5ea;
                font-size: 13px;
                outline: none;
            }
            QTableWidget::item {
                padding: 8px;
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

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents) # #
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents) # ID
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)          # Name (Flexible)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Role
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)          # Missing PPE (Flexible)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents) # Time
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)          # Zone (Flexible)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents) # Camera
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents) # Preview

        # ✅ Set minimum row height for better readability
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.verticalHeader().setVisible(False)  # Hide default row numbers
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Graph Container (Initially Hidden)
        self.graph_container = QWidget()
        self.graph_container.setVisible(False)
        graph_layout = QVBoxLayout(self.graph_container)
        graph_layout.setContentsMargins(0, 0, 0, 0)
        
        # Graph Controls
        controls_layout = QHBoxLayout()
        controls_layout.addStretch()
        controls_layout.addWidget(QLabel("Chart Type:"))
        self.chart_type_combo = CustomComboBox()
        self.chart_type_combo.addItems(["Bar Chart", "Pie Chart"])
        self.chart_type_combo.currentTextChanged.connect(self._on_chart_type_changed)
        controls_layout.addWidget(self.chart_type_combo)
        graph_layout.addLayout(controls_layout)
        
        # Graph Widget
        self.graph_view = MetricGraphWidget({})
        graph_layout.addWidget(self.graph_view)
        
        card_layout.addWidget(self.graph_container, 1)
        
        # TABLE DEFAULT
        card_layout.addWidget(self.table, 1)
        root.addWidget(card, 1)

        # PAGINATION
        self.pagination_container = QFrame()
        self.pagination_container.setStyleSheet("background: transparent;")
        pagination_layout = QHBoxLayout(self.pagination_container)
        pagination_layout.setContentsMargins(0, 0, 0, 0)
        
        self.pagination = QHBoxLayout()
        self.pagination.setSpacing(6)
        pagination_layout.addStretch()
        pagination_layout.addLayout(self.pagination)
        pagination_layout.addStretch()
        
        root.addWidget(self.pagination_container)
        
        # STATUS BAR
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        root.addWidget(self.status_label)

    def _load_camera_zones(self):
        """Fetch camera details to map IDs to Zones"""
        try:
            r = requests.get(f"{BACKEND_URL}/api/cameras", timeout=5)
            if r.status_code == 200:
                resp = r.json()
                if resp.get("success"):
                    for cam in resp.get("data", []):
                        self.camera_zones[cam["camera_id"]] = cam.get("zone", "Default")
        except Exception as e:
            print(f"Failed to load camera zones: {e}")

    def _load_data(self, force=False):
        try:
            params = {
                "page": self.current_page,
                "page_size": PAGE_SIZE
            }

            if self.search_text:
                params["search"] = self.search_text.strip()

            if hasattr(self, 'role_filter') and self.role_filter.currentText() != "All Roles":
                params["role"] = self.role_filter.currentText().lower()

            if hasattr(self, 'date_from') and hasattr(self, 'date_to'):
                params["start_date"] = self.date_from.date().toString("yyyy-MM-dd")
                params["end_date"] = self.date_to.date().toString("yyyy-MM-dd")

            if self.violation_type != "all":
                params["log_type"] = self.violation_type

            r = requests.get(
                f"{BACKEND_URL}/api/ppe/violations",
                params=params,
                timeout=5
            )

            resp = r.json()

            if not resp.get("success"):
                raise RuntimeError(resp.get("error"))

            rows = resp.get("data", [])
            self.total_rows = resp.get("total", len(rows))

            self._populate_table(rows)
            self._update_status()
            self._update_pagination()

        except Exception as e:
            self.status_label.setText(f"Error loading data: {e}")
    


    def _refresh_data(self):
        self.current_page = 1
        self._load_data(force=True)

    def _on_filter_changed(self):
        """Auto-update when any filter (role, date) changes"""
        self.current_page = 1
        self._load_data()

    def _update_status(self):
        total_pages = ceil(self.total_rows / PAGE_SIZE) if self.total_rows > 0 else 1
        self.status_label.setText(
            f"Showing page {self.current_page} of {total_pages} "
            f"({self.total_rows} total violations)"
        )

    def _populate_table(self, logs):
        """
        ✅ FIXED: Proper row numbering and track ID display
        """
        self.table.setRowCount(0)
        self.table.setRowCount(len(logs))

        for row, log in enumerate(logs):
            # ✅ Column 0 – Row Number
            row_number = (self.current_page - 1) * PAGE_SIZE + row + 1
            row_item = QTableWidgetItem(str(row_number))
            row_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            row_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(row, 0, row_item)

            # ✅ Column 1 – ID
            person_id = log.get("person_id")
            track_id = log.get("track_id")
            is_unknown = log.get("is_unknown_person", False)
            id_display = str(person_id) if person_id and person_id != "UNKNOWN" else (str(track_id) if track_id else "—")
            self.table.setItem(row, 1, QTableWidgetItem(id_display))

            # ✅ Column 2 – Name
            name_display = log.get("person_name") or ("Unknown" if is_unknown else "Visitor")
            self.table.setItem(row, 2, QTableWidgetItem(name_display))

            # Column 3 – Role
            role = log.get("role", "visitor").capitalize()
            self.table.setItem(row, 3, QTableWidgetItem(role))

            # Column 4 – Missing PPE / Violation Type
            log_type = log.get("log_type", "ppe_violation")
            if log_type == "zone_violation":
                zone_name = log.get("zone", "Unknown")
                allowed_roles = log.get("allowed_roles", [])
                text = f"⚠️ Unauthorized Zone Access"
                if allowed_roles:
                    allowed_text = ", ".join([r.replace('_', ' ').title() for r in allowed_roles])
                    text += f" (Allowed: {allowed_text})"
                ppe_item = QTableWidgetItem(text)
                ppe_item.setForeground(QColor(220, 38, 38))
            elif log_type == "night_mode_violation":
                text = "🌙 Night Mode Security Breach"
                ppe_item = QTableWidgetItem(text)
                ppe_item.setForeground(QColor(255, 0, 255)) # Magenta for Night Mode
            elif log_type == "fire_violation":
                fire_cat = log.get("fire_category", "fire").upper()
                text = f"🔥 {fire_cat} DETECTED"
                ppe_item = QTableWidgetItem(text)
                ppe_item.setForeground(QColor(185, 28, 28))  # Dark red for fire
            elif log_type == "fall_violation":
                text = f"🆘 LYING PERSON DETECTED"
                ppe_item = QTableWidgetItem(text)
                ppe_item.setForeground(QColor(194, 65, 12))  # Orange
            else:
                missing = log.get("missing_ppe", [])
                text = ", ".join(missing) if missing else "—"
                ppe_item = QTableWidgetItem(text)
                ppe_item.setForeground(QColor(194, 65, 12))
            self.table.setItem(row, 4, ppe_item)

            # Column 5 – Time
            ts = log.get("timestamp")
            time_text = utc_to_local(ts) if ts else "—"
            self.table.setItem(row, 5, QTableWidgetItem(time_text))

            # Column 6 – Zone
            cam_id = log.get("camera_id", "—")
            zone_name = self.camera_zones.get(cam_id, "—")
            self.table.setItem(row, 6, QTableWidgetItem(zone_name))

            # Column 7 – Camera
            self.table.setItem(row, 7, QTableWidgetItem(cam_id))

            # Column 8 – Preview
            preview_container = QWidget()
            preview_layout = QHBoxLayout(preview_container)
            preview_layout.setContentsMargins(0, 0, 0, 0)
            preview_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            snapshot_url = log.get("snapshot_url")
            icon_preview = CustomIconLabel("visibility", "View Violation Snapshot", color="#4b5563", hover_color="#2563eb")
            icon_preview.clicked.connect(lambda url=snapshot_url: self._show_preview(url))
            preview_layout.addWidget(icon_preview)
            self.table.setCellWidget(row, 8, preview_container)

    def _show_preview(self, url):
        """Show full image preview dialog"""
        if not url:
            QMessageBox.information(self, "No Image", "No snapshot recorded for this violation.")
            return
            
        dlg = ViolationPreviewDialog(url, self)
        dlg.exec()

    def _on_search(self):
        self.search_text = self.search_input.text()
        self.current_page = 1
        self._load_data()

    def _update_pagination(self):
        """Update pagination buttons"""
        for button in self._pagination_buttons:
            if button.parent():
                button.setParent(None)
            button.deleteLater()
        self._pagination_buttons.clear()
        
        while self.pagination.count():
            item = self.pagination.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        total_pages = ceil(self.total_rows / PAGE_SIZE) if self.total_rows > 0 else 1

        if total_pages <= 1:
            return

        # Previous button
        btn_prev = QPushButton("◀ Prev")
        btn_prev.setEnabled(self.current_page > 1)
        if self.current_page > 1:
            btn_prev.clicked.connect(lambda: self._go_page(self.current_page - 1))
        self._style_pagination_button(btn_prev)
        self.pagination.addWidget(btn_prev)
        self._pagination_buttons.append(btn_prev)

        # Page numbers
        pages_to_show = []
        if total_pages <= 7:
            pages_to_show = list(range(1, total_pages + 1))
        else:
            pages_to_show.append(1)
            
            if self.current_page > 3:
                pages_to_show.append("...")
            
            start = max(2, self.current_page - 1)
            end = min(total_pages - 1, self.current_page + 1)
            
            for p in range(start, end + 1):
                if p not in pages_to_show:
                    pages_to_show.append(p)
            
            if self.current_page < total_pages - 2:
                if end < total_pages - 2:
                    pages_to_show.append("...")
            
            if total_pages not in pages_to_show:
                pages_to_show.append(total_pages)

        for p in pages_to_show:
            if p == "...":
                lbl = QLabel("...")
                lbl.setStyleSheet("padding: 4px 8px; color: #555;")
                self.pagination.addWidget(lbl)
            else:
                btn = QPushButton(str(p))
                if p == self.current_page:
                    btn.setStyleSheet("""
                        QPushButton {
                            background: #0b5cff;
                            color: white;
                            border-radius: 6px;
                            padding: 4px 10px;
                            font-weight: bold;
                        }
                    """)
                else:
                    self._style_pagination_button(btn)
                    btn.clicked.connect(lambda checked, page=p: self._go_page(page))
                
                self.pagination.addWidget(btn)
                self._pagination_buttons.append(btn)

        # Next button
        btn_next = QPushButton("Next ▶")
        btn_next.setEnabled(self.current_page < total_pages)
        if self.current_page < total_pages:
            btn_next.clicked.connect(lambda: self._go_page(self.current_page + 1))
        self._style_pagination_button(btn_next)
        self.pagination.addWidget(btn_next)
        self._pagination_buttons.append(btn_next)

    def _style_pagination_button(self, btn):
        btn.setStyleSheet("""
            QPushButton {
                background: #e5e5ea;
                padding: 4px 10px;
                border-radius: 6px;
                color: #333;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #d1d1d6;
            }
            QPushButton:disabled {
                background: #f0f0f0;
                color: #999;
            }
        """)

    def _go_page(self, page):
        total_pages = ceil(self.total_rows / PAGE_SIZE) if self.total_rows > 0 else 1
        if 1 <= page <= total_pages and page != self.current_page:
            self.current_page = page
            self._load_data(force=True)

    def _export_pdf(self):
        """✅ Export violations to PDF using ReportLab"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Violations PDF",
            f"violations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            "PDF Files (*.pdf)"
        )

        if not file_path:
            return

        try:
            params = {"page": 1, "page_size": 10000}
            
            if self.search_text:
                params["search"] = self.search_text.strip()
            
            if hasattr(self, 'role_filter') and self.role_filter.currentText() != "All Roles":
                params["role"] = self.role_filter.currentText().lower()
                
            if hasattr(self, 'date_from') and hasattr(self, 'date_to'):
                params["start_date"] = self.date_from.date().toString("yyyy-MM-dd")
                params["end_date"] = self.date_to.date().toString("yyyy-MM-dd")

            r = requests.get(
                f"{BACKEND_URL}/api/ppe/violations",
                params=params,
                timeout=30
            )

            resp = r.json()
            if not resp.get("success"):
                raise RuntimeError(resp.get("error"))

            rows = resp.get("data", [])

            if not rows:
                QMessageBox.warning(self, "No Data", "No violation records found to export.")
                return

            # PDF Generation
            # landscape(A4) is approx 842x595 points. 
            # We add margins (72 points = 1 inch, so 36 = 0.5 inch on each side)
            doc = SimpleDocTemplate(
                file_path, 
                pagesize=landscape(A4),
                rightMargin=36,
                leftMargin=36,
                topMargin=36,
                bottomMargin=36
            )
            elements = []
            styles = getSampleStyleSheet()

            # Title
            title_text = "<b>Safety Violation Report</b>"
            elements.append(Paragraph(title_text, styles['Title']))
            elements.append(Spacer(1, 12))

            # Report Meta Info
            meta_text = f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/>"
            if self.search_text:
                meta_text += f"Filter Search: {self.search_text}<br/>"
            if hasattr(self, 'role_filter') and self.role_filter.currentText() != "All Roles":
                meta_text += f"Filter Role: {self.role_filter.currentText()}<br/>"
            
            elements.append(Paragraph(meta_text, styles['Normal']))
            elements.append(Spacer(1, 20))

            # Table Data
            data = [[
                "Row #",
                "Person ID / Track ID",
                "Person Name",
                "Role",
                "Missing PPE",
                "Zone",
                "Camera",
                "Timestamp"
            ]]

            for idx, log in enumerate(rows, 1):
                person_id = log.get("person_id", "")
                track_id = log.get("track_id")
                is_unknown = log.get("is_unknown_person", False)
                
                if is_unknown and track_id:
                    person_identifier = f"Unknown ({track_id})"
                elif person_id:
                    person_identifier = person_id
                else:
                    person_identifier = "Unknown"

                data.append([
                    str(idx),
                    person_identifier,
                    log.get("person_name", ""),
                    log.get("role", "visitor").capitalize(),
                    ", ".join(log.get("missing_ppe", [])),
                    self.camera_zones.get(log.get("camera_id"), "—"),
                    log.get("camera_id", ""),
                    utc_to_local(log.get("timestamp", ""))
                ])

            # Create Table
            col_widths = [40, 150, 120, 80, 150, 90, 90, 120]
            table = Table(data, colWidths=col_widths, repeatRows=1)
            
            # Style Table
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('WORDWRAP', (0, 0), (-1, -1), True),
            ]))

            elements.append(table)
            doc.build(elements)

            QMessageBox.information(
                self,
                "Export Complete",
                f"Exported {len(rows)} records to {file_path}"
            )

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Export Error", str(e))

    def _toggle_graph_view(self):
        """Toggle between table view and graph view"""
        if self.graph_container.isVisible():
            # Switch to Table View
            self.graph_container.setVisible(False)
            self.table.setVisible(True)
            self.pagination_container.setVisible(True)
            self.btn_graph.setText(" Graph")
            self.btn_graph.setIcon(self._get_white_icon("desktop_ui/assets/images/profit.png"))
            self._update_status() # Restore count text
        else:
            # Switch to Graph View
            self._load_graph_data()

    def _on_chart_type_changed(self, text):
        mode = "bar" if "Bar" in text else "pie"
        self.graph_view.set_mode(mode)

    def _load_graph_data(self):
        try:
            # Prepare params (Fetch all data)
            params = {
                "page": 1,
                "page_size": 10000
            }

            if self.search_text:
                params["search"] = self.search_text.strip()
            
            if hasattr(self, 'role_filter') and self.role_filter.currentText() != "All Roles":
                params["role"] = self.role_filter.currentText().lower()
            
            if hasattr(self, 'date_from') and hasattr(self, 'date_to'):
                params["start_date"] = self.date_from.date().toString("yyyy-MM-dd")
                params["end_date"] = self.date_to.date().toString("yyyy-MM-dd")

            self.status_label.setText("Loading graph data...")
            from PyQt6.QtWidgets import QApplication
            QApplication.processEvents()

            r = requests.get(f"{BACKEND_URL}/api/ppe/violations", params=params, timeout=10)
            resp = r.json()
            
            if not resp.get("success"):
                raise RuntimeError(resp.get("error"))
            
            data = resp.get("data", [])
            
            # Aggregate
            from collections import Counter
            counts = Counter(d.get("camera_id", "Unknown") for d in data)
            
            if not counts:
                QMessageBox.information(self, "No Data", "No violations found for current filters.")
                self.status_label.setText("No data for graph.")
                return

            # Update Graph
            self.graph_view.set_data(counts)
            
            # Show Graph UI
            # Show Graph UI
            self.table.setVisible(False)
            self.pagination_container.setVisible(False)
            self.graph_container.setVisible(True)
            self.btn_graph.setText(" List View")
            self.btn_graph.setIcon(self._get_white_icon("desktop_ui/assets/images/view.png"))
            self.status_label.setText(f"Graph Displaying {sum(counts.values())} violations across {len(counts)} cameras.")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to generate graph: {e}")
            self.status_label.setText("Graph generation failed.")


class ViolationsReportScreen(QWidget):
    def __init__(self, camera_manager=None, parent=None):
        super().__init__(parent)
        self.cm = camera_manager
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ✅ Main Content Area with Header
        content_container = QWidget()
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(25, 25, 25, 25)
        content_layout.setSpacing(15)

        # Header with Centered Logo
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 10)
        
        header.addStretch()
        logo_label = QLabel()
        logo_pix = QPixmap(get_resource_path("desktop_ui/assets/images/Logo.png"))
        if not logo_pix.isNull():
            h = 100
            scaled_pix = logo_pix.scaledToHeight(h * 2, Qt.TransformationMode.SmoothTransformation)
            scaled_pix.setDevicePixelRatio(2.0)
            logo_label.setPixmap(scaled_pix)
        header.addWidget(logo_label)
        header.addStretch()
        content_layout.addLayout(header)

        # Title
        title = QLabel("Violation Records")
        title.setStyleSheet("font-size: 28px; font-weight: 700; color: #111827;")
        title.setAlignment(Qt.AlignmentFlag.AlignLeft)
        content_layout.addWidget(title)
        
        # Tab Widget
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background: white;
            }
            QTabBar::tab {
                padding: 12px 25px;
                font-size: 14px;
                font-weight: 700;
                color: #6b7280;
                background: #f3f4f6;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                margin-right: 4px;
            }
            QTabBar::tab:selected {
                color: #1e40af;
                background: white;
                border-bottom: 3px solid #3b82f6;
            }
            QTabBar::tab:hover {
                background: #e5e7eb;
            }
        """)

        # Tab 1: PPE Violations
        self.ppe_tab = ViolationsReportTab("ppe_violation", self.cm)
        self.tabs.addTab(self.ppe_tab, "PPE Violations")

        # Tab 2: Zone Violations
        self.zone_tab = ViolationsReportTab("zone_violation", self.cm)
        self.tabs.addTab(self.zone_tab, "Zone Violations")

        # Tab 3: Night Mode Violations
        self.night_tab = ViolationsReportTab("night_mode_violation", self.cm)
        self.tabs.addTab(self.night_tab, "Night Mode")

        # Tab 4: Fire Alerts
        self.fire_tab = ViolationsReportTab("fire_violation", self.cm)
        self.tabs.addTab(self.fire_tab, "🔥 Fire Alerts")

        # Tab 5: Fall Alerts
        self.fall_tab = ViolationsReportTab("fall_violation", self.cm)
        self.tabs.addTab(self.fall_tab, "🆘 Fall Alerts")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        
        content_layout.addWidget(self.tabs)
        root.addWidget(content_container)

    def _on_tab_changed(self, index):
        """Refresh tab data when selected"""
        tab = self.tabs.widget(index)
        if isinstance(tab, ViolationsReportTab):
            tab._refresh_data()

# Removed GraphPopup class

class MetricGraphWidget(QWidget):
    def __init__(self, data: dict):
        super().__init__()
        self.data = data
        self.mode = "bar"
        self.setStyleSheet("background: white;")
        
    def set_data(self, data):
        self.data = data
        self.update()

    def set_mode(self, mode):
        self.mode = mode
        self.update()
        
    def get_color(self, value):
        """Color based on violation severity"""
        if value > 500: return QColor("#ef4444") # Red (High)
        if value > 10: return QColor("#f97316") # Orange (Medium)
        return QColor("#22c55e") # Green (Low)
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        w = self.width()
        h = self.height()
        
        if not self.data:
            painter.setFont(QFont("Arial", 12))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No Data to Display")
            return

        if self.mode == "bar":
            self._draw_bar(painter, w, h)
        else:
            self._draw_pie(painter, w, h)

    def _draw_bar(self, painter, w, h):
        import math
        keys = list(self.data.keys())
        values = list(self.data.values())
        max_val = max(values) if values else 1
        
        # Responsive Margins
        margin_left = max(60, w * 0.08)
        margin_bottom = max(60, h * 0.15)
        margin_top = 40
        margin_right = 30
        
        # Draw axes
        painter.setPen(QPen(QColor("#e5e7eb"), 2))
        painter.drawLine(int(margin_left), int(h - margin_bottom), int(w - margin_right), int(h - margin_bottom))
        painter.drawLine(int(margin_left), int(h - margin_bottom), int(margin_left), int(margin_top))
        
        # Draw Y-Axis labels (Grid lines)
        num_ticks = 5
        painter.setFont(QFont("Arial", 8))
        painter.setPen(QPen(QColor("#9ca3af"), 0.5, Qt.PenStyle.DashLine))
        
        for i in range(num_ticks + 1):
            val = int(max_val * i / num_ticks)
            y = h - margin_bottom - (val / max_val) * (h - margin_bottom - margin_top - 20)
            if i > 0:
                painter.drawLine(int(margin_left), int(y), int(w - margin_right), int(y))
            
            painter.setPen(QColor("#6b7280"))
            painter.drawText(int(10), int(y - 10), int(margin_left - 15), 20, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(val))
            painter.setPen(QPen(QColor("#e5e7eb"), 0.5, Qt.PenStyle.DashLine))
            
        # Draw Labels
        base_font_size = max(8, min(11, w // 100))
        painter.setFont(QFont("Arial", base_font_size, QFont.Weight.Bold))
        painter.setPen(QColor("#374151"))
        
        # X Axis Title
        painter.drawText(int(margin_left), int(h - 25), int(w - margin_left - margin_right), 25, Qt.AlignmentFlag.AlignCenter, "Cameras")
        
        # Y Axis Title (Rotated)
        painter.save()
        painter.translate(15, h / 2)
        painter.rotate(-90)
        painter.drawText(-50, 0, 100, 30, Qt.AlignmentFlag.AlignCenter, "Violations")
        painter.restore()
        
        # Draw bars
        num_bars = len(keys)
        available_width = (w - margin_right - margin_left)
        bar_group_width = available_width / num_bars if num_bars > 0 else available_width
        bar_width = bar_group_width * 0.6
        
        for i, (key, val) in enumerate(zip(keys, values)):
            center_x = margin_left + (i + 0.5) * bar_group_width
            x = center_x - bar_width / 2
            
            bar_height = (val / max_val) * (h - margin_bottom - margin_top - 30)
            y = h - margin_bottom - bar_height
            
            # Bar with rounded top
            painter.setBrush(QBrush(self.get_color(val)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(int(x), int(y), int(bar_width), int(bar_height), 4, 4)
            
            # Label on top
            painter.setPen(QColor("#1f2937"))
            painter.setFont(QFont("Arial", base_font_size - 1, QFont.Weight.Bold))
            painter.drawText(int(x), int(y - 20), int(bar_width), 20, Qt.AlignmentFlag.AlignCenter, str(val))
            
            # X-Axis label
            painter.setFont(QFont("Arial", base_font_size - 1))
            display_key = str(key)
            if len(display_key) > 12: display_key = display_key[:10] + ".."
            
            painter.save()
            painter.translate(center_x, h - margin_bottom + 10)
            painter.rotate(45 if num_bars > 6 else 0)
            painter.drawText(-50, 0, 100, 20, Qt.AlignmentFlag.AlignCenter, display_key)
            painter.restore()

    def _draw_pie(self, painter, w, h):
        import math
        
        # Layout: Right side for legend if wide enough
        is_wide = w > 600
        legend_width = 180 if is_wide else 0
        pie_area_w = w - legend_width
        
        size = min(pie_area_w, h) * 0.75
        pie_rect = QRectF((pie_area_w - size)/2, (h - size)/2, size, size)
        
        keys = list(self.data.keys())
        values = list(self.data.values())
        total = sum(values)
        
        if total == 0: return

        start_angle = 90 * 16
        
        # Sort by value for better look
        sorted_items = sorted(zip(keys, values), key=lambda x: x[1], reverse=True)
        
        for i, (k, v) in enumerate(sorted_items):
            span_angle = -(v / total) * 360 * 16
            color = self.get_color(v)
            
            painter.setBrush(QBrush(color))
            painter.setPen(QPen(Qt.GlobalColor.white, 1.5))
            painter.drawPie(pie_rect, int(start_angle), int(span_angle))
            
            # Percentage label
            percent = (v / total) * 100
            if percent > 4:
                mid_angle = (start_angle + span_angle / 2) / 16.0
                rad = math.radians(mid_angle)
                
                # Position label at 70% of radius
                lx = pie_rect.center().x() + (size/2) * 0.65 * math.cos(rad)
                ly = pie_rect.center().y() - (size/2) * 0.65 * math.sin(rad)
                
                painter.setPen(Qt.GlobalColor.white)
                painter.setFont(QFont("Arial", max(8, int(size/25)), QFont.Weight.Bold))
                painter.drawText(int(lx - 20), int(ly - 10), 40, 20, Qt.AlignmentFlag.AlignCenter, f"{v}")

            start_angle += span_angle

        # Legend
        if is_wide:
            legend_x = pie_area_w + 10
            legend_y = (h - (len(keys) * 25)) / 2
            
            painter.setPen(QColor("#374151"))
            painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
            painter.drawText(int(legend_x), int(legend_y - 25), 150, 20, Qt.AlignmentFlag.AlignLeft, "Cameras")
            
            for k, v in sorted_items:
                painter.setBrush(QBrush(self.get_color(v)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(int(legend_x), int(legend_y), 12, 12, 3, 3)
                
                painter.setPen(QColor("#4b5563"))
                painter.setFont(QFont("Arial", 9))
                label = f"{k}: {v}"
                if len(label) > 20: label = label[:17] + "..."
                painter.drawText(int(legend_x + 20), int(legend_y + 10), label)
                legend_y += 25