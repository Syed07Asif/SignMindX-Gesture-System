"""
Floating status indicator widget for SignMind X.
Always-on-top, non-focusable bubble/panel overlay for detection status.

Context-safety guarantee:
  Window title is set to 'SignMind Status' — the existing
  context_resolver already skips windows with that title.

STRICT: No backend references. No signal emissions. Purely passive display.
"""

import math

from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QProgressBar,
    QApplication, QGraphicsDropShadowEffect, QGraphicsOpacityEffect,
)
from PySide6.QtCore import (
    Qt, Slot, QPropertyAnimation, QRect, QPoint, QSize,
    QEasingCurve, QTimer, QEvent, QVariantAnimation
)
from PySide6.QtGui import (
    QPainter, QColor, QBrush, QPen, QFont, QRadialGradient
)


# ── Design tokens ─────────────────────────────────────────────────────────────
_BG_DARK  = QColor(15, 17, 24, 240)
_CYAN     = QColor(27, 198, 212)
_GREEN    = QColor(34, 197, 94)
_RED      = QColor(239, 68, 68)
_ORANGE   = QColor(251, 146, 60)   # motion mode colour
_VIOLET   = QColor(139, 92, 246)   # chain colour
_TXT_MED  = QColor(180, 180, 190)

BUBBLE_SIZE  = 64  # Increased for neon orb feel
PANEL_W      = 270


# ─────────────────────────────────────────────────────────────────────────────
# Bubble widget (Neon Orb)
# ─────────────────────────────────────────────────────────────────────────────
class _BubbleWidget(QWidget):
    """
    Custom-painted circular bubble. Neon Orb mode.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(BUBBLE_SIZE, BUBBLE_SIZE)
        self.setAttribute(Qt.WA_TranslucentBackground)

        # Normal state
        self._dot_color   = QColor("#3D3D3D")
        self._dot_alpha   = 255
        self._center_text = "—"

        # Chain state
        self._chain_active = False
        self._chain_steps  = 0
        self._chain_max    = 4
        self._chain_status = ""

        # Motion state
        self._motion_mode      = False
        self._motion_direction = ""

        # Flash ring
        self._flash_alpha    = 0
        self._flash_color    = _CYAN
        self._flash_timer    = QTimer(self)
        self._flash_timer.setInterval(28)
        self._flash_timer.timeout.connect(self._fade_flash)
        
        # Hover Scale
        self._hover_scale = 1.0
        self._scale_anim = QVariantAnimation(self)
        self._scale_anim.setDuration(150)
        self._scale_anim.valueChanged.connect(self._update_scale)

    def enterEvent(self, event):
        self._scale_anim.setStartValue(self._hover_scale)
        self._scale_anim.setEndValue(1.08)
        self._scale_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._scale_anim.setStartValue(self._hover_scale)
        self._scale_anim.setEndValue(1.0)
        self._scale_anim.start()
        super().leaveEvent(event)
        
    def _update_scale(self, v):
        self._hover_scale = v
        self.update()

    def set_dot_color(self, c: QColor):
        self._dot_color = c; self.update()

    def set_dot_alpha(self, a: int):
        self._dot_alpha = a; self.update()

    def set_center_text(self, t: str):
        self._center_text = t; self.update()

    def set_chain_mode(self, active: bool, steps: int, status: str, max_hint: int = 4):
        self._chain_active = active
        self._chain_steps  = steps
        self._chain_status = status
        self._chain_max    = max(steps, max_hint)
        if active and steps > 0:
            self._flash(_CYAN)
        self.update()

    def set_motion_direction(self, direction: str):
        self._motion_direction = direction
        self._flash(_ORANGE)
        self.update()

    def set_motion_mode(self, active: bool):
        self._motion_mode = active
        if not active:
            self._motion_direction = ""
        self.update()

    def _flash(self, color: QColor):
        self._flash_color = color
        self._flash_alpha = 230
        if not self._flash_timer.isActive():
            self._flash_timer.start()

    def _fade_flash(self):
        self._flash_alpha = max(0, self._flash_alpha - 13)
        self.update()
        if self._flash_alpha == 0:
            self._flash_timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        cx = BUBBLE_SIZE / 2
        cy = BUBBLE_SIZE / 2
        
        # Apply hover scale transform
        p.translate(cx, cy)
        p.scale(self._hover_scale, self._hover_scale)
        p.translate(-cx, -cy)

        border_col = _ORANGE if self._motion_mode else (_VIOLET if self._chain_active else _CYAN)
        if hasattr(self, '_detecting') and not getattr(self, '_detecting', False) and not self._motion_mode and not self._chain_active:
             border_col = _CYAN  # Idle dark cyan

        # Ambient breathing neon orb glow
        grad = QRadialGradient(cx, cy, BUBBLE_SIZE/2 - 2)
        bc = QColor(border_col)
        bc.setAlpha(int(self._dot_alpha * 0.25)) # Soft glow using alpha from pulse
        grad.setColorAt(0, bc)
        bc.setAlpha(0)
        grad.setColorAt(1, bc)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawEllipse(2, 2, BUBBLE_SIZE - 4, BUBBLE_SIZE - 4)

        # Main fill
        p.setBrush(QBrush(_BG_DARK))
        p.drawEllipse(8, 8, BUBBLE_SIZE - 16, BUBBLE_SIZE - 16)

        # Border
        if self._chain_active and self._chain_steps > 0:
            self._paint_chain_arc(p)
        else:
            pen_c = QColor(border_col)
            pen_c.setAlpha(120)
            p.setPen(QPen(pen_c, 2.0))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(8, 8, BUBBLE_SIZE - 16, BUBBLE_SIZE - 16)

        # Flash glow ring
        if self._flash_alpha > 0:
            fc = QColor(self._flash_color); fc.setAlpha(self._flash_alpha)
            p.setPen(QPen(fc, 3.0)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(6, 6, BUBBLE_SIZE - 12, BUBBLE_SIZE - 12)

        # Inner content
        if self._motion_mode:
            self._paint_motion(p, cx, cy)
        elif self._chain_active:
            self._paint_chain_text(p, cx, cy)
        else:
            # Center text for normal mode
            p.setPen(QPen(QColor(220, 220, 230)))
            p.setFont(QFont("Segoe UI", 10, QFont.Bold))
            p.drawText(0, 0, BUBBLE_SIZE, BUBBLE_SIZE, Qt.AlignCenter,
                       self._center_text[:3])
            
            # small dot indicator above center
            dc = QColor(self._dot_color)
            dc.setAlpha(max(100, self._dot_alpha)) # Never fully invisible
            
            # Halo for the dot
            halo = QColor(dc)
            halo.setAlpha(int(dc.alpha() * 0.4))
            p.setBrush(halo)
            p.setPen(Qt.NoPen)
            p.drawEllipse(cx - 5, cy - 18, 10, 10)
            
            p.setBrush(dc)
            p.drawEllipse(cx - 3, cy - 16, 6, 6)

        p.end()

    def _paint_chain_arc(self, p: QPainter):
        col = _GREEN if self._chain_status == "completed" else \
              _RED   if self._chain_status == "invalid"   else _VIOLET
        rect = QRect(8, 8, BUBBLE_SIZE - 16, BUBBLE_SIZE - 16)
        
        track = QColor(255, 255, 255, 18)
        p.setPen(QPen(track, 3.0, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(rect, 90 * 16, -360 * 16)

        gap = 8
        seg = max((360 / self._chain_max) - gap, 4)
        for i in range(self._chain_steps):
            start = 90 - i * (360 / self._chain_max)
            sc = QColor(col)
            sc.setAlpha(255 if i == self._chain_steps - 1 else 180)
            pw = 3.5 if i == self._chain_steps - 1 else 2.8
            p.setPen(QPen(sc, pw, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, int(start * 16), -int(seg * 16))

    def _paint_chain_text(self, p: QPainter, cx, cy):
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        if self._chain_status == "completed":
            p.setPen(QPen(_GREEN))
            p.drawText(0, 0, BUBBLE_SIZE, BUBBLE_SIZE, Qt.AlignCenter, "✓")
        elif self._chain_status == "invalid":
            p.setPen(QPen(_RED))
            p.drawText(0, 0, BUBBLE_SIZE, BUBBLE_SIZE, Qt.AlignCenter, "✕")
        else:
            p.setPen(QPen(_VIOLET))
            p.drawText(0, 0, BUBBLE_SIZE, BUBBLE_SIZE, Qt.AlignCenter,
                       f"{self._chain_steps}→")

    def _paint_motion(self, p: QPainter, cx, cy):
        arrows = {"UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→"}
        arrow = arrows.get(self._motion_direction, "⦿")
        p.setPen(Qt.NoPen)
        glow = QColor(_ORANGE); glow.setAlpha(40)
        p.setBrush(glow)
        p.drawEllipse(cx - 16, cy - 16, 32, 32)
        p.setPen(QPen(_ORANGE))
        p.setFont(QFont("Segoe UI", 18, QFont.Bold))
        p.drawText(0, 0, BUBBLE_SIZE, BUBBLE_SIZE, Qt.AlignCenter, arrow)


# ─────────────────────────────────────────────────────────────────────────────
# Panel widget (Neon Strict Layout)
# ─────────────────────────────────────────────────────────────────────────────
class _PanelWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(PANEL_W)
        self.setAttribute(Qt.WA_TranslucentBackground)

        # Base Shadow
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(24)
        self._shadow.setColor(QColor(27, 198, 212, 40)) # Soft teal glow
        self._shadow.setOffset(0, 4)
        self.setGraphicsEffect(self._shadow)
        
        self._build_layout()

    def _build_layout(self):
        # Strict vertical stack
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(16, 12, 16, 12)  # Strict constraints
        self.layout.setSpacing(8)

        # --- Row 1: Detection Status ---
        self.detection_label = QLabel("● Detection: Stopped")
        self.detection_label.setStyleSheet(
            "color: #EF4444; font-size: 13px; font-weight: 700; "
            "background: transparent; border: none; letter-spacing: 0.5px;"
        )
        self.layout.addWidget(self.detection_label)

        # --- Row 2: Context Row ---
        self.context_label = QLabel("Context: GLOBAL")
        self.context_label.setStyleSheet(
            "color: #1BC6D4; font-size: 11px; font-weight: 600; text-transform: uppercase;"
            "background: transparent; border: none; letter-spacing: 0.8px;"
        )
        self.layout.addWidget(self.context_label)

        # --- Row 3: Gesture/Chain/Motion Layer ---
        # Container to hold dynamic view (only one visible at a time)
        self.dynamic_container = QWidget()
        self.dynamic_container.setStyleSheet("background: transparent;")
        dyn_layout = QVBoxLayout(self.dynamic_container)
        dyn_layout.setContentsMargins(0, 0, 0, 0)
        dyn_layout.setSpacing(4)
        self.layout.addWidget(self.dynamic_container)
        
        # 3a. Gesture View
        self.gesture_view = QWidget()
        gv_layout = QVBoxLayout(self.gesture_view)
        gv_layout.setContentsMargins(0,0,0,0)
        
        self.gesture_label = QLabel("—")
        self.gesture_label.setWordWrap(True)
        self.gesture_label.setStyleSheet("""
            color: #FFFFFF; font-size: 15px; font-weight: 800;
            background: rgba(255,255,255,0.03);
            border-bottom: 2px solid transparent; 
            padding: 6px 10px; border-radius: 6px;
        """)
        gv_layout.addWidget(self.gesture_label)
        dyn_layout.addWidget(self.gesture_view)
        
        # 3b. Chain View
        self.chain_view = QWidget()
        cv_layout = QVBoxLayout(self.chain_view)
        cv_layout.setContentsMargins(0,0,0,0)
        cv_layout.setSpacing(4)
        
        chain_header = QLabel("⛓  CHAIN IN PROGRESS")
        chain_header.setStyleSheet(
            "color: #A78BFA; font-size: 10px; font-weight: 800; "
            "background: transparent; letter-spacing: 1px;"
        )
        cv_layout.addWidget(chain_header)
        self.chain_sequence_label = QLabel("")
        self.chain_sequence_label.setWordWrap(True)
        self.chain_sequence_label.setStyleSheet("""
            color: #DDD6FE; font-size: 12px; font-weight: 700;
            background: rgba(139, 92, 246, 0.15);
            border: 1px solid rgba(139, 92, 246, 0.5);
            border-radius: 6px; padding: 6px 10px;
        """)
        cv_layout.addWidget(self.chain_sequence_label)
        dyn_layout.addWidget(self.chain_view)
        self.chain_view.hide()
        
        # 3c. Motion View
        self.motion_view = QWidget()
        mv_layout = QHBoxLayout(self.motion_view)
        mv_layout.setContentsMargins(0,0,0,0)
        mv_layout.setSpacing(8)
        self.motion_arrow_label = QLabel("→")
        self.motion_arrow_label.setStyleSheet("color: #FB923C; font-size: 24px; font-weight: 900;")
        mv_layout.addWidget(self.motion_arrow_label)
        self.motion_dir_label = QLabel("RIGHT")
        self.motion_dir_label.setStyleSheet("""
            color: #FB923C; font-size: 13px; font-weight: 800;
            background: rgba(251, 146, 60, 0.18);
            border: 1px solid rgba(251, 146, 60, 0.5);
            border-radius: 6px; padding: 6px 12px;
        """)
        mv_layout.addWidget(self.motion_dir_label)
        mv_layout.addStretch()
        dyn_layout.addWidget(self.motion_view)
        self.motion_view.hide()

        # --- Row 4: Confidence Bar (Neon Core) ---
        self.conf_bar = QProgressBar()
        self.conf_bar.setFixedHeight(8)
        self.conf_bar.setTextVisible(False)
        self.conf_bar.setRange(0, 100)
        self.conf_bar.setValue(0)
        
        # Animated value for smooth progress
        self._conf_anim = QPropertyAnimation(self.conf_bar, b"value")
        self._conf_anim.setDuration(150)
        self._conf_anim.setEasingCurve(QEasingCurve.OutCubic)
        
        # Styling handled in update function
        self.layout.addWidget(self.conf_bar)

        # --- Row 5: Confidence % Text ---
        self.confidence_label = QLabel("Waiting...")
        self.confidence_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.confidence_label.setStyleSheet(
            "color: #888899; font-size: 11px; font-weight: 600;"
        )
        self.layout.addWidget(self.confidence_label)
        
        # Gest fade animation
        self._gest_eff = QGraphicsOpacityEffect(self.gesture_label)
        self.gesture_label.setGraphicsEffect(self._gest_eff)
        self._gest_anim = QPropertyAnimation(self._gest_eff, b"opacity")
        self._gest_anim.setDuration(600)
        self._gest_anim.setStartValue(1.0)
        self._gest_anim.setEndValue(0.5)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        
        # Dark Gradient base
        grad = QRadialGradient(self.rect().width()/2, 0, self.rect().width())
        grad.setColorAt(0, QColor(36, 40, 52, 245))
        grad.setColorAt(1, _BG_DARK)
        
        p.setPen(QPen(QColor(255, 255, 255, 15), 1))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 16, 16)
        p.end()

    def trigger_gesture_glow(self, gesture_text):
        self.gesture_label.setText(gesture_text)
        # Apply glowing underline
        self.gesture_label.setStyleSheet("""
            color: #FFFFFF; font-size: 16px; font-weight: 800;
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(27,198,212,0.15), stop:1 rgba(0,0,0,0));
            border-bottom: 2px solid #1BC6D4;
            padding: 6px 10px; border-radius: 6px;
        """)
        self._gest_anim.stop()
        self._gest_eff.setOpacity(1.0)
        self._gest_anim.start()
        
    def reset_gesture_glow(self):
        self.gesture_label.setStyleSheet("""
            color: #C0C0CC; font-size: 15px; font-weight: 700;
            background: rgba(255,255,255,0.02);
            border-bottom: 2px solid transparent; 
            padding: 6px 10px; border-radius: 6px;
        """)
        self._gest_anim.stop()
        self._gest_eff.setOpacity(1.0)

    def update_confidence_style(self, pct):
        if pct < 40:
            c_hex = "#F59E0B" # Amber
            bg_hex = "rgba(245, 158, 11, 0.4)"
        elif pct < 80:
            c_hex = "#1BC6D4" # Teal
            bg_hex = "rgba(27, 198, 212, 0.4)"
        else:
            c_hex = "#22D3EE" # Cyan bright
            bg_hex = "rgba(34, 211, 238, 0.6)"
            
        ss = f"""
            QProgressBar {{
                background: #1A1C23;
                border: 1px solid {bg_hex};
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c_hex}, stop:1 #FFFFFF);
                border-radius: 3px;
                width: 10px; margin: 1px;
            }}
        """
        self.conf_bar.setStyleSheet(ss)
        self.confidence_label.setStyleSheet(f"color: {c_hex}; font-size: 12px; font-weight: 700;")
        self.confidence_label.setText(f"{pct}% MATCH")


# ─────────────────────────────────────────────────────────────────────────────
# Main floating widget
# ─────────────────────────────────────────────────────────────────────────────
class FloatingStatusWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SignMind Status")

        self.setWindowFlags(
            Qt.Tool |
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.NoDropShadowWindowHint |
            Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_X11DoNotAcceptFocus, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setFocusPolicy(Qt.NoFocus)

        self._expanded        = False
        self._detecting       = False
        self._motion_mode     = False
        self._context         = "GLOBAL"
        self._chain_status    = ""

        self._dragging           = False
        self._drag_start_global  = QPoint()
        self._drag_start_win     = QPoint()
        
        self._bubble = _BubbleWidget()
        self._panel  = _PanelWidget()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._bubble)
        layout.addWidget(self._panel)
        self._panel.hide()
        
        # Initial geometry set
        self.resize(BUBBLE_SIZE, BUBBLE_SIZE)

        self._geo_anim = QPropertyAnimation(self, b"geometry")
        self._geo_anim.finished.connect(self._on_geo_anim_finished)

        self._pulse_phase = 0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(40) # 2.5s cycle (~62 steps)
        self._pulse_timer.timeout.connect(self._tick_pulse)

        self._gesture_reset_timer = QTimer(self)
        self._gesture_reset_timer.setSingleShot(True)
        self._gesture_reset_timer.setInterval(600)
        self._gesture_reset_timer.timeout.connect(self._panel.reset_gesture_glow)

        self._gesture_idle_timer = QTimer(self)
        self._gesture_idle_timer.setSingleShot(True)
        self._gesture_idle_timer.setInterval(4000)
        self._gesture_idle_timer.timeout.connect(self._clear_gesture_idle)

        self._chain_clear_timer = QTimer(self)
        self._chain_clear_timer.setSingleShot(True)
        self._chain_clear_timer.timeout.connect(self._clear_chain_display)

        self._motion_clear_timer = QTimer(self)
        self._motion_clear_timer.setSingleShot(True)
        self._motion_clear_timer.setInterval(900)
        self._motion_clear_timer.timeout.connect(self._clear_motion_display)

        self._snap_to_default()

    def _snap_to_default(self):
        screen = QApplication.primaryScreen()
        if not screen: return
        sr = screen.availableGeometry()
        self.move(sr.right() - self.width() - 24, sr.bottom() - self.height() - 24)

    def _clamp(self, pos: QPoint, w: int, h: int) -> QPoint:
        screen = QApplication.primaryScreen()
        if not screen: return pos
        sr = screen.availableGeometry()
        return QPoint(
            max(sr.left(), min(pos.x(), sr.right()  - w)),
            max(sr.top(),  min(pos.y(), sr.bottom() - h))
        )

    def _tick_pulse(self):
        self._pulse_phase = (self._pulse_phase + 1) % 63
        # Slow pulse matching ~2.5s cycle 
        # Using sine wave 160 -> 255 -> 160
        alpha = int(207 + 48 * math.sin(self._pulse_phase * 0.1))
        self._bubble.set_dot_alpha(alpha)
        # Sync dot color active state in bubble update

    def _expand_to_panel(self):
        if self._expanded: return
        self._expanded = True
        self._bubble.hide()
        self._panel.show()
        
        # Determine panel height naturally
        self._panel.adjustSize()
        pw, ph = self._panel.width(), self._panel.height()

        screen = QApplication.primaryScreen()
        sr = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        bpos = self.pos()
        tx = bpos.x() - (pw - BUBBLE_SIZE) // 2
        ty = bpos.y() - ph - 8
        tx = max(sr.left() + 4, min(tx, sr.right()  - pw - 4))
        ty = max(sr.top() + 4, ty)

        self.resize(pw, ph)
        self.move(tx, ty)

        start_rect = QRect(tx + pw//2, ty + ph, 4, 4)
        end_rect   = QRect(tx, ty, pw, ph)
        self._geo_anim.setDuration(250)
        self._geo_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._geo_anim.setStartValue(start_rect)
        self._geo_anim.setEndValue(end_rect)
        self._geo_anim.start()

    def _collapse_to_bubble(self):
        if not self._expanded: return
        self._expanded = False

        screen = QApplication.primaryScreen()
        sr = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        
        pw, ph = self.width(), self.height()

        bx = max(sr.left() + 4, min(self.pos().x() + pw//2 - BUBBLE_SIZE//2, sr.right() - BUBBLE_SIZE - 4))
        by = max(sr.top()  + 4, min(self.pos().y() + ph + 8, sr.bottom() - BUBBLE_SIZE - 4))

        self._geo_anim.setDuration(200)
        self._geo_anim.setEasingCurve(QEasingCurve.InCubic)
        self._geo_anim.setStartValue(self.geometry())
        self._geo_anim.setEndValue(QRect(bx, by, BUBBLE_SIZE, BUBBLE_SIZE))
        self._geo_anim.start()

    def _on_geo_anim_finished(self):
        if not self._expanded:
            self._panel.hide()
            self._bubble.show()
            self.resize(BUBBLE_SIZE, BUBBLE_SIZE)
        else:
            self.resize(self._panel.width(), self._panel.height())

    def event(self, e):
        if e.type() in (QEvent.WindowActivate, QEvent.FocusIn):
            return True
        return super().event(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_start_global = e.globalPos()
            self._drag_start_win = self.pos()
            self._dragging = False
            e.accept()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            delta = e.globalPos() - self._drag_start_global
            dist = (delta.x()**2 + delta.y()**2) ** 0.5
            if not self._dragging and dist > 6:
                self._dragging = True
            if self._dragging:
                new_pos = self._clamp(self._drag_start_win + delta, self.width(), self.height())
                self.move(new_pos)
                e.accept()
                return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            was_dragging = self._dragging
            self._dragging = False
            if not was_dragging:
                if self._expanded: self._collapse_to_bubble()
                else: self._expand_to_panel()
            e.accept()

    def showEvent(self, e):
        super().showEvent(e)
        self.clearFocus()

    def closeEvent(self, e):
        self._pulse_timer.stop()
        self._gesture_reset_timer.stop()
        self._gesture_idle_timer.stop()
        self._chain_clear_timer.stop()
        self._motion_clear_timer.stop()
        super().closeEvent(e)

    # ── Internal View Switchers ───────────────────────────────────────────────

    def _show_gesture_view(self):
        self._panel.chain_view.hide()
        self._panel.motion_view.hide()
        self._panel.gesture_view.show()
        if self._expanded:
            self.resize(PANEL_W, self._panel.sizeHint().height())

    def _show_chain_view(self):
        self._panel.gesture_view.hide()
        self._panel.motion_view.hide()
        self._panel.chain_view.show()
        if self._expanded:
            self.resize(PANEL_W, self._panel.sizeHint().height())

    def _show_motion_view(self):
        self._panel.gesture_view.hide()
        self._panel.chain_view.hide()
        self._panel.motion_view.show()
        if self._expanded:
            self.resize(PANEL_W, self._panel.sizeHint().height())

    # ── Clears ────────────────────────────────────────────────────────────────

    def _clear_gesture_idle(self):
        if not (self._chain_status in ("pending", "active")):
            self._bubble.set_center_text("—")
        self._panel.gesture_label.setText("Waiting...")
        self._panel.reset_gesture_glow()

    def _clear_chain_display(self):
        self._chain_status = ""
        self._bubble.set_chain_mode(False, 0, "")
        self._show_gesture_view()

    def _clear_motion_display(self):
        self._show_gesture_view()

    # ── Public Slots from Detection Engine ────────────────────────────────────

    @Slot(bool)
    def set_detecting(self, detecting: bool):
        self._detecting = detecting
        self._bubble._detecting = detecting
        if detecting:
            self._bubble.set_dot_color(_GREEN)
            self._panel.detection_label.setText("● Detection: Active")
            self._panel.detection_label.setStyleSheet("color: #22C55E; font-size: 13px; font-weight: 800; letter-spacing: 0.5px;")
            self._pulse_timer.start()
        else:
            self._bubble.set_dot_color(_RED)
            self._panel.detection_label.setText("● Detection: Stopped")
            self._panel.detection_label.setStyleSheet("color: #EF4444; font-size: 13px; font-weight: 800; letter-spacing: 0.5px;")
            self._pulse_timer.stop()
            self._bubble.set_dot_alpha(255)
            self._clear_chain_display()
            self._clear_motion_display()

    @Slot(str)
    def set_context(self, context: str):
        self._context = context
        self._panel.context_label.setText(f"Context: {context}")

    @Slot(str)
    def set_last_gesture(self, gesture: str):
        if not gesture: 
            return
            
        display = gesture[:3].upper()
        if not (self._chain_status in ("pending", "active")):
            self._bubble.set_center_text(display)
            self._show_gesture_view()
            
        chip_text = gesture.replace("->", " → ")
        self._panel.trigger_gesture_glow(f"  {chip_text}")
        
        self._gesture_reset_timer.start()
        self._gesture_idle_timer.start()

    @Slot(str)
    def set_motion_direction(self, direction: str):
        self._bubble.set_motion_mode(True)
        self._bubble.set_motion_direction(direction)
        
        arrows = {"UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→"}
        self._panel.motion_arrow_label.setText(arrows.get(direction, "⦿"))
        self._panel.motion_dir_label.setText(direction)
        self._show_motion_view()
        self._motion_clear_timer.start()

    @Slot(bool)
    def set_motion_mode(self, active: bool):
        self._motion_mode = active
        self._bubble.set_motion_mode(active)
        if not active:
            self._clear_motion_display()

    @Slot(str, list)
    def set_chain_status(self, status: str, sequence: list):
        self._chain_status = status
        steps = len(sequence)

        if status == "reset":
            if self._chain_status in ("completed", "invalid") and self._chain_clear_timer.isActive():
                return
            self._chain_clear_timer.stop()
            self._clear_chain_display()
            return

        self._chain_clear_timer.stop()
        chain_active = status in ("pending", "active", "completed", "invalid")
        self._bubble.set_chain_mode(chain_active, steps, status)
        
        if chain_active and steps:
            self._bubble.set_center_text(" → ".join(g[:2].upper() for g in sequence))
            self._show_chain_view()

            parts = [g[:6] for g in sequence]
            header = self._panel.chain_view.layout().itemAt(0).widget()

            if status == "completed":
                seq_text = "✅  " + "  →  ".join(parts)
                header.setText("⛓  CHAIN EXECUTED!")
                header.setStyleSheet("color: #22C55E; font-size: 10px; font-weight: 800; letter-spacing: 1px;")
                self._panel.chain_sequence_label.setStyleSheet("""
                    color: #22C55E; font-size: 13px; font-weight: 800;
                    background: rgba(34, 197, 94, 0.2);
                    border: 1px solid rgba(34, 197, 94, 0.6);
                    border-radius: 6px; padding: 6px 10px;
                """)
                self._chain_clear_timer.setInterval(1500)
                self._chain_clear_timer.start()
            elif status == "invalid":
                seq_text = "❌  CHAIN BROKEN"
                header.setText("⛓  CHAIN FAILED")
                header.setStyleSheet("color: #EF4444; font-size: 10px; font-weight: 800; letter-spacing: 1px;")
                self._panel.chain_sequence_label.setStyleSheet("""
                    color: #EF4444; font-size: 13px; font-weight: 800;
                    background: rgba(239, 68, 68, 0.15);
                    border: 1px solid rgba(239, 68, 68, 0.5);
                    border-radius: 6px; padding: 6px 10px;
                """)
                self._chain_clear_timer.setInterval(800)
                self._chain_clear_timer.start()
            else:
                seq_text = "  " + "  →  ".join(parts)
                header.setText("⛓  CHAIN IN PROGRESS")
                header.setStyleSheet("color: #A78BFA; font-size: 10px; font-weight: 800; letter-spacing: 1px;")
                self._panel.chain_sequence_label.setStyleSheet("""
                    color: #DDD6FE; font-size: 12px; font-weight: 700;
                    background: rgba(139, 92, 246, 0.15);
                    border: 1px solid rgba(139, 92, 246, 0.5);
                    border-radius: 6px; padding: 6px 10px;
                """)

            self._panel.chain_sequence_label.setText(seq_text)

    @Slot(float)
    def set_confidence(self, value: float):
        pct = int(value * 100)
        self._panel._conf_anim.setEndValue(pct)
        self._panel._conf_anim.start()
        self._panel.update_confidence_style(pct)

    def show_and_stay(self):
        self.show()
        self.raise_()

    def hide_gracefully(self):
        self._collapse_to_bubble()
        QTimer.singleShot(250, self.hide)