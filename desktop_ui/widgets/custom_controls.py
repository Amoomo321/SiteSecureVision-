from PyQt6.QtWidgets import QLabel, QAbstractButton, QComboBox
from PyQt6.QtCore import Qt, QPropertyAnimation, pyqtProperty, QEasingCurve, QPoint, pyqtSignal, QRect
from PyQt6.QtGui import QColor, QPainter, QBrush, QPen

class CustomComboBox(QComboBox):
    """QComboBox that ignores mouse wheel events and uses custom styling"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet("""
            QComboBox {
                padding: 8px 12px;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                background: white;
                font-size: 13px;
                color: #374151;
            }
            QComboBox:hover {
                border: 1px solid #9ca3af;
                background-color: #f9fafb;
            }
            QComboBox:focus {
                border: 1px solid #3b82f6;
                outline: none;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 0px;
                border: none;
                background: transparent;
            }
            QComboBox::down-arrow {
                image: none;
                border: none;
            }
        """)

    def wheelEvent(self, event):
        # Disable scroll-to-change behavior
        event.ignore()

    def paintEvent(self, event):
        # First call base paint for internal logic
        super().paintEvent(event)
        
        # Now paint our custom triangle icon on the right
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        w = self.width()
        h = self.height()
        
        # Triangle dimensions
        tw = 10
        th = 6
        
        # Position (aligned right)
        tx = w - 20
        ty = (h - th) // 2
        
        p.setBrush(QBrush(QColor("#000000"))) # Pure black triangle
        p.setPen(Qt.PenStyle.NoPen)
        
        from PyQt6.QtGui import QPolygon
        triangle = QPolygon([
            QPoint(tx, ty),
            QPoint(tx + tw, ty),
            QPoint(tx + tw // 2, ty + th)
        ])
        p.drawPolygon(triangle)


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent=None, track_radius=10, thumb_radius=8):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(track_radius * 4, track_radius * 2)

        self._track_radius = track_radius
        self._thumb_radius = thumb_radius
        self._thumb_pos = track_radius
        self._track_color = QColor("#e5e7eb")
        self._active_color = QColor("#3b82f6") # Blue
        self._thumb_color = QColor("white")

        self.animation = QPropertyAnimation(self, b"thumb_pos", self)
        self.animation.setDuration(200)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutCubic)

    @pyqtProperty(int)
    def thumb_pos(self):
        return self._thumb_pos

    @thumb_pos.setter
    def thumb_pos(self, pos):
        self._thumb_pos = pos
        self.update()

    def setChecked(self, checked):
        super().setChecked(checked)
        self.animation.stop()
        self._thumb_pos = 3 * self._track_radius if checked else self._track_radius
        self.update()

    def nextCheckState(self):
        super().nextCheckState()
        self.animation.stop()
        if self.isChecked():
            self.animation.setStartValue(self._thumb_pos)
            self.animation.setEndValue(3 * self._track_radius)
        else:
            self.animation.setStartValue(self._thumb_pos)
            self.animation.setEndValue(self._track_radius)
        self.animation.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw track
        curr_track_color = self._active_color if self.isChecked() else self._track_color
        p.setBrush(QBrush(curr_track_color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(0, 0, self.width(), self.height(), self._track_radius, self._track_radius)

        # Draw thumb
        p.setBrush(QBrush(self._thumb_color))
        p.drawEllipse(QPoint(self._thumb_pos, self._track_radius), self._thumb_radius, self._thumb_radius)


class CustomIconLabel(QLabel):
    """Clickable icon label with custom QPainter drawing for premium Material icons"""
    clicked = pyqtSignal()

    def __init__(self, icon_name, tooltip="", color="#6b7280", hover_color="#3b82f6", parent=None):
        super().__init__("", parent)
        self.icon_name = icon_name
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._color = QColor(color)
        self._hover_color = QColor(hover_color)
        self._current_color = self._color
        self.setFixedSize(24, 24)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def enterEvent(self, event):
        self._current_color = self._hover_color
        self.update()

    def leaveEvent(self, event):
        self._current_color = self._color
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Center the icon in the 24x24 area with more breathing room
        rect = self.rect().adjusted(4, 4, -4, -4)
        color = self._current_color
        
        if self.icon_name == "edit_square":
            # Draw Material 'edit_square' icon
            pen = QPen(color, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            
            p.drawPolyline([
                QPoint(rect.left(), rect.top() + rect.height()//3),
                QPoint(rect.left(), rect.top()),
                QPoint(rect.right() - rect.width()//3, rect.top()),
            ])
            p.drawPolyline([
                QPoint(rect.right(), rect.top() + rect.height()//3),
                QPoint(rect.right(), rect.bottom()),
                QPoint(rect.left(), rect.bottom()),
                QPoint(rect.left(), rect.top() + rect.height()//3)
            ])
            p.drawLine(rect.left() + 4, rect.bottom() - 4, rect.right() - 2, rect.top() + 2)
            
        elif self.icon_name == "delete":
            # Draw Material 'delete' icon (Trash can)
            pen = QPen(color, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            
            p.drawLine(rect.left(), rect.top() + 4, rect.right(), rect.top() + 4)
            p.drawRect(rect.center().x() - 4, rect.top(), 8, 4)
            
            p.drawPolyline([
                QPoint(rect.left() + 3, rect.top() + 4),
                QPoint(rect.left() + 3, rect.bottom()),
                QPoint(rect.right() - 3, rect.bottom()),
                QPoint(rect.right() - 3, rect.top() + 4)
            ])
            
            p.drawLine(rect.center().x(), rect.top() + 8, rect.center().x(), rect.bottom() - 3)
            p.drawLine(rect.left() + 7, rect.top() + 8, rect.left() + 7, rect.bottom() - 3)
            p.drawLine(rect.right() - 7, rect.top() + 8, rect.right() - 7, rect.bottom() - 3)

        elif self.icon_name == "visibility":
            # Draw Material 'visibility' icon (Eye)
            pen = QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            
            # Draw eye shape (two arcs)
            eye_rect = rect.adjusted(0, 2, 0, -2)
            p.drawArc(eye_rect, 35 * 16, 110 * 16)
            p.drawArc(eye_rect, 215 * 16, 110 * 16)
            
            # Draw pupil
            p.setBrush(QBrush(color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(rect.center(), 3, 3)

        elif self.icon_name == "monitor_eye":
            # Draw Monitor with Eye and Zigzag (Matching user request)
            pen = QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            
            # 1. Main Monitor Frame (leaving space for dot at top right)
            monitor_rect = rect.adjusted(0, 2, -2, -3)
            p.drawRect(monitor_rect)
            
            # 2. Stand
            stand_x = monitor_rect.center().x()
            p.drawLine(stand_x, monitor_rect.bottom(), stand_x, rect.bottom())
            p.drawLine(stand_x - 5, rect.bottom(), stand_x + 5, rect.bottom())
            
            # 3. Eye (left side of screen)
            eye_w = monitor_rect.width() // 2 - 1
            eye_h = monitor_rect.height() // 2 - 1
            eye_rect = QRect(monitor_rect.left() + 2, monitor_rect.top() + 3, eye_w, eye_h)
            p.drawArc(eye_rect, 35 * 16, 110 * 16)
            p.drawArc(eye_rect, 215 * 16, 110 * 16)
            
            # Pupild as solid dot
            p.setBrush(QBrush(color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(eye_rect.center() + QPoint(0, 1), 2, 2)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            
            # 4. Zigzag Line (right side of screen)
            p.drawPolyline([
                QPoint(monitor_rect.center().x() + 2, monitor_rect.bottom() - 3),
                QPoint(monitor_rect.center().x() + 5, monitor_rect.center().y() + 1),
                QPoint(monitor_rect.right() - 5, monitor_rect.bottom() - 6),
                QPoint(monitor_rect.right() - 2, monitor_rect.center().y() - 1),
            ])
            
            # 5. Notification Dot (top right)
            dot_center = QPoint(rect.right() + 1, rect.top() + 1)
            p.setBrush(QBrush(color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(dot_center, 3, 3)
        else:
            super().paintEvent(event)
