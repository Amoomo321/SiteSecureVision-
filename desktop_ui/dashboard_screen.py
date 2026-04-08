
import sys
import os
import requests
from datetime import datetime
from PyQt6.QtCore import Qt, QSize, QRectF, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QPainter, QPen, QBrush, QIcon, QPainterPath, QPixmap, QImage
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, 
    QScrollArea, QGridLayout, QPushButton, QDialog
)
import cv2

from path_utils import get_resource_path

BACKEND_URL = "http://127.0.0.1:5000"

class MetricCard(QFrame):
    def __init__(self, title, value, icon_name, color="#3b82f6", subtitle="", parent=None):
        super().__init__(parent)
        self.setMinimumWidth(250)
        self.setFixedHeight(140)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: white;
                border-radius: 16px;
                border: 1px solid #e5e7eb;
            }}
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        
        header = QHBoxLayout()
        
        title_lyt = QVBoxLayout()
        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet("color: #6b7280; font-size: 14px; font-weight: 600; border: none;")
        self.lbl_value = QLabel(str(value))
        self.lbl_value.setStyleSheet(f"color: #111827; font-size: 28px; font-weight: 800; border: none;")
        
        title_lyt.addWidget(self.lbl_title)
        title_lyt.addWidget(self.lbl_value)
        header.addLayout(title_lyt)
        header.addStretch()
        
        self.lbl_icon = QLabel()
        icon_path = get_resource_path(f"desktop_ui/assets/images/{icon_name}.png")
        pix = QPixmap_safe_load(icon_path, 32, 32)
        self.lbl_icon.setPixmap(pix)
        self.lbl_icon.setFixedSize(48, 48)
        self.lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_icon.setStyleSheet(f"background-color: {color}20; border-radius: 12px; padding: 8px; border: none;")
        
        header.addWidget(self.lbl_icon)
        layout.addLayout(header)
        
        self.lbl_subtitle = QLabel(subtitle if subtitle else "")
        self.lbl_subtitle.setStyleSheet("color: #10b981; font-size: 12px; font-weight: 500; margin-top: 5px; border: none;")
        layout.addWidget(self.lbl_subtitle)

    def update_value(self, value, subtitle=None):
        self.lbl_value.setText(str(value))
        if subtitle is not None:
            self.lbl_subtitle.setText(subtitle)
            if "-" in subtitle: # Negative or reduction
                 self.lbl_subtitle.setStyleSheet("color: #6b7280; font-size: 12px; border: none;")
            else:
                 self.lbl_subtitle.setStyleSheet("color: #10b981; font-size: 12px; border: none;")

def QPixmap_safe_load(path, w, h):
    from PyQt6.QtGui import QPixmap
    pix = QPixmap(path)
    if pix.isNull():
        # Fallback empty pixmap
        pix = QPixmap(w, h)
        pix.fill(Qt.GlobalColor.transparent)
    return pix.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

class ChartCard(QFrame):
    def __init__(self, title, chart_type="bar", parent=None):
        super().__init__(parent)
        self.chart_type = chart_type
        self.data = {}
        self.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 16px;
                border: 1px solid #e5e7eb;
            }
        """)
        self.setMinimumHeight(400)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        
        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("font-size: 17px; font-weight: 700; color: #1f2937; border: none; margin-bottom: 10px;")
        layout.addWidget(lbl_title)
        
        self.chart_widget = DashboardGraph(self.data, self.chart_type)
        layout.addWidget(self.chart_widget)

    def update_data(self, data):
        self.data = data
        self.chart_widget.set_data(data)

class DashboardGraph(QWidget):
    def __init__(self, data, mode="bar"):
        super().__init__()
        self.data = data
        self.mode = mode
        self.setMinimumHeight(280)

    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        if not self.data:
            painter.setPen(QColor("#9ca3af"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Waiting for data...")
            return
            
        w, h = self.width(), self.height()
        
        if self.mode == "bar":
            self._draw_bars(painter, w, h)
        else:
            self._draw_pie(painter, w, h)

    def _draw_bars(self, painter, w, h):
        keys = list(self.data.keys())
        values = list(self.data.values())
        max_val = max(values) if values and max(values) > 0 else 1
        
        margin_b = 50
        margin_l = 50
        margin_t = 30
        chart_h = h - margin_b - margin_t
        chart_w = w - margin_l - 20
        
        num_items = len(keys)
        spacing = chart_w / num_items if num_items > 0 else chart_w
        bar_w = spacing * 0.5
        
        # Grid lines (X)
        painter.setPen(QPen(QColor("#f3f4f6"), 1))
        for i in range(5):
            y = h - margin_b - (i * chart_h / 4)
            painter.drawLine(margin_l, int(y), w - 20, int(y))
            # Y Labels
            painter.setPen(QColor("#9ca3af"))
            painter.setFont(QFont("Inter", 8))
            painter.drawText(5, int(y-10), margin_l-10, 20, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(int(i * max_val / 4)))
            painter.setPen(QPen(QColor("#f3f4f6"), 1))
            
        for i, (k, v) in enumerate(zip(keys, values)):
            val_h = (v / max_val) * chart_h
            x = margin_l + (i * spacing) + (spacing - bar_w)/2
            y = h - margin_b - val_h
            
            # Gradient Bar
            path = QPainterPath()
            path.addRoundedRect(QRectF(x, y, bar_w, val_h), 6, 6)
            painter.fillPath(path, QBrush(QColor("#3b82f6")))
            
            # Label
            painter.setPen(QColor("#4b5563"))
            painter.setFont(QFont("Inter", 9, QFont.Weight.Medium))
            painter.drawText(int(x - spacing*0.2), h - 35, int(bar_w + spacing*0.4), 30, Qt.AlignmentFlag.AlignCenter, str(k))
            
            if v > 0:
                painter.setPen(QColor("#1e40af"))
                painter.setFont(QFont("Inter", 9, QFont.Weight.Bold))
                painter.drawText(int(x), int(y - 25), int(bar_w), 20, Qt.AlignmentFlag.AlignCenter, str(v))

    def _draw_pie(self, painter, w, h):
        import math
        size = min(w, h) * 0.75
        rect = QRectF((w-size)/2, (h-size)/2, size, size)
        
        items = [(k, v) for k, v in self.data.items() if v > 0]
        if not items:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No entries today")
            return
            
        total = sum(v for k, v in items)
        start_angle = 90 * 16
        colors = ["#3b82f6", "#ef4444", "#10b981", "#f59e0b", "#6366f1", "#8b5cf6"]
        
        for i, (k, v) in enumerate(items):
            span = -(v / total) * 360 * 16
            painter.setBrush(QBrush(QColor(colors[i % len(colors)])))
            painter.setPen(QPen(Qt.GlobalColor.white, 2))
            painter.drawPie(rect, int(start_angle), int(span))
            
            # Label Outside
            angle = (start_angle + span/2) / 16
            rad = math.radians(angle)
            lx = rect.center().x() + (size/1.6) * math.cos(rad)
            ly = rect.center().y() - (size/1.6) * math.sin(rad)
            
            painter.setPen(QColor(colors[i % len(colors)]))
            painter.setFont(QFont("Inter", 9, QFont.Weight.Bold))
            painter.drawText(int(lx-40), int(ly-10), 80, 20, Qt.AlignmentFlag.AlignCenter, f"{k}: {v}")
            
            start_angle += span

class VideoPlayerDialog(QDialog):
    def __init__(self, filename, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Incident Recording: {filename}")
        self.setFixedSize(854, 550)
        self.setStyleSheet("background-color: #111827;")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.video_lbl = QLabel("Loading video...")
        self.video_lbl.setStyleSheet("color: white; font-weight: bold;")
        self.video_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.video_lbl)
        
        self.cap = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_frame)
        
        from path_utils import get_resource_path
        import os
        local_path = os.path.normpath(get_resource_path(f"incident_videos/{filename}"))
        self.cap = cv2.VideoCapture(str(local_path))
        
        if not self.cap.isOpened():
            # Try absolute path directly if relative failed
            abs_path = os.path.abspath(local_path)
            self.cap = cv2.VideoCapture(str(abs_path))

        if not self.cap.isOpened():
            # Try raw string path
            self.cap = cv2.VideoCapture(str(local_path).replace("\\", "/"))

        if not self.cap.isOpened():
            self.video_lbl.setText(f"❌ Error: Could not load file\n{local_path}")
        else:
            # Get video properties
            fps = self.cap.get(cv2.CAP_PROP_FPS) or 10
            self.timer.start(int(1000 / fps))
            
        # Modal
        self.setModal(True)

    def update_frame(self):
        if not self.cap: return
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = frame.shape
            bytes_per_line = ch * w
            q_img = QImage(frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
            pix = QPixmap.fromImage(q_img)
            self.video_lbl.setPixmap(pix.scaled(
                self.video_lbl.size(), 
                Qt.AspectRatioMode.KeepAspectRatio, 
                Qt.TransformationMode.SmoothTransformation
            ))
        else:
            # Loop
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def closeEvent(self, event):
        if self.cap:
            self.cap.release()
        self.timer.stop()
        super().closeEvent(event)

class VideoCard(QFrame):
    clicked = pyqtSignal(str) # Emits filename
    def __init__(self, vid_data, parent=None):
        super().__init__(parent)
        self.setFixedSize(200, 160)
        self.vid_data = vid_data
        self.setStyleSheet("""
            QFrame {
                background-color: #f9fafb;
                border-radius: 12px;
                border: 1px solid #e5e7eb;
            }
            QFrame:hover {
                background-color: #ffffff;
                border-color: #3b82f6;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Thumbnail placeholder
        thumb = QFrame()
        thumb.setFixedSize(180, 100)
        thumb.setStyleSheet("background-color: #111827; border-radius: 6px; border: none;")
        t_layout = QVBoxLayout(thumb)
        
        icon = QLabel()
        icon_path = get_resource_path("desktop_ui/assets/images/view.png")
        pix = QPixmap_safe_load(icon_path, 40, 40)
        icon.setPixmap(pix)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t_layout.addWidget(icon)
        
        play_lbl = QLabel("PLAY INCIDENT")
        play_lbl.setStyleSheet("color: white; font-size: 10px; font-weight: 800; border: none;")
        play_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t_layout.addWidget(play_lbl)
        
        layout.addWidget(thumb)
        
        # Name
        name = vid_data["filename"]
        if len(name) > 28: name = name[:26] + ".."
        lbl_name = QLabel(name)
        lbl_name.setStyleSheet("font-weight: 700; color: #1f2937; font-size: 12px; border: none; margin-top: 5px;")
        layout.addWidget(lbl_name)
        
        # Date
        ts = vid_data["created_at"].split(".")[0].replace("T", " ")
        lbl_ts = QLabel(ts)
        lbl_ts.setStyleSheet("color: #6b7280; font-size: 11px; border: none;")
        layout.addWidget(lbl_ts)
        
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.filename = vid_data["filename"]

    def mousePressEvent(self, event):
        try:
            self.clicked.emit(self.filename)
            # Only call super if we are still alive
            if hasattr(self, 'filename'):
                super().mousePressEvent(event)
        except RuntimeError:
            pass # Object was deleted during click

class DashboardScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("DashboardScreen")
        self.current_video_filenames = [] # ✅ Track to prevent unnecessary refreshes
        self.setup_ui()
        
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.load_data)
        self.refresh_timer.start(15000) # Every 15 seconds
        
        self.load_data()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: #f3f4f6; }")
        
        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: #f3f4f6;")
        self.content_layout = QVBoxLayout(scroll_content)
        self.content_layout.setContentsMargins(30, 30, 30, 30)
        self.content_layout.setSpacing(30)
        
        # Header with Centered Logo (Same as other pages)
        header_container = QVBoxLayout()
        header_container.setContentsMargins(0, 0, 0, 10)
        
        logo_row = QHBoxLayout()
        logo_row.addStretch()
        logo_label = QLabel()
        logo_pix = QPixmap(get_resource_path("desktop_ui/assets/images/Logo.png"))
        if not logo_pix.isNull():
            # ✅ HIGH-DPI FIX: Scale to 2x for crispness
            h = 100
            scaled_pix = logo_pix.scaledToHeight(h * 2, Qt.TransformationMode.SmoothTransformation)
            scaled_pix.setDevicePixelRatio(2.0)
            logo_label.setPixmap(scaled_pix)
        logo_row.addWidget(logo_label)
        logo_row.addStretch()
        header_container.addLayout(logo_row)
        
        # Status Bar Row
        status_row = QHBoxLayout()
        status_row.addStretch()
        self.last_update_lbl = QLabel("Syncing...")
        self.last_update_lbl.setStyleSheet("color: #3b82f6; font-size: 12px; font-weight: 600; padding: 5px 12px; background: white; border-radius: 20px; border: 1px solid #dbeafe;")
        status_row.addWidget(self.last_update_lbl)
        header_container.addLayout(status_row)
        
        self.content_layout.addLayout(header_container)
        
        # Metrics
        metrics_grid = QGridLayout()
        metrics_grid.setSpacing(20)
        self.card_workers = MetricCard("Total Workforce", "0", "worker", color="#3b82f6")
        self.card_violations = MetricCard("Daily Violations", "0", "report", color="#ef4444")
        self.card_emergencies = MetricCard("Critical Alerts", "0", "notification", color="#f97316")
        self.card_cameras = MetricCard("Camera Network", "0/0", "cctv", color="#10b981")
        
        metrics_grid.addWidget(self.card_workers, 0, 0)
        metrics_grid.addWidget(self.card_violations, 0, 1)
        metrics_grid.addWidget(self.card_emergencies, 0, 2)
        metrics_grid.addWidget(self.card_cameras, 0, 3)
        self.content_layout.addLayout(metrics_grid)
        
        # Charts
        charts_row = QHBoxLayout()
        charts_row.setSpacing(25)
        self.trend_chart = ChartCard("Incident Trend (Last 7 Days)", "bar")
        self.role_chart = ChartCard("Violation Distribution", "pie")
        charts_row.addWidget(self.trend_chart, 2)
        charts_row.addWidget(self.role_chart, 1)
        self.content_layout.addLayout(charts_row)
        
        # Recordings
        v_header = QLabel("Latest Incident Recordings")
        v_header.setStyleSheet("font-size: 20px; font-weight: 700; color: #1f2937; margin-top: 10px; border: none;")
        self.content_layout.addWidget(v_header)
        
        self.videos_grid = QGridLayout()
        self.videos_grid.setSpacing(20)
        self.content_layout.addLayout(self.videos_grid)
        
        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll)

    def load_data(self):
        try:
            r = requests.get(f"{BACKEND_URL}/api/dashboard/stats", timeout=5)
            if r.status_code == 200:
                res = r.json()
                if res.get("success"):
                    stats = res["stats"]
                    self.card_workers.update_value(stats["workers"]["total"], f"{stats['workers']['attendance']} present today")
                    
                    tv = stats["violations"]["today"]
                    yv = stats["violations"]["yesterday"]
                    diff = tv - yv
                    
                    # Sentiment: Less violations is better
                    self.card_violations.update_value(tv, f"{'+' if diff>0 else ''}{diff} vs yesterday")
                    self.card_violations.lbl_subtitle.setStyleSheet(f"color: {'#ef4444' if diff > 0 else '#10b981'}; font-size: 12px; font-weight: 500; border: none;")
                    
                    self.card_emergencies.update_value(stats["emergencies"]["today"], "Active safety concerns" if stats["emergencies"]["today"] > 0 else "System clear")
                    self.card_emergencies.lbl_subtitle.setStyleSheet(f"color: {'#ef4444' if stats['emergencies']['today'] > 0 else '#10b981'}; font-size: 12px; font-weight: 500; border: none;")
                    
                    self.card_cameras.update_value(f"{stats['cameras']['active']}/{stats['cameras']['total']}", "Network integrity stable")
                    
                    trend_data = {i["date"]: i["count"] for i in stats["violations"]["trend"]}
                    self.trend_chart.update_data(trend_data)
                    
                    role_data = stats["role_breakdown"]
                    if not role_data:
                         if tv > 0:
                              role_data = {"Unknown": tv}
                         else:
                              role_data = {"Safe": 1} # Placeholder for empty pie
                    
                    self.role_chart.update_data(role_data)
                    
                    self.update_videos(stats.get("latest_videos", []))
                    self.last_update_lbl.setText(f"● LIVE SYNC: {datetime.now().strftime('%H:%M:%S')}")
        except Exception as e:
            print(f"Stats Error: {e}")
            self.last_update_lbl.setText("● OFFLINE")

    def update_videos(self, videos):
        # 1. Deduplication: check if anything actually changed
        new_filenames = [v["filename"] for v in videos]
        if new_filenames == self.current_video_filenames:
            return  # No change, don't flicker
            
        self.current_video_filenames = new_filenames

        # 2. CLEAR PREVIOUS (Safe Deletion)
        while self.videos_grid.count():
            item = self.videos_grid.takeAt(0)
            if item and item.widget():
                w = item.widget()
                try:
                    # Disconnect all signals to prevent clicks on dying objects
                    w.clicked.disconnect()
                except:
                    pass
                w.setParent(None)
                w.deleteLater()
            
        if not videos:
            lbl = QLabel("No incident recordings found for today.")
            lbl.setStyleSheet("color: #9ca3af; font-style: italic; border: none; font-size: 13px; padding: 20px;")
            self.videos_grid.addWidget(lbl, 0, 0, 1, 5, Qt.AlignmentFlag.AlignCenter)
            return
            
        # 3. ADD NEW CARDS
        # Limit to 10 latest videos for performance
        for i, vid in enumerate(videos[:10]):
            card = VideoCard(vid)
            card.clicked.connect(self.play_video)
            row = i // 5
            col = i % 5
            self.videos_grid.addWidget(card, row, col)

    def play_video(self, filename):
        dialog = VideoPlayerDialog(filename, self)
        dialog.exec()
