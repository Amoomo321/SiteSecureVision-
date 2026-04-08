from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QInputDialog, QMessageBox, QFrame, QDialog, QCheckBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QSpinBox, QComboBox,
    QScrollArea, QGroupBox, QAbstractButton, QLineEdit
)
from PyQt6.QtCore import Qt, QPropertyAnimation, pyqtProperty, QEasingCurve, QPoint, pyqtSignal, QSize
from PyQt6.QtGui import QPixmap, QFont, QColor, QPainter, QBrush, QPen, QIcon
from path_utils import get_resource_path
import requests

BACKEND_URL = "http://127.0.0.1:5000"


from desktop_ui.widgets.custom_controls import ToggleSwitch, CustomIconLabel, CustomComboBox


class ZonesScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.all_zones = []
        self.zone_cameras = {}
        self.zone_person_counts = {}
        self._build_ui()
        self._load_zones()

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
        title = QLabel("Zone Management")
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
        self.search_input.setPlaceholderText("🔍 Search zones by name...")
        self.search_input.setStyleSheet("""
            QLineEdit {
                padding: 10px 15px;
                border: 1px solid #d1d5db;
                border-radius: 8px;
                font-size: 13px;
                background-color: #f9fafb;
                outline: none;
            }
            QLineEdit:focus {
                border: 1px solid #3b82f6;
                background-color: white;
                outline: none;
            }
        """)
        self.search_input.textChanged.connect(self._apply_filters)
        toolbar.addWidget(self.search_input)

        toolbar.addSpacing(10)
        toolbar.addWidget(QLabel("Camera:"))
        self.camera_filter = CustomComboBox()
        self.camera_filter.currentIndexChanged.connect(self._apply_filters)
        toolbar.addWidget(self.camera_filter)

        self.btn_add = QPushButton(" Add Zone")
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

        self.btn_add.clicked.connect(self._add_zone)
        self.btn_refresh.clicked.connect(self._load_zones)

        toolbar.addStretch()
        toolbar.addWidget(self.btn_refresh)
        toolbar.addWidget(self.btn_add)
        content_layout.addLayout(toolbar)

        # Search and Filter section moved to toolbar above

        # Zones table
        self.zones_table = QTableWidget()
        self.zones_table.setColumnCount(9)
        self.zones_table.setHorizontalHeaderLabels([
            "#", "Zone Name", "Cameras", "Allowed Roles", "Person Limit", "Current Count", "Status", "Edit", "Remove"
        ])
        self.zones_table.horizontalHeaderItem(8).setForeground(QColor("#ef4444"))
        
        # Table styling
        self.zones_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
                gridline-color: #f3f4f6;
                outline: none;
            }
            QTableWidget::item {
                padding: 0 4px;
                color: #374151;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #eff6ff;
                color: #1e40af;
                outline: none;
            }
            QTableWidget::item:focus {
                border: none;
                outline: none;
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
        
        # Configure table responsiveness
        header = self.zones_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents) # #
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)           # Zone Name
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents) # Cameras
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)           # Allowed Roles
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Person Limit
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents) # Current Count
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents) # Status
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents) # Edit
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents) # Remove
        
        self.zones_table.verticalHeader().setDefaultSectionSize(32) # Maximum tightness
        self.zones_table.verticalHeader().setVisible(False)
        self.zones_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.zones_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.zones_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        
        content_layout.addWidget(self.zones_table, 1)

        # Stats label
        self.stats_label = QLabel("Total Zones: 0")
        self.stats_label.setStyleSheet("font-size: 13px; color: #6b7280; font-weight: 500;")
        content_layout.addWidget(self.stats_label)

        layout.addWidget(content_frame)

    def _load_zones(self):
        """Load all zones from database and populate table"""
        try:
            # Fetch zones from database
            response = requests.get(f"{BACKEND_URL}/api/zones", timeout=5)
            data = response.json()
            
            if not data.get("success"):
                raise RuntimeError(data.get("error", "Failed to fetch zones"))
            
            self.all_zones = data.get("data", [])
            
            # Get camera counts and names per zone
            camera_response = requests.get(f"{BACKEND_URL}/api/cameras?status=all", timeout=5)
            camera_data = camera_response.json()
            
            self.zone_cameras = {}
            all_cameras_list = []
            if camera_data.get("success"):
                cameras = camera_data.get("data", [])
                for camera in cameras:
                    camera_id = camera.get("camera_id", "Unknown")
                    all_cameras_list.append(camera_id)
                    zone = camera.get("zone", "default")
                    if zone not in self.zone_cameras:
                        self.zone_cameras[zone] = []
                    self.zone_cameras[zone].append(camera_id)
            
            # Update camera filter dropdown
            current_camera_filter = self.camera_filter.currentText()
            self.camera_filter.blockSignals(True)
            self.camera_filter.clear()
            self.camera_filter.addItem("All Cameras", "all")
            for cam_id in sorted(all_cameras_list):
                self.camera_filter.addItem(cam_id, cam_id)
            
            # Restore filter if possible
            index = self.camera_filter.findText(current_camera_filter)
            if index >= 0:
                self.camera_filter.setCurrentIndex(index)
            self.camera_filter.blockSignals(False)

            # Get current person counts per zone (from live status)
            self.zone_person_counts = self._get_zone_person_counts()
            
            self._apply_filters()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load zones: {str(e)}")

    def _apply_filters(self):
        """Filter zones based on search text and selected camera"""
        search_text = self.search_input.text().lower().strip()
        selected_camera = self.camera_filter.currentData()
        
        filtered_zones = []
        for zone in self.all_zones:
            zone_name = zone.get("zone_name", "Unknown")
            
            # Search filter
            match_search = search_text in zone_name.lower()
            
            # Camera filter
            cameras_in_zone = self.zone_cameras.get(zone_name, [])
            match_camera = (
                selected_camera == "all" or
                selected_camera in cameras_in_zone
            )
            
            if match_search and match_camera:
                filtered_zones.append(zone)
        
        self._populate_table(filtered_zones)

    def _populate_table(self, zones_to_show):
        """Populate the table with the given zones"""
        self.zones_table.setRowCount(0)
        
        # Sort zones alphabetically
        sorted_zones = sorted(zones_to_show, key=lambda z: z.get("zone_name", ""))
        
        # Populate table
        for idx, zone in enumerate(sorted_zones, 1):
            zone_name = zone.get("zone_name", "Unknown")
            cameras_in_zone = self.zone_cameras.get(zone_name, [])
            camera_count = len(cameras_in_zone)
            allowed_roles = zone.get("allowed_roles", [])
            person_limit = zone.get("person_limit", {})
            current_count = self.zone_person_counts.get(zone_name, 0)
            
            row = self.zones_table.rowCount()
            self.zones_table.insertRow(row)
            
            # Row Number
            num_item = QTableWidgetItem(str(idx))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.zones_table.setItem(row, 0, num_item)

            name_item = QTableWidgetItem(zone_name)
            self.zones_table.setItem(row, 1, name_item)
            
            # Camera Count
            camera_item = QTableWidgetItem(f"{camera_count} camera{'s' if camera_count != 1 else ''}")
            camera_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.zones_table.setItem(row, 2, camera_item)
            
            # Allowed Roles
            if allowed_roles:
                roles_text = ", ".join([r.replace('_', ' ').title() for r in allowed_roles[:3]])
                if len(allowed_roles) > 3:
                    roles_text += f" +{len(allowed_roles) - 3} more"
            else:
                roles_text = "All roles allowed"
            roles_item = QTableWidgetItem(roles_text)
            self.zones_table.setItem(row, 3, roles_item)
            
            # Person Limit
            limit_text = self._format_person_limit(person_limit)
            limit_item = QTableWidgetItem(limit_text)
            limit_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.zones_table.setItem(row, 4, limit_item)
            
            # Current Count
            count_item = QTableWidgetItem(str(current_count))
            count_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if self._is_limit_exceeded(current_count, person_limit):
                count_item.setForeground(QColor("#ef4444"))
            self.zones_table.setItem(row, 5, count_item)
            
            # Status (Sliding Button) - Column 6
            status_container = QWidget()
            status_layout = QHBoxLayout(status_container)
            status_layout.setContentsMargins(0, 0, 0, 0)
            status_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            status_toggle = ToggleSwitch(track_radius=7, thumb_radius=5)
            is_active = zone.get("status", "active") == "active"
            status_toggle.setChecked(is_active)
            
            status_toggle.clicked.connect(lambda checked, z=zone_name: self._toggle_zone_status(z, checked))
            status_layout.addWidget(status_toggle)
            self.zones_table.setCellWidget(row, 6, status_container)
            
            # Edit (Icon) - Column 7
            edit_container = QWidget()
            edit_layout = QHBoxLayout(edit_container)
            edit_layout.setContentsMargins(0, 0, 0, 0)
            edit_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            icon_edit = CustomIconLabel("edit_square", "Edit Zone", color="#111827", hover_color="#3b82f6")
            icon_edit.clicked.connect(lambda z=zone_name: self._edit_zone(z))
            edit_layout.addWidget(icon_edit)
            self.zones_table.setCellWidget(row, 7, edit_container)
            
            # Remove (Icon) - Column 8
            remove_container = QWidget()
            remove_layout = QHBoxLayout(remove_container)
            remove_layout.setContentsMargins(0, 0, 0, 0)
            remove_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            icon_remove = CustomIconLabel("delete", "Remove Zone", color="#ef4444", hover_color="#dc2626")
            icon_remove.clicked.connect(lambda z=zone_name: self._remove_zone(z))
            remove_layout.addWidget(icon_remove)
            self.zones_table.setCellWidget(row, 8, remove_container)
        
        # Update stats
        self.stats_label.setText(f"Total Zones: {len(self.all_zones)} (Showing {len(zones_to_show)})")

    def _toggle_zone_status(self, zone_name: str, active: bool):
        """Toggle zone status between active and inactive"""
        try:
            status = "active" if active else "inactive"
            response = requests.put(
                f"{BACKEND_URL}/api/zones/{zone_name}",
                json={"status": status},
                timeout=5
            )
            data = response.json()
            if not data.get("success"):
                QMessageBox.warning(self, "Error", f"Failed to update status: {data.get('error')}")
                self._load_zones() # Revert UI
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to connect to backend: {e}")
            self._load_zones() # Revert UI

    def _get_zone_person_counts(self):
        """Get current person count for each zone from live camera feeds"""
        zone_counts = {}
        try:
            # Get all cameras
            response = requests.get(f"{BACKEND_URL}/api/cameras", timeout=5)
            if not response.ok:
                return zone_counts
            
            cameras_data = response.json()
            if not cameras_data.get("success"):
                return zone_counts
            
            cameras = cameras_data.get("data", [])
            
            # For each camera, get live status and count persons
            for camera in cameras:
                camera_id = camera.get("camera_id")
                zone = camera.get("zone", "default")
                
                try:
                    status_response = requests.get(
                        f"{BACKEND_URL}/api/cameras/{camera_id}/live_status",
                        timeout=2
                    )
                    if status_response.ok:
                        status_data = status_response.json()
                        if status_data.get("success"):
                            data = status_data.get("data", {})
                            # Support both old (list) and new (dict) structures for robustness
                            if isinstance(data, dict):
                                count = data.get("current_count", 0)
                            elif isinstance(data, list):
                                count = len(data)
                            else:
                                count = 0
                            
                            zone_counts[zone] = zone_counts.get(zone, 0) + count
                except:
                    continue
            
        except Exception as e:
            print(f"Error getting zone person counts: {e}")
        
        return zone_counts

    def _format_person_limit(self, person_limit):
        """Format person limit for display"""
        if not person_limit:
            return "No limit"
        
        limit_type = person_limit.get("type", "none")
        value = person_limit.get("value", 0)
        
        if limit_type == "max":
            return f"Max {value}"
        elif limit_type == "min":
            return f"Min {value}"
        elif limit_type == "exact":
            return f"Exactly {value}"
        else:
            return "No limit"

    def _is_limit_exceeded(self, current_count, person_limit):
        """Check if current count exceeds the limit"""
        if not person_limit:
            return False
        
        limit_type = person_limit.get("type", "none")
        value = person_limit.get("value", 0)
        
        if limit_type == "max":
            return current_count > value
        elif limit_type == "min":
            return current_count < value
        elif limit_type == "exact":
            return current_count != value
        
        return False

    def _show_zone_info(self, zone_name, cameras_in_zone):
        """Show detailed information about a zone"""
        try:
            # Fetch zone data
            response = requests.get(f"{BACKEND_URL}/api/zones", timeout=5)
            zones_data = response.json()
            
            if not zones_data.get("success"):
                QMessageBox.warning(self, "Error", "Failed to fetch zone data")
                return
            
            # Find the zone
            zone = None
            for z in zones_data.get("data", []):
                if z.get("zone_name") == zone_name:
                    zone = z
                    break
            
            if not zone:
                QMessageBox.warning(self, "Error", f"Zone '{zone_name}' not found")
                return
            
            # Get current person count
            zone_counts = self._get_zone_person_counts()
            current_count = zone_counts.get(zone_name, 0)
            
            # Create info dialog
            dialog = ZoneInfoDialog(zone, cameras_in_zone, current_count, self)
            dialog.exec()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load zone info: {str(e)}")

    def _add_zone(self):
        """Add a new zone with comprehensive settings"""
        dialog = ZoneEditDialog(None, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._load_zones()

    def _edit_zone(self, zone_name):
        """Edit an existing zone"""
        try:
            # Fetch zone data
            response = requests.get(f"{BACKEND_URL}/api/zones", timeout=5)
            zones_data = response.json()
            
            if not zones_data.get("success"):
                QMessageBox.warning(self, "Error", "Failed to fetch zone data")
                return
            
            # Find the zone
            zone = None
            for z in zones_data.get("data", []):
                if z.get("zone_name") == zone_name:
                    zone = z
                    break
            
            if not zone:
                QMessageBox.warning(self, "Error", f"Zone '{zone_name}' not found")
                return
            
            # Show edit dialog
            dialog = ZoneEditDialog(zone, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self._load_zones()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to edit zone: {str(e)}")

    def _remove_zone(self, zone_name):
        """Remove a zone"""
        # Check if any cameras are using this zone
        try:
            response = requests.get(f"{BACKEND_URL}/api/cameras", timeout=5)
            data = response.json()
            
            cameras_in_zone = []
            if data.get("success"):
                cameras = data.get("data", [])
                cameras_in_zone = [c for c in cameras if c.get("zone") == zone_name]
            
            if cameras_in_zone:
                reply = QMessageBox.question(
                    self,
                    "Zone In Use",
                    f"Zone '{zone_name}' is currently assigned to {len(cameras_in_zone)} camera(s).\n\n"
                    "Removing this zone will set those cameras to 'default' zone.\n\n"
                    "Do you want to continue?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                
                if reply != QMessageBox.StandardButton.Yes:
                    return
            else:
                reply = QMessageBox.question(
                    self,
                    "Confirm Removal",
                    f"Are you sure you want to remove zone '{zone_name}'?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                
                if reply != QMessageBox.StandardButton.Yes:
                    return
        
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to check zone usage: {str(e)}")
            return
        
        # Delete zone via API
        try:
            response = requests.delete(
                f"{BACKEND_URL}/api/zones/{zone_name}",
                timeout=5
            )
            
            result = response.json()
            
            if result.get("success"):
                cameras_updated = result.get("cameras_updated", 0)
                message = f"Zone '{zone_name}' has been removed successfully!"
                if cameras_updated > 0:
                    message += f"\n\n{cameras_updated} camera(s) were moved to 'default' zone."
                
                QMessageBox.information(self, "Success", message)
                self._load_zones()
            else:
                QMessageBox.critical(
                    self,
                    "Error",
                    result.get("error", "Failed to remove zone")
                )
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to remove zone: {str(e)}")


# ============================================================================
# Zone Info Dialog
# ============================================================================
class ZoneInfoDialog(QDialog):
    """Dialog showing detailed zone information"""
    
    def __init__(self, zone, cameras, current_count, parent=None):
        super().__init__(parent)
        self.zone = zone
        self.cameras = cameras
        self.current_count = current_count
        
        self.setWindowTitle(f"Zone Information: {zone.get('zone_name')}")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)
        
        self._build_ui()
    
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Zone name
        name_label = QLabel(f"📍 {self.zone.get('zone_name')}")
        name_label.setStyleSheet("font-size: 20px; font-weight: 700; color: #111827;")
        layout.addWidget(name_label)
        
        # Cameras section
        cameras_group = QGroupBox("Cameras in this Zone")
        cameras_group.setStyleSheet("""
            QGroupBox {
                font-weight: 600;
                font-size: 13px;
                color: #374151;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        cameras_layout = QVBoxLayout(cameras_group)
        
        if self.cameras:
            for camera_id in self.cameras:
                cam_label = QLabel(f"📹 {camera_id}")
                cam_label.setStyleSheet("font-size: 12px; color: #6b7280; padding: 4px;")
                cameras_layout.addWidget(cam_label)
        else:
            no_cam_label = QLabel("No cameras assigned to this zone")
            no_cam_label.setStyleSheet("font-size: 12px; color: #9ca3af; font-style: italic;")
            cameras_layout.addWidget(no_cam_label)
        
        layout.addWidget(cameras_group)
        
        # Allowed roles section
        roles_group = QGroupBox("Allowed Roles")
        roles_group.setStyleSheet("""
            QGroupBox {
                font-weight: 600;
                font-size: 13px;
                color: #374151;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        roles_layout = QVBoxLayout(roles_group)
        
        allowed_roles = self.zone.get("allowed_roles", [])
        if allowed_roles:
            for role in allowed_roles:
                role_label = QLabel(f"👤 {role.replace('_', ' ').title()}")
                role_label.setStyleSheet("font-size: 12px; color: #6b7280; padding: 4px;")
                roles_layout.addWidget(role_label)
        else:
            all_roles_label = QLabel("All roles are allowed in this zone")
            all_roles_label.setStyleSheet("font-size: 12px; color: #9ca3af; font-style: italic;")
            roles_layout.addWidget(all_roles_label)
        
        layout.addWidget(roles_group)
        
        # Person limit and current count
        stats_group = QGroupBox("Occupancy Status")
        stats_group.setStyleSheet("""
            QGroupBox {
                font-weight: 600;
                font-size: 13px;
                color: #374151;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        stats_layout = QVBoxLayout(stats_group)
        
        # Current count
        count_label = QLabel(f"Current Persons Detected: {self.current_count}")
        count_label.setStyleSheet("font-size: 13px; color: #111827; font-weight: 600; padding: 4px;")
        stats_layout.addWidget(count_label)
        
        # Person limit
        person_limit = self.zone.get("person_limit", {})
        if person_limit and person_limit.get("type") != "none":
            limit_type = person_limit.get("type", "none")
            value = person_limit.get("value", 0)
            
            if limit_type == "max":
                limit_text = f"Maximum Allowed: {value}"
            elif limit_type == "min":
                limit_text = f"Minimum Required: {value}"
            elif limit_type == "exact":
                limit_text = f"Exact Count Required: {value}"
            else:
                limit_text = "No limit set"
            
            limit_label = QLabel(limit_text)
            limit_label.setStyleSheet("font-size: 12px; color: #6b7280; padding: 4px;")
            stats_layout.addWidget(limit_label)
        else:
            no_limit_label = QLabel("No occupancy limit set")
            no_limit_label.setStyleSheet("font-size: 12px; color: #9ca3af; font-style: italic;")
            stats_layout.addWidget(no_limit_label)
        
        layout.addWidget(stats_group)
        
        layout.addStretch()
        
        # Close button
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 24px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #2563eb;
            }
        """)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


# ============================================================================
# Zone Edit Dialog
# ============================================================================
class ZoneEditDialog(QDialog):
    """Comprehensive dialog for adding/editing zones"""
    
    def __init__(self, zone_data, parent=None):
        super().__init__(parent)
        self.zone_data = zone_data
        self.is_new = zone_data is None
        
        if self.is_new:
            self.setWindowTitle("Add New Zone")
        else:
            self.setWindowTitle(f"Edit Zone: {zone_data.get('zone_name')}")
        
        self.setMinimumWidth(800)
        self.setMinimumHeight(600)
        
        self._build_ui()
        if not self.is_new:
            self._populate_data()
    
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Title
        title = QLabel("Zone Configuration" if self.is_new else "Edit Zone Settings")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #111827;")
        layout.addWidget(title)
        
        # Main content area with two panels
        content_layout = QHBoxLayout()
        content_layout.setSpacing(20)
        
        # LEFT PANEL: Cameras
        left_panel = QFrame()
        left_panel.setStyleSheet("""
            QFrame {
                background: #f9fafb;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
            }
        """)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(15, 15, 15, 15)
        
        cameras_label = QLabel("Cameras in Zone")
        cameras_label.setStyleSheet("font-size: 14px; font-weight: 600; color: #374151;")
        left_layout.addWidget(cameras_label)
        
        cameras_info = QLabel("(Cameras are assigned to zones in Camera Management)")
        cameras_info.setStyleSheet("font-size: 11px; color: #9ca3af; font-style: italic;")
        left_layout.addWidget(cameras_info)
        
        # Camera list (read-only, for information)
        self.cameras_list = QLabel("Loading cameras...")
        self.cameras_list.setStyleSheet("""
            QLabel {
                background: white;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
                padding: 10px;
                font-size: 12px;
                color: #6b7280;
            }
        """)
        self.cameras_list.setWordWrap(True)
        self.cameras_list.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        left_layout.addWidget(self.cameras_list, 1)
        
        content_layout.addWidget(left_panel, 1)
        
        # RIGHT PANEL: Settings
        right_panel = QFrame()
        right_panel.setStyleSheet("""
            QFrame {
                background: #f9fafb;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
            }
        """)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(15, 15, 15, 15)
        
        settings_label = QLabel("Zone Settings")
        settings_label.setStyleSheet("font-size: 14px; font-weight: 600; color: #374151;")
        right_layout.addWidget(settings_label)
        
        # Scroll area for settings
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(15)
        
        # Zone name (only for new zones)
        if self.is_new:
            from PyQt6.QtWidgets import QLineEdit
            name_label = QLabel("Zone Name:")
            name_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #374151;")
            scroll_layout.addWidget(name_label)
            
            self.zone_name_input = QLineEdit()
            self.zone_name_input.setPlaceholderText("Enter zone name...")
            self.zone_name_input.setStyleSheet("""
                QLineEdit {
                    padding: 8px;
                    border: 1px solid #d1d5db;
                    border-radius: 6px;
                    font-size: 13px;
                    background: white;
                }
                QLineEdit:focus {
                    border: 2px solid #3b82f6;
                }
            """)
            self.zone_name_input.returnPressed.connect(self._save_zone) # ✅ Enable Enter to save
            scroll_layout.addWidget(self.zone_name_input)
        
        # Allowed roles
        roles_label = QLabel("Allowed Roles:")
        roles_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #374151;")
        scroll_layout.addWidget(roles_label)
        
        roles_info = QLabel("Select which roles can access this zone (leave all unchecked for all roles)")
        roles_info.setStyleSheet("font-size: 11px; color: #6b7280; font-style: italic;")
        scroll_layout.addWidget(roles_info)
        
        # Fetch and display roles as checkboxes
        self.role_checkboxes = {}
        try:
            response = requests.get(f"{BACKEND_URL}/api/system/roles", timeout=5)
            roles_data = response.json()
            if roles_data.get("success"):
                available_roles = roles_data.get("roles", [])
                for role in available_roles:
                    checkbox = QCheckBox(role.replace('_', ' ').title())
                    checkbox.setStyleSheet("""
                        QCheckBox {
                            font-size: 12px;
                            padding: 4px;
                            color: #374151;
                        }
                        QCheckBox::indicator {
                            width: 16px;
                            height: 16px;
                        }
                    """)
                    self.role_checkboxes[role] = checkbox
                    scroll_layout.addWidget(checkbox)
        except:
            error_label = QLabel("Failed to load roles")
            error_label.setStyleSheet("color: #ef4444; font-size: 12px;")
            scroll_layout.addWidget(error_label)
        
        # Person limit section
        limit_label = QLabel("Occupancy Limit:")
        limit_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #374151; margin-top: 15px;")
        scroll_layout.addWidget(limit_label)
        
        self.limit_type_combo = CustomComboBox()
        self.limit_type_combo.addItems(["No Limit", "Maximum", "Minimum", "Exact Count"])
        self.limit_type_combo.currentIndexChanged.connect(self._on_limit_type_changed)
        scroll_layout.addWidget(self.limit_type_combo)
        
        self.limit_value_spin = QSpinBox()
        self.limit_value_spin.setRange(1, 1000)
        self.limit_value_spin.setValue(10)
        self.limit_value_spin.setStyleSheet("""
            QSpinBox {
                padding: 8px;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                font-size: 12px;
                background: white;
            }
        """)
        self.limit_value_spin.setEnabled(False)
        scroll_layout.addWidget(self.limit_value_spin)

        # Status toggle
        status_label = QLabel("Zone Status:")
        status_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #374151; margin-top: 15px;")
        scroll_layout.addWidget(status_label)
        
        status_container = QWidget()
        status_h_layout = QHBoxLayout(status_container)
        status_h_layout.setContentsMargins(0, 0, 0, 0)
        
        self.status_toggle = ToggleSwitch()
        self.status_toggle.setChecked(True)
        status_h_layout.addWidget(self.status_toggle)
        
        self.status_text_label = QLabel("Active")
        self.status_text_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #10b981;")
        status_h_layout.addWidget(self.status_text_label)
        status_h_layout.addStretch()
        
        def _update_status_text(checked):
            if checked:
                self.status_text_label.setText("Active")
                self.status_text_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #10b981;")
            else:
                self.status_text_label.setText("Inactive")
                self.status_text_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #ef4444;")
        
        self.status_toggle.clicked.connect(_update_status_text)
        scroll_layout.addWidget(status_container)
        
        scroll_layout.addStretch()
        
        scroll.setWidget(scroll_widget)
        right_layout.addWidget(scroll, 1)
        
        content_layout.addWidget(right_panel, 1)
        
        layout.addLayout(content_layout, 1)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)
        
        save_btn = QPushButton("Save Zone" if self.is_new else "Update Zone")
        save_btn.clicked.connect(self._save_zone)
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 24px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #2563eb;
            }
        """)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #ef4444;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 24px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #dc2626;
            }
        """)
        
        button_layout.addStretch()
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        
        # Load camera info
        self._load_camera_info()
    
    def _load_camera_info(self):
        """Load and display cameras in this zone"""
        try:
            response = requests.get(f"{BACKEND_URL}/api/cameras", timeout=5)
            if response.ok:
                data = response.json()
                if data.get("success"):
                    cameras = data.get("data", [])
                    
                    if self.is_new:
                        self.cameras_list.setText("No cameras yet.\nAssign cameras after creating the zone.")
                    else:
                        zone_name = self.zone_data.get("zone_name")
                        zone_cameras = [c.get("camera_id") for c in cameras if c.get("zone") == zone_name]
                        
                        if zone_cameras:
                            camera_text = "\n".join([f"📹 {cam}" for cam in zone_cameras])
                            self.cameras_list.setText(camera_text)
                        else:
                            self.cameras_list.setText("No cameras assigned to this zone yet.")
        except:
            self.cameras_list.setText("Failed to load camera information")
    
    def _on_limit_type_changed(self, index):
        """Enable/disable limit value spinner based on limit type"""
        self.limit_value_spin.setEnabled(index > 0)
    
    def _populate_data(self):
        """Populate form with existing zone data"""
        if not self.zone_data:
            return
        
        # Set allowed roles
        allowed_roles = self.zone_data.get("allowed_roles", [])
        for role, checkbox in self.role_checkboxes.items():
            if role in allowed_roles:
                checkbox.setChecked(True)
        
        # Set person limit
        person_limit = self.zone_data.get("person_limit", {})
        limit_type = person_limit.get("type", "none")
        limit_value = person_limit.get("value", 10)
        
        if limit_type == "max":
            self.limit_type_combo.setCurrentIndex(1)
        elif limit_type == "min":
            self.limit_type_combo.setCurrentIndex(2)
        elif limit_type == "exact":
            self.limit_type_combo.setCurrentIndex(3)
        else:
            self.limit_type_combo.setCurrentIndex(0)
        
        self.limit_value_spin.setValue(limit_value)
        
        # Set status
        is_active = self.zone_data.get("status", "active") == "active"
        self.status_toggle.setChecked(is_active)
        if is_active:
            self.status_toggle.thumb_pos = self.status_toggle._track_radius * 3
            self.status_text_label.setText("Active")
            self.status_text_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #10b981;")
        else:
            self.status_toggle.thumb_pos = self.status_toggle._track_radius
            self.status_text_label.setText("Inactive")
            self.status_text_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #ef4444;")
    
    def _save_zone(self):
        """Save zone configuration"""
        # Get zone name
        if self.is_new:
            zone_name = self.zone_name_input.text().strip()
            if not zone_name:
                QMessageBox.warning(self, "Validation Error", "Please enter a zone name")
                return
        else:
            zone_name = self.zone_data.get("zone_name")
        
        # Get selected roles
        selected_roles = []
        for role, checkbox in self.role_checkboxes.items():
            if checkbox.isChecked():
                selected_roles.append(role)
        
        # Get person limit
        limit_index = self.limit_type_combo.currentIndex()
        person_limit = {}
        
        if limit_index == 1:  # Maximum
            person_limit = {"type": "max", "value": self.limit_value_spin.value()}
        elif limit_index == 2:  # Minimum
            person_limit = {"type": "min", "value": self.limit_value_spin.value()}
        elif limit_index == 3:  # Exact
            person_limit = {"type": "exact", "value": self.limit_value_spin.value()}
        else:  # No limit
            person_limit = {"type": "none", "value": 0}
        
        # Get status
        status = "active" if self.status_toggle.isChecked() else "inactive"
        
        # Save via API
        try:
            if self.is_new:
                response = requests.post(
                    f"{BACKEND_URL}/api/zones",
                    json={
                        "zone_name": zone_name,
                        "description": "",
                        "allowed_roles": selected_roles,
                        "person_limit": person_limit,
                        "status": status
                    },
                    timeout=5
                )
            else:
                response = requests.put(
                    f"{BACKEND_URL}/api/zones/{zone_name}",
                    json={
                        "allowed_roles": selected_roles,
                        "person_limit": person_limit,
                        "status": status
                    },
                    timeout=5
                )
            
            result = response.json()
            
            if result.get("success"):
                action = "created" if self.is_new else "updated"
                QMessageBox.information(
                    self,
                    "Success",
                    f"Zone '{zone_name}' has been {action} successfully!"
                )
                self.accept()
            else:
                QMessageBox.warning(
                    self,
                    "Error",
                    result.get("error", f"Failed to {'create' if self.is_new else 'update'} zone")
                )
        
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save zone: {str(e)}")
