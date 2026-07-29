"""
Main window for SignMind X.
Orchestrates the UI, camera manager, and detection engine.
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QComboBox, QMessageBox,
    QTabWidget, QStackedWidget, QCheckBox, QSlider, QFrame,
    QGraphicsOpacityEffect, QGraphicsDropShadowEffect,
    QSystemTrayIcon, QMenu, QApplication, QStyle, QSizePolicy,
    QScroller, QScrollerProperties, QAbstractScrollArea
)
from PySide6.QtCore import (
    Slot, Signal, Qt, QPropertyAnimation, QVariantAnimation,
    QTimer, QEvent, QEasingCurve, QAbstractNativeEventFilter
)
from PySide6.QtGui import QAction, QShortcut, QKeySequence, QColor, QIcon, QFont, QFontDatabase


# ── Premium UI helper: collapsible panel ─────────────────────────────────────
class CollapsibleSection(QWidget):
    """Self-contained collapsible panel. Pure UI — no engine coupling."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)

        self._collapsed = True

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Toggle header button
        self._toggle_btn = QPushButton(f"▶  {title}")
        self._toggle_btn.setCheckable(True)
        self._toggle_btn.setChecked(False)
        self._toggle_btn.setFixedHeight(36)
        self._toggle_btn.setStyleSheet("""
            QPushButton {
                background-color: #252730;
                color: #AAAAAA;
                border: none;
                border-radius: 8px;
                padding: 0 14px;
                text-align: left;
                font-size: 12px;
                font-weight: 600;
                letter-spacing: 0.5px;
            }
            QPushButton:checked {
                color: #FFFFFF;
            }
            QPushButton:hover { background-color: #2d2f3a; }
        """)

        outer.addWidget(self._toggle_btn)

        # Content widget (hidden by default)
        self._content = QWidget()
        self._content.setVisible(False)
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(0, 8, 0, 0)
        self._content_layout.setSpacing(8)
        outer.addWidget(self._content)

        self._toggle_btn.clicked.connect(self._toggle)
        self._anim = QPropertyAnimation(self._content, b"maximumHeight")
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)

    def _toggle(self, checked: bool):
        self._collapsed = not checked
        target_h = self._content.sizeHint().height() if checked else 0
        if checked:
            self._content.setVisible(True)
            self._content.setMaximumHeight(0)
        self._anim.setStartValue(self._content.maximumHeight())
        self._anim.setEndValue(target_h)
        if not checked:
            self._anim.finished.connect(lambda: self._content.setVisible(False))
        self._toggle_btn.setText(f"{'▼' if checked else '▶'}  {self._toggle_btn.text()[2:]}")
        self._anim.start()

    def addWidget(self, widget):
        self._content_layout.addWidget(widget)

    def addLayout(self, layout):
        self._content_layout.addLayout(layout)


# ── Module-level imports needed by MainWindow ─────────────────────────────────
import os
import json

from core.camera_manager import CameraManager, CameraError
from core.detection_engine import DetectionEngine
from core.action_registry import ActionRegistry
from core.execution_worker import ExecutionWorker
from core.context_resolver import ContextActionResolver

from ui.video_widget import VideoWidget
from ui.action_builder_page import ActionBuilderPage
from ui.context_manager_page import ContextManagerPage
from ui.configuration_page import ConfigurationPage
from ui.gesture_library_page import GestureLibraryPage
from ui.training_panel import TrainingPanel
from ui.floating_status_widget import FloatingStatusWidget
from ui.contexts_page import ContextsPage
from ui.graph_view_page import GraphViewPage

import ctypes
from ctypes import wintypes

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
WM_HOTKEY = 0x0312
VK_C = 0x43

try:
    import win32gui
    import win32process
    import psutil
except ImportError:
    win32gui = None
    win32process = None
    psutil = None



class GlobalHotkeyFilter(QAbstractNativeEventFilter):
    """Wrapper to legally hook Windows API OS-level events inside PySide6."""
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, eventType, message):
        if eventType == b"windows_generic_MSG" or eventType == "windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == 1:
                print("🚀 Global Ctrl+Alt+C detected")
                self.callback()
                return True, 0
        return False, 0

# ─────────────────────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    """Main application window. Orchestrates tabs, detection and context."""

    actions_updated = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SignMind X")
        self.setMinimumSize(1200, 800)

        # ── Safe Global Font Fallback ──────────────────────────────────
        def apply_safe_global_font(app):
            families = QFontDatabase().families()
            if "Inter" in families:
                font = QFont("Inter", 13)
            elif "Segoe UI Variable" in families:
                font = QFont("Segoe UI Variable", 13)
            elif "Segoe UI" in families:
                font = QFont("Segoe UI", 13)
            else:
                font = QFont()
            app.setFont(font)
            print("[UI DEBUG] Global font applied safely.")
            
        apply_safe_global_font(QApplication.instance())

        # ── Backend engines (untouched) ────────────────────────────────
        self.capture_history: list = []
        self.action_registry = ActionRegistry()
        self.action_registry.config_changed.connect(self._on_registry_change)
        self.camera_manager = CameraManager()
        self.detection_engine = DetectionEngine()
        self.execution_worker = ExecutionWorker()
        self.context_resolver = ContextActionResolver(self.action_registry)

        # Floating overlay widget
        self.floating_widget = FloatingStatusWidget()

        # Status bar widgets always-visible
        self.status_light = QLabel()
        self.status_light.setFixedSize(12, 12)
        self.status_light.setStyleSheet("background-color: #3D3D3D; border-radius: 6px;")
        # Status dot: plain QSS color toggled on start/stop instead of effect

        self.context_badge = QLabel("Context: —")
        self.context_badge.setStyleSheet(
            "color: #555; font-size: 11px; padding: 0 8px; background: transparent; border: none;"
        )

        self.gesture_indicator = QLabel("")
        self.gesture_indicator.setStyleSheet(
            "background-color: rgba(30,32,40,0); color: transparent;"
            " border-radius: 10px; padding: 4px 12px; font-size: 11px;"
            " border: 1px solid rgba(255,255,255,0.0);"
        )

        sb = self.statusBar()
        sb.setStyleSheet(
            "QStatusBar { background: #0F1015; border-top: 1px solid #1E2030; }"
            " QStatusBar::item { border: none; }"
        )
        sb.addPermanentWidget(self.status_light)
        sb.addPermanentWidget(self.context_badge)
        sb.addPermanentWidget(self.gesture_indicator)

    # Global standardized QSS - Premium Typography & UI/UX enhancements
        QApplication.instance().setStyleSheet("""
            QWidget {
                background-color: #16171D;
                color: #E0E0E0;
                font-family: 'Inter', 'Segoe UI Variable', 'Segoe UI', Arial, sans-serif;
                font-size: 13px;
                font-weight: 400;
            }
            QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget {
                background: transparent;
                border: none;
            }
            /* Cards with soft inner shadow feel & Neon border glow */
            QGroupBox {
                background-color: #1E2128;
                border: 1px solid rgba(27,198,212,0.15); /* Slight neon teal border glow */
                border-top: 1px solid rgba(255,255,255,0.15); /* Subtly elevated lip */
                border-radius: 14px;
                padding: 16px; /* 16px inner card padding per spec */
                margin-top: 16px;
                font-size: 13px;
                font-weight: 500;
                color: #C0C0CC;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 14px;
                padding: 0 6px;
                color: #1BC6D4;
                font-size: 16px; /* Section titles: 16-18px semibold */
                font-weight: 600;
                letter-spacing: 0.5px;
            }
            
            /* Buttons Global (120ms conceptual feel via colors) */
            QPushButton {
                background-color: #252833;
                color: #C8C8D8;
                border: 1px solid rgba(255,255,255,0.09);
                border-top: 1px solid rgba(255,255,255,0.15); /* subtle 3D lip */
                border-radius: 8px;
                min-height: 40px;
                max-height: 40px;
                padding: 0 16px;
                font-size: 13px;
                font-family: 'Inter', 'Segoe UI Variable', 'Segoe UI', Arial, sans-serif;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #2D3040;
                color: #FFFFFF;
                border-color: rgba(27,198,212,0.3); /* Subtle neon glow */
            }
            QPushButton:pressed {
                background-color: #1E2030;
                color: #A0A0B0;
                border-top: 1px solid rgba(0,0,0,0.5); /* inset feel */
                padding-top: 2px; /* micro compression */
                padding-left: 1px;
            }
            QPushButton:disabled {
                color: #3D3D4A;
                background-color: #1A1C24;
                border-color: rgba(255,255,255,0.03);
            }
            
            /* Primary CTA Buttons (Glow + Shimmer) */
            QPushButton[class="primary"] {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0B9CA8, stop:1 #1BC6D4);
                color: #000000;
                border: 1px solid #28E0EE;
                border-top: 1px solid rgba(255,255,255,0.6);
                font-weight: 600;
                border-radius: 10px;
            }
            QPushButton[class="primary"]:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #10B8C8, stop:1 #3DFBFF); /* Shimmer bright shift */
                border: 1px solid #FFFFFF;
            }
            QPushButton[class="primary"]:pressed {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #09757E, stop:1 #1397A3);
                border-top: 1px solid rgba(0,0,0,0.4);
                padding-top: 2px;
                padding-left: 1px;
                color: rgba(0,0,0,0.7);
            }
            
            /* Danger Buttons */
            QPushButton[class="danger"] {
                background-color: rgba(185,28,28,0.15);
                color: #F87171;
                border: 1px solid rgba(239,68,68,0.25);
            }
            QPushButton[class="danger"]:hover {
                background-color: rgba(239,68,68,0.28);
                color: #FECACA;
                border: 1px solid rgba(239,68,68,0.6);
            }
            QPushButton[class="danger"]:pressed {
                background-color: rgba(153,27,27,0.4);
                color: #B91C1C;
                padding-top: 2px;
                padding-left: 1px;
            }

            /* Inputs and Focus Glows */
            QLineEdit, QPlainTextEdit, QTextEdit {
                background: #191B22;
                border: 1px solid rgba(255,255,255,0.07);
                border-top: 1px solid rgba(0,0,0,0.25); /* inset shadow */
                border-radius: 8px;
                padding: 0 10px;
                color: #E0E0E0;
                font-size: 13px;
                selection-background-color: rgba(27,198,212,0.4);
            }
            QLineEdit, QPlainTextEdit {
                min-height: 38px;
                max-height: 38px;
            }
            QTextEdit {
                min-height: 80px;
                padding: 8px 10px;
            }
            QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {
                border-color: rgba(255,255,255,0.15);
            }
            QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
                border: 1px solid #1BC6D4; /* Crisp teal neon focus */
                background: #1C1E2A;
            }
            QLineEdit:disabled, QPlainTextEdit:disabled {
                color: #3D3D4A;
                background: #16171D;
                border-color: rgba(255,255,255,0.02);
            }
            
            /* ComboBox */
            QComboBox {
                background: #191B22;
                border: 1px solid rgba(255,255,255,0.07);
                border-top: 1px solid rgba(0,0,0,0.25);
                border-radius: 8px;
                padding: 0 12px;
                color: #E0E0E0;
                font-size: 13px;
                min-height: 38px;
                max-height: 38px;
            }
            QComboBox:hover {
                border-color: rgba(255,255,255,0.18);
            }
            QComboBox:focus {
                border: 1px solid #1BC6D4;
                background: #1C1E2A;
            }
            QComboBox::drop-down { border: none; width: 30px; }
            QComboBox::down-arrow {
                image: none;
                width: 0; height: 0;
           
                border-left:  4px solid transparent;
                border-right: 4px solid transparent;
                border-top:   5px solid #555;
            }
            QComboBox QAbstractItemView {
                background: #1E2030;
                border: 1px solid rgba(255,255,255,0.10);
                border-radius: 8px;
                color: #E0E0E0;
                selection-background-color: rgba(27,198,212,0.2);
                outline: none;
            }
            
            /* Advanced Data Displays */
            QListWidget {
                background: #1C1E27;
                border: 1px solid rgba(255,255,255,0.07);
                border-top: 1px solid rgba(0,0,0,0.25);
                border-radius: 8px;
                outline: none;
                padding: 4px;
                font-family: 'JetBrains Mono', 'Consolas', monospace; /* Monospace table data */
                font-size: 13px;
            }
            QListWidget::item {
                padding: 8px 12px;
                border-radius: 6px;
                margin: 1px 0;
                min-height: 32px;
                border-left: 3px solid transparent; /* placeholder for selection */
            }
            QListWidget::item:hover    { background: rgba(0,0,0,0.2); } /* soft dark highlight */
            QListWidget::item:selected { 
                background: rgba(27,198,212,0.12); 
                color: #1BC6D4; 
                border-left: 3px solid #1BC6D4; /* thin teal left accent */
                border-top-left-radius: 0px;
                border-bottom-left-radius: 0px;
            }
            
            QTableWidget {
                background: #1C1E27;
                border: 1px solid rgba(255,255,255,0.07);
                border-top: 1px solid rgba(0,0,0,0.25);
                border-radius: 10px;
                gridline-color: rgba(255,255,255,0.03);
                outline: none;
                font-family: 'JetBrains Mono', 'Consolas', monospace; /* Monospace table data */
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 0 10px;
                border: none;
                border-bottom: 1px solid rgba(255,255,255,0.02);
                min-height: 42px;
            }
            QTableWidget::item:hover { 
                background: rgba(0,0,0,0.15); /* soft dark highlight */
            }
            QTableWidget::item:selected { 
                background: rgba(27,198,212,0.1); 
                color: #28E0EE; 
            }
            /* Apply the left teal accent specifically to the first column when row selected */
            QTableView::item:selected:!previous-selected {
                 border-left: 2px solid #1BC6D4;
            }
            
            QHeaderView { min-height: 44px; background: transparent; }
            QHeaderView::section {
                background: #1A1C24;
                color: #888899;
                padding: 0 10px;
                border: none;
                border-bottom: 1px solid rgba(255,255,255,0.07);
                font-family: 'Inter', 'Segoe UI Variable', 'Segoe UI', Arial, sans-serif;
                font-size: 12px;
                font-weight: 600;
                letter-spacing: 0.5px;
                min-height: 44px;
            }
            QHeaderView::section:first { border-top-left-radius: 10px; }
            QHeaderView::section:last  { border-top-right-radius: 10px; }
            
            QTabWidget::pane {
                border: 1px solid rgba(255,255,255,0.07);
                border-radius: 12px;
                background: #16171D;
                padding: 4px; /* Default inner bounds for pages */
            }
            QTabBar { margin-bottom: 12px; }
            QTabBar::tab {
                background: transparent;
                color: #555;
                padding: 8px 18px;
                margin-right: 2px;
                border: none;
                border-bottom: 2px solid transparent;
                font-family: 'Inter', 'Segoe UI Variable', 'Segoe UI', Arial, sans-serif;
                font-weight: 600;
                font-size: 14px; /* Subtitles: 14px medium */
            }
            QTabBar::tab:hover    { color: #AAA; border-bottom-color: rgba(27,198,212,0.3); }
            QTabBar::tab:selected { color: #1BC6D4; border-bottom-color: #1BC6D4; }
            
            /* Smooth custom premium scrollbar */
            QScrollBar:vertical { background: transparent; width: 6px; margin: 4px 0; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,0.12); border-radius: 3px; min-height: 24px; }
            QScrollBar::handle:vertical:hover { background: rgba(255,255,255,0.25); }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
            QScrollBar:horizontal { background: transparent; height: 6px; margin: 0 4px; }
            QScrollBar::handle:horizontal { background: rgba(255,255,255,0.12); border-radius: 3px; min-width: 24px; }
            QScrollBar::handle:horizontal:hover { background: rgba(27,198,212,0.35); }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
            QLabel { background: transparent; border: none; font-size: 12px; }
            QSpinBox {
                background: #1C1E27;
                border: 1px solid rgba(255,255,255,0.09);
                border-radius: 8px;
                padding: 0 10px;
                color: #E0E0E0;
                min-height: 38px;
                max-height: 38px;
            }
            QSpinBox:focus { border-color: rgba(27,198,212,0.6); }
            QSpinBox::up-button, QSpinBox::down-button { background: transparent; border: none; width: 18px; }
            QSlider::groove:horizontal { height: 6px; background: #2d2f3a; border-radius: 3px; }
            QSlider::handle:horizontal { background: #1BC6D4; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; }
            QSlider::sub-page:horizontal { background: #1BC6D4; border-radius: 3px; }
            QCheckBox { spacing: 8px; }
            QCheckBox::indicator { width: 16px; height: 16px; border-radius: 5px; border: 1px solid rgba(255,255,255,0.15); background: #1C1E27; }
            QCheckBox::indicator:checked { background: #1BC6D4; border-color: #1BC6D4; image: none; }
            QDialog { background: #1E2128; border-radius: 14px; }
            QDialogButtonBox QPushButton { min-width: 88px; }
            QMessageBox { background: #1E2128; }
        """)

        # Central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._animate_tab_transition)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(24)
        main_layout.addWidget(self.tabs)
        
        self.camera_stack = QStackedWidget()

        # ─────────────────────────────────────────────────────────────
        # Tab 1: Camera & Detection (Page 0)  — Premium UI layer v2
        # Detection logic / signals: UNTOUCHED
        # ─────────────────────────────────────────────────────────────
        camera_page = QWidget()
        camera_page.setStyleSheet("""
            QWidget {
                background-color: #16171D;
                color: #E0E0E0;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QLabel { font-size: 12px; }
            QSlider::groove:horizontal {
                height: 4px; background: #2d2f3a; border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #1BC6D4; width: 14px; height: 14px;
                margin: -5px 0; border-radius: 7px;
            }
            QSlider::sub-page:horizontal { background: #1BC6D4; border-radius: 2px; }
            QLineEdit {
                background: #252730; border: 1px solid #35374a;
                border-radius: 8px; padding: 6px 10px;
                color: #E0E0E0; font-size: 12px;
            }
            QLineEdit:focus { border-color: #1BC6D4; }
        """)
        camera_layout = QVBoxLayout(camera_page)
        camera_layout.setContentsMargins(24, 16, 24, 16)
        camera_layout.setSpacing(12)

        # ── HeaderBar v2 ──────────────────────────────────────────────
        header_bar = QWidget()
        header_bar.setFixedHeight(40)
        header_bar.setStyleSheet("background: transparent;")
        header_layout = QHBoxLayout(header_bar)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(10)

        # Animated status dot — drives opacity pulse when active
        self._dot_container = QWidget()
        self._dot_container.setFixedSize(22, 22)
        self._dot_container.setStyleSheet("background: transparent;")
        _dot_layout = QHBoxLayout(self._dot_container)
        _dot_layout.setContentsMargins(5, 5, 5, 5)
        self.status_light = QLabel()
        self.status_light.setFixedSize(12, 12)
        self.status_light.setStyleSheet(
            "background-color: #3D3D3D; border-radius: 6px;"
        )
        _dot_layout.addWidget(self.status_light)
        header_layout.addWidget(self._dot_container)

        # Status dot: no animation effect — plain green/gray color change on start/stop

        _app_label = QLabel("SignMind X")
        _app_label.setStyleSheet(
            "color: #555; font-size: 11px; font-weight: 600; letter-spacing: 1.5px;"
        )
        header_layout.addWidget(_app_label)
        header_layout.addStretch()

        # Right badge group: gesture + context stacked closely
        _badge_group = QWidget()
        _badge_group.setStyleSheet("background: transparent;")
        _badge_layout = QHBoxLayout(_badge_group)
        _badge_layout.setContentsMargins(0, 0, 0, 0)
        _badge_layout.setSpacing(6)

        self.gesture_indicator = QLabel("Detected: —")
        self.gesture_indicator.setStyleSheet("""
            background-color: rgba(30, 32, 40, 0.90);
            color: #999;
            border: 1px solid rgba(255,255,255,0.06);
            border-radius: 10px;
            padding: 4px 12px;
            font-size: 11px;
        """)
        _badge_layout.addWidget(self.gesture_indicator)

        self.context_badge = QLabel("Context: GLOBAL")
        self.context_badge.setStyleSheet("""
            background-color: rgba(27, 198, 212, 0.12);
            color: #1BC6D4;
            border: 1px solid rgba(27,198,212,0.28);
            border-radius: 10px;
            padding: 4px 12px;
            font-size: 11px;
            font-weight: 600;
        """)
        _badge_layout.addWidget(self.context_badge)
        header_layout.addWidget(_badge_group)
        camera_layout.addWidget(header_bar)

        # ── CameraFrameContainer — single card (no nested frames) ────
        self._cam_frame = QFrame()
        self._cam_frame.setObjectName("cam_frame")
        self._cam_frame.setStyleSheet("""
            QFrame#cam_frame {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1A1B22, stop:1 #13141A);
                border-radius: 16px;
                border: 1px solid rgba(255,255,255,0.06);
            }
        """)
        self._cam_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        # No QGraphicsEffect on camera frame — prevents QPainter corruption

        cam_frame_layout = QVBoxLayout(self._cam_frame)
        cam_frame_layout.setContentsMargins(0, 0, 0, 0)

        # VideoWidget — unchanged, only wrapped
        self.video_widget = VideoWidget()
        cam_frame_layout.addWidget(self.video_widget)
        camera_layout.addWidget(self._cam_frame, stretch=1)

        # Motion direction overlay (parented to video_widget — same as before)
        self.motion_overlay = QLabel("", self.video_widget)
        self.motion_overlay.setAlignment(Qt.AlignCenter)
        self.motion_overlay.setStyleSheet(
            "color: white; font-size: 30px; font-weight: bold;"
            " background-color: rgba(0,0,0,150); border-radius: 14px; padding: 8px 14px;"
        )
        # Motion overlay: use setVisible instead of opacity effect
        self.motion_overlay.setVisible(False)
        self._motion_overlay_timer = QTimer(self)
        self._motion_overlay_timer.setSingleShot(True)
        self._motion_overlay_timer.timeout.connect(lambda: self.motion_overlay.setVisible(False))

        # ── Floating glass overlay (top-left of video_widget) ─────────
        self.overlay_panel = QFrame(self.video_widget)
        self.overlay_panel.setObjectName("overlay_panel")
        self.overlay_panel.setStyleSheet("""
            QFrame#overlay_panel {
                background: rgba(18, 20, 28, 0.72);
                border-radius: 14px;
                border: 1px solid rgba(255,255,255,0.07);
            }
        """)
        self.overlay_panel.setFixedWidth(156)
        overlay_inner = QVBoxLayout(self.overlay_panel)
        overlay_inner.setContentsMargins(12, 10, 12, 10)
        overlay_inner.setSpacing(6)

        # Confidence label
        self.confidence_badge = QLabel("Conf: —")
        self.confidence_badge.setStyleSheet(
            "color: #666; font-size: 10px; background: transparent; border: none;"
        )
        overlay_inner.addWidget(self.confidence_badge)

        # State badge — gradient pill with drop shadow
        self.state_badge = QLabel("READY")
        self.state_badge.setAlignment(Qt.AlignCenter)
        self.state_badge.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #16A34A, stop:1 #22C55E);
            color: white;
            padding: 5px 10px;
            border-radius: 10px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.5px;
        """)
        # No QGraphicsDropShadowEffect — plain rounded QSS badge is sufficient
        overlay_inner.addWidget(self.state_badge)
        self.overlay_panel.adjustSize()
        self.overlay_panel.move(10, 10)
        self.overlay_panel.show()

        # Chain overlay — positioned BELOW the overlay_panel (which sits at y=10)
        # overlay_panel auto-sizes to ~76px tall → place chain chip at y = 10+76+6 = 92
        self.chain_overlay = QLabel("", self.video_widget)
        self.chain_overlay.setStyleSheet("""
            background-color: rgba(27, 198, 212, 0.18);
            color: #1BC6D4;
            border: 1px solid rgba(27,198,212,0.35);
            padding: 6px 12px;
            border-radius: 10px;
            font-weight: 700;
            font-size: 11px;
            letter-spacing: 0.3px;
        """)
        self._chain_overlay_x = 10
        self._chain_overlay_y = 92   # below overlay_panel (10 + ~76px + 6px gap)
        self.chain_overlay.move(self._chain_overlay_x, self._chain_overlay_y)
        self.chain_overlay.hide()

        # Detection stopped placeholder overlay (shown when idle)
        self._stopped_overlay = QLabel(self.video_widget)
        self._stopped_overlay.setAlignment(Qt.AlignCenter)
        self._stopped_overlay.setText(
            "\U0001F4F7\n\nDetection Stopped\n"
            "<span style='color:#555; font-size:10px;'>"
            "Press Start to activate gesture recognition</span>"
        )
        self._stopped_overlay.setTextFormat(Qt.RichText)
        self._stopped_overlay.setWordWrap(True)
        self._stopped_overlay.setStyleSheet("""
            color: rgba(255,255,255,0.18);
            font-size: 16px;
            font-weight: 600;
            background: transparent;
        """)
        # Use setVisible() instead of opacity effect

        def _resize_stopped_overlay():
            self._stopped_overlay.setGeometry(self.video_widget.rect())
        # Reposition on first show
        QTimer.singleShot(0, _resize_stopped_overlay)

        # ── PrimaryControls v2 ────────────────────────────────────────
        primary_row = QHBoxLayout()
        primary_row.setSpacing(10)

        # CTA pill – enhanced with glow shadow
        self.toggle_button = QPushButton("\u25b6  Start Detection")
        self.toggle_button.setCheckable(True)
        self.toggle_button.clicked.connect(self.on_toggle_camera)
        self.toggle_button.setFixedHeight(48)
        self.toggle_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.toggle_button.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0B9CA8, stop:1 #1BC6D4);
                color: white;
                border: none;
                border-radius: 24px;
                font-size: 14px;
                font-weight: 700;
                letter-spacing: 0.5px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10B8C8, stop:1 #28E0EE);
            }
            QPushButton:checked {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7F1D1D, stop:1 #DC2626);
            }
            QPushButton:checked:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #991B1B, stop:1 #EF4444);
            }
            QPushButton:pressed { padding-top: 2px; }
        """)
        primary_row.addWidget(self.toggle_button)

        # Segmented mode toggle v2 — same logic, tighter visuals
        seg_widget = QWidget()
        seg_widget.setFixedHeight(48)
        seg_widget.setFixedWidth(160)
        seg_widget.setStyleSheet(
            "background: #1E1F26; border-radius: 24px; border: 1px solid #2D2F3A;"
        )
        seg_layout = QHBoxLayout(seg_widget)
        seg_layout.setContentsMargins(4, 4, 4, 4)
        seg_layout.setSpacing(0)

        _seg_active = """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0B9CA8, stop:1 #1BC6D4);
                color: #000;
                border: none; border-radius: 20px;
                font-size: 11px; font-weight: 700;
                padding: 0 14px;
            }
        """
        _seg_inactive = """
            QPushButton {
                background: transparent; color: #555;
                border: none; border-radius: 20px;
                font-size: 11px; font-weight: 600;
                padding: 0 14px;
            }
            QPushButton:hover { color: #AAA; }
        """
        self._seg_static_btn = QPushButton("Static")
        self._seg_motion_btn = QPushButton("Motion")
        self._seg_static_btn.setStyleSheet(_seg_active)
        self._seg_motion_btn.setStyleSheet(_seg_inactive)
        seg_layout.addWidget(self._seg_static_btn)
        seg_layout.addWidget(self._seg_motion_btn)
        primary_row.addWidget(seg_widget)

        # Hidden checkbox preserves engine signal connection — untouched
        self.motion_mode_checkbox = QCheckBox()
        self.motion_mode_checkbox.setVisible(False)
        self.motion_mode_checkbox.toggled.connect(self.on_motion_mode_toggled)

        def _on_seg_static():
            self.motion_mode_checkbox.setChecked(False)
            self._seg_static_btn.setStyleSheet(_seg_active)
            self._seg_motion_btn.setStyleSheet(_seg_inactive)

        def _on_seg_motion():
            self.motion_mode_checkbox.setChecked(True)
            self._seg_motion_btn.setStyleSheet(_seg_active)
            self._seg_static_btn.setStyleSheet(_seg_inactive)

        self._seg_static_btn.clicked.connect(_on_seg_static)
        self._seg_motion_btn.clicked.connect(_on_seg_motion)
        camera_layout.addLayout(primary_row)

        # ── Restored Manual Train ────────────────────────────────────
        train_row = QHBoxLayout()
        self.capture_name_input = QLineEdit()
        self.capture_name_input.setPlaceholderText("Gesture name  (e.g. fist)")
        self.capture_name_input.textChanged.connect(self._on_capture_name_changed)
        train_row.addWidget(self.capture_name_input)
        
        self.capture_button = QPushButton("Train")
        self.capture_button.setFixedHeight(34)
        self.capture_button.setFixedWidth(80)
        self.capture_button.clicked.connect(self.on_capture_pose)
        self.capture_button.setEnabled(False)
        self.capture_button.setStyleSheet("""
            QPushButton {
                background: #1E1F26; color: #1BC6D4;
                border: 1px solid rgba(27,198,212,0.5);
                border-radius: 8px; font-size: 12px; font-weight: 600;
            }
            QPushButton:hover { background: rgba(27,198,212,0.12); }
            QPushButton:disabled { color: #333; border-color: #2A2B33; }
        """)
        train_row.addWidget(self.capture_button)
        camera_layout.addLayout(train_row)

        # Load existing UX settings (same method — untouched)
        self._load_motion_ux_settings()

        self.camera_stack.addWidget(camera_page) # Index 0

        # -------------------------------------------------------------
        # Training Panel (Page 1)
        # -------------------------------------------------------------
        self.training_panel = TrainingPanel(self.detection_engine, self.detection_engine.matcher, self)
        self.training_panel.training_cancelled.connect(self._exit_training)
        self.training_panel.training_completed.connect(self._on_training_completed)
        self.camera_stack.addWidget(self.training_panel) # Index 1
        
        self.tabs.addTab(self.camera_stack, "Camera & Detection")

        # -------------------------------------------------------------
        # Tab 2: Action Builder
        # -------------------------------------------------------------
        self.action_builder_page = ActionBuilderPage(self.action_registry)
        self.tabs.addTab(self.action_builder_page, "Action Builder")
        
        # -------------------------------------------------------------
        # Tab 3: Context Manager (Phase 3 UI)
        # -------------------------------------------------------------
        self.context_manager_page = ContextManagerPage(self.action_registry)
        self.tabs.addTab(self.context_manager_page, "Context Manager")
        
        # New Tab: Configuration Page
        self.configuration_page = ConfigurationPage(self.action_registry)
        self.tabs.addTab(self.configuration_page, "Configuration")

        # New Tab: Gesture Library (Phase 3 — Gesture Authority)
        self.gesture_library_page = GestureLibraryPage(self.action_registry)
        self.tabs.addTab(self.gesture_library_page, "Available Gestures")

        # ── New Tab: Contexts (Phase 2) ────────────────────────────────
        self.contexts_page = ContextsPage(self.action_registry)
        self.tabs.addTab(self.contexts_page, "Contexts")

        # ── New Tab: Graph View ────────────────────────────────────────
        self.graph_view_page = GraphViewPage(self.action_registry)
        self.tabs.addTab(self.graph_view_page, "Graph View")

        # Central Unified Refresh Topography (Phase 3 SEC 3)
        self.action_registry.config_changed.connect(self.route_global_refresh)
        self.actions_updated.connect(self._populate_action_combo)
        
        # Wire engine signals and tray ONCE at startup
        self._setup_signals_and_tray()
        self._register_global_hotkey()

        # Phase 2 — Decoupled Context Polling
        self.context_timer = QTimer(self)
        self.context_timer.timeout.connect(self._check_context_update_from_timer)
        self.context_timer.timeout.connect(self._push_context_to_floating)
        # Note: self.context_timer is now explicitly started within start_detection() 
        # to match the detection lifecycle natively.

        self._apply_premium_animations()

    def _apply_premium_animations(self):
        """Applies hardware-accelerated kinetic scrolling and tab transition physics."""
        # 1. Kinetic Scrolling injection across entirely built nested widgets
        for widget in QApplication.instance().allWidgets():
            if isinstance(widget, QAbstractScrollArea):
                vp = widget.viewport() # type: ignore
                QScroller.grabGesture(vp, QScroller.LeftMouseButtonGesture)
                scroller = QScroller.scroller(vp)
                props = scroller.scrollerProperties()
                props.setScrollMetric(QScrollerProperties.DecelerationFactor, 0.05)
                props.setScrollMetric(QScrollerProperties.MaximumVelocity, 0.8)
                props.setScrollMetric(QScrollerProperties.OvershootDragResistanceFactor, 0.1)
                props.setScrollMetric(QScrollerProperties.OvershootScrollTime, 0.3)
                scroller.setScrollerProperties(props)
        
        # 2. Tab Opacity Fade
        self.tabs.currentChanged.connect(self._animate_tab_change)

    @Slot(int)
    def _animate_tab_change(self, index: int):
        current_widget = self.tabs.widget(index)
        if not current_widget:
            return
            
        effect = QGraphicsOpacityEffect(current_widget)
        current_widget.setGraphicsEffect(effect)
        
        anim = QPropertyAnimation(effect, b"opacity", current_widget)
        anim.setDuration(160)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        current_widget._fade_anim = anim # Prevent GC
        anim.start(QPropertyAnimation.DeleteWhenStopped)

    @Slot(dict)
    def route_global_refresh(self, change_meta: dict):
        """Typed UI router. Routes to only the components affected by each change type.
        Only reads registry in-memory data. Never reloads JSON. Never emits config_changed."""
        change_type = change_meta.get("type", "all")
        print(f"[GLOBAL REFRESH] type={change_type}")
        try:
            if change_type == "action":
                # Actions affect: action lists, tables, and action dropdowns everywhere
                if hasattr(self.action_builder_page, "refresh_actions_list"):
                    self.action_builder_page.refresh_actions_list()
                self.configuration_page.refresh_all_tables()
                self.configuration_page.refresh_context_dropdowns()  # repopulates chain/static action combos
                self.context_manager_page.refresh_action_dropdowns()
                self.actions_updated.emit()

            elif change_type == "gesture":
                # Gesture template changes: gesture manager, dropdowns, chain builder, detection
                if hasattr(self.configuration_page, "_load_gesture_manager_table"):
                    self.configuration_page._load_gesture_manager_table()
                if hasattr(self.context_manager_page, "refresh_gesture_dropdowns"):
                    self.context_manager_page.refresh_gesture_dropdowns()
                if hasattr(self.configuration_page, "refresh_chain_builder_gestures"):
                    self.configuration_page.refresh_chain_builder_gestures()
                if hasattr(self, "gesture_library_page"):
                    self.gesture_library_page.load_table()
                if hasattr(self.detection_engine, "reload_templates"):
                    self.detection_engine.reload_templates()

            elif change_type == "static_map":
                # Static mapping changes: static maps table only
                if hasattr(self.configuration_page, "_load_static_maps"):
                    self.configuration_page._load_static_maps()

            elif change_type == "chain":
                # Chain changes: chain maps table, chain manager, chain dropdowns
                self.configuration_page._load_chain_maps()
                if hasattr(self.configuration_page, "_load_chain_manager_table"):
                    self.configuration_page._load_chain_manager_table()
                if hasattr(self.context_manager_page, "refresh_chain_dropdowns"):
                    self.context_manager_page.refresh_chain_dropdowns()

            elif change_type == "motion":
                # Motion changes: motion maps table only
                self.configuration_page._load_motion_maps()

            elif change_type == "context":
                # Context changes: all context dropdowns
                if hasattr(self.context_manager_page, "_refresh_context_dropdowns"):
                    self.context_manager_page._refresh_context_dropdowns()

            elif change_type == "capture":
                # Capture changes: captures table + reload contexts into registry memory
                if hasattr(self.configuration_page, "refresh_capture_table"):
                    self.configuration_page.refresh_capture_table()
                # Reload contexts so get_all_contexts() returns updated list
                if hasattr(self.action_registry, "load_contexts"):
                    self.action_registry.load_contexts()
                # Refresh context dropdowns in all pages
                if hasattr(self.context_manager_page, "_refresh_context_dropdowns"):
                    self.context_manager_page._refresh_context_dropdowns()
                if hasattr(self.configuration_page, "refresh_context_dropdowns"):
                    self.configuration_page.refresh_context_dropdowns()

            else:
                # Fallback: full refresh
                if hasattr(self.action_builder_page, "refresh_actions_list"):
                    self.action_builder_page.refresh_actions_list()
                if hasattr(self.context_manager_page, "refresh_action_dropdowns"):
                    self.context_manager_page.refresh_action_dropdowns()
                if hasattr(self.context_manager_page, "_refresh_context_dropdowns"):
                    self.context_manager_page._refresh_context_dropdowns()
                if hasattr(self.configuration_page, "refresh_all_tables"):
                    self.configuration_page.refresh_all_tables()
                self.actions_updated.emit()

        except RuntimeError:
            pass  # Widget destroyed during shutdown

    # Legacy alias — kept for any external callers
    def refresh_all_pages(self):
        self.route_global_refresh({"type": "all"})

    def _setup_signals_and_tray(self):
        """Wire detection engine signals, hotkeys, and system tray. Called ONCE from __init__."""
        # Connect detection engine signals
        self.detection_engine.frame_ready.connect(self.video_widget.receive_frame)
        self.detection_engine.frame_ready.connect(self._check_context_update)
        self.detection_engine.detection_stopped.connect(self.video_widget.clear_frame)
        
        # Connect gesture/motion triggers to execution
        self.detection_engine.gesture_triggered.connect(self.handle_gesture)
        self.detection_engine.motion_triggered.connect(self.handle_motion_gesture)

        # Feedback layer
        self.detection_engine.chain_status_changed.connect(self._update_chain_overlay)
        self.detection_engine.confidence_updated.connect(self._update_confidence)
        self.detection_engine.state_changed.connect(self._update_state_badge)

        # ── Floating widget (listen-only, no backend changes) ─────────────
        self.detection_engine.gesture_triggered.connect(self.floating_widget.set_last_gesture)
        self.detection_engine.confidence_updated.connect(self.floating_widget.set_confidence)
        self.detection_engine.chain_status_changed.connect(self.floating_widget.set_chain_status)
        self.detection_engine.motion_triggered.connect(self.floating_widget.set_motion_direction)
        self.motion_mode_checkbox.toggled.connect(self.floating_widget.set_motion_mode)
        
        # System hotkeys
        self.emergency_stop_shortcut = QShortcut(QKeySequence("Ctrl+Shift+X"), self)
        self.emergency_stop_shortcut.activated.connect(self._emergency_stop)
        
        self.exit_shortcut = QShortcut(QKeySequence("Ctrl+Shift+Q"), self)
        self.exit_shortcut.activated.connect(self._exit_application)
        
        # System tray — created ONCE with guard
        if not QSystemTrayIcon.isSystemTrayAvailable():
            print("System tray not available.")
            self.detection_running = False
            return

        QApplication.instance().setQuitOnLastWindowClosed(False)

        if not hasattr(self, "tray_icon"):
            self.tray_icon = QSystemTrayIcon(self)
            
            icon_path = "assets/icon.ico"
            if os.path.exists(icon_path):
                self.tray_icon.setIcon(QIcon(icon_path))
            else:
                self.tray_icon.setIcon(self.style().standardIcon(QStyle.SP_ComputerIcon))

            self.tray_menu = QMenu()
            self.action_show = QAction("Show")
            self.action_hide = QAction("Hide")
            self.action_toggle_detection = QAction("Start Detection")
            self.action_exit = QAction("Exit")

            self.tray_menu.addAction(self.action_show)
            self.tray_menu.addAction(self.action_hide)
            self.tray_menu.addSeparator()
            self.tray_menu.addAction(self.action_toggle_detection)
            self.tray_menu.addSeparator()
            self.tray_menu.addAction(self.action_exit)

            self.tray_icon.setContextMenu(self.tray_menu)

            self.action_show.triggered.connect(self.show)
            self.action_hide.triggered.connect(self.hide)
            self.action_exit.triggered.connect(self._exit_application)
            self.action_toggle_detection.triggered.connect(self._toggle_detection_from_tray)
            self.tray_icon.activated.connect(self._tray_icon_activated)
            self.tray_icon.show()

        self.detection_running = False

    @Slot()
    def _emergency_stop(self) -> None:
        """Emergency kill switch logic."""
        print("[SYSTEM] Emergency Stop Activated")
        self.stop_detection()

    @Slot(dict)
    def _handle_context_capture(self, data):
        # Prevent duplicates (same process + title)
        exists = any(
            e["process"] == data["process"] and e["title"] == data["title"]
            for e in self.capture_history
        )

        if not exists:
            self.capture_history.append(data)

            # Refresh context table safely
            if hasattr(self, "configuration_page"):
                self.configuration_page.refresh_capture_table()

        self.tray_icon.showMessage(
            "Context Captured",
            f"{data['suggested_name']}",
            QSystemTrayIcon.Information,
            2000
        )

    @Slot()
    def capture_current_context(self) -> None:
        print("[DEBUG] Ctrl+Alt+C triggered.")

        ctx_data = self.context_resolver.resolve_current_context()
        print(f"[DEBUG] Captured context: {ctx_data}")

        if not ctx_data:
            print("[DEBUG] No context detected by resolver.")
            return

        print(f"[DEBUG] Captured context: {ctx_data}")

        self.action_registry.add_website_capture(ctx_data)

        if hasattr(self, "configuration_page"):
            print("[DEBUG] Refreshing capture table UI.")
            self.configuration_page.refresh_capture_table()

        if hasattr(self, "tray_icon"):
            self.tray_icon.showMessage(
                "Context Captured",
                f"{ctx_data.get('suggested_name', 'UNKNOWN')}",
                QSystemTrayIcon.Information,
                2000
            )

    @Slot(dict)
    def _on_registry_change(self, meta: dict):
        change_type = meta.get("type")

        if change_type == "gesture":
            self.detection_engine.reload_templates()
            if hasattr(self, "gesture_library_page"):
                self.gesture_library_page.load_table()

        elif change_type == "capture":
            if hasattr(self, "configuration_page"):
                self.configuration_page.refresh_capture_table()

    @Slot()
    def _reload_configurations_global(self):
        """DEPRECATED: Replaced by native ActionRegistry.config_changed hooks in refresh_all_pages."""
        pass

    @Slot(object)
    def _check_context_update(self, frame) -> None:
        """Passive context update triggered by frame acquisition."""
        self._update_context_ui()

    @Slot()
    def _check_context_update_from_timer(self) -> None:
        """Active background context detection independent of camera."""
        self._update_context_ui()

    def _update_context_ui(self) -> None:
        """Unified internal method to refresh context badge from resolver."""
        if not getattr(self, "detection_running", False):
            return
            
        if not self.detection_engine.training_mode:
            app_name = self.context_resolver.get_active_app()
            self.context_badge.setText(f"Context: {app_name}")

    @Slot()
    def _push_context_to_floating(self) -> None:
        """Feed current resolved context to floating widget (passive, no backend touch)."""
        if not self.detection_engine.training_mode:
            app_name = self.context_resolver.get_active_app()
            self.floating_widget.set_context(app_name)

    @Slot()
    def _on_action_modified(self, data=None) -> None:
        """DEPRECATED: Hook handled via config_changed."""
        pass

    @Slot()
    def _on_context_mapping_saved(self):
        """DEPRECATED: Hook handled via config_changed."""
        pass

    def _populate_action_combo(self) -> None:
        pass

    @Slot()
    def _on_training_completed(self):
        print("[DEBUG] Training completed signal received.")

        gesture_name = self.training_panel.target_gesture_name
        gesture_id = gesture_name  # id == name for trained gestures

        if gesture_name:
            print(f"[DEBUG] Saving gesture to registry: {gesture_id}")
            self.action_registry.save_gesture(gesture_id, gesture_name)

            print("[DEBUG] Reloading detection templates...")
            self.detection_engine.reload_templates()

        print("[DEBUG] Exiting training screen.")
        self._exit_training()

    @Slot()
    def _exit_training(self):
        """Exit the embedded training panel."""
        self.camera_stack.setCurrentIndex(0)

    @Slot()
    def on_toggle_camera(self) -> None:
        """Handle start/stop button toggle."""
        is_checked = self.toggle_button.isChecked()
        
        if is_checked:
            self.start_detection()
        else:
            self.stop_detection()
            
    @Slot(str)
    def _on_capture_name_changed(self, text: str) -> None:
        """Enable capture button only if name is provided."""
        self.capture_button.setEnabled(bool(text.strip()))

    @Slot()
    def on_capture_pose(self) -> None:
        """Handle open embedded training workspace."""
        gesture_name = self.capture_name_input.text().strip()
        if not gesture_name:
            return
            
        self.open_training_screen()
        self.start_training_auto(gesture_name)

    def _load_motion_ux_settings(self):
        """Phase 5: UI sliders removed, config handled elsewhere."""
        pass

    def _sync_motion_ux(self):
        """Phase 5: UI sliders removed, config handled elsewhere."""
        pass

    @Slot(str)
    def handle_gesture(self, gesture_id: str) -> None:
        """
        Handle a triggered static or chain gesture by resolving its contextual mapping.
        """
        if getattr(self, "isTraining", False) or self.detection_engine.motion_mode or self.detection_engine.training_mode:
            return
            
        current_context = self.context_resolver.get_active_app()
        print(f"[DEBUG] Resolved context: {current_context}")


        category = "chain" if "->" in gesture_id else "static"
        
        action = self.action_registry.get_action_by_gesture_with_context(
            gesture_id,
            current_context
        )
        
        if not action:
            return
            
        if category == "static":
            print(f"[STATIC] Gesture: {gesture_id} -> Action: {action.id} (Context: {current_context})")
        else:
            print(f"[{category.upper()}] {gesture_id} -> Action: {action.id} (Context: {current_context})")
                
        self.statusBar().showMessage(f"Recognized: {gesture_id} | Dispatching: {action.name}", 2000)
        
        self.gesture_indicator.setText(f"Detected: {gesture_id}")
        # Flash gesture indicator teal then fade back
        self.gesture_anim = QVariantAnimation()
        self.gesture_anim.setDuration(500)
        self.gesture_anim.setStartValue(QColor("#1BC6D4"))
        self.gesture_anim.setEndValue(QColor(30, 32, 40))
        self.gesture_anim.valueChanged.connect(
            lambda color: self.gesture_indicator.setStyleSheet(
                f"background-color: {color.name()};"
                " color: white; border-radius: 10px; padding: 4px 12px; font-size: 11px;"
                " border: 1px solid rgba(255,255,255,0.06);"
            )
        )
        self.gesture_anim.start()

        # Cyan border flash: swap _cam_frame border color briefly via QSS
        self._cam_frame.setStyleSheet("""
            QFrame#cam_frame {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1A1B22, stop:1 #13141A);
                border-radius: 16px;
                border: 1px solid rgba(27,198,212,0.55);
            }
        """)
        QTimer.singleShot(180, lambda: self._cam_frame.setStyleSheet("""
            QFrame#cam_frame {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1A1B22, stop:1 #13141A);
                border-radius: 16px;
                border: 1px solid rgba(255,255,255,0.06);
            }
        """))

        self.execution_worker.execute_action(action)

    @Slot(str)
    def handle_motion_gesture(self, direction: str) -> None:
        """
        Handle directional joystick sweeps locally through ContextActionResolver string mapping natively.
        """
        if getattr(self, "isTraining", False) or not self.detection_engine.motion_mode or self.detection_engine.training_mode:
            return
            
        context = self.context_resolver.get_active_app()
        action_id = self.context_resolver.resolve_action(context, "motion", direction)
            
        if not action_id:
            return
            
        action = self.action_registry.actions.get(action_id)
        if action:
            print(f"[MOTION] {direction} -> Action: {action.id}")
            self.statusBar().showMessage(f"Motion ({direction}): {action.name} | Dispatching...", 2000)
            
            arrows = {"UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→"}
            self.motion_overlay.setText(arrows.get(direction, direction))
            self.motion_overlay.setVisible(True)
            self._motion_overlay_timer.start(400)


            self.execution_worker.execute_action(action)

    @Slot(bool)
    def on_motion_mode_toggled(self, checked: bool) -> None:
        self.detection_engine.motion_mode = checked
        if checked:
            self.statusBar().showMessage("Switched to Motion Override.", 2000)
        else:
            self.statusBar().showMessage("Switched to Static Templates.", 2000)

    def start_detection(self) -> None:
        """Start camera and detection engine."""
        try:
            print("MainWindow: Starting detection...")
            self.camera_manager.start()
            self.detection_engine.start_engine()
            
            if hasattr(self, "context_timer"):
                print("[CTX DEBUG] Starting context polling timer.")
                self.context_timer.start(300)
                
            self.toggle_button.setText("⏹  Stop Detection")
            self.toggle_button.setChecked(True)
            self.status_light.setStyleSheet("background-color: #22C55E; border-radius: 6px;")
            # Hide stopped placeholder
            self._stopped_overlay.setVisible(False)

            self.detection_running = True
            if getattr(self, "action_toggle_detection", None):
                self.action_toggle_detection.setText("Stop Detection")

            # Show floating indicator
            self.floating_widget.set_detecting(True)
            self.floating_widget.show_and_stay()

            print("MainWindow: Detection started.")
        except CameraError as e:
            print(f"MainWindow: Camera error: {e}")
            QMessageBox.critical(self, "Camera Error", str(e))
            self.toggle_button.setChecked(False)
            self.toggle_button.setText("▶  Start Detection")
            # Disable button if camera fails permanently? 
            # Maybe not, user might plug in camera and try again.
        except Exception as e:
            print(f"MainWindow: Unexpected error: {e}")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            self.toggle_button.setChecked(False)

    def stop_detection(self) -> None:
        """Stop camera and detection engine."""
        print("MainWindow: Stopping detection...")
        
        if hasattr(self, "context_timer"):
            print("[CTX DEBUG] Stopping context polling timer.")
            self.context_timer.stop()
            
        # Stop engine first to stop requesting frames
        self.detection_engine.stop_engine()
        
        # Stop camera
        self.camera_manager.stop()
        
        self.toggle_button.setText("▶  Start Detection")
        self.toggle_button.setChecked(False)
        self.status_light.setStyleSheet("background-color: #3D3D3D; border-radius: 6px;")
        # Show stopped placeholder
        self._stopped_overlay.setVisible(True)
        # Reset state badge to idle
        self.state_badge.setStyleSheet("""
            background: #252730; color: #555;
            padding: 5px 10px; border-radius: 10px;
            font-size: 11px; font-weight: 700;
        """)
        self.state_badge.setText("STOPPED")
        self.overlay_panel.adjustSize()

        self.detection_running = False
        if getattr(self, "action_toggle_detection", None):
            self.action_toggle_detection.setText("Start Detection")

        # Update floating indicator
        self.floating_widget.set_detecting(False)
            
        print("MainWindow: Detection stopped.")

    def _animate_tab_transition(self, index: int):
        pass  # Tab crossfade removed — prevents QPainter corruption from QGraphicsOpacityEffect

    def _exit_training(self):
        self.isTraining = False
        self.detection_engine.training_mode = False
        self.camera_stack.setCurrentIndex(0)

    def open_training_screen(self):
        self.tabs.setCurrentIndex(0)
        self.camera_stack.setCurrentIndex(1)

    def start_training_auto(self, gesture_name: str):
        if not getattr(self, "detection_running", False):
            self.start_detection()
        self.isTraining = True
        self.detection_engine.training_mode = True
        # training_panel manages the stages and engine state
        self.training_panel.start_training(gesture_name)

    def open_training_tab(self, gesture_name: str):
        """Navigate automatically to original training interface and start training."""
        self.open_training_screen()
        self.start_training_auto(gesture_name)

    def closeEvent(self, event) -> None:
        """Minimize to tray instead of closing."""
        if hasattr(self, 'tray_icon') and self.tray_icon.isVisible():
            event.ignore()
            self.hide()
            self.tray_icon.showMessage(
                "SignMind X",
                "Running in background.",
                QSystemTrayIcon.Information,
                2000
            )
        else:
            event.accept()

    def _tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            if self.isVisible():
                self.hide()
            else:
                self.show()
                self.raise_()
                self.activateWindow()

    def _toggle_detection_from_tray(self):
        if getattr(self, "detection_running", False):
            self.stop_detection()
            self.detection_running = False
            self.action_toggle_detection.setText("Start Detection")
        else:
            self.start_detection()
            self.detection_running = True
            self.action_toggle_detection.setText("Stop Detection")

    # ── Feedback layer slots ─────────────────────────────────────────────
    @Slot(str, list)
    def _update_chain_overlay(self, status: str, sequence: list) -> None:
        if status == "reset":
            self.chain_overlay.hide()
            return
        if status == "pending":
            text = f"⏳  {' → '.join(sequence)} → ..."
        elif status == "active":
            text = f"🔗  {' → '.join(sequence)} → ..."
        elif status == "completed":
            text = "✅  Chain Executed"
        elif status == "invalid":
            text = "❌  Chain Aborted"
        else:
            self.chain_overlay.hide()
            return
        self.chain_overlay.setText(text)
        self.chain_overlay.adjustSize()
        self.chain_overlay.move(self._chain_overlay_x, self._chain_overlay_y)
        self.chain_overlay.show()
        self.chain_overlay.raise_()
        if status in ("completed", "invalid"):
            QTimer.singleShot(1200, self.chain_overlay.hide)

    @Slot(float)
    def _update_confidence(self, value: float) -> None:
        percent = int(value * 100)
        if value > 0.75:
            color = "#22C55E"
        elif value > 0.5:
            color = "#F59E0B"
        else:
            color = "#EF4444"
        self.confidence_badge.setText(f"Conf: {percent}%")
        self.confidence_badge.setStyleSheet(
            f"color: {color}; font-size: 10px; background: transparent; border: none;"
        )
        self.overlay_panel.adjustSize()

    @Slot(str)
    def _update_state_badge(self, state: str) -> None:
        _gradients = {
            "READY":        ("#16A34A", "#22C55E", QColor(34, 197, 94, 180)),
            "COOLDOWN":     ("#B45309", "#F59E0B", QColor(245, 158, 11, 180)),
            "WAIT_RELEASE": ("#B91C1C", "#EF4444", QColor(239, 68, 68, 180)),
        }
        g = _gradients.get(state, ("#2d2f3a", "#444", QColor(80, 80, 80, 80)))
        
        self.state_badge.setText(state)
        self.state_badge.setStyleSheet(f"""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {g[0]}, stop:1 {g[1]});
            color: white;
            padding: 5px 10px;
            border-radius: 10px;
            border: 1px solid rgba({g[2].red()}, {g[2].green()}, {g[2].blue()}, 0.9);
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.5px;
        """)
        
        # Add dynamic neon drop shadow glow
        effect = QGraphicsDropShadowEffect(self.state_badge)
        effect.setColor(g[2])
        effect.setBlurRadius(15)
        effect.setOffset(0, 0)
        self.state_badge.setGraphicsEffect(effect)
        
        self.overlay_panel.adjustSize()

    def _register_global_hotkey(self):
        print("[GLOBAL HOTKEY] Attempting to register Ctrl+Alt+C")
        user32 = ctypes.windll.user32
        if not user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_ALT, VK_C):
            print("[GLOBAL HOTKEY] Registration FAILED.")
        else:
            print("[GLOBAL HOTKEY] Successfully registered Ctrl+Alt+C")
            
        self._hotkey_filter = GlobalHotkeyFilter(self.capture_current_context)
        QApplication.instance().installNativeEventFilter(self._hotkey_filter)

    def _unregister_global_hotkey(self):
        print("[GLOBAL HOTKEY] Unregistering Ctrl+Alt+C")
        ctypes.windll.user32.UnregisterHotKey(None, 1)
        if hasattr(self, "_hotkey_filter"):
            QApplication.instance().removeNativeEventFilter(self._hotkey_filter)

    def _exit_application(self):

        print("MainWindow: Exiting application...")
        self._unregister_global_hotkey()
        self.tray_icon.hide()
        
        if hasattr(self, "detection_engine") and self.detection_engine.isRunning():
            self.detection_engine.stop_engine()
        
        if hasattr(self, "camera_manager") and getattr(self.camera_manager, "is_running", lambda: False)():
            self.camera_manager.stop()
            
        # Stop execution worker
        if hasattr(self, "execution_worker"):
            self.execution_worker.stop()
            self.execution_worker.wait() # Ensure thread joined
            
        QApplication.quit()
