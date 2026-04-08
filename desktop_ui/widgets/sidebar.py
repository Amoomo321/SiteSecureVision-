from PyQt6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QHBoxLayout
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QPoint, QRect
from PyQt6.QtGui import QFont, QPixmap, QIcon, QPainter, QPen, QBrush, QColor, QPainterPath
import os
from path_utils import get_resource_path
from buzzer_utils import buzzer


class ModernSidebar(QWidget):
    """Modern sidebar with navigation buttons and collapse feature"""
    
    # Signals for navigation
    dashboard_clicked = pyqtSignal()
    monitor_clicked = pyqtSignal()
    zones_clicked = pyqtSignal()
    cameras_clicked = pyqtSignal()
    workers_clicked = pyqtSignal()
    violations_clicked = pyqtSignal()
    settings_clicked = pyqtSignal()
    ocr_clicked = pyqtSignal()
    collapse_toggled = pyqtSignal(bool) # Emits True if collapsed
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.is_collapsed = False
        self.expanded_width = 220
        self.collapsed_width = 85
        
        # Set initial width
        self.setFixedWidth(self.expanded_width)
        self.setObjectName("ModernSidebar")
        
        self.setStyleSheet("""
            #ModernSidebar {
                background-color: #f8f9fa;
                border-right: 1px solid #e5e7eb;
            }
        """)
        
        # Main layout
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(10, 20, 10, 20)
        self.layout.setSpacing(10)
        
        # Collapse Toggle Button
        self.btn_toggle = QPushButton("")
        self.btn_toggle.setIcon(QIcon(get_resource_path("desktop_ui/assets/images/menu.png")))
        self.btn_toggle.setIconSize(QSize(24, 24))
        self.btn_toggle.setFixedSize(50, 70)
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #374151;
                font-size: 20px;
                border: none;
                border-radius: 8px;
                text-align: left;
                padding-left: 15px;
            }
            QPushButton:hover { background-color: #e5e7eb; }
        """)
        self.btn_toggle.clicked.connect(self.toggle_collapse)
        self.layout.addWidget(self.btn_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        
        # Navigation buttons
        # Note: icons are simulated with text/emojis or custom QPainter icons
        self.btn_dashboard = self._create_nav_button("", "Dashboard", icon_name="dashboard_img")
        self.btn_monitor = self._create_nav_button("", "Live Monitor", icon_name="monitor_img")
        self.btn_zones = self._create_nav_button("", "Zones", icon_name="zone_img")
        self.btn_cameras = self._create_nav_button("", "Cameras", icon_name="camera_img")
        self.btn_workers = self._create_nav_button("", "Workers", icon_name="worker_img")
        self.btn_violations = self._create_nav_button("", "Violations", icon_name="violations_img")
        self.btn_ocr = self._create_nav_button("", "OCR Monitor", icon_name="ocr_img")
        self.btn_settings = self._create_nav_button("", "Settings", icon_name="settings_img")
        
        self.nav_buttons = [
            self.btn_dashboard,
            self.btn_monitor, 
            self.btn_zones,
            self.btn_cameras,
            self.btn_workers, 
            self.btn_violations, 
            self.btn_ocr,
            self.btn_settings
        ]
        
        for btn in self.nav_buttons:
            self.layout.addWidget(btn)
        
        self.layout.addStretch()

        # Buzzer Toggle Button at bottom
        self.btn_buzzer = self._create_nav_button("", "Audible Buzzer", icon_name="buzzer_img")
        self.btn_buzzer.clicked.connect(self._toggle_buzzer)
        self.layout.addWidget(self.btn_buzzer)
        self._update_buzzer_ui()

        # Connect signals
        self.btn_dashboard.clicked.connect(lambda: self._handle_click(self.btn_dashboard, self.dashboard_clicked))
        self.btn_monitor.clicked.connect(lambda: self._handle_click(self.btn_monitor, self.monitor_clicked))
        self.btn_zones.clicked.connect(lambda: self._handle_click(self.btn_zones, self.zones_clicked))
        self.btn_cameras.clicked.connect(lambda: self._handle_click(self.btn_cameras, self.cameras_clicked))
        self.btn_workers.clicked.connect(lambda: self._handle_click(self.btn_workers, self.workers_clicked))
        self.btn_violations.clicked.connect(lambda: self._handle_click(self.btn_violations, self.violations_clicked))
        self.btn_ocr.clicked.connect(lambda: self._handle_click(self.btn_ocr, self.ocr_clicked))
        self.btn_settings.clicked.connect(lambda: self._handle_click(self.btn_settings, self.settings_clicked))
        
        self._set_active(self.btn_monitor)
    
    def toggle_collapse(self):
        self.is_collapsed = not self.is_collapsed
        self.setFixedWidth(self.collapsed_width if self.is_collapsed else self.expanded_width)
            
        for btn in self.nav_buttons:
            btn.set_collapsed(self.is_collapsed)
            
        self.collapse_toggled.emit(self.is_collapsed)
 
    def _create_nav_button(self, icon_text, text, icon_name=None):
        return NavButton(icon_text, text, icon_name)
    
    def _handle_click(self, clicked_btn, signal):
        self._set_active(clicked_btn)
        signal.emit()

    def _toggle_buzzer(self):
        new_state = not buzzer.is_enabled()
        buzzer.set_enabled(new_state)
        # Try to sync with backend as well
        try:
            import requests
            requests.put("http://127.0.0.1:5000/api/settings/alerts", json={"enable_buzzer": new_state}, timeout=1)
        except: pass
        self._update_buzzer_ui()

    def _update_buzzer_ui(self):
        enabled = buzzer.is_enabled()
        status_text = "Enabled" if enabled else "Disabled (Muted)"
        self.btn_buzzer.full_text = f"Buzzer: {status_text}"
        self.btn_buzzer.set_collapsed(self.is_collapsed) # Refresh text
        self.btn_buzzer.update_style()
    
    def _set_active(self, active_btn):
        for btn in self.nav_buttons:
            btn.set_active(btn == active_btn)

class NavButton(QPushButton):
    def __init__(self, icon_text, full_text, icon_name=None):
        super().__init__()
        self.icon_text = icon_text
        self.full_text = full_text
        self.icon_name = icon_name # If provided, we draw using CustomIconLabel logic
        self.is_active = False
        self.is_collapsed = False
        
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(48)
        self.set_collapsed(False)
        self.update_style()

    def set_collapsed(self, collapsed):
        self.is_collapsed = collapsed
        
        # If we have a custom icon_name, we handle text differently
        if self.icon_name:
            self.setText("" if collapsed else f"        {self.full_text}")
        else:
            self.setText(self.icon_text if collapsed else f"{self.icon_text}  {self.full_text}")
            
        if collapsed:
            self.setToolTip(self.full_text)
        else:
            self.setToolTip("")

    def set_active(self, active):
        self.is_active = active
        self.update_style()

    def update_style(self):
        if self.is_active:
            style = """
                QPushButton {
                    background-color: #dbeafe;
                    color: #1e40af;
                    border: none;
                    border-radius: 8px;
                    text-align: left;
                    padding-left: 15px;
                    font-size: 16px;
                    font-weight: 600;
                }
            """
        else:
            style = """
                QPushButton {
                    background-color: transparent;
                    color: #4b5563;
                    border: none;
                    border-radius: 8px;
                    text-align: left;
                    padding-left: 15px;
                    font-size: 16px;
                    font-weight: 600;
                }
                QPushButton:hover { background-color: #f3f4f6; }
                QPushButton:pressed { 
                    background-color: #e5e7eb;
                    padding-top: 2px;
                }
            """
        
        # Stay left-aligned even if collapsed
        self.setStyleSheet(style)

    def paintEvent(self, event):
        # Call base class to draw background and text
        super().paintEvent(event)
        
        if self.icon_name == "buzzer_img":
            p = QPainter(self)
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            p.setPen(QPen(QColor("#4b5563")))
            f = QFont("Segoe UI Emoji", 15)
            f.setBold(True)
            p.setFont(f)
            from buzzer_utils import buzzer
            emoji = "🔊" if buzzer.is_enabled() else "🔇"
            p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, emoji)

        elif self.icon_name == "dashboard_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            img_path = get_resource_path("desktop_ui/assets/images/graph.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "📊")

        elif self.icon_name == "monitor_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/image-removebg-preview.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "📊")

        elif self.icon_name == "availability_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/correct.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "📅")

        elif self.icon_name == "violations_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            # Position the icon: x=15 (padding-left), center-y
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/report.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                # Render the PNG image centered in the icon area
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback to emoji if image fails to load
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "⚠️")

        elif self.icon_name == "monitor_eye":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            # Determine color based on active state
            color = QColor("#1e40af") if self.is_active else QColor("#4b5563")
            
            # Position the icon: x=15 (padding-left), center-y
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            pen = QPen(color, 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            
            # 1. Main Monitor Frame
            monitor_rect = icon_rect.adjusted(0, 2, -3, -4)
            p.drawRect(monitor_rect)
            
            # 2. Stand
            stand_x = monitor_rect.center().x()
            p.drawLine(stand_x, monitor_rect.bottom(), stand_x, icon_rect.bottom())
            p.drawLine(stand_x - 5, icon_rect.bottom(), stand_x + 5, icon_rect.bottom())
            
            # 3. Eye
            eye_w = monitor_rect.width() // 2 - 1
            eye_h = monitor_rect.height() // 2 - 1
            eye_rect = QRect(monitor_rect.left() + 2, monitor_rect.top() + 3, eye_w, eye_h)
            p.drawArc(eye_rect, 35 * 16, 110 * 16)
            p.drawArc(eye_rect, 215 * 16, 110 * 16)
            
            p.setBrush(QBrush(color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(eye_rect.center() + QPoint(0, 1), 2, 2)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            
            # 4. Zigzag
            p.drawPolyline([
                QPoint(monitor_rect.center().x() + 2, monitor_rect.bottom() - 3),
                QPoint(monitor_rect.center().x() + 5, monitor_rect.center().y() + 1),
                QPoint(monitor_rect.right() - 5, monitor_rect.bottom() - 6),
                QPoint(monitor_rect.right() - 2, monitor_rect.center().y() - 1),
            ])
            
            # 5. Notification Dot
            dot_center = QPoint(icon_rect.right() - 1, icon_rect.top() + 2)
            p.setBrush(QBrush(color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(dot_center, 4, 4)

        elif self.icon_name == "zone_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/zone.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "📏")

        elif self.icon_name == "camera_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/cctv.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "📹")

        elif self.icon_name == "location_pin":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            color = QColor("#1e40af") if self.is_active else QColor("#4b5563")
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            cx = icon_rect.center().x()
            
            pen = QPen(color, 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            
            # 1. Base Shadow (Ellipse at bottom)
            shadow_w = 12
            shadow_h = 4
            shadow_rect = QRect(cx - shadow_w//2, icon_rect.bottom() - shadow_h + 2, shadow_w, shadow_h)
            p.drawEllipse(shadow_rect)
            
            # 2. Pin Body
            path = QPainterPath()
            pin_w = 14
            radius = pin_w / 2
            
            # Center of the circular head
            head_cy = icon_rect.top() + radius
            
            # Tip point
            tip_y = shadow_rect.top() - 2
            
            # Start at left tangent
            path.moveTo(cx - radius, head_cy)
            
            # Top Arc (9 o'clock to 3 o'clock)
            path.arcTo(cx - radius, icon_rect.top(), pin_w, pin_w, 180, -180)
            
            # Right Line to Tip (with curve)
            path.quadTo(cx + radius, head_cy + radius, cx, tip_y)
            
            # Left Line from Tip (with curve)
            path.quadTo(cx - radius, head_cy + radius, cx - radius, head_cy)
            
            p.drawPath(path)
            
            # 3. Inner Circle
            p.drawEllipse(QPoint(cx, int(head_cy)), 3, 3)

        elif self.icon_name == "camera_video":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            color = QColor("#1e40af") if self.is_active else QColor("#4b5563")
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            pen = QPen(color, 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            
            # 1. Camera Body (Rounded Rectangle)
            body_w = 13
            body_h = 11
            body_rect = QRect(icon_rect.left(), icon_rect.center().y() - body_h//2, body_w, body_h)
            p.drawRoundedRect(body_rect, 2.5, 2.5)
            
            # 2. Camera Lens (Triangle)
            lens_x = body_rect.right() + 2
            lens_y_center = body_rect.center().y()
            lens_h = 8
            lens_w = 5
            
            path = QPainterPath()
            path.moveTo(lens_x, lens_y_center - 2)
            path.lineTo(lens_x + lens_w, lens_y_center - lens_h//2)
            path.lineTo(lens_x + lens_w, lens_y_center + lens_h//2)
            path.lineTo(lens_x, lens_y_center + 2)
            path.closeSubpath()
            p.drawPath(path)

        elif self.icon_name == "worker_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            # Position the icon: x=15 (padding-left), center-y
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/worker.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                # Render the PNG image centered in the icon area
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback to emoji if image fails to load
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "👥")

        elif self.icon_name == "settings_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            # Position the icon: x=15 (padding-left), center-y
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/settings.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                # Render the PNG image centered in the icon area
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback to emoji if image fails to load
                p.setPen(QPen(QColor("#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "⚙️")

        elif self.icon_name == "ocr_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/ocr.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback for now - using a nice document emoji
                p.setPen(QPen(QColor("#1e40af" if self.is_active else "#4b5563")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "📄")

        elif self.icon_name == "logout_img":
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            
            icon_rect = QRect(15, (self.height() - 26) // 2, 26, 26)
            
            img_path = get_resource_path("desktop_ui/assets/images/power.png")
            pixmap = QPixmap(img_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(23, 23, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                px = icon_rect.x() + (icon_rect.width() - scaled.width()) // 2
                py = icon_rect.y() + (icon_rect.height() - scaled.height()) // 2
                p.drawPixmap(px, py, scaled)
            else:
                # Fallback to emoji
                p.setPen(QPen(QColor("#ef4444")))
                f = QFont("Segoe UI Emoji", 15)
                f.setBold(True)
                p.setFont(f)
                p.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "🔌")