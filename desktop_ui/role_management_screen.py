
import requests
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QGroupBox, QTableWidget, QTableWidgetItem, 
    QHeaderView, QLineEdit, QMessageBox, QFrame, QDialog, QDialogButtonBox
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QPixmap, QColor, QFont, QIcon
from desktop_ui.widgets.custom_controls import CustomIconLabel, CustomComboBox
from path_utils import get_resource_path

BACKEND_URL = "http://127.0.0.1:5000"
HEADERS_ADMIN = {"X-User": "ui", "X-User-Role": "admin"}

class RoleManagementScreen(QWidget):
    """Standalone Role Management Screen"""
    def __init__(self, parent=None, is_admin=True):
        super().__init__(parent)
        self.is_admin = is_admin
        self.rules = {}
        self.colors = {}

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
            logo_label.setPixmap(logo_pix.scaledToHeight(100, Qt.TransformationMode.SmoothTransformation))
        header.addWidget(logo_label)
        header.addStretch()
        layout.addLayout(header)

        # Title
        title = QLabel("Role Management")
        title.setStyleSheet("font-size: 28px; font-weight: 700; color: #111827;")
        title.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(title)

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

        # ROLE CREATION
        role_section = QGroupBox("Create New Role")
        role_section.setStyleSheet("font-weight: 600; color: #374151;")
        role_layout = QHBoxLayout(role_section)
        role_layout.setContentsMargins(15, 20, 15, 15)

        role_layout.addWidget(QLabel("Role Name:"))
        self.new_role_input = QLineEdit()
        self.new_role_input.setPlaceholderText("e.g. Supervisor")
        self.new_role_input.setMinimumWidth(150)
        self.new_role_input.setStyleSheet("padding: 8px; border: 1px solid #d1d5db; border-radius: 6px;")
        self.new_role_input.returnPressed.connect(self.add_role) # ✅ Enable Enter to add
        role_layout.addWidget(self.new_role_input)
        
        role_layout.addWidget(QLabel("Color:"))
        self.color_selector = CustomComboBox()
        self.color_selector.addItems([
            "Yellow", "White", "Blue", "Red", "Green", "Orange", "Grey", "Brown", "Purple", "Pink"
        ])
        role_layout.addWidget(self.color_selector)
        
        self.add_role_btn = QPushButton(" Add Role")
        self.add_role_btn.setIcon(QIcon(get_resource_path("desktop_ui/assets/images/plus.png")))
        self.add_role_btn.setIconSize(QSize(18, 18))
        self.add_role_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_role_btn.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 20px;
                font-size: 13px;
                font-weight: 600;
                min-width: 120px;
            }
            QPushButton:hover { background-color: #2563eb; }
        """)
        self.add_role_btn.clicked.connect(self.add_role)
        role_layout.addWidget(self.add_role_btn)

        content_layout.addWidget(role_section)

        # Role List Display
        list_section = QGroupBox("Existing Roles")
        list_section.setStyleSheet("font-weight: 600; color: #374151;")
        list_layout = QVBoxLayout(list_section)
        list_layout.setContentsMargins(15, 20, 15, 15)
        
        self.role_table = QTableWidget(0, 6)
        self.role_table.setHorizontalHeaderLabels([
            "#", "Role Name", "Assigned Color", "PPE Requirements", "Edit", "Remove"
        ])
        
        # Table configuration
        header = self.role_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents) # Number
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents) # Name
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents) # Color
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)          # Requirements
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)            # Edit
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)            # Remove
        
        self.role_table.setColumnWidth(4, 50)
        self.role_table.setColumnWidth(5, 70)
        
        # Style header items
        self.role_table.horizontalHeaderItem(5).setForeground(QColor("#ef4444"))
        
        self.role_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.role_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.role_table.verticalHeader().setVisible(False)
        self.role_table.verticalHeader().setDefaultSectionSize(45)
        self.role_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.role_table.setStyleSheet("""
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
                padding: 10px;
                border: none;
                border-bottom: 2px solid #e5e7eb;
                font-weight: 600;
                color: #4b5563;
                text-align: left;
            }
        """)
        list_layout.addWidget(self.role_table)
        
        
        content_layout.addWidget(list_section)
        layout.addWidget(content_frame)

        if not is_admin:
            role_section.setEnabled(False)

        self.load_data()

    def load_data(self):
        try:
            r = requests.get(f"{BACKEND_URL}/api/settings/ppe", timeout=5)
            if r.status_code != 200: return
            data = r.json()["data"]
            self.rules = data.get("role_rules", {})
            self.colors = data.get("role_colors", {})
            
            # Update table
            self.role_table.setRowCount(0)
            for i, role in enumerate(sorted(self.rules.keys())):
                row = self.role_table.rowCount()
                self.role_table.insertRow(row)
                
                # # Number
                num_item = QTableWidgetItem(str(i + 1))
                num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.role_table.setItem(row, 0, num_item)
                
                # Role Name
                name_item = QTableWidgetItem(role.replace('_', ' ').title())
                name_item.setData(Qt.ItemDataRole.UserRole, role)  # Store role key
                self.role_table.setItem(row, 1, name_item)
                
                # Color
                color = self.colors.get(role.lower(), "N/A")
                color_item = QTableWidgetItem(color)
                color_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.role_table.setItem(row, 2, color_item)
                
                # Requirements
                ppe_list = self.rules.get(role, [])
                ppe_display = ", ".join([p.replace('_', ' ').title() for p in ppe_list]) if ppe_list else "None"
                self.role_table.setItem(row, 3, QTableWidgetItem(ppe_display))

                if self.is_admin:
                    # ✅ Column 4 – Edit Icon (Color)
                    edit_container = QWidget()
                    edit_layout = QHBoxLayout(edit_container)
                    edit_layout.setContentsMargins(0, 0, 0, 0)
                    edit_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    
                    btn_edit = CustomIconLabel("edit_square", tooltip="Edit Role", color="#4b5563", hover_color="#3b82f6")
                    btn_edit.clicked.connect(lambda r=role: self.edit_role(r))
                    edit_layout.addWidget(btn_edit)
                    self.role_table.setCellWidget(row, 4, edit_container)
                    
                    # ✅ Column 5 – Remove Icon
                    remove_container = QWidget()
                    remove_layout = QHBoxLayout(remove_container)
                    remove_layout.setContentsMargins(0, 0, 0, 0)
                    remove_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    
                    btn_remove = CustomIconLabel("delete", tooltip="Remove Role", color="#ef4444", hover_color="#dc2626")
                    btn_remove.clicked.connect(lambda r=role: self.delete_role(r))
                    remove_layout.addWidget(btn_remove)
                    self.role_table.setCellWidget(row, 5, remove_container)
                
        except Exception as e:
            print(f"Error loading roles: {e}")

    def add_role(self):
        role_raw = self.new_role_input.text().strip()
        if not role_raw: return
        role = role_raw.lower().replace(" ", "_")
        
        if role in self.rules:
            QMessageBox.warning(self, "Role Exists", f"Role '{role}' already exists!")
            return
            
        color = self.color_selector.currentText()
        
        payload = {
            "role_rules": {role: []},
            "role_colors": {role: color}
        }
        
        try:
            r = requests.put(f"{BACKEND_URL}/api/settings/ppe", json=payload, headers=HEADERS_ADMIN)
            if r.status_code == 200:
                QMessageBox.information(self, "Success", f"Role '{role}' created with color {color}!")
                self.new_role_input.clear()
                self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
    
    def edit_role(self, role_key=None):
        """Edit the name and color assigned to a role"""
        if not role_key:
            # Fallback for manual selection if called without arg
            row = self.role_table.currentRow()
            if row < 0: return
            role_key = self.role_table.item(row, 1).data(Qt.ItemDataRole.UserRole)
        
        if not role_key: return
        
        # Get current details
        current_color = self.colors.get(role_key.lower(), "Yellow")
        role_display_name = role_key.replace('_', ' ').title()
        
        # Create Enhanced Dialog
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Edit Role: {role_display_name}")
        dialog.setMinimumWidth(400)
        
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(15)
        
        # 1. Role Name
        layout.addWidget(QLabel("<b>Role Name:</b>"))
        name_input = QLineEdit(role_display_name)
        name_input.setStyleSheet("padding: 8px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 13px;")
        name_input.returnPressed.connect(dialog.accept) # ✅ Enable Enter to save
        layout.addWidget(name_input)
        
        # 2. Assigned Color
        layout.addWidget(QLabel("<b>Role Color:</b>"))
        color_combo = CustomComboBox()
        color_combo.addItems([
            "Yellow", "White", "Blue", "Red", "Green", "Orange", "Grey", "Brown", "Purple", "Pink"
        ])
        index = color_combo.findText(current_color)
        if index >= 0: color_combo.setCurrentIndex(index)
        layout.addWidget(color_combo)
        
        # 3. Warning/Info Label
        info_lbl = QLabel("Note: Renaming the role will migrate all rules to the new name.")
        info_lbl.setWordWrap(True)
        info_lbl.setStyleSheet("color: #6b7280; font-size: 11px; font-style: italic;")
        layout.addWidget(info_lbl)

        # Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_name_display = name_input.text().strip()
            new_name_key = new_name_display.lower().replace(" ", "_")
            new_color = color_combo.currentText()
            
            if not new_name_key:
                QMessageBox.warning(self, "Invalid Name", "Role name cannot be empty.")
                return

            try:
                # If name changed, verify availability
                if new_name_key != role_key.lower() and new_name_key in self.rules:
                    QMessageBox.warning(self, "Role Exists", f"Role '{new_name_key}' already exists!")
                    return

                # Preserve existing PPE requirements
                existing_rules = self.rules.get(role_key.lower(), [])
                
                # Prepare Rename Payload
                rename_data = {
                    "old_name": role_key.lower(),
                    "new_name": new_name_key,
                    "new_color": new_color
                }
                
                # Perform atomic rename via new API endpoint
                r = requests.post(f"{BACKEND_URL}/api/settings/ppe/rename", json=rename_data, headers=HEADERS_ADMIN)
                
                if r.status_code == 200:
                    resp = r.json()
                    migrated = resp.get("migrated_workers", 0)
                    msg = f"Role '{role_display_name}' updated successfully!"
                    if migrated > 0:
                        msg += f"\n\n{migrated} workers were migrated to the new role name."
                        
                    QMessageBox.information(self, "Success", msg)
                    self.load_data()
                else:
                    error_msg = r.json().get("error", "Unknown error")
                    QMessageBox.warning(self, "Error", f"Failed to update role: {error_msg}")
                    
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to update role: {str(e)}")

    def delete_role(self, role_key=None):
        if not role_key:
            row = self.role_table.currentRow()
            if row < 0: return
            role_key = self.role_table.item(row, 1).data(Qt.ItemDataRole.UserRole)
        
        if not role_key: return

        try:
            if QMessageBox.question(self, "Confirm Deletion", f"Are you sure you want to delete role '{role_key}'?\n\nThis action cannot be undone.") == QMessageBox.StandardButton.Yes:
                r = requests.delete(f"{BACKEND_URL}/api/settings/ppe/{role_key}", headers=HEADERS_ADMIN)
                if r.status_code == 200: 
                    QMessageBox.information(self, "Success", f"Role '{role_key}' deleted successfully!")
                    self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
