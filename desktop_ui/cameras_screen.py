from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QFrame, QDialog, QFormLayout, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QPixmap, QColor, QIcon
from desktop_ui.widgets.custom_controls import ToggleSwitch, CustomIconLabel, CustomComboBox
from path_utils import get_resource_path
import requests

BACKEND_URL = "http://127.0.0.1:5000"


class CameraDialog(QDialog):
    """Dialog for adding or editing a camera"""
    def __init__(self, zones, camera_data=None, parent=None):
        super().__init__(parent)
        self.is_edit = camera_data is not None
        self.setWindowTitle("Edit Camera" if self.is_edit else "Add Camera")
        self.setFixedWidth(450)
        self.setStyleSheet("""
            QDialog {
                background-color: white;
            }
            QLabel {
                font-size: 13px;
                color: #374151;
            }
            QLineEdit, QComboBox {
                padding: 8px;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                font-size: 13px;
                background-color: white;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 2px solid #3b82f6;
            }
            QComboBox:hover {
                border: 1px solid #9ca3af;
                background-color: #f9fafb;
            }
        """)
        
        layout = QFormLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Camera ID
        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("e.g., CAM001")
        if self.is_edit:
            self.id_input.setText(camera_data.get("camera_id", ""))
            self.id_input.setEnabled(False)  # Don't allow ID change on edit
        layout.addRow("Camera ID*:", self.id_input)
        
        # Camera Name
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Main Entrance Camera")
        if self.is_edit:
            self.name_input.setText(camera_data.get("name", ""))
        layout.addRow("Camera Name*:", self.name_input)
        
        # Zone (Dropdown)
        self.zone_combo = CustomComboBox()
        self.zone_combo.addItems(zones if zones else ["default"])
        self.zone_combo.setEditable(False) # Strict selection from available zones
        if self.is_edit:
            current_zone = camera_data.get("zone", "default")
            index = self.zone_combo.findText(current_zone)
            if index >= 0:
                self.zone_combo.setCurrentIndex(index)
            else:
                self.zone_combo.addItem(current_zone)
                self.zone_combo.setCurrentText(current_zone)
        layout.addRow("Zone*:", self.zone_combo)
        
        # RTSP URL or Index
        self.rtsp_input = QLineEdit()
        self.rtsp_input.setPlaceholderText("rtsp://... or 0 for webcam")
        if self.is_edit:
            rtsp = camera_data.get("rtsp_url")
            if rtsp is None:
                rtsp = str(camera_data.get("stream_index", ""))
            self.rtsp_input.setText(str(rtsp))
        layout.addRow("RTSP URL/Index:", self.rtsp_input)
        
        # ✅ Enable Enter Key to submit
        self.id_input.returnPressed.connect(self.accept)
        self.name_input.returnPressed.connect(self.accept)
        self.rtsp_input.returnPressed.connect(self.accept)
        
        # Buttons
        btns = QHBoxLayout()
        btns.setSpacing(10)
        
        submit_text = "Save Changes" if self.is_edit else "Add Camera"
        ok_btn = QPushButton(submit_text)
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setStyleSheet("""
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
        ok_btn.clicked.connect(self.accept)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #f3f4f6;
                color: #374151;
                font-weight: 600;
                padding: 10px 20px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover { background-color: #e5e7eb; }
        """)
        cancel_btn.clicked.connect(self.reject)
        
        btns.addStretch()
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)
        
        layout.addRow(btns)
        
    def get_data(self):
        """Get camera data from form"""
        rtsp_value = self.rtsp_input.text().strip()
        data = {
            "camera_id": self.id_input.text().strip(),
            "name": self.name_input.text().strip(),
            "zone": self.zone_combo.currentText().strip() or "default"
        }
        
        if rtsp_value.isdigit():
            data["stream_index"] = int(rtsp_value)
            data["rtsp_url"] = ""
        elif rtsp_value:
            data["rtsp_url"] = rtsp_value
            data["stream_index"] = None
            
        return data


class CamerasScreen(QWidget):
    """Cameras Management Screen"""
    def __init__(self):
        super().__init__()
        self.cameras = []
        self._build_ui()
        self._load_cameras()

    def _build_ui(self):
        # Main vertical layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(20)

        # Header with Centered Logo
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 10)
        
        header.addStretch()
        logo_label = QLabel()
        logo_pix = QPixmap(get_resource_path("desktop_ui/assets/images/Logo.png"))
        if not logo_pix.isNull():
            # ✅ HIGH-DPI FIX: Scale to 2x for crispness and set devicePixelRatio
            h = 100
            scaled_pix = logo_pix.scaledToHeight(h * 2, Qt.TransformationMode.SmoothTransformation)
            scaled_pix.setDevicePixelRatio(2.0)
            logo_label.setPixmap(scaled_pix)
        header.addWidget(logo_label)
        header.addStretch()
        layout.addLayout(header)

        # Title
        title = QLabel("Camera Management")
        title.setStyleSheet("font-size: 28px; font-weight: 700; color: #111827;")
        title.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(title)

        # Content area
        content_frame = QFrame()
        content_frame.setStyleSheet("""
            QFrame {
                background: white;
                border-radius: 12px;
                border: 1px solid #e5e7eb;
            }
        """)
        content_layout = QVBoxLayout(content_frame)
        content_layout.setContentsMargins(30, 30, 30, 30)
        content_layout.setSpacing(20)

        # Toolbar
        toolbar = QHBoxLayout()
        
        # Search Input
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search cameras by name or ID...")
        self.search_input.setStyleSheet("""
            QLineEdit {
                padding: 10px 15px;
                border: 1px solid #d1d5db;
                border-radius: 8px;
                font-size: 13px;
                background-color: #f9fafb;
            }
            QLineEdit:focus {
                border: 2px solid #3b82f6;
                background-color: white;
            }
        """)
        self.search_input.textChanged.connect(self._apply_filters)
        toolbar.addWidget(self.search_input)

        toolbar.addSpacing(10)
        toolbar.addWidget(QLabel("Zone:"))
        self.zone_filter = CustomComboBox()
        self.zone_filter.currentIndexChanged.connect(self._apply_filters)
        toolbar.addWidget(self.zone_filter)

        self.btn_add = QPushButton(" Add Camera")
        self.btn_add.setIcon(QIcon(get_resource_path("desktop_ui/assets/images/plus.png")))
        self.btn_add.setIconSize(QSize(18, 18))
        self.btn_refresh = QPushButton(" Refresh")
        self.btn_refresh.setIcon(QIcon(get_resource_path("desktop_ui/assets/images/reload.png")))
        self.btn_refresh.setIconSize(QSize(18, 18))

        for btn, color, hover in [
            (self.btn_add, "#3b82f6", "#2563eb"),
            (self.btn_refresh, "#3b82f6", "#2563eb")
        ]:
            text_color = "white"
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: {text_color};
                    border: none;
                    border-radius: 6px;
                    padding: 10px 20px;
                    font-size: 13px;
                    font-weight: 600;
                }}
                QPushButton:hover {{ background-color: {hover}; }}
                QPushButton:pressed {{ 
                    background-color: #1d4ed8; 
                    padding-top: 12px;
                    padding-bottom: 8px;
                }}
            """)

        self.btn_add.clicked.connect(self._add_camera)
        self.btn_refresh.clicked.connect(self._load_cameras)

        toolbar.addStretch()
        toolbar.addWidget(self.btn_refresh)
        toolbar.addWidget(self.btn_add)
        content_layout.addLayout(toolbar)

        # Cameras table
        self.cameras_table = QTableWidget(0, 7)
        self.cameras_table.setHorizontalHeaderLabels([
            "#", "Camera ID", "Camera Name", "Zone", "Status", "Edit", "Remove"
        ])
        
        # Table configuration
        header = self.cameras_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents) # #
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents) # ID
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)          # Name
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Zone
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Status
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents) # Edit
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents) # Remove
        
        # Style header items
        self.cameras_table.horizontalHeaderItem(6).setForeground(QColor("#ef4444"))
        
        self.cameras_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.cameras_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.cameras_table.verticalHeader().setVisible(False)
        self.cameras_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cameras_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
                gridline-color: #f3f4f6;
            }
            QTableWidget::item {
                padding: 0 4px;
                color: #374151;
            }
            QHeaderView::section {
                background-color: #f9fafb;
                padding: 8px;
                border: none;
                border-bottom: 1px solid #e5e7eb;
                font-weight: 600;
                color: #4b5563;
                text-align: left;
            }
        """)
        content_layout.addWidget(self.cameras_table, 1)

        # Stats label
        self.stats_label = QLabel("Total Cameras: 0")
        self.stats_label.setStyleSheet("font-size: 13px; color: #6b7280; font-weight: 500;")
        content_layout.addWidget(self.stats_label)

        layout.addWidget(content_frame)

    def _load_cameras(self):
        """Load all cameras from backend"""
        self.cameras = []
        
        # Update zone filter
        current_zone_filter = self.zone_filter.currentText()
        self.zone_filter.blockSignals(True)
        self.zone_filter.clear()
        self.zone_filter.addItem("All Zones", "all")
        zones = self._get_zones()
        if zones:
            for zone in zones:
                self.zone_filter.addItem(zone, zone)
        
        # Restore filter if possible
        index = self.zone_filter.findText(current_zone_filter)
        if index >= 0:
            self.zone_filter.setCurrentIndex(index)
        self.zone_filter.blockSignals(False)

        try:
            # 1. Get cameras
            response = requests.get(f"{BACKEND_URL}/api/cameras?status=all", timeout=5)
            data = response.json()
            
            if not data.get("success"):
                raise RuntimeError(data.get("error", "Failed to fetch cameras"))
            
            self.cameras = data.get("data", [])
            self._apply_filters()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load cameras: {str(e)}")

    def _apply_filters(self):
        """Filter cameras based on search text and selected zone"""
        search_text = self.search_input.text().lower().strip()
        selected_zone = self.zone_filter.currentData()
        
        filtered_cameras = []
        for camera in self.cameras:
            # Search filter
            match_search = (
                search_text in camera.get("name", "").lower() or
                search_text in camera.get("camera_id", "").lower()
            )
            
            # Zone filter
            match_zone = (
                selected_zone == "all" or
                camera.get("zone") == selected_zone
            )
            
            if match_search and match_zone:
                filtered_cameras.append(camera)
        
        self._populate_table(filtered_cameras)

    def _populate_table(self, cameras_to_show):
        """Populate the table with the given cameras"""
        self.cameras_table.setRowCount(0)
        self.cameras_table.setRowCount(len(cameras_to_show))
        self.cameras_table.verticalHeader().setDefaultSectionSize(32)

        for i, camera in enumerate(cameras_to_show):
            camera_id = camera.get("camera_id", "N/A")
            name = camera.get("name", "Unnamed")
            zone = camera.get("zone", "default")
            is_active = camera.get("status") == "active"
            
            # Column 0: #
            num_item = QTableWidgetItem(str(i + 1))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.cameras_table.setItem(i, 0, num_item)
            
            # Column 1: Camera ID
            self.cameras_table.setItem(i, 1, QTableWidgetItem(camera_id))
            
            # Column 2: Camera Name
            self.cameras_table.setItem(i, 2, QTableWidgetItem(name))
            
            # Column 3: Zone
            self.cameras_table.setItem(i, 3, QTableWidgetItem(zone))
            
            # Column 4: Status (Toggle)
            status_container = QWidget()
            status_layout = QHBoxLayout(status_container)
            status_layout.setContentsMargins(0, 0, 0, 0)
            status_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            switch = ToggleSwitch(track_radius=7, thumb_radius=5)
            switch.setChecked(is_active)
            switch.clicked.connect(lambda checked, cid=camera_id: self._toggle_camera_status(cid, checked))
            status_layout.addWidget(switch)
            self.cameras_table.setCellWidget(i, 4, status_container)
            
            # Column 5: Edit Icon
            edit_container = QWidget()
            edit_layout = QHBoxLayout(edit_container)
            edit_layout.setContentsMargins(0, 0, 0, 0)
            edit_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            btn_edit = CustomIconLabel("edit_square", tooltip="Edit Camera Settings", color="#4b5563", hover_color="#3b82f6")
            btn_edit.clicked.connect(lambda cid=camera_id: self._edit_camera(cid))
            edit_layout.addWidget(btn_edit)
            self.cameras_table.setCellWidget(i, 5, edit_container)
            
            # Column 6: Remove Icon
            remove_container = QWidget()
            remove_layout = QHBoxLayout(remove_container)
            remove_layout.setContentsMargins(0, 0, 0, 0)
            remove_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            btn_remove = CustomIconLabel("delete", tooltip="Remove Camera", color="#ef4444", hover_color="#dc2626")
            btn_remove.clicked.connect(lambda cid=camera_id: self._remove_camera_by_id(cid))
            remove_layout.addWidget(btn_remove)
            self.cameras_table.setCellWidget(i, 6, remove_container)
        
        # Update stats
        self.stats_label.setText(f"Total Cameras: {len(self.cameras)} (Showing {len(cameras_to_show)})")

    def _toggle_camera_status(self, camera_id, checked):
        """Toggle camera active/inactive status"""
        status = "active" if checked else "inactive"
        try:
            # We'll use the PUT endpoint (to be added)
            requests.put(f"{BACKEND_URL}/api/cameras/{camera_id}", json={"status": status}, timeout=5)
        except Exception as e:
            print(f"Failed to toggle camera {camera_id}: {e}")

    def _edit_camera(self, camera_id):
        """Show edit dialog and update camera settings"""
        # 1. Fetch current camera data
        try:
            response = requests.get(f"{BACKEND_URL}/api/cameras/{camera_id}", timeout=5)
            result = response.json()
            if not result.get("success"):
                raise RuntimeError(result.get("error", "Camera not found"))
            
            camera_data = result["data"]
            
            # 2. Get available zones
            zones = self._get_zones()
            
            # 3. Show dialog
            dlg = CameraDialog(zones, camera_data=camera_data, parent=self)
            if not dlg.exec():
                return
            
            updated_data = dlg.get_data()
            
            # 4. Save changes
            resp = requests.put(
                f"{BACKEND_URL}/api/cameras/{camera_id}",
                json=updated_data,
                timeout=5
            )
            
            save_result = resp.json()
            if save_result.get("success"):
                QMessageBox.information(self, "Success", "Camera updated successfully")
                self._load_cameras()
            else:
                QMessageBox.critical(self, "Error", save_result.get("error", "Failed to update"))
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to edit camera: {str(e)}")

    def _remove_camera_by_id(self, camera_id):
        """Remove camera by ID directly from icon"""
        reply = QMessageBox.question(
            self, "Confirm", f"Remove camera {camera_id}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                requests.delete(f"{BACKEND_URL}/api/cameras/{camera_id}", timeout=5)
                self._load_cameras()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def _get_zones(self):
        """Get list of available zones from database"""
        try:
            response = requests.get(f"{BACKEND_URL}/api/zones", timeout=5)
            data = response.json()
            
            if data.get("success"):
                zones = data.get("data", [])
                zone_names = [z.get("zone_name") for z in zones if z.get("zone_name")]
                return sorted(zone_names) if zone_names else ["default"]
        except:
            pass
        
        return ["default"]

    def _add_camera(self):
        """Add a new camera"""
        # Get available zones
        zones = self._get_zones()
        
        dlg = CameraDialog(zones, parent=self)
        if not dlg.exec():
            return
            
        data = dlg.get_data()
        
        if not data.get("camera_id") or not data.get("name"):
            QMessageBox.warning(self, "Validation Error", "Camera ID and Name are required!")
            return
        
        try:
            response = requests.post(
                f"{BACKEND_URL}/api/cameras/register",
                json=data,
                timeout=5
            )
            
            result = response.json()
            
            if result.get("success"):
                QMessageBox.information(
                    self,
                    "Success",
                    f"Camera '{data['camera_id']}' has been added successfully!"
                )
                self._load_cameras()
            else:
                QMessageBox.critical(
                    self,
                    "Error",
                    result.get("error", "Failed to add camera")
                )
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to add camera: {str(e)}")

    def _remove_camera(self):
        """Remove selected camera"""
        current_item = self.cameras_list.currentItem()
        
        if not current_item:
            QMessageBox.warning(self, "No Selection", "Please select a camera to remove.")
            return
        
        camera = current_item.data(Qt.ItemDataRole.UserRole)
        camera_id = camera.get("camera_id")
        camera_name = camera.get("name")
        
        reply = QMessageBox.question(
            self,
            "Confirm Removal",
            f"Are you sure you want to remove camera:\n\n"
            f"ID: {camera_id}\n"
            f"Name: {camera_name}\n\n"
            "This action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        try:
            response = requests.delete(
                f"{BACKEND_URL}/api/cameras/{camera_id}",
                timeout=5
            )
            
            result = response.json()
            
            if result.get("success"):
                QMessageBox.information(
                    self,
                    "Success",
                    f"Camera '{camera_id}' has been removed successfully!"
                )
                self._load_cameras()
            else:
                QMessageBox.critical(
                    self,
                    "Error",
                    result.get("error", "Failed to remove camera")
                )
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to remove camera: {str(e)}")
