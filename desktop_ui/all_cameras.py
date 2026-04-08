"""
Live Monitor Screen - FIXED VERSION
✅ Red dot showing correctly on cameras with violations
✅ FPS overlay on video
✅ Video fills frame (no black borders)
✅ Compact status panel (3 items, no scroll)
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QListWidget, QFrame, QListWidgetItem, QPushButton,
    QDialog, QLineEdit, QMessageBox, QComboBox, QCheckBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import QImage, QPixmap, QPainter, QColor, QFont, QIcon
from path_utils import get_resource_path
import requests
import time
from datetime import datetime, timezone

BACKEND_URL = "http://127.0.0.1:5000"


class ImageLoader(QThread):
    """Background thread for loading images"""
    image_loaded = pyqtSignal(QPixmap)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.running = True
    
    def run(self):
        if not self.running: return
        try:
            print(f"🖼 Loading image from: {self.url}")
            # ✅ RETRY LOGIC: Fire/Fall images are saved asynchronously, so they may
            # not be on disk yet when the user clicks. Retry up to 5 times with
            # a 500ms delay between each attempt to allow the disk write to complete.
            MAX_RETRIES = 5
            for attempt in range(MAX_RETRIES):
                if not self.running:
                    return
                r = requests.get(self.url, timeout=10)
                print(f"📡 Attempt {attempt+1}/{MAX_RETRIES} - Status: {r.status_code}")
                
                if r.status_code == 200 and self.running:
                    image = QImage.fromData(r.content)
                    if not image.isNull():
                        pixmap = QPixmap.fromImage(image)
                        self.image_loaded.emit(pixmap)
                        return  # Success
                    else:
                        self.error_occurred.emit("Invalid image data")
                        return
                elif r.status_code == 404 and attempt < MAX_RETRIES - 1:
                    # Image may still be saving asynchronously, wait and retry
                    time.sleep(0.5)
                    continue
                elif self.running:
                    self.error_occurred.emit(f"HTTP {r.status_code}")
                    return
        except Exception as e:
            if self.running:
                self.error_occurred.emit(str(e))

    def stop(self):
        self.running = False
        self.quit()
        self.wait(500)


class ViolationPopup(QDialog):
    """Popup to show violation screenshot"""
    def __init__(self, image_url, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Violation Snapshot")
        self.resize(1000, 700)
        self.setStyleSheet("background-color: #111827; color: white;")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        self.image_label = QLabel("Loading snapshot...")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setStyleSheet("border: 1px solid #374151; border-radius: 4px;")
        layout.addWidget(self.image_label)
        
        footer = QHBoxLayout()
        close_btn = QPushButton("Close")
        close_btn.setFixedWidth(120)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                font-weight: 600;
                padding: 10px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover { background-color: #2563eb; }
        """)
        close_btn.clicked.connect(self.accept)
        footer.addStretch()
        footer.addWidget(close_btn)
        footer.addStretch()
        layout.addLayout(footer)
        
        # Load image in background thread
        self.loader = ImageLoader(image_url)
        self.loader.image_loaded.connect(self._on_image_loaded)
        self.loader.error_occurred.connect(self._on_error)
        self.loader.start()
    
    def _on_image_loaded(self, pixmap):
        """Called when image is loaded successfully"""
        if not self.isVisible():
            return
        # Scale to fit label
        scaled_pixmap = pixmap.scaled(
            self.image_label.width() - 20, 
            self.image_label.height() - 20,
            Qt.AspectRatioMode.KeepAspectRatio, 
            Qt.TransformationMode.SmoothTransformation
        )
        self.image_label.setPixmap(scaled_pixmap)
    
    def _on_error(self, error_msg):
        """Called when image loading fails"""
        self.image_label.setText(f"❌ Failed to load image: {error_msg}")

    def closeEvent(self, event):
        """Stop loader thread safely when dialog is closed"""
        try:
            if hasattr(self, 'loader') and self.loader and self.loader.isRunning():
                self.loader.running = False
                self.loader.quit()
                # Don't block the UI waiting for the thread
        except Exception:
            pass
        super().closeEvent(event)


class ClickableLabel(QLabel):
    """Label that emits a signal when clicked"""
    clicked = pyqtSignal(str) # snapshot_url

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.snapshot_url = None
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            print(f"🖱 Click on label - Snapshot: {self.snapshot_url}")
            if self.snapshot_url:
                self.clicked.emit(self.snapshot_url)
            else:
                print("⚠️ No snapshot_url available for this item")
        
        # Safety check: only call super if widget is still valid
        try:
            super().mousePressEvent(event)
        except RuntimeError:
            # Widget was deleted during event processing, ignore
            pass


class MJPEGStreamThread(QThread):
    """🚀 ULTRA-OPTIMIZED: Streams raw MJPEG video with maximum performance"""
    frame_ready = pyqtSignal(QImage)
    error = pyqtSignal(str)

    def __init__(self, stream_url: str, parent=None):
        super().__init__(parent)
        self.stream_url = stream_url
        self.running = True
        self.frame_count = 0
        self.dropped_frames = 0
        self.last_frame_time = 0

    def run(self):
        buffer = b""
        last_emit_time = 0
        min_emit_interval = 0.012  # ~80 FPS max emit rate to reduce jitter
        
        try:
            # ✅ ULTRA-OPTIMIZED: Aggressive settings for low latency
            print(f"📡 [MJPEG] Connecting to: {self.stream_url}")
            response = requests.get(
                self.stream_url, 
                stream=True, 
                timeout=15,
                headers={
                    'Connection': 'keep-alive',
                    'Cache-Control': 'no-cache',
                    'Accept': 'multipart/x-mixed-replace'
                }
            )
            print(f"📡 [MJPEG] Status: {response.status_code}")
            
            if response.status_code != 200:
                self.error.emit(f"HTTP {response.status_code}")
                return

            # ✅ Use smaller chunks for more immediate processing
            for chunk in response.iter_content(chunk_size=4096):
                if not self.running:
                    break
                if not chunk:
                    continue

                buffer += chunk
                
                # Check for multiple frames in buffer (purge backlog)
                while True:
                    start = buffer.find(b"\xff\xd8")
                    if start == -1:
                        # No start found, but buffer could be growing
                        if len(buffer) > 8192:
                            buffer = buffer[-4096:] # Keep end of buffer
                        break

                    end = buffer.find(b"\xff\xd9", start)
                    if end == -1:
                        # Incomplete frame, keep data and wait for next chunk
                        if len(buffer) > 524288: # 512KB safety limit
                            buffer = buffer[start:] # Drop garbage before start
                        break
                    
                    # Found a complete frame
                    jpg = buffer[start:end+2]
                    buffer = buffer[end+2:]
                    
                    current_time = time.time()
                    if current_time - last_emit_time >= min_emit_interval:
                        image = QImage.fromData(jpg)
                        if not image.isNull():
                            self.frame_count += 1
                            self.last_frame_time = current_time
                            self.frame_ready.emit(image)
                            last_emit_time = current_time
                    else:
                        self.dropped_frames += 1

                    # If the buffer is still massive, loop again immediately to clear it
                    if len(buffer) < 2000:
                        break

        except Exception as e:
            if self.running:
                print(f"📡 Stream error: {e}")
                self.error.emit(str(e))

    def stop(self):
        self.running = False
        self.quit() # Stop event loop if any
        if not self.wait(2000): # Wait up to 2 seconds
            self.terminate()
            self.wait()



class HistoryLoader(QThread):
    """Load historical violations asynchronously"""
    history_loaded = pyqtSignal(list, str) # violations, camera_id

    def __init__(self, camera_id):
        super().__init__()
        self.camera_id = camera_id
        self.running = True

    def run(self):
        if not self.running: return
        try:
            # Fetch violations from database for this camera for TODAY only
            from datetime import datetime
            today_str = datetime.now().strftime('%Y-%m-%d')

            response = requests.get(
                f"{BACKEND_URL}/api/ppe/violations",
                params={
                    "camera_id": self.camera_id,
                    "page_size": 100,  # Get last 100 violations
                    "start_date": today_str,
                    "end_date": today_str
                },
                timeout=5
            )

            if response.status_code == 200 and self.running:
                data = response.json()
                violations = data.get("data", [])
                self.history_loaded.emit(violations, self.camera_id)
            elif self.running:
                self.history_loaded.emit([], self.camera_id)
        except Exception as e:
            print(f"⚠️ HistoryLoader error: {e}")

    def stop(self):
        self.running = False
        self.quit()
        self.wait(1000)


class CurrentStatusPanel(QWidget):
    """✅ UPDATED: Shows only current detections for active camera (no history)"""
    def __init__(self):
        super().__init__()
        
        from PyQt6.QtWidgets import QScrollArea
        
        # Main layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header with filter checkboxes on the same line
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(12, 8, 12, 8)
        header_layout.setSpacing(12)
        
        header_label = QLabel("Active Detections")
        header_label.setStyleSheet("""
            QLabel {
                font-weight: 600;
                font-size: 13px;
                color: #374151;
            }
        """)
        header_layout.addWidget(header_label)
        
        header_layout.addSpacing(20)  # Add some space between title and checkboxes
        
        # Filter checkboxes — each with its own brand color
        def _cb_style(color):
            return f"""
                QCheckBox {{
                    font-size: 11px;
                    font-weight: 600;
                    color: {color};
                }}
                QCheckBox::indicator {{
                    width: 16px;
                    height: 16px;
                    border: 2px solid {color};
                    border-radius: 3px;
                    background: white;
                }}
                QCheckBox::indicator:checked {{
                    background: {color};
                    border: 2px solid {color};
                    image: url(none);
                }}
            """

        self.cb_ppe = QCheckBox("PPE")
        self.cb_ppe.setChecked(True)
        self.cb_ppe.setStyleSheet(_cb_style("#f97316"))   # Orange
        self.cb_ppe.stateChanged.connect(self._apply_filters)

        self.cb_zone = QCheckBox("Zone")
        self.cb_zone.setChecked(True)
        self.cb_zone.setStyleSheet(_cb_style("#dc2626"))  # Red
        self.cb_zone.stateChanged.connect(self._apply_filters)

        self.cb_night = QCheckBox("Night Mode")
        self.cb_night.setChecked(True)
        self.cb_night.setStyleSheet(_cb_style("#9333ea"))  # Purple
        self.cb_night.stateChanged.connect(self._apply_filters)

        self.cb_compliant = QCheckBox("Compliant")
        self.cb_compliant.setChecked(True)
        self.cb_compliant.setStyleSheet(_cb_style("#16a34a"))  # Green
        self.cb_compliant.stateChanged.connect(self._apply_filters)
        
        header_layout.addWidget(self.cb_ppe)
        header_layout.addWidget(self.cb_zone)
        header_layout.addWidget(self.cb_night)
        header_layout.addWidget(self.cb_compliant)
        header_layout.addStretch()
        
        header_container = QWidget()
        header_container.setLayout(header_layout)
        header_container.setStyleSheet("""
            QWidget {
                background: #f3f4f6;
                border-bottom: 1px solid #e5e7eb;
            }
        """)
        layout.addWidget(header_container)
        
        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: white;
            }
            QScrollBar:vertical {
                border: none;
                background: #f3f4f6;
                width: 8px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #9ca3af;
                border-radius: 4px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: #6b7280;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
        
        # Container for status items
        self.container = QWidget()
        self.container_layout = QVBoxLayout(self.container)
        self.container_layout.setContentsMargins(12, 8, 12, 8)
        self.container_layout.setSpacing(6)
        self.container_layout.addStretch()  # Push items to top
        
        scroll.setWidget(self.container)
        layout.addWidget(scroll)
        
        # Track active widgets: {person_id: label_widget}
        self.person_widgets = {}
        
        # Track shown session keys to avoid duplicate entries: set of session_key strings
        # A session_key encodes (person_id + violation_log_id) or (person_id + state + time_bucket)
        self.shown_session_keys = set()
        
        # Track last seen time for TTL-based session cleanup: {person_id: timestamp}
        self.person_last_seen = {}
        
        # Track event time for stable sorting: {person_id: timestamp}
        self.person_event_time = {}
        
        self.setStyleSheet("""
            QWidget {
                background: white;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
            }
        """)
        
        self.setFixedHeight(200)  # Increased height for scrolling
        
        # Track which camera we're showing violations for
        self.current_camera_id = None
        
        self.history_loader = None
        self.global_fire_active = False
        
        # 🚨 Emergency fire banner (hidden by default, shown when fire is active)
        self.fire_banner = QLabel("🔥  FIRE / SMOKE EMERGENCY DETECTED — EVACUATE IMMEDIATELY  🔥")
        self.fire_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fire_banner.setStyleSheet("""
            QLabel {
                background: #8B0000;
                color: white;
                font-weight: 800;
                font-size: 13px;
                padding: 10px;
                border-radius: 0px;
                letter-spacing: 1px;
            }
        """)
        self.fire_banner.setVisible(False)
        layout.insertWidget(1, self.fire_banner)  # Insert between header and scroll

    def stop_threads(self):
        if self.history_loader:
            self.history_loader.stop()
            self.history_loader = None
    
    def set_global_fire(self, active: bool, message: str = ""):
        self.global_fire_active = active
        if active and message:
            self.fire_banner.setText(message)
            self.fire_banner.setVisible(True)
        elif not active:
            # Let _apply_filters handle the local fire fallback
            self._apply_filters()

    def _apply_filters(self):
        """Apply visibility filters based on checkboxes"""
        sender = self.sender()
        
        # ✅ EXCLUSIVITY: Night Mode vs (PPE, Zone, Compliant)
        if sender == self.cb_night and self.cb_night.isChecked():
            self.cb_ppe.blockSignals(True); self.cb_ppe.setChecked(False); self.cb_ppe.blockSignals(False)
            self.cb_zone.blockSignals(True); self.cb_zone.setChecked(False); self.cb_zone.blockSignals(False)
            self.cb_compliant.blockSignals(True); self.cb_compliant.setChecked(False); self.cb_compliant.blockSignals(False)
        elif sender in [self.cb_ppe, self.cb_zone, self.cb_compliant] and sender.isChecked():
            self.cb_night.blockSignals(True); self.cb_night.setChecked(False); self.cb_night.blockSignals(False)

        show_ppe = self.cb_ppe.isChecked()
        show_zone = self.cb_zone.isChecked()
        show_night = self.cb_night.isChecked()
        show_compliant = self.cb_compliant.isChecked()
        
        # Check if any fire entry currently exists in the panel
        if not self.global_fire_active:
            has_fire = False
            has_fall = False
            zone = "Unknown Zone"
            cam_name = "Unknown Camera"
            
            for i in range(self.container_layout.count()):
                w = self.container_layout.itemAt(i).widget()
                if w is not None:
                    v_type = w.property('violation_type')
                    if v_type == 'fire':
                        has_fire = True
                        zone = w.property('zone_name') or zone
                        cam_name = w.property('camera_name') or cam_name
                    elif v_type == 'fall':
                        has_fall = True
                        zone = w.property('zone_name') or zone
                        cam_name = w.property('camera_name') or cam_name
            
            if not has_fire and not has_fall:
                self.fire_banner.setVisible(False)
            else:
                if has_fire and has_fall:
                    msg = f"🔥🆘 EMERGENCY DETECTED (FIRE & PERSON FALL) IN {zone} (CAMERA: {cam_name}) — IMMEDIATE ACTION REQUIRED 🆘🔥"
                    bg_color = "#8B0000"
                elif has_fire:
                    msg = f"🔥 FIRE / SMOKE EMERGENCY DETECTED IN {zone} (CAMERA: {cam_name}) — EVACUATE IMMEDIATELY 🔥"
                    bg_color = "#8B0000"
                else:
                    msg = f"🆘 EMERGENCY: PERSON LYING ON GROUND DETECTED IN {zone} (CAMERA: {cam_name}) — IMMEDIATE ASSISTANCE REQUIRED 🆘"
                    bg_color = "#c2410c"
                
                self.fire_banner.setText(msg)
                self.fire_banner.setStyleSheet(f"""
                    QLabel {{
                        background: {bg_color};
                        color: white;
                        font-weight: 800;
                        font-size: 13px;
                        padding: 10px;
                        border-radius: 0px;
                        letter-spacing: 1px;
                    }}
                """)
                self.fire_banner.setVisible(True)
        else:
            self.fire_banner.setVisible(True)
        
        # Iterate through ALL widgets in the container layout
        for i in range(self.container_layout.count()):
            item = self.container_layout.itemAt(i)
            if item and item.widget():
                widget = item.widget()
                v_type = widget.property('violation_type')
                
                if v_type in ['fire', 'fall']:
                    widget.setVisible(True)  # 🚨 Emergency ALWAYS visible — emergency override
                elif v_type == 'ppe':
                    widget.setVisible(show_ppe)
                elif v_type == 'zone':
                    widget.setVisible(show_zone)
                elif v_type == 'night_mode':
                    widget.setVisible(show_night)
                elif v_type == 'compliant':
                    widget.setVisible(show_compliant)

    def load_violations_history(self, camera_id):
        """Asynchronously load historical violations"""
        self.current_camera_id = camera_id
        
        # Stop existing loader if running
        if self.history_loader and self.history_loader.isRunning():
            try:
                self.history_loader.history_loaded.disconnect()
            except:
                pass
            self.history_loader.stop()
        
        self.history_loader = HistoryLoader(camera_id)
        self.history_loader.history_loaded.connect(self._on_history_loaded)
        self.history_loader.start()

    def _on_history_loaded(self, violations: list, camera_id: str):
        """Process loaded historical violations"""
        if camera_id != self.current_camera_id:
            return
            
        try:
            # Filter only violations (PPE, Zone, Night Mode, and Fire)
            violation_entries = [v for v in violations if v.get("log_type") in [
                "ppe_violation", "zone_violation", "night_mode_violation", "fire_violation", "fall_violation"
            ]]
            
            print(f" Loaded {len(violation_entries)} historical violations for {camera_id}")
            
            # Add each violation to the panel (Iterate in REVERSE so newest ends up at top)
            for v in reversed(violation_entries):
                # Use _id as unique identifier for historical violations
                violation_id = v.get("_id", v.get("person_id"))
                
                # Create a data structure similar to live status
                violation_data = {
                    "person_id": violation_id,
                    "track_id": v.get("track_id"),
                    "person_name": v.get("person_name"),
                    "role": v.get("role", ""),
                    "is_unknown": v.get("is_unknown_person", False),
                    "missing_ppe": v.get("missing_ppe", []),
                    "is_zone_authorized": v.get("log_type") != "zone_violation",
                    "is_compliant": v.get("log_type") not in ["ppe_violation", "zone_violation", "fire_violation", "fall_violation"],
                    "zone_name": v.get("zone", v.get("location")),
                    "log_type": v.get("log_type"),
                    "snapshot_url": v.get("snapshot_url"),
                    "timestamp": v.get("timestamp")
                }
                
                # Add to panel as a single-item list
                self.add_status([violation_data], camera_id=camera_id)
                    
        except Exception as e:
            print(f"⚠️ Failed to process violation history: {e}")
            import traceback
            traceback.print_exc()

    def add_status(self, data_list, camera_id=None):
        """
        Feed-style log: each unique violation event gets its own entry.
        Deduplication is based on (person_id + violation_log_id) so that:
        - The same ongoing detection frame doesn't spam duplicate entries
        - A NEW violation for the same person always appears as a new entry
        
        ✅ PRIORITY SORTING: Fire violations are processed FIRST to appear at top
        """
        # Race condition check: Only add if this data is for the currently selected camera
        if camera_id and self.current_camera_id and camera_id != self.current_camera_id:
            return

        import time, math
        current_time_val = time.time()

        # ✅ FIX: Sort by priority and timestamp in ASCENDING order.
        # Since we use `insertWidget(0, ...)`, the LAST item processed ends up at the absolute top.
        # So we want (Low Priority, Oldest) items first, and (High Priority, Newest) items last.
        priority_order = {'compliant': 0, 'ppe_violation': 1, 'zone_violation': 2, 'night_mode_violation': 3, 'fire_violation': 4, 'fall_violation': 4, 'fire_smoke_alert': 4}
        
        def get_sort_key(item):
            p = priority_order.get(item.get('log_type', ''), 0)
            # Parse timestamp for secondary sorting
            ts = item.get('timestamp') or item.get('last_update') or 0
            if isinstance(ts, str):
                try:
                    # Basic string sort works for ISO format, or parse it
                    dt_val = datetime.fromisoformat(ts.replace('Z', '+00:00')).timestamp()
                except:
                    dt_val = 0
            else:
                dt_val = float(ts) if ts else 0
            
            # ✅ ROBUST SORTING: If time is in the far future, it's a double-shift bug.
            # Subtract 5.5 hours (19800s) to get the "true" numerical value for sorting.
            if dt_val > current_time_val + 3600:
                dt_val -= 19800
                
            return (p, dt_val)

        data_list_sorted = sorted(data_list, key=get_sort_key)
        batch_ids = set()
        
        for d in data_list_sorted:
            # Determine unique person ID
            raw_pid = d.get("person_id")
            if not raw_pid or raw_pid == "unknown":
                person_id = d.get("track_id") or "unknown"
            else:
                person_id = raw_pid

            batch_ids.add(person_id)
            
            name = d.get("person_name") or d.get("person") or "Unknown"
            missing = d.get("missing_ppe") or d.get("missing", [])
            if isinstance(missing, list):
                missing = sorted(missing)
            
            is_compliant = d.get("is_compliant", len(missing) == 0)
            is_zone_authorized = d.get("is_zone_authorized", True)
            zone_name = d.get("zone_name") or d.get("zone") or d.get("location") or "Unknown Zone"
            snapshot_url = d.get("snapshot_url")
            log_type = d.get("log_type")

            # ✅ KEY FIX: Build a session key that includes the violation identity.
            # For live detections: use violation_log_id if present (unique per violation event).
            # Fallback: use a 5-second time bucket so the same ongoing detection
            # doesn't spam entries, but a new detection after 5s creates a new entry.
            violation_log_id = d.get("violation_log_id") or d.get("_id")
            if violation_log_id:
                session_key = f"{person_id}::{violation_log_id}"
            else:
                # Bucket time into 5-second windows
                time_bucket = math.floor(current_time_val / 5)
                state_sig = f"{is_compliant}:{','.join(missing)}:{is_zone_authorized}:{log_type}"
                session_key = f"{person_id}::{state_sig}::{time_bucket}"
            
            # Determine timestamp text
            d_ts = d.get("timestamp") or d.get("last_update")
            item_time_str = ""
            try:
                if isinstance(d_ts, (int, float)):
                    dt = datetime.fromtimestamp(float(d_ts))
                    item_time_str = dt.strftime("%H:%M:%S")
                elif d_ts:
                    ts_str = str(d_ts)
                    if ts_str.endswith("Z"):
                        ts_str = ts_str.replace("Z", "+00:00")
                    dt = datetime.fromisoformat(ts_str)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    dt = dt.astimezone()
                    
                    # ✅ DISPLAY FIX: If the result is > 1 hour in the future, it's double-shifted.
                    # Subtract the 5.5 hour offset to show the correct local time.
                    now_local = datetime.now()
                    if dt > now_local + timedelta(hours=1):
                        dt = dt - timedelta(hours=5, minutes=30)
                    
                    item_time_str = dt.strftime("%H:%M:%S")
                else:
                    item_time_str = datetime.now().strftime("%H:%M:%S")
            except:
                item_time_str = datetime.now().strftime("%H:%M:%S")

            # Only create a new widget if this session_key hasn't been shown yet
            if session_key not in self.shown_session_keys:
                self.shown_session_keys.add(session_key)

                # Determine violation type and formatting
                violation_type = 'compliant'
                violation_parts = []

                if log_type == "night_mode_violation":
                    violation_type = 'night_mode'
                    text = f"[{item_time_str}] 🌙 {self._display_name(d)} — SECURITY BREACH (Night Mode)"
                    bg_color = "#fdf4ff"
                    text_color = "#d946ef"
                elif log_type in ("fire_violation", "fire_smoke_alert"):
                    # 🚨 EMERGENCY — override all other styling decisions
                    violation_type = 'fire'
                    fire_cat = str(d.get('fire_category') or d.get('category') or 'fire').upper()
                    zone_str = f" in {zone_name}" if zone_name and zone_name not in ("Unknown", "Unknown Zone") else ""
                    text = f"[🚨 {item_time_str}] 🔥 {fire_cat} DETECTED{zone_str} — EVACUATE IMMEDIATELY"
                    bg_color = "#8B0000"
                    text_color = "#ffffff"
                    # Show the emergency banner immediately
                    self.fire_banner.setVisible(True)
                elif log_type == "fall_violation":
                    violation_type = 'fall'
                    zone_str = f" in {zone_name}" if zone_name and zone_name not in ("Unknown", "Unknown Zone") else ""
                    text = f"[🆘 {item_time_str}] 🆘 PERSON LYING ON GROUND{zone_str}"
                    bg_color = "#c2410c"
                    text_color = "#ffffff"
                    self.fire_banner.setVisible(True)
                elif not is_zone_authorized:
                    violation_parts.append(f"Wrong Zone: {zone_name or 'restricted'}")
                    violation_type = 'zone'

                # Skip PPE/compliant logic for fire/fall — handled above already
                if violation_type not in ('fire', 'fall', 'night_mode') and not is_compliant:
                    missing_str = ", ".join(missing) if missing else "PPE"
                    violation_parts.append(f"Missing: {missing_str}")
                    if violation_type == 'compliant':
                        violation_type = 'ppe'

                if violation_type in ('night_mode', 'fire', 'fall'):
                    pass  # Already set above
                elif not violation_parts:
                    text = f"[{item_time_str}] ✓ {self._display_name(d)} — Compliant"
                    bg_color = "#dcfce7"
                    text_color = "#16a34a"
                    violation_type = 'compliant'
                elif violation_type == 'zone':
                    violation_text = " + ".join(violation_parts)
                    text = f"[{item_time_str}] ⛔ {self._display_name(d)} — {violation_text}"
                    bg_color = "#fee2e2"
                    text_color = "#dc2626"
                else:
                    violation_text = " + ".join(violation_parts)
                    text = f"[{item_time_str}] ⚠️ {self._display_name(d)} — {violation_text}"
                    bg_color = "#ffedd5"
                    text_color = "#c2410c"

                label = ClickableLabel()
                label.snapshot_url = snapshot_url
                label.clicked.connect(self._show_violation_popup)
                label.setText(text)
                
                # Fire/Fall entries get a bold, urgent style
                if violation_type in ('fire', 'fall'):
                    label.setStyleSheet(f"""
                        QLabel {{
                            padding: 10px 12px;
                            border-radius: 4px;
                            background: {bg_color};
                            font-size: 12px;
                            color: {text_color};
                            font-weight: 800;
                            border: 2px solid #ff9999;
                            letter-spacing: 0.5px;
                        }}
                        QLabel:hover {{
                            background: #660000;
                            border: 2px solid #ffcccc;
                        }}
                    """)
                else:
                    label.setStyleSheet(f"""
                        QLabel {{
                            padding: 8px 10px;
                            border-radius: 4px;
                            background: {bg_color};
                            font-size: 11px;
                            color: {text_color};
                            font-weight: 600;
                            border: 1px solid {text_color}44;
                        }}
                        QLabel:hover {{
                            border: 1px solid {text_color};
                        }}
                    """)
                label.setWordWrap(True)
                label.setProperty('violation_type', violation_type)
                label.setProperty('zone_name', zone_name)
                
                # Fetch friendly camera name from widget registry, fallback to ID
                cam_name = d.get('camera_id') or camera_id or "Unknown Camera"
                
                # Retrieve parent DashboardWindow safely to look up friendly camera names
                parent_window = self.window()
                if hasattr(parent_window, 'camera_widgets') and camera_id and camera_id in parent_window.camera_widgets:
                    cam_name = getattr(parent_window.camera_widgets[camera_id], 'camera_name', cam_name)
                    
                label.setProperty('camera_name', cam_name)

                # Insert at TOP (newest first)
                self.container_layout.insertWidget(0, label)

                # Track widget for snapshot updates
                self.person_widgets[person_id] = label

                # Cap total items to 50 to prevent unbounded growth
                while self.container_layout.count() > 51:  # 50 items + 1 stretch
                    item = self.container_layout.takeAt(self.container_layout.count() - 2)
                    if item and item.widget():
                        item.widget().deleteLater()

                self._apply_filters()

            else:
                # Same session - update snapshot if we now have one
                if person_id in self.person_widgets and snapshot_url:
                    widget = self.person_widgets[person_id]
                    if not widget.snapshot_url:
                        widget.snapshot_url = snapshot_url

            # Update last seen for session management
            self.person_last_seen[person_id] = current_time_val

        # Session cleanup: if a person hasn't been seen for 15s, allow fresh entries next time
        for pid in list(self.person_last_seen.keys()):
            if pid not in batch_ids:
                last = self.person_last_seen[pid]
                if current_time_val - last > 15.0:
                    self.person_last_seen.pop(pid, None)
                    self.person_widgets.pop(pid, None)

    def _display_name(self, d):
        name = d.get("person_name") or d.get("person") or "Unknown"
        role = d.get("role", "")
        if role and role.lower() not in ["", "unknown", "visitor", "default"]:
            return f"{name} ({role.replace('_', ' ').title()})"
        return name

    def _show_violation_popup(self, url):
        """Show the violation snapshot in a popup"""
        print(f"🚀 Opening violation popup for: {url}")
        if not url:
            return
        
        # URL might be relative, ensure it's absolute
        if not url.startswith("http"):
            url = f"{BACKEND_URL}{url}"
            
        dlg = ViolationPopup(url, self)
        # ✅ FIX: Use show() instead of exec() to keep background stream running
        # We store it as an attribute to prevent garbage collection
        self.active_popup = dlg
        dlg.show()

    def clear_history(self):
        """Clear all current entries"""
        self.shown_session_keys.clear()
        if hasattr(self, 'person_last_seen'):
            self.person_last_seen.clear()
        self.person_widgets.clear()
        
        # ✅ Robust cleanup: Clear entire layout safely
        while self.container_layout.count() > 0:
            item = self.container_layout.takeAt(0)
            widget = item.widget()
            if widget:
                try:
                    # Dissociate from any lists just in case
                    widget.deleteLater()
                except:
                    pass
        
        # Re-add stretch for next use to push items to top
        self.container_layout.addStretch()

class VideoLabel(QLabel):
    """Custom video label with FPS and person count overlay"""
    def __init__(self):
        super().__init__()
        self.current_fps = 0.0
        self.person_count = 0
        self.current_pixmap = None
        
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("""
            background-color: #000000;
            border-radius: 8px;
            border: 2px solid #e5e7eb;
        """)
        self.setMinimumSize(640, 360) # 16:9 ratio minimum
        
        self.setText("Select a camera to start monitoring")
        self.setStyleSheet("""
            background-color: #000000;
            color: #9ca3af;
            font-size: 16px;
            border-radius: 8px;
            border: 2px solid #e5e7eb;
        """)
    
    def set_person_count(self, count: int):
        """Update the person count"""
        self.person_count = count
        self.update()

    def set_frame(self, image: QImage, fps: float):
        """🚀 ULTRA-OPTIMIZED: Set frame with minimal processing"""
        self.current_fps = fps
        
        # ✅ CRITICAL: Skip scaling if image is already close to target size
        # This dramatically improves performance
        target_size = self.size()
        img_size = image.size()
        
        # Only scale if size difference is significant (>10%)
        size_diff = abs(img_size.width() - target_size.width()) / target_size.width()
        
        if size_diff < 0.1:
            # Image is close enough - use directly without scaling
            self.current_pixmap = QPixmap.fromImage(image)
        else:
            # Scale with fastest method
            self.current_pixmap = QPixmap.fromImage(image).scaled(
                target_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation
            )
        
        # ✅ Use update() instead of repaint() for better performance
        self.update()

    def paintEvent(self, event):
        """Custom paint with FPS and person count overlay"""
        # Removed super().paintEvent as we perform total manual drawing
        
        if not self.current_pixmap:
            return
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        x_offset = (self.width() - self.current_pixmap.width()) // 2
        y_offset = (self.height() - self.current_pixmap.height()) // 2
        painter.drawPixmap(x_offset, y_offset, self.current_pixmap)
        
        # FPS overlay
        if self.current_fps == 0.0:
            color = QColor("#ef4444")
        elif self.current_fps < 15.0:
            color = QColor("#f59e0b")
        else:
            color = QColor("#22c55e")
        
        painter.setBrush(QColor(0, 0, 0, 180))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.width() - 110, 10, 100, 30, 6, 6)
        
        painter.setPen(color)
        font = QFont("Arial", 12, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(self.width() - 105, 10, 90, 30, 
                        Qt.AlignmentFlag.AlignCenter, 
                        f"{self.current_fps:.1f} FPS")
        
        # Person count overlay (below FPS)
        painter.setBrush(QColor(0, 0, 0, 180))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.width() - 110, 50, 100, 30, 6, 6)
        
        painter.setPen(QColor("#3b82f6"))
        painter.setFont(font)
        painter.drawText(self.width() - 105, 50, 90, 30, 
                        Qt.AlignmentFlag.AlignCenter, 
                        f"{self.person_count} Person{'s' if self.person_count != 1 else ''}")
        
        painter.end()


class CameraListItem(QWidget):
    """Custom camera item with violation indicator"""
    def __init__(self, camera_id: str, camera_name: str):
        super().__init__()
        
        self.camera_id = camera_id
        self.camera_name = camera_name
        self.has_violations = False
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        
        # Violation indicator (red dot)
        self.indicator = QLabel()
        self.indicator.setFixedSize(10, 10)
        self.indicator.setStyleSheet("""
            background: transparent;
            border-radius: 5px;
        """)

        layout.addWidget(self.indicator, alignment=Qt.AlignmentFlag.AlignVCenter)

        
        # Camera info
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        
        id_label = QLabel(camera_id)
        id_label.setStyleSheet("font-weight: 600; font-size: 13px;")
        
        name_label = QLabel(camera_name)
        name_label.setStyleSheet("font-size: 12px; color: #6b7280;")
        
        info_layout.addWidget(id_label)
        info_layout.addWidget(name_label)
        
        layout.addLayout(info_layout)
        layout.addStretch()
    
    def set_violation_status(self, has_violations: bool):
        self.has_violations = has_violations
        if has_violations:
            self.indicator.setStyleSheet("""
                background: #ef4444;
                border-radius: 5px;
            """)
        else:
            self.indicator.setStyleSheet("""
                background: transparent;
                border-radius: 5px;
            """)



class CameraMonitorScreen(QWidget):
    """Live Monitor - Single camera with raw feed"""

    # Signal emitted from background thread with fresh DB violations
    recent_violations_ready = pyqtSignal(list)

    def __init__(self):
        super().__init__()

        self.cameras = []
        self.current_camera_id = None
        self.video_thread = None
        self.current_fps = 0.0
        self.camera_widgets = {}

        self._build_ui()
        self._load_cameras()

        # Connect the background-thread signal to the main-thread slot
        self.recent_violations_ready.connect(self._apply_recent_violations)

        # FPS timer
        self.fps_timer = QTimer()
        self.fps_timer.timeout.connect(self._refresh_fps)
        self.fps_timer.start(500)

        # Live inference status timer (persons currently in frame)
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self._refresh_live_status)
        self.status_timer.start(1000)

        # Recent DB violations timer (auto-updates panel with newly logged violations)
        self.recent_violations_timer = QTimer(self)
        self.recent_violations_timer.timeout.connect(self._refresh_recent_violations)
        self.recent_violations_timer.start(1000)

        # Violation indicator checker for camera list red dots
        self.violation_timer = QTimer(self)
        self.violation_timer.timeout.connect(self._check_camera_violations)
        self.violation_timer.start(1000)

    def __del__(self):
        self._stop_all_threads()

    def _stop_all_threads(self):
        """Helper to stop all active threads"""
        if hasattr(self, 'video_thread') and self.video_thread:
            self.video_thread.stop()
            self.video_thread = None
        
        if hasattr(self, 'status_panel') and self.status_panel:
            self.status_panel.stop_threads()

    def hideEvent(self, event):
        """Stop streaming when page is hidden to save resources"""
        if self.video_thread:
            print(f"⏸ Hiding Monitor: Stopping thread for {self.current_camera_id}")
            self.video_thread.stop()
            self.video_thread = None
        super().hideEvent(event)

    def showEvent(self, event):
        """Automatically restart streaming when page is shown again"""
        super().showEvent(event)
        if self.current_camera_id and not self.video_thread:
            print(f"▶ Showing Monitor: Restarting thread for {self.current_camera_id}")
            # Request resized stream to match UI size
            stream_url = f"{BACKEND_URL}/api/stream/raw/{self.current_camera_id}?width=960"
            self.video_thread = MJPEGStreamThread(stream_url, self)
            self.video_thread.frame_ready.connect(self._update_frame)
            self.video_thread.error.connect(self._on_stream_error)
            self.video_thread.start()

    def _build_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(16)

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
        
        main.addLayout(header)

        # Body
        body = QHBoxLayout()

        # LEFT: Camera List
        left_panel = QVBoxLayout()
        
        # Camera List Header
        # Header Label
        list_label = QLabel("Camera List")
        list_label.setStyleSheet("font-weight: 700; font-size: 15px; margin-bottom: 4px;")
        left_panel.addWidget(list_label)
        
        # Button Toolbar - Only Refresh
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        self.btn_refresh = QPushButton(" Refresh")
        self.btn_refresh.setIcon(QIcon(get_resource_path("desktop_ui/assets/images/reload.png")))
        self.btn_refresh.setIconSize(QSize(18, 18))
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                font-weight: 600;
                font-size: 13px;
                border-radius: 6px;
                padding: 10px 20px;
                min-width: 120px;
                border: none;
            }
            QPushButton:hover { background-color: #2563eb; }
        """)
        self.btn_refresh.clicked.connect(self._refresh_all)

        button_layout.addWidget(self.btn_refresh)
        left_panel.addLayout(button_layout)
        
        self.camera_list = QListWidget()
        self.camera_list.setStyleSheet("""
            QListWidget {
                border: 1px solid #e5e7eb;
                border-radius: 8px;
                background: white;
                padding: 4px;
            }
            QListWidget::item {
                padding: 4px;
                border-radius: 6px;
                margin-bottom: 4px;
                border: none;
            }
            QListWidget::item:selected {
                background: #3b82f6;
                color: white;
            }
            QListWidget::item:hover {
                background: #eff6ff;
            }
        """)
        self.camera_list.itemClicked.connect(self._select_camera)
        left_panel.addWidget(self.camera_list)

        body.addLayout(left_panel, 2)

        # CENTER: Video + Status
        center_panel = QVBoxLayout()
        center_panel.setSpacing(12)
        
        # Video container
        self.video_label = VideoLabel()
        center_panel.addWidget(self.video_label, 1)
        
        # Status panel
        self.status_panel = CurrentStatusPanel()
        center_panel.addWidget(self.status_panel, 0)

        body.addLayout(center_panel, 8)

        main.addLayout(body)

    def _load_cameras(self):
        """Load camera list from backend"""
        try:
            # Preserve current selection
            previous_id = self.current_camera_id
            
            r = requests.get(f"{BACKEND_URL}/api/cameras?status=active", timeout=5)
            r.raise_for_status()
            payload = r.json()

            self.cameras = payload.get("data", [])
            self.camera_list.clear()
            self.camera_widgets.clear()

            target_row = 0
            for i, cam in enumerate(self.cameras):
                camera_id = cam['camera_id']
                camera_name = cam['name']
                
                # Check if this was our previous camera
                if camera_id == previous_id:
                    target_row = i

                widget = CameraListItem(camera_id, camera_name)
                self.camera_widgets[camera_id] = widget
                
                item = QListWidgetItem(self.camera_list)
                item.setSizeHint(widget.sizeHint())
                self.camera_list.addItem(item)
                self.camera_list.setItemWidget(item, widget)

            if self.cameras:
                # Re-select the previous camera or default to first
                self.camera_list.setCurrentRow(target_row)
                self._select_camera(self.camera_list.item(target_row))

        except Exception as e:
            print(f"[LiveMonitor] Failed to load cameras: {e}")

    def _refresh_all(self):
        """Refresh cameras and status panel based on current filters"""
        # Reload camera list
        self._load_cameras()
        
        # Clear and reload status panel for current camera
        if self.current_camera_id:
            self.status_panel.clear_history()
            self.status_panel.load_violations_history(self.current_camera_id)


    def _select_camera(self, item):

        """Switch to selected camera"""
        idx = self.camera_list.currentRow()
        if idx < 0:
            return

        camera = self.cameras[idx]
        camera_id = camera['camera_id']

        if camera_id == self.current_camera_id:
            return

        if self.video_thread:
            self.video_thread.stop()
            self.video_thread = None

        self.current_camera_id = camera_id
        
        # Clear current status and load historical violations for this camera
        self.status_panel.clear_history()
        self.status_panel.load_violations_history(camera_id)

        # ✅ OPTIMIZED: Request resized stream to match UI size (max 950px)
        # This saves bandwidth and decoding time
        stream_url = f"{BACKEND_URL}/api/stream/raw/{camera_id}?width=960"
        
        self.video_thread = MJPEGStreamThread(stream_url, self)
        self.video_thread.frame_ready.connect(self._update_frame)
        self.video_thread.error.connect(self._on_stream_error)
        self.video_thread.start()

    def _update_frame(self, image: QImage):
        """Update video display with FPS overlay - optimized for low latency"""
        # ✅ CRITICAL: Process frames immediately without queuing
        # This ensures we always show the latest frame
        self.video_label.set_frame(image, self.current_fps)

    def _on_stream_error(self, error_msg: str):
        """Handle stream errors"""
        self.video_label.setText(f"⚠️ Stream Error\n{error_msg}")
        self.current_fps = 0.0

    def _refresh_fps(self):
        """Update FPS value"""
        if not self.current_camera_id:
            return

        try:
            r = requests.get(f"{BACKEND_URL}/api/cameras/performance", timeout=2)
            if r.status_code == 200:
                fps_data = r.json()["decode_fps"]
                self.current_fps = fps_data.get(self.current_camera_id, 0.0)
            else:
                self.current_fps = 0.0
                
        except Exception:
            self.current_fps = 0.0

    def _refresh_live_status(self):
        """
        ✅ UPDATED: Fetch and add live detections to scrollable history
        """
        if not self.current_camera_id:
            return

        try:
            r = requests.get(
                f"{BACKEND_URL}/api/cameras/{self.current_camera_id}/live_status",
                timeout=2
            )

            # Update Night Mode Status (Global) - Logic preserved on backend, UI label removed
            # status_r = requests.get(f"{BACKEND_URL}/api/settings/night_mode/status", timeout=1)

            if r.status_code != 200:
                print(f"⚠️ Status endpoint returned {r.status_code}")
                self.video_label.set_person_count(0)
                return

            payload = r.json()
            
            if not payload.get("success"):
                print(f"⚠️ Status endpoint error: {payload.get('error', 'Unknown')}")
                self.video_label.set_person_count(0)
                return

            data = payload.get("data", {})
            
            # Extract history (list) and current count (int)
            history = data.get("history", [])
            current_count = data.get("current_count", 0)
            
            # Update person count - shows ONLY persons in frame right now
            self.video_label.set_person_count(current_count)
            
            # Add new detections to history log
            if history:
                print(f"📊 Live status for {self.current_camera_id}: {current_count} in frame, {len(history)} total recent")
                self.status_panel.add_status(history, camera_id=self.current_camera_id)

        except requests.exceptions.Timeout:
            print(f"⚠️ Timeout fetching status for {self.current_camera_id}")
            self.video_label.set_person_count(0)
        except Exception as e:
            print(f"❌ Status refresh error: {e}")
            self.video_label.set_person_count(0)
            import traceback
            traceback.print_exc()
    def _refresh_recent_violations(self):
        """
        Polls the DB every second for violations logged in the last 60 seconds.
        This ensures the Active Detections panel auto-updates even when persons
        are no longer actively in frame (e.g., they walked through and left).
        Runs in a background thread to avoid blocking the UI.
        """
        if not self.current_camera_id:
            return

        camera_id = self.current_camera_id

        def _fetch():
            try:
                r = requests.get(
                    f"{BACKEND_URL}/api/cameras/{camera_id}/recent_violations",
                    params={"seconds": 60},
                    timeout=2
                )
                if r.status_code == 200:
                    payload = r.json()
                    if payload.get("success"):
                        violations = payload.get("data", [])
                        if violations:
                            # Emit signal to update panel on the main thread
                            self.recent_violations_ready.emit(violations)
            except Exception:
                pass  # Silent fail — this is a background poll

        import threading
        threading.Thread(target=_fetch, daemon=True).start()

    def _apply_recent_violations(self, violations):
        """Called on main thread to add recent DB violations to the panel."""
        if self.status_panel and violations:
            self.status_panel.add_status(violations, camera_id=self.current_camera_id)


    def _check_camera_violations(self):
        """
        Check for violations and update red dot indicators on camera list items.
        """
        global_fire_active = False
        global_fire_msg = ""
        
        for camera_id, widget in self.camera_widgets.items():
            try:
                r = requests.get(
                    f"{BACKEND_URL}/api/cameras/{camera_id}/live_status",
                    timeout=1
                )
                
                if not r.ok:
                    continue

                payload = r.json()
                if not payload.get("success"):
                    continue

                data_dict = payload.get("data", {})
                history = data_dict.get("history", [])
                
                # Filter for very recent detections to determine live violation status
                now_ts = time.time()
                recent_history = [
                    item for item in history 
                    if now_ts - item.get("last_seen", 0) < 8.0  # Increased margin
                ]

                # Check for fire or fall emergencies
                for item in recent_history:
                    log_type = item.get("log_type", "")
                    
                    if log_type in ["fire_violation", "fire_smoke_alert", "fall_violation", "fall_detection"]:
                        global_fire_active = True
                        zone = item.get("zone_name") or item.get("zone") or item.get("location") or "Unknown Zone"
                        cam_name = getattr(widget, "camera_name", camera_id)
                        
                        if log_type in ["fire_violation", "fire_smoke_alert"]:
                            cat = item.get("fire_category") or item.get("category") or ("smoke" if "smoke" in str(log_type).lower() else "FIRE/SMOKE")
                            cat = str(cat).upper()
                            global_fire_msg = f"🔥 {cat} DETECTED (ZONE: {zone}, CAMERA: {cam_name}) — EVACUATE IMMEDIATELY 🔥"
                        else:
                            global_fire_msg = f"🆘 EMERGENCY: PERSON LYING ON GROUND DETECTED (ZONE: {zone}, CAMERA: {cam_name}) — IMMEDIATE ASSISTANCE REQUIRED 🆘"
                            
                        break # Got an emergency message, can stop looking at history for emergencies
                        
                # ✅ Check if ANY person has missing PPE OR is a night mode violation OR is fire OR is fall
                has_violations = any(
                    len(item.get("missing_ppe", [])) > 0
                    or item.get("log_type") in ["night_mode_violation", "fire_violation", "fire_smoke_alert", "fall_violation", "fall_detection"]
                    for item in recent_history
                )

                widget.set_violation_status(has_violations)
                
            except Exception as e:
                # Don't clear state on error, just log
                print(f"⚠️ Violation check error for {camera_id}: {e}")
                continue
                
        if self.status_panel:
            self.status_panel.set_global_fire(global_fire_active, global_fire_msg)



    def closeEvent(self, event):
        """Cleanup on close"""
        self.fps_timer.stop()
        self.status_timer.stop()
        self.violation_timer.stop()
        
        if self.video_thread:
            self.video_thread.stop()
        
        event.accept()