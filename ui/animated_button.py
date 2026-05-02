from PySide6.QtWidgets import QPushButton
from PySide6.QtCore import QVariantAnimation, QEvent
from PySide6.QtGui import QColor

class AnimatedTableButton(QPushButton):
    """
    A specific button for table row actions that features a 120ms 
    hardware-accelerated color fade on hover, overriding standard QSS.
    Theme: 'teal' (Rename), 'blue' (Re-train), 'red' (Delete)
    """
    def __init__(self, text, theme="red", parent=None):
        super().__init__(text, parent)
        self.theme = theme
        
        # Determine colors based on theme
        if self.theme == "red":
            self.base_col = QColor(185, 28, 28, 45)       # rgba(185,28,28,0.18) approx
            self.hover_col = QColor(220, 38, 38, 120)     # brighter red
            self.text_col = "#F87171"
            self.border_str = "rgba(239,68,68,0.3)"
        elif self.theme == "teal":
            self.base_col = QColor(11, 156, 168, 30)
            self.hover_col = QColor(27, 198, 212, 100)
            self.text_col = "#1BC6D4"
            self.border_str = "rgba(27,198,212,0.3)"
        elif self.theme == "blue":
            self.base_col = QColor(37, 99, 235, 30)
            self.hover_col = QColor(59, 130, 246, 100)
            self.text_col = "#60A5FA"
            self.border_str = "rgba(59,130,246,0.3)"
            
        self.current_bg = QColor(self.base_col)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(120) # 120ms fade
        self._anim.valueChanged.connect(self._update_color)
        
        self.setFixedHeight(32)
        self._apply_style()

    def _apply_style(self):
        bg = f"rgba({self.current_bg.red()}, {self.current_bg.green()}, {self.current_bg.blue()}, {self.current_bg.alpha()})"
        
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {self.text_col};
                border: 1px solid {self.border_str};
                border-radius: 6px;
                font-size: 11px;
                font-weight: 700;
                padding: 0 10px;
            }}
            QPushButton:pressed {{
                padding-top: 1px;
                background-color: rgba({self.base_col.red()}, {self.base_col.green()}, {self.base_col.blue()}, 150);
            }}
        """)

    def _update_color(self, color):
        self.current_bg = color
        self._apply_style()

    def enterEvent(self, event):
        self._anim.stop()
        self._anim.setStartValue(self.current_bg)
        self._anim.setEndValue(self.hover_col)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._anim.stop()
        self._anim.setStartValue(self.current_bg)
        self._anim.setEndValue(self.base_col)
        self._anim.start()
        super().leaveEvent(event)
