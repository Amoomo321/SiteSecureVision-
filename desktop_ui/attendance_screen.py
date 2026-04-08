# ui/screens/availability_screen.py (Worker Availability Tracking)
from datetime import datetime, timezone, date, timedelta
from math import ceil
import os
import requests
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QMessageBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from path_utils import get_resource_path
import pytz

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


BACKEND_URL = "http://127.0.0.1:5000"


class AttendanceScreen(QWidget):  # Renamed to Availability in UI
    def __init__(self, camera_manager=None, parent=None, embedded=False):
        super().__init__(parent)
        self.cm = camera_manager
        self.embedded = embedded

        self.selected_worker = None
        self.current_month = date.today().month
        self.current_year = date.today().year

        self._build_ui()
        self._load_workers()

    def _build_ui(self):
        # Main vertical layout
        layout = QVBoxLayout(self)
        if self.embedded:
            layout.setContentsMargins(0, 10, 0, 0)
        else:
            layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(20)

        # Header with Centered Logo
        if not self.embedded:
            header = QHBoxLayout()
            header.setContentsMargins(0, 0, 0, 10)
            
            header.addStretch()
            logo_label = QLabel()
            logo_pix = QPixmap(get_resource_path("desktop_ui/assets/images/Logo.png"))
            if not logo_pix.isNull():
                # ✅ HIGH-DPI FIX: Scale to 2x for crispness
                h = 100
                scaled_pix = logo_pix.scaledToHeight(h * 2, Qt.TransformationMode.SmoothTransformation)
                scaled_pix.setDevicePixelRatio(2.0)
                logo_label.setPixmap(scaled_pix)
            header.addWidget(logo_label)
            header.addStretch()
            layout.addLayout(header)

        # Content area (horizontal)
        content_h = QHBoxLayout()
        layout.addLayout(content_h)
        content_h.setSpacing(25)

        # LEFT — Worker list panel
        left = QFrame()
        left.setStyleSheet("""
            QFrame { background: white; border-radius: 12px; border:1px solid #dadada; }
        """)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(20, 20, 20, 20)
        left_layout.setSpacing(15)

        title_label = QLabel("Registered Workers")
        title_label.setStyleSheet("font-size:20px; font-weight:400; color:#1d1d1f;")
        left_layout.addWidget(title_label)

        # Worker List
        self.worker_list = QListWidget()
        self.worker_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.worker_list.setStyleSheet("""
            QListWidget {
                border: none;
                outline: none;
            }
            QListWidget::item {
                padding: 10px;
                border-bottom: 1px solid #f0f0f0;
            }
            QListWidget::item:selected {
                background-color: #f3f4f6;
                color: #111827;
                outline: none;
            }
        """)
        self.worker_list.itemClicked.connect(self._select_worker)
        left_layout.addWidget(self.worker_list, 1)

        content_h.addWidget(left, 30)

        # RIGHT — Worker details + attendance
        right = QFrame()
        right.setStyleSheet("""
            QFrame { background:white; border-radius:12px; border:1px solid #dadada; }
        """)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(20, 20, 20, 20)
        right_layout.setSpacing(20)

        # Worker info area
        self.worker_img = QLabel()
        self.worker_img.setMinimumSize(180, 220)
        self.worker_img.setMaximumSize(300, 360)
        self.worker_img.setStyleSheet("border:1px solid #ccc; border-radius:8px;")
        self.worker_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.worker_img.setText("No Image")

        self.worker_name = QLabel("Select a worker")
        self.worker_name.setStyleSheet("font-size:22px; font-weight:400;")

        self.worker_role = QLabel("")
        self.person_id = QLabel("")

        top = QHBoxLayout()
        top.addWidget(self.worker_img)

        info = QVBoxLayout()
        info.addWidget(self.worker_name)
        info.addWidget(self.worker_role)
        info.addWidget(self.person_id)

        top.addLayout(info)
        right_layout.addLayout(top)

        # Month navigation
        nav = QHBoxLayout()
        self.prev_btn = QPushButton("◀")
        self.next_btn = QPushButton("▶")
        self.month_label = QLabel("")
        self.month_label.setStyleSheet("font-size:18px; font-weight:400;")

        self.prev_btn.clicked.connect(self._prev_month)
        self.next_btn.clicked.connect(self._next_month)

        nav.addWidget(self.prev_btn)
        nav.addWidget(self.month_label)
        nav.addWidget(self.next_btn)
        nav.addStretch()

        right_layout.addLayout(nav)

        # Availability Table
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["No.", "Date"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.verticalHeader().setVisible(False)
        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #eee;
                outline: none;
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
        """)
        right_layout.addWidget(self.table)

        content_h.addWidget(right, 70)

        self._update_month_label()

    def _update_month_label(self):
        d = date(self.current_year, self.current_month, 1)
        self.month_label.setText(d.strftime("%B %Y"))

    def _prev_month(self):
        self.current_month -= 1
        if self.current_month < 1:
            self.current_month = 12
            self.current_year -= 1
        self._update_month_label()
        self._load_attendance()

    def _next_month(self):
        self.current_month += 1
        if self.current_month > 12:
            self.current_month = 1
            self.current_year += 1
        self._update_month_label()
        self._load_attendance()

    def _load_workers(self):
        self.worker_list.clear()

        try:
            r = requests.get(f"{BACKEND_URL}/api/persons", timeout=5)
            resp = r.json()

            if not resp.get("success"):
                raise RuntimeError(resp.get("error"))

            for p in resp["data"]:
                item = QListWidgetItem(
                    f"{p['person_id']} | {p['name']} | {p.get('role','')}"
                )
                item.setData(Qt.ItemDataRole.UserRole, p)
                self.worker_list.addItem(item)

        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _select_worker(self, item):
        w = item.data(Qt.ItemDataRole.UserRole)
        self.selected_worker = w

        # Update visual details
        self.worker_name.setText(w.get("name"))
        self.worker_role.setText(f"Role: {w.get('role', 'N/A')}")
        self.person_id.setText(f"ID: {w.get('person_id')}")

        # Try to load worker image from embeddings
        self._load_worker_image(w.get('person_id'))
        
        # Load availability records
        self._load_attendance()

    def _load_worker_image(self, person_id):
        """Try to load worker's face image from backend"""
        try:
            # Get person details with embeddings
            r = requests.get(f"{BACKEND_URL}/api/persons/{person_id}", timeout=5)
            resp = r.json()
            
            if resp.get("success") and resp.get("data"):
                person = resp["data"]
                embeddings = person.get("embeddings", [])
                
                # Find primary or first embedding with image
                for emb in embeddings:
                    if emb.get("image_id"):
                        img_id = emb["image_id"]
                        
                        # Fetch image from backend
                        img_resp = requests.get(
                            f"{BACKEND_URL}/api/logs/image/{img_id}", 
                            timeout=5
                        )
                        
                        if img_resp.status_code == 200:
                            img_data = img_resp.json()
                            if img_data.get("success"):
                                # Decode base64 image
                                import base64
                                base64_str = img_data["image"].split(",")[1]
                                img_bytes = base64.b64decode(base64_str)
                                
                                # Create pixmap
                                pixmap = QPixmap()
                                pixmap.loadFromData(img_bytes)
                                
                                # Scale and display
                                scaled = pixmap.scaled(
                                    180, 220,
                                    Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation
                                )
                                self.worker_img.setPixmap(scaled)
                                return  # Success
                
                # No image found
                self.worker_img.setText("No Image")
        
        except Exception as e:
            print(f"Failed to load worker image: {e}")
            self.worker_img.setText("No Image")

    def _load_attendance(self):
        """
        ✅ FIXED: Load availability records ONLY for selected month
        """
        if not self.selected_worker:
            return

        person_id = self.selected_worker["person_id"]

        try:
            # ✅ Calculate EXACT date range for the selected month
            # First day of selected month at 00:00:00
            start_date = datetime(self.current_year, self.current_month, 1, 0, 0, 0)
            
            # First day of NEXT month at 00:00:00
            if self.current_month == 12:
                end_date = datetime(self.current_year + 1, 1, 1, 0, 0, 0)
            else:
                end_date = datetime(self.current_year, self.current_month + 1, 1, 0, 0, 0)
            
            days_in_month = (end_date - start_date).days
            
            params = {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "days": days_in_month
            }

            print(f"📅 Loading availability for {person_id}: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")

            r = requests.get(
                f"{BACKEND_URL}/api/persons/{person_id}/attendance",
                params=params,
                timeout=5
            )

            resp = r.json()
            if not resp.get("success"):
                raise RuntimeError(resp.get("error"))

            # ✅ Filter records to ONLY show records from selected month
            all_records = resp.get("data", [])
            filtered_records = []
            
            for record in all_records:
                date_obj = record.get("date")
                
                # Parse date if it's a string
                if isinstance(date_obj, str):
                    try:
                        date_obj = datetime.fromisoformat(date_obj.replace('Z', '+00:00'))
                    except:
                        continue
                
                # Check if date falls within selected month
                if isinstance(date_obj, datetime):
                    if (date_obj.year == self.current_year and 
                        date_obj.month == self.current_month):
                        filtered_records.append(record)

            print(f"✅ Found {len(filtered_records)} records for {self.current_year}-{self.current_month:02d}")

            self._populate_table(filtered_records)

        except Exception as e:
            print(f"❌ Error loading availability: {e}")
            QMessageBox.critical(self, "Error Loading Availability", str(e))
            self.table.setRowCount(0)

    def _populate_table(self, attendance_records):
        """Populate table with availability records"""
        self.table.setRowCount(0) 
        
        if not attendance_records:
            self.table.setRowCount(1)
            no_data = QTableWidgetItem("No availability records for this month")
            no_data.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(0, 0, no_data)
            self.table.setSpan(0, 0, 1, 2)
            return

        self.table.setRowCount(len(attendance_records))

        for row, record in enumerate(attendance_records):
            # Column 0: Number
            num_item = QTableWidgetItem(str(row + 1))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, num_item)

            # Column 1: Date
            date_obj = record.get("date")
            if isinstance(date_obj, str):
                # Parse ISO date string
                try:
                    date_obj = datetime.fromisoformat(date_obj.replace('Z', '+00:00'))
                    date_str = date_obj.strftime("%Y-%m-%d")
                except:
                    date_str = date_obj
            else:
                date_str = str(date_obj)
            
            date_item = QTableWidgetItem(date_str)
            date_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 1, date_item)

    def _delete_worker(self):
        if not self.selected_worker:
            return

        person_id = self.selected_worker["person_id"]

        if QMessageBox.question(
            self,
            "Confirm",
            f"Delete person {person_id}?"
        ) != QMessageBox.StandardButton.Yes:
            return

        try:
            r = requests.delete(
                f"{BACKEND_URL}/api/persons/{person_id}",
                timeout=5
            )
            
            if r.status_code == 200:
                QMessageBox.information(self, "Success", "Worker deleted")
                self.selected_worker = None
                self._load_workers()
            else:
                raise RuntimeError("Failed to delete")

        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))