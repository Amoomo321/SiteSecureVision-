
import sys
import os
from pathlib import Path
from datetime import datetime
import requests
from path_utils import get_resource_path

BACKEND_URL = "http://127.0.0.1:5000"

# Add parent directory to path so imports work from any directory
sys.path.insert(0, str(Path(__file__).parent.parent))

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontDatabase, QIcon
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QHBoxLayout, QStackedWidget
)

# Import the modern sidebar (place this file as: desktop_ui/widgets/modern_sidebar.py)
from desktop_ui.widgets.sidebar import ModernSidebar

# Import your screens
# from desktop_ui.camera_grid_screen import CameraGridScreen
from desktop_ui.all_cameras import CameraMonitorScreen
from desktop_ui.workers_screen import WorkersScreen
from desktop_ui.attendance_screen import AttendanceScreen
from desktop_ui.violations_report_screen import ViolationsReportScreen
from desktop_ui.settings_screen import SettingsScreen
from desktop_ui.zones_screen import ZonesScreen
from desktop_ui.cameras_screen import CamerasScreen
from desktop_ui.ocr_screen import OCRScreen
from desktop_ui.dashboard_screen import DashboardScreen


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("SiteSecureVision")
        self.setWindowIcon(QIcon(get_resource_path("desktop_ui/assets/images/Logo.png")))
        self.resize(1400, 900)
        self.showMaximized()

        # Root widget
        root = QWidget(self)
        self.setCentralWidget(root)

        # Main horizontal layout
        self.main_layout = QHBoxLayout(root)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # ==========================================
        # SIDEBAR (Modern)
        # ==========================================
        self.sidebar = ModernSidebar()
        self.main_layout.addWidget(self.sidebar)

        # ==========================================
        # MAIN CONTENT AREA
        # ==========================================
        content_container = QWidget()
        content_container.setObjectName("MainContent")
        
        content_layout = QHBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)

        # Stacked widget for pages
        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack)

        self.main_layout.addWidget(content_container, 1)

        # ==========================================
        # CREATE PAGES
        # ==========================================
        self.pages = {
            "dashboard": DashboardScreen(),
            "monitor": CameraMonitorScreen(),
            "zones": ZonesScreen(),
            "cameras": CamerasScreen(),
            "workers": WorkersScreen(),
            "violations": ViolationsReportScreen(),
            "ocr": OCRScreen(),
            "settings": SettingsScreen(),
        }

        # Add pages to stack
        for page in self.pages.values():
            self.stack.addWidget(page)

        # Show sidebar and dashboard page by default (Landing Page)
        self.sidebar.show()
        self._switch_page("dashboard")

        # ==========================================
        # CONNECT SIDEBAR SIGNALS
        self.sidebar.dashboard_clicked.connect(lambda: self._switch_page("dashboard"))
        self.sidebar.monitor_clicked.connect(lambda: self._switch_page("monitor"))
        self.sidebar.zones_clicked.connect(lambda: self._switch_page("zones"))
        self.sidebar.cameras_clicked.connect(lambda: self._switch_page("cameras"))
        self.sidebar.workers_clicked.connect(lambda: self._switch_page("workers"))
        self.sidebar.violations_clicked.connect(lambda: self._switch_page("violations"))
        self.sidebar.ocr_clicked.connect(lambda: self._switch_page("ocr"))
        self.sidebar.settings_clicked.connect(lambda: self._switch_page("settings"))
        self.sidebar.collapse_toggled.connect(self._on_sidebar_toggled)

        # Notify Session Start
        self._notify_session_start()

    def _notify_session_start(self):
        try:
            requests.post(f"{BACKEND_URL}/api/audit/session/start", timeout=2)
        except: pass

    def closeEvent(self, event):
        """Handle application close - notify session end"""
        try:
            requests.post(f"{BACKEND_URL}/api/audit/session/end", timeout=2)
        except: pass
        super().closeEvent(event)

    def _on_sidebar_toggled(self, collapsed):
        """
        Maintain constant page width when sidebar toggles.
        Expanded: 220px, Collapsed: 85px (Diff: 135px)
        """
        if collapsed:
            # If sidebar is narrow, add empty space on the right to keep content width SAME
            self.main_layout.setContentsMargins(0, 0, 135, 0)
        else:
            # Sidebar is wide, content uses the rest of the window
            self.main_layout.setContentsMargins(0, 0, 0, 0)

    def _switch_page(self, page_key):
        if page_key in self.pages:
            self.stack.setCurrentWidget(self.pages[page_key])

            # Sync sidebar active state
            sidebar_map = {
                "dashboard": self.sidebar.btn_dashboard,
                "monitor": self.sidebar.btn_monitor,
                "zones": self.sidebar.btn_zones,
                "cameras": self.sidebar.btn_cameras,
                "workers": self.sidebar.btn_workers,
                "violations": self.sidebar.btn_violations,
                "ocr": self.sidebar.btn_ocr,
                "settings": self.sidebar.btn_settings,
            }

            btn = sidebar_map.get(page_key)
            if btn:
                self.sidebar._set_active(btn)

            print(f"[MainWindow] Switched to: {page_key}")


def main():
    app = QApplication(sys.argv)
    
    # ✅ HIGH-DPI SUPPORT (Qt6 handles this mostly, but rounding policy helps)
    app.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app.setWindowIcon(QIcon(get_resource_path("desktop_ui/assets/images/Logo.png")))

    # Load fonts
    QFontDatabase.addApplicationFont(get_resource_path("desktop_ui/assets/fonts/Inter-Regular.ttf"))
    QFontDatabase.addApplicationFont(get_resource_path("desktop_ui/assets/fonts/Inter-SemiBold.ttf"))
    QFontDatabase.addApplicationFont(get_resource_path("desktop_ui/assets/fonts/Inter-Bold.ttf"))

    # Load modern theme
    try:
        theme_path = get_resource_path("desktop_ui/assets/theme.qss")
        with open(theme_path, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())
            print("[Theme] Modern theme loaded successfully")
    except FileNotFoundError:
        
        print("[Theme] Warning theme.qss not found, using default styling")

    # Create and show main window
    window = MainWindow()
    window.showMaximized()

    print("""
    ==========================================
    🚀 SiteSecureVision Started
    ==========================================
    Modern UI with responsive sidebar
    ==========================================
    """)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()