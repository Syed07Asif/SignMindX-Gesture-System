from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QComboBox,
    QLabel, QPushButton, QGroupBox, QMessageBox, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QListWidget,
    QListWidgetItem, QSizePolicy, QFrame, QScrollArea
)
from PySide6.QtCore import Slot, Signal, Qt
from ui.animated_button import AnimatedTableButton
from core.action_registry import ActionRegistry
import os
import json

# ── Shared style constants ─────────────────────────────────────────────────────
_CTRL_H   = 38      # uniform height for inputs / combos
_BTN_H    = 40      # uniform height for buttons
_LBL_W    = 140     # label column fixed width
_BTN_W    = 180     # action-button fixed width
_CARD_SS  = """
    QGroupBox {
        background-color: #1E2128;
        border: 1px solid rgba(255,255,255,0.07);
        border-radius: 14px;
        margin-top: 10px;
        padding: 20px;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 14px;
        padding: 0 6px;
        color: #1BC6D4;
        font-weight: 700;
        font-size: 12px;
    }
"""
_BTN_SS   = """
    QPushButton {
        background: #252833;
        color: #E0E0E0;
        border: 1px solid rgba(255,255,255,0.10);
        border-radius: 10px;
        min-height: 40px;
        max-height: 40px;
        min-width: 180px;
        max-width: 180px;
        font-weight: 600;
        font-size: 12px;
    }
    QPushButton:hover  { background: #2E3140; border-color: rgba(27,198,212,0.35); }
    QPushButton:pressed { background: #1E2028; padding-top: 1px; }
"""
_CTRL_SS  = f"""
    QComboBox, QLineEdit {{
        background: #1C1E27;
        color: #E0E0E0;
        border: 1px solid rgba(255,255,255,0.10);
        border-radius: 8px;
        min-height: {_CTRL_H}px;
        max-height: {_CTRL_H}px;
        padding: 0 10px;
        font-size: 12px;
    }}
    QComboBox:focus, QLineEdit:focus {{ border-color: #1BC6D4; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox::down-arrow {{ width: 10px; height: 10px; }}
    QLineEdit[readOnly="true"] {{ color: #888; }}
"""


def _lbl(text: str) -> QLabel:
    """Fixed-width label cell."""
    l = QLabel(text)
    l.setFixedWidth(_LBL_W)
    l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    l.setStyleSheet("color: #A0A0B0; font-size: 12px;")
    return l


def _save_btn(text: str) -> QPushButton:
    btn = QPushButton(text)
    btn.setStyleSheet(_BTN_SS)
    btn.setFixedHeight(_BTN_H)
    btn.setFixedWidth(_BTN_W)
    return btn


class ContextManagerPage(QWidget):
    """
    UI for managing Process & Window Title based Context configurations
    along with mapping definitions.
    """
    mapping_saved = Signal()
    static_mapping_saved = Signal()

    def __init__(self, action_registry: ActionRegistry) -> None:
        super().__init__()
        self.action_registry = action_registry

        # Scrollable outer layout so all sections are reachable
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)

        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(24, 20, 24, 24)
        main_layout.setSpacing(24)

        # ── Page header ──────────────────────────────────────────────
        _header = QLabel("  Context Manager")
        _header.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #E0E0E0; letter-spacing: 0.3px;"
        )
        main_layout.addWidget(_header)

        # ── Bootstrap ────────────────────────────────────────────────
        self.contexts = []
        self.actions_list = []
        self._load_system_contexts()

        # Available Contexts section removed — managed in the dedicated Contexts tab

        # ── Section 1: Static Gesture Mapping ───────────────────────
        main_layout.addWidget(self._build_static_section())

        # ── Section 2: Chain Mapping (UI REMOVED per user request) ────

        # ── Section 3: Motion Mapping ────────────────────────────────
        main_layout.addWidget(self._build_motion_section())

        main_layout.addSpacing(20)

        # Reactive refresh: when contexts change anywhere, update dropdowns here
        self.action_registry.config_changed.connect(self._on_registry_changed)



    # ── Section builders ─────────────────────────────────────────────────────

    def _build_contexts_section(self) -> QGroupBox:
        grp = QGroupBox("Available Contexts")
        grp.setStyleSheet(_CARD_SS)
        lay = QVBoxLayout(grp)
        lay.setContentsMargins(20, 28, 20, 20)
        lay.setSpacing(12)

        self.context_table = QTableWidget(0, 3)
        self.context_table.setHorizontalHeaderLabels(["Context ID", "Type", ""])
        self.context_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.context_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.context_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.context_table.horizontalHeader().resizeSection(2, 90)
        self.context_table.horizontalHeader().setFixedHeight(44)
        self.context_table.setAlternatingRowColors(True)
        self.context_table.verticalHeader().setVisible(False)
        self.context_table.verticalHeader().setDefaultSectionSize(42)
        self.context_table.setMinimumHeight(180)
        self.context_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.context_table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )
        lay.addWidget(self.context_table)
        self.load_all_contexts()
        return grp

    def _build_static_section(self) -> QGroupBox:
        grp = QGroupBox("Static Gesture Mapping")
        grp.setStyleSheet(_CARD_SS)
        lay = QVBoxLayout(grp)
        lay.setContentsMargins(20, 28, 20, 20)
        lay.setSpacing(16)

        # Apply ctrl stylesheet to group so children inherit
        grp.setStyleSheet(_CARD_SS + _CTRL_SS)

        grid = QGridLayout()
        grid.setColumnMinimumWidth(0, _LBL_W)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        grid.setColumnMinimumWidth(3, _BTN_W)
        grid.setSpacing(12)

        # Row 0: Gesture | Context
        self.static_gesture_combo = QComboBox()
        self.refresh_gesture_dropdowns()
        self.static_context_combo = QComboBox()
        self.static_context_combo.addItems(self.contexts)
        self.static_context_combo.setEditable(True)
        grid.addWidget(_lbl("Gesture:"), 0, 0)
        grid.addWidget(self.static_gesture_combo, 0, 1)
        grid.addWidget(_lbl("Context:"), 0, 2)
        grid.addWidget(self.static_context_combo, 0, 3)

        # Row 1: Action | Save button
        self.static_action_combo = QComboBox()
        for act in self.action_registry.get_all_actions():
            self.static_action_combo.addItem(act.name, act.id)

        save_btn = _save_btn("Save Static Mapping")
        save_btn.clicked.connect(self._save_static_mapping)

        grid.addWidget(_lbl("Action:"), 1, 0)
        grid.addWidget(self.static_action_combo, 1, 1, 1, 2)
        grid.addWidget(save_btn, 1, 3, Qt.AlignRight)

        lay.addLayout(grid)
        return grp


    def _build_motion_section(self) -> QGroupBox:
        grp = QGroupBox("Motion Mapping")
        grp.setStyleSheet(_CARD_SS + _CTRL_SS)
        lay = QVBoxLayout(grp)
        lay.setContentsMargins(20, 28, 20, 20)
        lay.setSpacing(16)

        grid = QGridLayout()
        grid.setColumnMinimumWidth(0, _LBL_W)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        grid.setColumnMinimumWidth(3, _BTN_W)
        grid.setSpacing(12)

        # Row 0: Context | Direction
        self.motion_context_combo = QComboBox()
        self.motion_context_combo.addItems(self.contexts)
        self.motion_context_combo.setEditable(True)
        self.motion_direction_combo = QComboBox()
        self.motion_direction_combo.addItems(["LEFT", "RIGHT", "UP", "DOWN"])
        grid.addWidget(_lbl("Context:"), 0, 0)
        grid.addWidget(self.motion_context_combo, 0, 1)
        grid.addWidget(_lbl("Direction:"), 0, 2)
        grid.addWidget(self.motion_direction_combo, 0, 3)

        # Row 1: Action | Save button
        self.motion_action_combo = QComboBox()
        self.motion_action_combo.addItem("Unassigned", "")
        for act in self.action_registry.get_all_actions():
            self.motion_action_combo.addItem(act.name, act.id)

        save_btn = _save_btn("Save Motion Mapping")
        save_btn.clicked.connect(self._save_motion_mapping)

        grid.addWidget(_lbl("Action:"), 1, 0)
        grid.addWidget(self.motion_action_combo, 1, 1, 1, 2)
        grid.addWidget(save_btn, 1, 3, Qt.AlignRight)

        lay.addLayout(grid)
        return grp

    # ── Backend methods (UNTOUCHED) ──────────────────────────────────────────

    def _load_system_contexts(self):
        self.contexts = ["GLOBAL"]
        for ctx_id, ctx_type in self.action_registry.get_all_contexts():
            if ctx_type == "Application" and ctx_id not in self.contexts:
                self.contexts.append(ctx_id)

    def _refresh_context_dropdowns(self):
        self._load_system_contexts()

        self.static_context_combo.clear()
        self.static_context_combo.addItems(self.contexts)

        self.motion_context_combo.clear()
        self.motion_context_combo.addItems(self.contexts)

    @Slot(dict)
    def _on_registry_changed(self, payload: dict):
        """Reactive slot: refresh context dropdowns whenever registry changes."""
        change_type = payload.get("type", "")
        if change_type in ("context", "gesture", "static_map", "chain", "motion"):
            self._refresh_context_dropdowns()
            if change_type == "gesture":
                self.refresh_gesture_dropdowns()


    def _load_gestures(self):
        return self.action_registry.get_all_gestures()

    def _load_chains(self):
        chains = []
        for c in self.action_registry.get_all_chain_mappings():
            seq = c.get("sequence", [])
            if seq and seq not in chains:
                chains.append(seq)
        return chains

    def refresh_gesture_dropdowns(self):
        gestures = self.action_registry.get_all_gestures()
        self.static_gesture_combo.blockSignals(True)
        self.static_gesture_combo.clear()
        for g_id, g_name in gestures:
            self.static_gesture_combo.addItem(g_name, g_id)
        self.static_gesture_combo.blockSignals(False)

    def refresh_chain_dropdowns(self):
        pass # UI removed
    @Slot()
    def _save_static_mapping(self):
        gesture_id = self.static_gesture_combo.currentData()
        context = self.static_context_combo.currentText().strip().upper()
        action_id = self.static_action_combo.currentData()

        if not gesture_id or not action_id:
            QMessageBox.warning(self, "Warning", "Please select a gesture and an action.")
            return

        self.action_registry.save_static_mapping(gesture_id, context, action_id)
        self.load_static_mappings()
        QMessageBox.information(self, "Static Updated", "Mapping successfully configured.")

    def load_static_mappings(self):
        self.static_mapping_saved.emit()

    @Slot()
    def _save_chain_mapping(self):
        pass # UI removed

    @Slot()
    def _save_motion_mapping(self):
        context = self.motion_context_combo.currentText().strip().upper()
        if context == "UNIVERSAL":
            context = "GLOBAL"
        direction = self.motion_direction_combo.currentText()
        action_id = self.motion_action_combo.currentData()

        self.action_registry.save_motion_mapping(context, direction, action_id)
        self.mapping_saved.emit()
        self._notify_save("Motion", "Motion configured successfully.")

    def _notify_save(self, mapping_type: str, custom_message: str):
        self.mapping_saved.emit()
        QMessageBox.information(
            self, f"{mapping_type} Updated",
            f"{custom_message}\nConfiguration dynamically reloaded."
        )

    # Removed obsolete load_all_contexts and delete_context since Section 1 was removed


    def refresh_action_dropdowns(self):
        self.actions_list = self.action_registry.get_all_actions()

        combos = [
            self.static_action_combo,
            self.motion_action_combo
        ]

        for combo in combos:
            combo.blockSignals(True)
            combo.clear()

            if combo == self.motion_action_combo:
                combo.addItem("Unassigned", "")

            for act in self.actions_list:
                combo.addItem(act.name, act.id)

            combo.blockSignals(False)
