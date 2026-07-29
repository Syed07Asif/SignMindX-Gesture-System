"""
GestureLibraryPage — Premium Gesture Intelligence Panel.

Shows:
- Template count with integrity indicator (red if != 5)
- Variance (Low / Medium / High) colour-coded
- Threshold
- Last trained timestamp
- Re-train and Delete actions
Auto-refreshes on gesture registry changes.
"""

import json
import os
from datetime import datetime

import numpy as np

from ui.animated_button import AnimatedTableButton

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHeaderView, QMessageBox, QLabel, QAbstractItemView
)
from PySide6.QtCore import Qt, Slot, Signal
from PySide6.QtGui import QColor, QBrush

TEMPLATES_FILE = "config/gesture_templates.json"
EXPECTED_STAGES = 5


def _load_template_data() -> dict:
    """Return {gesture_id: template_dict} from gesture_templates.json."""
    if not os.path.exists(TEMPLATES_FILE):
        return {}
    try:
        with open(TEMPLATES_FILE, "r") as f:
            data = json.load(f)
        return {g["id"]: g for g in data.get("gestures", []) if "id" in g}
    except Exception:
        return {}


def _compute_variance(template_vectors: list) -> float:
    """Mean L2 distance of each stage vector from the centroid."""
    if len(template_vectors) < 2:
        return 0.0
    arr = np.array(template_vectors, dtype=float)
    centroid = np.mean(arr, axis=0)
    return float(np.mean([np.linalg.norm(v - centroid) for v in arr]))


def _variance_label(v: float) -> tuple:
    """Return (label, hex_colour) based on variance magnitude."""
    if v < 0.10:
        return "Low", "#27ae60"
    if v < 0.25:
        return "Medium", "#f39c12"
    return "High", "#e74c3c"


class GestureLibraryPage(QWidget):
    """
    Premium Gesture Intelligence Panel with template stats and re-train workflow.
    """
    retrain_requested = Signal(str)  # emits gesture_id when Retrain is clicked

    def __init__(self, registry):
        super().__init__()
        self.registry = registry
        self._init_ui()
        self.load_table()
        self.registry.config_changed.connect(self._on_registry_update)

    # ── UI Setup ──────────────────────────────────────────────────────────
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header = QLabel("  Gesture Intelligence Panel")
        header.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #E0E0E0; letter-spacing: 0.3px;"
        )
        layout.addWidget(header)

        hint = QLabel(
            "Templates = 5 -> complete  |  Variance: Low / Medium / High"
            "  |  Double-click Name to rename, then press Rename."
        )
        hint.setStyleSheet("color: #555; font-size: 11px; letter-spacing: 0.2px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # Empty-state placeholder (shown when no gestures trained)
        self._empty_label = QLabel(
            "No gestures trained yet.\n"
            "Go to Camera & Detection > Train to add gestures."
        )
        self._empty_label.setAlignment(Qt.AlignCenter)
        self._empty_label.setStyleSheet(
            "color: #3D3D4A; font-size: 14px; font-weight: 600; padding: 48px;"
        )
        self._empty_label.hide()
        layout.addWidget(self._empty_label)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Gesture Name", "Templates", "Variance", "Threshold", "Last Trained", "Actions"]
        )
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(42)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeToContents)

        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.SelectedClicked
        )
        layout.addWidget(self.table)


    # ── Data Loading ──────────────────────────────────────────────────────
    @Slot(dict)
    def _on_registry_update(self, meta: dict):
        if meta.get("type") == "gesture":
            self.load_table()

    def load_table(self):
        """Reload table from live registry + template file."""
        gestures = self.registry.get_all_gestures()   # [(id, name), ...]
        template_data = _load_template_data()

        # Empty state toggle
        empty = len(gestures) == 0
        self._empty_label.setVisible(empty)
        self.table.setVisible(not empty)

        self.table.setRowCount(len(gestures))
        self.table.blockSignals(True)

        for row, (gid, name) in enumerate(gestures):
            tpl = template_data.get(gid, {})
            vectors     = tpl.get("templates", [])
            threshold   = tpl.get("threshold", "-")
            created_at  = tpl.get("created_at", None)
            stage_count = len(vectors)

            # ── Col 0: Gesture Name (editable) ──────────────────────────
            name_item = QTableWidgetItem(name)
            name_item.setData(Qt.UserRole, gid)
            self.table.setItem(row, 0, name_item)

            # ── Col 1: Templates — red if != EXPECTED_STAGES ─────────────
            count_item = _ro_item(str(stage_count))
            if stage_count != EXPECTED_STAGES:
                count_item.setForeground(QBrush(QColor("#EF4444")))
                count_item.setToolTip(
                    f"Expected {EXPECTED_STAGES} stages, found {stage_count}. Re-train recommended."
                )
            else:
                count_item.setForeground(QBrush(QColor("#22C55E")))
            self.table.setItem(row, 1, count_item)

            # ── Col 2: Variance ───────────────────────────────────────────
            variance = _compute_variance(vectors)
            v_label, v_color = _variance_label(variance)
            var_item = _ro_item(v_label)
            var_item.setBackground(QBrush(QColor(v_color)))
            var_item.setForeground(QBrush(QColor("#ffffff")))
            var_item.setToolTip(f"Raw variance: {variance:.4f}")
            self.table.setItem(row, 2, var_item)

            # ── Col 3: Threshold ──────────────────────────────────────────
            self.table.setItem(row, 3, _ro_item(str(threshold)))

            # ── Col 4: Last Trained ───────────────────────────────────────
            if created_at:
                try:
                    ts = datetime.fromtimestamp(float(created_at)).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    ts = str(created_at)
            else:
                ts = "—"
            self.table.setItem(row, 4, _ro_item(ts))

            # ── Col 5: Actions ────────────────────────────────────────────
            btn_container = QWidget()
            btn_layout = QHBoxLayout(btn_container)
            btn_layout.setContentsMargins(4, 4, 4, 4)
            btn_layout.setSpacing(6)

            rename_btn = AnimatedTableButton("Rename", "teal")
            rename_btn.setFixedWidth(72)
            rename_btn.clicked.connect(lambda _, r=row: self._rename_gesture(r))

            retrain_btn = AnimatedTableButton("Re-train", "blue")
            retrain_btn.setFixedWidth(78)
            retrain_btn.clicked.connect(lambda _, g=gid: self._retrain_gesture(g))

            delete_btn = AnimatedTableButton("x", "red")
            delete_btn.setFixedWidth(32)
            delete_btn.clicked.connect(lambda _, g=gid: self._delete_gesture(g))

            btn_layout.addWidget(rename_btn)
            btn_layout.addWidget(retrain_btn)

            btn_layout.addWidget(delete_btn)
            self.table.setCellWidget(row, 5, btn_container)

        self.table.blockSignals(False)

    # ── Actions ───────────────────────────────────────────────────────────
    def _rename_gesture(self, row: int):
        name_item = self.table.item(row, 0)
        if not name_item:
            return
        new_name = name_item.text().strip()
        gesture_id = name_item.data(Qt.UserRole)
        if not new_name:
            QMessageBox.warning(self, "Invalid Name", "Gesture name cannot be empty.")
            return
        self.registry.rename_gesture(gesture_id, new_name)

    def _retrain_gesture(self, gesture_id: str):
        """Switch to the Train Gesture tab and start retraining."""
        # Walk up widget hierarchy to find MainWindow
        parent = self.parent()
        while parent is not None and not hasattr(parent, "open_training_tab"):
            parent = parent.parent()
        if parent is not None:
            parent.open_training_tab(gesture_id)
        else:
            # Fallback: emit signal (can be connected by whoever instantiates this)
            self.retrain_requested.emit(gesture_id)

    def _delete_gesture(self, gesture_id: str):
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete gesture '{gesture_id}' and ALL related static + chain mappings?\n\nThis cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.registry.delete_gesture(gesture_id)


# ── Helpers ───────────────────────────────────────────────────────────────
def _ro_item(text: str) -> QTableWidgetItem:
    """Create a read-only, centre-aligned table item."""
    item = QTableWidgetItem(text)
    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    item.setTextAlignment(Qt.AlignCenter)
    return item
