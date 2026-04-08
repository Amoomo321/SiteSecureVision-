import os
import requests
from path_utils import get_resource_path
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QPushButton, QHBoxLayout, QFileDialog, QMessageBox, QDialog,
    QFormLayout, QLineEdit, QFrame, QComboBox, QHeaderView, QTabWidget
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QPixmap, QColor, QIcon
from desktop_ui.widgets.custom_controls import ToggleSwitch, CustomIconLabel, CustomComboBox
from desktop_ui.role_management_screen import RoleManagementScreen
from desktop_ui.attendance_screen import AttendanceScreen

BACKEND_URL = "http://127.0.0.1:5000"


# -------------------------------------------------
# Add Worker Dialog
# -------------------------------------------------
class AddWorkerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Worker")
        self.resize(450, 350)

        # Custom Styling for Dialog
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
                outline: none;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #3b82f6;
            }
            QPushButton {
                background-color: #3b82f6;
                color: white;
                font-weight: 600;
                padding: 10px 20px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover { background-color: #2563eb; }
            QPushButton:pressed { 
                background-color: #1d4ed8; 
                padding-top: 12px;
                padding-bottom: 8px;
            }
        """)

        layout = QFormLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("e.g., WRK001")
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., John Doe")
        self.role_input = CustomComboBox()
        self._load_roles()
        self.images = []

        btn_imgs = QPushButton("📁 Select Face Images (3–5)")
        btn_imgs.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_imgs.setStyleSheet("""
            QPushButton {
                background-color: #f3f4f6;
                color: #374151;
            }
            QPushButton:hover { background-color: #e5e7eb; }
        """)
        btn_imgs.clicked.connect(self._select_images)

        layout.addRow("Worker ID*:", self.id_input)
        layout.addRow("Full Name*:", self.name_input)
        layout.addRow("Role*:", self.role_input)
        layout.addRow("Face Data:", btn_imgs)

        # ✅ Enable Enter key to submit
        self.id_input.returnPressed.connect(self.accept)
        self.name_input.returnPressed.connect(self.accept)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        
        ok = QPushButton("Add Worker")
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
            }
            QPushButton:hover { background-color: #2563eb; }
        """)
        
        cancel = QPushButton("Cancel")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.setStyleSheet("""
            QPushButton {
                background-color: #f3f4f6;
                color: #374151;
            }
            QPushButton:hover { background-color: #e5e7eb; }
        """)
        
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        
        btns.addStretch()
        btns.addWidget(cancel)
        btns.addWidget(ok)

        layout.addRow(btns)

    def _select_images(self):
        self.images, _ = QFileDialog.getOpenFileNames(
            self, "Select Images", "", 
            "Images (*.jpg *.jpeg *.png *.bmp *.tiff *.tif *.webp *.heic *.heif *.avif *.hicv);;All Files (*)"
        )

    def _load_roles(self):
        """Fetch available roles from backend"""
        self.role_input.clear()
        try:
            r = requests.get(f"{BACKEND_URL}/api/settings/ppe", timeout=5)
            if r.status_code == 200:
                data = r.json().get("data", {})
                roles = list(data.get("role_rules", {}).keys())
                
                if roles:
                    # Format for display (Title Case, no underscores)
                    display_roles = sorted([r.replace("_", " ").title() for r in roles])
                    self.role_input.addItems(display_roles)
                    
                    # Default selection
                    if "Worker" in display_roles:
                        self.role_input.setCurrentText("Worker")
                    return
        except Exception as e:
            print(f"Error loading roles: {e}")

        # Fallback defaults
        self.role_input.addItems(["Worker", "Visitor", "Engineer", "Supervisor"])

# -------------------------------------------------
# Edit Worker Dialog
# -------------------------------------------------
class EditWorkerDialog(QDialog):
    def __init__(self, person_id, current_name, current_role, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Edit Worker: {person_id}")
        self.resize(450, 300)

        self.setStyleSheet("""
            QDialog { background-color: white; }
            QLabel { font-size: 13px; color: #374151; }
            QLineEdit, QComboBox {
                padding: 8px;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                font-size: 13px;
                background-color: white;
            }
            QLineEdit:focus, QComboBox:focus { border: 2px solid #3b82f6; }
            QPushButton { font-weight: 600; padding: 10px 20px; border-radius: 6px; border: none; }
        """)

        layout = QFormLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)

        self.id_label = QLabel(person_id)
        self.id_label.setStyleSheet("font-weight: bold; color: #111827;")
        
        self.name_input = QLineEdit()
        self.name_input.setText(current_name)
        
        self.role_input = CustomComboBox()
        self._load_roles()
        
        # Set current role
        index = self.role_input.findText(current_role.replace("_", " ").title())
        if index >= 0:
            self.role_input.setCurrentIndex(index)
        elif current_role:
            self.role_input.addItem(current_role.replace("_", " ").title())
            self.role_input.setCurrentText(current_role.replace("_", " ").title())

        layout.addRow("Worker ID:", self.id_label)
        layout.addRow("Full Name:", self.name_input)
        layout.addRow("Role:", self.role_input)

        # ✅ Enable Enter key to submit
        self.name_input.returnPressed.connect(self.accept)

        btns = QHBoxLayout()
        btns.setSpacing(12)
        
        save = QPushButton("Save Changes")
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.setStyleSheet("background-color: #3b82f6; color: white;")
        save.clicked.connect(self.accept)
        
        cancel = QPushButton("Cancel")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.setStyleSheet("background-color: #f3f4f6; color: #374151;")
        cancel.clicked.connect(self.reject)
        
        btns.addStretch()
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addRow(btns)

    def _load_roles(self):
        """Fetch available roles from backend"""
        self.role_input.clear()
        try:
            r = requests.get(f"{BACKEND_URL}/api/settings/ppe", timeout=5)
            if r.status_code == 200:
                data = r.json().get("data", {})
                roles = list(data.get("role_rules", {}).keys())
                if roles:
                    display_roles = sorted([r.replace("_", " ").title() for r in roles])
                    self.role_input.addItems(display_roles)
                    return
        except: pass
        self.role_input.addItems(["Worker", "Visitor", "Engineer", "Supervisor"])

    def get_data(self):
        return {
            "name": self.name_input.text().strip(),
            "role": self.role_input.currentText().strip().lower().replace(" ", "_")
        }
class WorkersScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._load_workers()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(25, 25, 25, 0) # Bottom margin 0 as tabs handle it
        root.setSpacing(10)

        # Header with Centered Logo (Same as other pages)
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
        
        root.addLayout(header)

        # Title
        title = QLabel("Worker Management")
        title.setStyleSheet("font-size: 28px; font-weight: 700; color: #111827;")
        title.setAlignment(Qt.AlignmentFlag.AlignLeft)
        root.addWidget(title)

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

        # 1. Employees Tab
        self.workers_tab = QWidget()
        self._build_workers_tab_ui()
        self.tabs.addTab(self.workers_tab, "Worker List")

        # 2. Roles Tab
        self.roles_tab = RoleManagementScreen(is_admin=True)
        # Remove logo from Roles tab for cleaner look
        self._clean_roles_ui()
        self.tabs.addTab(self.roles_tab, "Role Management")

        # 3. Availability Tab
        self.availability_tab = AttendanceScreen(embedded=True)
        self.tabs.addTab(self.availability_tab, "Availability")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        
        root.addWidget(self.tabs)

    def _on_tab_changed(self, index):
        """Refresh tab data when selected"""
        if self.tabs.widget(index) == self.availability_tab:
            self.availability_tab._load_workers()

    def _clean_roles_ui(self):
        """Removes redundant logo/title from RoleManagementScreen when used as a tab"""
        try:
            # RoleManagementScreen layout has structure:
            # 0: header (Layout)
            # 1: title (QLabel)
            # 2: content_frame (QFrame)
            l = self.roles_tab.layout()
            if l:
                # Hide the header layout (Logo)
                header_item = l.itemAt(0)
                if header_item and header_item.layout():
                    # To hide a layout's widgets, we must iterate them
                    for i in range(header_item.layout().count()):
                        w = header_item.layout().itemAt(i).widget()
                        if w: w.hide()
                
                # Hide the Title Label
                title_item = l.itemAt(1)
                if title_item and title_item.widget():
                    title_item.widget().hide()
        except Exception as e:
            print(f"Error cleaning roles UI: {e}")

    def _build_workers_tab_ui(self):
        layout = QVBoxLayout(self.workers_tab)
        layout.setContentsMargins(25, 25, 25, 25)

        # Content area (White Card)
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
        self.search_input.setPlaceholderText("🔍 Search workers by name or ID...")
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
        self.search_input.textChanged.connect(lambda: self._load_workers())
        toolbar.addWidget(self.search_input)

        toolbar.addSpacing(10)
        toolbar.addWidget(QLabel("Role:"))
        self.role_filter = CustomComboBox()
        self.role_filter.currentTextChanged.connect(lambda: self._load_workers())
        toolbar.addWidget(self.role_filter)

        self.btn_add = QPushButton(" Add Worker")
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

        self.btn_add.clicked.connect(self._add_worker)
        self.btn_refresh.clicked.connect(self._load_workers)

        toolbar.addStretch()
        toolbar.addWidget(self.btn_refresh)
        toolbar.addWidget(self.btn_add)
        content_layout.addLayout(toolbar)

        # Workers Table
        self.table = QTableWidget(0, 7)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideNone)
        
        self.table.setHorizontalHeaderLabels([
            "#", "Worker ID", "Full Name", "Role", "Status", "Edit", "Remove"
        ])
        
        # Table configuration
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents) # #
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents) # ID
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)           # Name
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Role
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Status
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)            # Edit
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents) # Remove
        self.table.setColumnWidth(5, 50)

        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.verticalHeader().setVisible(False)

        # Style header items
        self.table.horizontalHeaderItem(6).setForeground(QColor("#ef4444"))
        
        self.table.setStyleSheet("""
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
            }
            QTableWidget::item:focus {
                border: none;
                outline: none;
            }
            QTableWidget::item:selected {
                background-color: #eff6ff;
                color: #1e40af;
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
        content_layout.addWidget(self.table)

        # Stats label
        self.stats_label = QLabel("Total Workers: 0")
        self.stats_label.setStyleSheet("font-size: 13px; color: #6b7280; font-weight: 500;")
        content_layout.addWidget(self.stats_label)

        layout.addWidget(content_frame)
        self._load_filter_roles()

    # -------------------------------------------------
    def _load_workers(self):
        if not hasattr(self, 'table'):
            return
        self.table.setRowCount(0)

        try:
            search_query = self.search_input.text().strip()
            role_filter = self.role_filter.currentText()
            
            params = {}
            if search_query:
                params["search"] = search_query
            if role_filter and role_filter != "All Roles":
                params["role"] = role_filter.lower().replace(" ", "_")
                
            r = requests.get(f"{BACKEND_URL}/api/persons", params=params, timeout=10)
            resp = r.json()

            if not resp.get("success"):
                raise RuntimeError(resp.get("error", "Unknown error"))

            persons = resp.get("data", [])

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load workers:\n{e}")
            return

        for i, p in enumerate(persons):
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.verticalHeader().setDefaultSectionSize(32)

            person_id = p.get("person_id", "")
            name = p.get("name", "")
            role = p.get("role", "")
            is_active = p.get("status") == "active"

            # Column 0: #
            num_item = QTableWidgetItem(str(row + 1))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, num_item)
            
            # Column 1: ID
            id_item = QTableWidgetItem(person_id)
            id_item.setData(Qt.ItemDataRole.UserRole, person_id)
            if not is_active:
                id_item.setForeground(QColor("#9ca3af")) # Grey
            self.table.setItem(row, 1, id_item)
            
            # Column 2: Name
            name_item = QTableWidgetItem(name)
            if not is_active:
                name_item.setForeground(QColor("#9ca3af")) # Grey
            self.table.setItem(row, 2, name_item)
            
            # Column 3: Role
            role_item = QTableWidgetItem(role)
            role_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not is_active:
                role_item.setForeground(QColor("#9ca3af")) # Grey
            self.table.setItem(row, 3, role_item)
            
            # Column 4: Status (Toggle)
            status_container = QWidget()
            status_layout = QHBoxLayout(status_container)
            status_layout.setContentsMargins(0, 0, 0, 0)
            status_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            switch = ToggleSwitch(track_radius=7, thumb_radius=5)
            switch.setChecked(is_active)
            switch.clicked.connect(lambda checked, pid=person_id: self._toggle_worker_status(pid, checked))
            status_layout.addWidget(switch)
            self.table.setCellWidget(row, 4, status_container)
            
            # Column 5: Edit
            edit_container = QWidget()
            edit_layout = QHBoxLayout(edit_container)
            edit_layout.setContentsMargins(0, 0, 0, 0)
            edit_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            btn_edit = CustomIconLabel("edit_square", tooltip="Edit Worker", color="#4b5563", hover_color="#3b82f6")
            btn_edit.clicked.connect(lambda pid=person_id: self._edit_worker(pid))
            edit_layout.addWidget(btn_edit)
            self.table.setCellWidget(row, 5, edit_container)
            
            # Column 6: Remove
            remove_container = QWidget()
            remove_layout = QHBoxLayout(remove_container)
            remove_layout.setContentsMargins(0, 0, 0, 0)
            remove_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            btn_remove = CustomIconLabel("delete", tooltip="Remove Worker", color="#ef4444", hover_color="#dc2626")
            btn_remove.clicked.connect(lambda pid=person_id: self._remove_worker_by_id(pid))
            remove_layout.addWidget(btn_remove)
            self.table.setCellWidget(row, 6, remove_container)

        # Update stats
        self.stats_label.setText(f"Total Workers: {len(persons)}")

    def _add_worker(self):
        dlg = AddWorkerDialog(self)
        if not dlg.exec():
            return

        if len(dlg.images) < 3:
            QMessageBox.warning(self, "Error", "Select at least 3 images")
            return

        file_handles = []  # Track file handles for proper cleanup
        try:
            import mimetypes
            files = []
            for p in dlg.images:
                mime_type, _ = mimetypes.guess_type(p)
                if not mime_type:
                    mime_type = "application/octet-stream"
                fh = open(p, "rb")
                file_handles.append(fh)  # Track for cleanup
                files.append(("images", (os.path.basename(p), fh, mime_type)))

            # ✅ Increased timeout for ArcFace processing (can take 2-3 minutes)
            r = requests.post(
                f"{BACKEND_URL}/api/persons/register-folder",
                data={
                    "person_id": dlg.id_input.text().strip(),
                    "name": dlg.name_input.text().strip(),
                    "role": dlg.role_input.currentText().strip().lower().replace(" ", "_"),
                    "department": "General"
                },
                files=files,
                timeout=180  # Increased from 60 to 180 seconds
            )

            resp = r.json()

            if not resp.get("success"):
                QMessageBox.critical(self, "Registration Failed", resp.get("error"))
                return

            QMessageBox.information(
                self,
                "Registration Complete",
                f"{resp['message']}\nImages used: {resp['images_used']}"
            )

            self._load_workers()

        except requests.exceptions.Timeout:
            QMessageBox.critical(
                self, 
                "Timeout Error", 
                "Registration took too long (>3 minutes).\nThe worker may have been registered - please refresh to check."
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Registration failed:\n{str(e)}")
        finally:
            # ✅ Properly close all file handles
            for fh in file_handles:
                try:
                    fh.close()
                except:
                    pass



    def _toggle_worker_status(self, person_id, checked):
        """Toggle worker active/inactive status"""
        status = "active" if checked else "inactive"
        try:
            r = requests.put(f"{BACKEND_URL}/api/persons/{person_id}", json={"status": status}, timeout=5)
            if r.status_code == 200:
                self._load_workers() # Refresh to show grey-out or restore colors
        except Exception as e:
            print(f"Failed to toggle worker {person_id}: {e}")

    def _edit_worker(self, person_id):
        """Fetch worker details and show edit dialog"""
        try:
            # 1. Fetch current data
            r = requests.get(f"{BACKEND_URL}/api/persons/{person_id}", timeout=5)
            if r.status_code != 200:
                QMessageBox.warning(self, "Error", f"Could not fetch worker details: {person_id}")
                return
            
            p = r.json().get("data", {})
            current_name = p.get("name", "")
            current_role = p.get("role", "worker")

            # 2. Show dialog
            dlg = EditWorkerDialog(person_id, current_name, current_role, self)
            if dlg.exec():
                new_data = dlg.get_data()
                
                # 3. Save changes
                upd_r = requests.put(
                    f"{BACKEND_URL}/api/persons/{person_id}",
                    json=new_data,
                    timeout=5
                )
                
                if upd_r.status_code == 200:
                    QMessageBox.information(self, "Success", "Worker details updated successfully!")
                    self._load_workers()
                else:
                    err = upd_r.json().get("error", "Unknown error")
                    QMessageBox.warning(self, "Update Failed", f"Failed to update worker: {err}")
                    
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An error occurred: {str(e)}")

    def _remove_worker_by_id(self, person_id):
        """Remove worker by ID directly from icon"""
        if QMessageBox.question(
            self, "Confirm", f"Delete person {person_id}?"
        ) == QMessageBox.StandardButton.Yes:
            try:
                requests.delete(f"{BACKEND_URL}/api/persons/{person_id}", timeout=10)
                self._load_workers()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def _load_filter_roles(self):
        """Populate role filter with available roles"""
        try:
            self.role_filter.clear()
            self.role_filter.addItem("All Roles")
            
            r = requests.get(f"{BACKEND_URL}/api/system/roles", timeout=5)
            if r.status_code == 200:
                roles = r.json().get("roles", [])
                display_roles = sorted([role.replace("_", " ").title() for role in roles])
                self.role_filter.addItems(display_roles)
        except Exception as e:
            print(f"Failed to load roles for filter: {e}")

    def _delete_worker(self):
        # Kept for compatibility if still used anywhere, but icons are preferred
        row = self.table.currentRow()
        if row >= 0:
            person_id = self.table.item(row, 1).data(Qt.ItemDataRole.UserRole)
            self._remove_worker_by_id(person_id)
