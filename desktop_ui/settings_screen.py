
import requests
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QCheckBox, QGroupBox, QGridLayout,
    QMessageBox, QSpinBox, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QLineEdit, QScrollArea,
    QFormLayout, QTimeEdit
)
from PyQt6.QtCore import Qt, QSize, QTime
from PyQt6.QtGui import QPixmap, QIcon
from path_utils import get_resource_path
from desktop_ui.widgets.custom_controls import CustomComboBox

BACKEND_URL = "http://127.0.0.1:5000"

class SettingsScreen(QWidget):
    """Main Settings Screen"""
    def __init__(self, parent=None, is_admin=True):
        super().__init__(parent)
        self.is_admin = is_admin
        self.current_user_name = "ui" # Default
        self.headers = {"X-User": self.current_user_name, "X-User-Role": "admin" if is_admin else "user"}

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

        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(20, 20))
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
        layout.addWidget(self.tabs)

        self.ppe_tab = PPETab(is_admin)
        self.alert_tab = AlertsTab(is_admin)
        self.night_tab = NightModeTab(is_admin)
        self.audit_tab = AuditTab()

        self.tabs.addTab(self.ppe_tab, QIcon(get_resource_path("desktop_ui/assets/images/checklist.png")), "PPE Rules")
        self.tabs.addTab(self.alert_tab, QIcon(get_resource_path("desktop_ui/assets/images/notification.png")), "Alerts")
        self.tabs.addTab(self.night_tab, QIcon(get_resource_path("desktop_ui/assets/images/night-mode.png")), "Night Mode")
        self.tabs.addTab(self.audit_tab, QIcon(get_resource_path("desktop_ui/assets/images/changelog.png")), "Audit Logs")

        self.tabs.currentChanged.connect(self.on_tab_changed)

    def on_tab_changed(self, index):
        """Refresh tab data when selected"""
        widget = self.tabs.widget(index)
        if hasattr(widget, "update_headers"):
            widget.update_headers(self.headers)

        if widget == self.ppe_tab:
            self.ppe_tab.load_data()
        elif widget == self.alert_tab:
            self.alert_tab.load_alerts()
        elif widget == self.night_tab:
            self.night_tab.load_settings()
        elif widget == self.audit_tab:
            self.audit_tab.load_logs()

    def set_user(self, user_data):
        """Set current user data and update headers for all tabs"""
        if not user_data: return
        self.current_user_name = user_data.get("username", "ui")
        self.headers = {
            "X-User": self.current_user_name,
            "X-User-Role": user_data.get("role", "admin")
        }
        
        # Update sub-tabs
        for tab in [self.ppe_tab, self.alert_tab, self.night_tab, self.audit_tab]:
            if hasattr(tab, "update_headers"):
                tab.update_headers(self.headers)

# ==================================================
# ROLE MANAGEMENT TAB
# ==================================================

# ==================================================
# PPE RULES TAB
class PPETab(QWidget):
    def __init__(self, is_admin: bool):
        super().__init__()
        self.is_admin = is_admin
        self.headers = {"X-User": "ui", "X-User-Role": "admin" if is_admin else "user"}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)

        # Role Selection
        role_select_section = QGroupBox("Select Role to Configure")
        role_select_layout = QHBoxLayout(role_select_section)
        role_select_layout.addWidget(QLabel("Role:"))
        self.role_selector = CustomComboBox()
        self.role_selector.setMinimumWidth(200)
        self.role_selector.currentTextChanged.connect(self.load_role)
        role_select_layout.addWidget(self.role_selector)
        role_select_layout.addStretch()
        layout.addWidget(role_select_section)

        # PPE REQUIREMENTS
        ppe_section = QGroupBox("Required PPE for Selected Role")
        ppe_layout = QVBoxLayout(ppe_section)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        self.ppe_grid = QGridLayout(scroll_widget)
        scroll.setWidget(scroll_widget)
        ppe_layout.addWidget(scroll)
        layout.addWidget(ppe_section)

        # Center the save button
        save_hbox = QHBoxLayout()
        save_hbox.addStretch()
        self.save_btn = QPushButton("💾 Save PPE Rules")
        self.save_btn.setFixedWidth(220)
        self.save_btn.clicked.connect(self.save_rules)
        save_hbox.addWidget(self.save_btn)
        save_hbox.addStretch()
        layout.addLayout(save_hbox)

        if not is_admin:
            role_select_section.setEnabled(False)
            ppe_section.setEnabled(False)
            self.save_btn.setEnabled(False)

        self.checkboxes = {}
        self.rules = {}
        self.available = []
        self.load_data()

    def load_data(self):
        try:
            r = requests.get(f"{BACKEND_URL}/api/settings/ppe")
            if r.status_code != 200: return
            data = r.json()["data"]
            self.available = sorted(data["available_ppe_classes"])
            self.rules = data["role_rules"]
            self.role_selector.blockSignals(True)
            self.role_selector.clear()
            self.role_selector.addItems(sorted(self.rules.keys()))
            self.role_selector.blockSignals(False)
            for i in range(self.ppe_grid.count()):
                self.ppe_grid.itemAt(i).widget().deleteLater()
            self.checkboxes.clear()
            for i, ppe in enumerate(self.available):
                cb = QCheckBox(ppe.replace('_', ' ').title())
                self.checkboxes[ppe] = cb
                self.ppe_grid.addWidget(cb, i // 3, i % 3)
            if self.rules:
                self.load_role(self.role_selector.currentText())
        except: pass

    def load_role(self, role):
        if not role: return
        required = self.rules.get(role, [])
        for ppe, cb in self.checkboxes.items():
            cb.setChecked(ppe in required)

    def save_rules(self):
        role = self.role_selector.currentText()
        if not role: return
        selected = [p for p, cb in self.checkboxes.items() if cb.isChecked()]
        payload = {"role_rules": {role: selected}}
        r = requests.put(f"{BACKEND_URL}/api/settings/ppe", json=payload, headers=self.headers)
        if r.status_code == 200:
            QMessageBox.information(self, "Saved", "PPE rules updated successfully!")
            self.load_data()

# ==================================================
# ALERTS TAB
# ==================================================
class AlertsTab(QWidget):
    def __init__(self, is_admin: bool):
        super().__init__()
        self.is_admin = is_admin
        self.headers = {"X-User": "ui", "X-User-Role": "admin" if is_admin else "user"}
        
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll_layout = QVBoxLayout(content)
        
        # Delivery Mode
        mode_group = QGroupBox("Alert Delivery")
        mode_layout = QFormLayout(mode_group)
        self.enable_alerts = QCheckBox("Enable System Notifications")
        self.enable_buzzer = QCheckBox("Enable  Buzzer ")
        self.delivery_mode = CustomComboBox()
        self.delivery_mode.addItems(["WhatsApp + SMS Fallback", "SMS Only", "WhatsApp Only"])
        mode_layout.addRow(self.enable_alerts)
        mode_layout.addRow(self.enable_buzzer)
        mode_layout.addRow("Delivery Mode:", self.delivery_mode)
        scroll_layout.addWidget(mode_group)

        # WhatsApp Settings
        wa_group = QGroupBox("WhatsApp Settings (WS Panel)")
        wa_layout = QFormLayout(wa_group)
        self.wa_token = QLineEdit(); self.wa_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.wa_instance = QLineEdit()
        self.wa_recipient = QLineEdit()
        wa_layout.addRow("Access Token:", self.wa_token)
        wa_layout.addRow("Instance ID:", self.wa_instance)
        wa_layout.addRow("Recipient:", self.wa_recipient)
        scroll_layout.addWidget(wa_group)

        # SMS Settings
        sms_group = QGroupBox("SMS Settings (Twilio)")
        sms_layout = QFormLayout(sms_group)
        self.sms_sid = QLineEdit()
        self.sms_token = QLineEdit(); self.sms_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.sms_from = QLineEdit()
        self.sms_recipient = QLineEdit()
        sms_layout.addRow("Account SID:", self.sms_sid)
        sms_layout.addRow("Auth Token:", self.sms_token)
        sms_layout.addRow("Twilio No:", self.sms_from)
        sms_layout.addRow("Recipient:", self.sms_recipient)
        scroll_layout.addWidget(sms_group)

        # Cooldown
        self.cooldown = QSpinBox()
        self.cooldown.setRange(0, 3600)
        scroll_layout.addWidget(QLabel("Cooldown (seconds):"))
        scroll_layout.addWidget(self.cooldown)

        # Center the save button
        save_hbox = QHBoxLayout()
        save_hbox.addStretch()
        self.save_btn = QPushButton("💾 Save Alert Settings")
        self.save_btn.setFixedWidth(220)
        self.save_btn.clicked.connect(self.save_alerts)
        save_hbox.addWidget(self.save_btn)
        save_hbox.addStretch()
        scroll_layout.addLayout(save_hbox)

        scroll.setWidget(content)
        layout.addWidget(scroll)

        if not is_admin: self.setEnabled(False)
        self.load_alerts()

    def load_alerts(self):
        try:
            r = requests.get(f"{BACKEND_URL}/api/settings/alerts")
            if r.status_code != 200: return
            cfg = r.json()["data"]
            self.enable_alerts.setChecked(cfg.get("enable_alerts", False))
            self.enable_buzzer.setChecked(cfg.get("enable_buzzer", True))
            self.cooldown.setValue(cfg.get("cooldown_seconds", 30))
            wa = cfg.get("whatsapp_cloud", {})
            self.wa_token.setText(wa.get("access_token", ""))
            self.wa_instance.setText(wa.get("instance_id", ""))
            self.wa_recipient.setText(wa.get("recipient_number", ""))
            sms = cfg.get("sms_twilio", {})
            self.sms_sid.setText(sms.get("account_sid", ""))
            self.sms_token.setText(sms.get("auth_token", ""))
            self.sms_from.setText(sms.get("twilio_number", ""))
            self.sms_recipient.setText(sms.get("recipient_number", ""))
        except: pass

    def save_alerts(self):
        modes = ["whatsapp_with_sms_fallback", "sms_only", "whatsapp_only"]
        payload = {
            "enable_alerts": self.enable_alerts.isChecked(),
            "enable_buzzer": self.enable_buzzer.isChecked(),
            "delivery_mode": modes[self.delivery_mode.currentIndex()],
            "cooldown_seconds": self.cooldown.value(),
            "whatsapp_cloud": {
                "access_token": self.wa_token.text().strip(),
                "instance_id": self.wa_instance.text().strip(),
                "recipient_number": self.wa_recipient.text().strip()
            },
            "sms_twilio": {
                "account_sid": self.sms_sid.text().strip(),
                "auth_token": self.sms_token.text().strip(),
                "twilio_number": self.sms_from.text().strip(),
                "recipient_number": self.sms_recipient.text().strip()
            }
        }
        r = requests.put(f"{BACKEND_URL}/api/settings/alerts", json=payload, headers=self.headers)
        if r.status_code == 200: QMessageBox.information(self, "Saved", "Alert settings updated")

# ==================================================
# NIGHT MODE TAB
# ==================================================
class NightModeTab(QWidget):
    def __init__(self, is_admin: bool):
        super().__init__()
        self.is_admin = is_admin
        self.headers = {"X-User": "ui", "X-User-Role": "admin" if is_admin else "user"}
        self._loading = False
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        
        content = QWidget()
        scroll_layout = QVBoxLayout(content)
        scroll_layout.setContentsMargins(20, 20, 20, 20)
        scroll_layout.setSpacing(20)

        # Master Switch
        status_group = QGroupBox("System Status")
        status_layout = QVBoxLayout(status_group)
        self.enabled_cb = QCheckBox("Enable Night Mode Surveillance System")
        self.enabled_cb.setStyleSheet("font-weight: bold; color: #1e40af; font-size: 15px;")
        status_layout.addWidget(self.enabled_cb)
        scroll_layout.addWidget(status_group)

        # Operating Mode (Schedule)
        schedule_group = QGroupBox("Automatic Night Mode")
        schedule_vbox = QVBoxLayout(schedule_group)
        schedule_vbox.setSpacing(15)
        
        time_layout = QHBoxLayout()
        # Start Time
        start_container = QHBoxLayout()
        self.start_edit = QTimeEdit()
        self.start_edit.setDisplayFormat("HH:mm")
        self.start_edit.setFixedWidth(80)
        start_container.addWidget(QLabel("Start Surveillance:"))
        start_container.addWidget(self.start_edit)
        
        # End Time
        end_container = QHBoxLayout()
        self.end_edit = QTimeEdit()
        self.end_edit.setDisplayFormat("HH:mm")
        self.end_edit.setFixedWidth(80)
        end_container.addWidget(QLabel("End Surveillance:"))
        end_container.addWidget(self.end_edit)
        
        time_layout.addLayout(start_container)
        time_layout.addSpacing(40)
        time_layout.addLayout(end_container)
        time_layout.addStretch()
        
        schedule_vbox.addLayout(time_layout)
        scroll_layout.addWidget(schedule_group)

        # Manual & Alert Controls
        settings_group = QGroupBox("Surveillance & Notification Settings")
        settings_layout = QVBoxLayout(settings_group)
        settings_layout.setSpacing(10)
        
        self.manual_cb = QCheckBox("Manual Night Mode")
        self.manual_cb.setCursor(Qt.CursorShape.PointingHandCursor)
        self.manual_cb.toggled.connect(self._on_manual_toggled)
        
        self.whatsapp_cb = QCheckBox("WhatsApp Security Alerts")
        self.whatsapp_cb.setCursor(Qt.CursorShape.PointingHandCursor)
        
        settings_layout.addWidget(self.manual_cb)
        settings_layout.addWidget(self.whatsapp_cb)
        settings_layout.addWidget(QLabel("Note: Manual activation takes precedence over the timer schedule."))
        scroll_layout.addWidget(settings_group)

        scroll_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll)

        # Global Save
        save_btn_hbox = QHBoxLayout()
        save_btn_hbox.addStretch()
        self.save_btn = QPushButton("💾 Save")
        self.save_btn.setFixedWidth(220)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self.save_settings)
        save_btn_hbox.addWidget(self.save_btn)
        save_btn_hbox.addStretch()
        layout.addLayout(save_btn_hbox)

        if not is_admin: self.setEnabled(False)
        self.load_settings()

    def _on_manual_toggled(self, checked):
        """Handle manual override state changes"""
        # Toggle immediate sync if not in loading phase
        if not self._loading:
            try:
                requests.post(
                    f"{BACKEND_URL}/api/settings/night_mode/toggle", 
                    json={"manual_on": checked}, 
                    headers=self.headers,
                    timeout=3
                )
            except Exception as e:
                print(f"Manual toggle sync error: {e}")

    def load_settings(self):
        self._loading = True
        try:
            r = requests.get(f"{BACKEND_URL}/api/settings/night_mode", timeout=5)
            if r.status_code == 200:
                data = r.json().get("data", {})
                # Combine enabled and automatic into one checkbox
                is_active = data.get("enabled", False) and data.get("automatic", True)
                self.enabled_cb.setChecked(is_active)
                self.whatsapp_cb.setChecked(data.get("whatsapp_alerts", True))
                
                # Time handling
                st = data.get("start_time", "20:00")
                et = data.get("end_time", "06:00")
                try:
                    sh, sm = map(int, st.split(":"))
                    eh, em = map(int, et.split(":"))
                    self.start_edit.setTime(QTime(sh, sm))
                    self.end_edit.setTime(QTime(eh, em))
                except ValueError: pass
                
                # Manual state
                manual_on = data.get("manual_on", False)
                self.manual_cb.setChecked(manual_on)
        except Exception as e:
            print(f"Error loading night mode settings: {e}")
        finally:
            self._loading = False

    def save_settings(self):
        # Combined checkbox sets both enabled and automatic
        is_active = self.enabled_cb.isChecked()
        payload = {
            "enabled": is_active,
            "automatic": is_active,
            "manual_on": self.manual_cb.isChecked(),
            "start_time": self.start_edit.time().toString("HH:mm"),
            "end_time": self.end_edit.time().toString("HH:mm"),
            "whatsapp_alerts": self.whatsapp_cb.isChecked()
        }
        try:
            r = requests.put(
                f"{BACKEND_URL}/api/settings/night_mode", 
                json=payload, 
                headers=self.headers,
                timeout=5
            )
            if r.status_code == 200:
                QMessageBox.information(self, "Settings Saved", "Night mode configuration has been updated.")
            else:
                QMessageBox.warning(self, "Error", f"Failed to save: {r.text}")
        except Exception as e:
            QMessageBox.critical(self, "Connection Error", f"Could not reach backend: {e}")

# ==================================================
# AUDIT LOG TAB
# ==================================================
class AuditTab(QWidget):
    def __init__(self):
        super().__init__()
        self.headers = {"X-User": "ui", "X-User-Role": "admin"}
        
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Start Time", "End Time", "User (Company)", "Actions / Activities"])
        
        # Configure Resize Modes
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #e5e7eb;
                outline: none;
                gridline-color: #f3f4f6;
            }
            QTableWidget::item { padding: 8px; }
            QTableWidget::item:selected {
                background-color: #f3f4f6;
                color: #111827;
            }
        """)
        layout.addWidget(self.table)
        self.load_logs()

    def load_logs(self):
        try:
            r = requests.get(f"{BACKEND_URL}/api/settings/audit/sessions", headers=self.headers, timeout=5)
            if r.status_code == 200:
                sessions = r.json().get("data", [])
                self.table.setRowCount(0)
                for sess in sessions:
                    row = self.table.rowCount()
                    self.table.insertRow(row)
                    
                    # Columns: Start, End, User, Actions
                    self.table.setItem(row, 0, QTableWidgetItem(str(sess.get("start", "N/A"))))
                    self.table.setItem(row, 1, QTableWidgetItem(str(sess.get("end", "Active"))))
                    self.table.setItem(row, 2, QTableWidgetItem(str(sess.get("user", "System"))))
                    
                    activities = sess.get("activities", [])
                    if not activities:
                        act_text = "No updates made"
                    else:
                        act_text = "• " + "\n• ".join(activities)
                    
                    act_item = QTableWidgetItem(act_text)
                    self.table.setItem(row, 3, act_item)
                
                self.table.resizeRowsToContents()
        except Exception as e:
            print(f"Error loading audit sessions: {e}")

def _add_update_headers(cls):
    def update_headers(self, headers):
        self.headers = headers
    cls.update_headers = update_headers
    return cls

# Apply to all sub-tabs
_add_update_headers(PPETab)
_add_update_headers(AlertsTab)
_add_update_headers(NightModeTab)
_add_update_headers(AuditTab)