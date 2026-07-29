"""
Contexts Page — Phase 2 Refactor
Shows all Available Contexts with Rename / Delete, plus Manual Context Creation.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QGroupBox, QMessageBox, QInputDialog, QScrollArea,
    QAbstractItemView, QListWidget, QListWidgetItem
)
from PySide6.QtCore import Qt, Slot
from core.action_registry import ActionRegistry
from core.application_scanner import ApplicationScanner

# ── Shared style constants (mirrors context_manager_page.py) ──────────────────
_CARD_SS = """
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
_INPUT_SS = """
    QLineEdit {
        background: #1C1E27;
        color: #E0E0E0;
        border: 1px solid rgba(255,255,255,0.10);
        border-radius: 8px;
        min-height: 38px;
        max-height: 38px;
        padding: 0 10px;
        font-size: 12px;
    }
    QLineEdit:focus { border-color: #1BC6D4; }
"""
_BTN_PRIMARY = """
    QPushButton {
        background: #0B9CA8;
        color: #000;
        border: none;
        border-radius: 10px;
        height: 40px;
        min-width: 160px;
        font-size: 13px;
        font-weight: 700;
    }
    QPushButton:hover { background: #1BC6D4; }
    QPushButton:pressed { padding-top: 1px; }
"""
_BTN_DANGER_SM = """
    QPushButton {
        background: rgba(185,28,28,0.18);
        color: #F87171;
        border: 1px solid rgba(239,68,68,0.3);
        border-radius: 6px;
        height: 29px;
        min-width: 70px;
        font-size: 11px;
        font-weight: 700;
    }
    QPushButton:hover { background: rgba(220,38,38,0.35); }
"""
_BTN_RENAME_SM = """
    QPushButton {
        background: rgba(11,156,168,0.12);
        color: #1BC6D4;
        border: 1px solid rgba(27,198,212,0.3);
        border-radius: 6px;
        height: 29px;
        min-width: 70px;
        font-size: 11px;
        font-weight: 700;
    }
    QPushButton:hover { background: rgba(27,198,212,0.25); }
"""


class ContextsPage(QWidget):
    """
    New standalone tab:
    • Lists all contexts (system + website) with Rename / Delete.
    • Manual Context Creation form.
    """

    def __init__(self, action_registry: ActionRegistry, parent=None):
        super().__init__(parent)
        self.registry = action_registry
        self.app_scanner = ApplicationScanner()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # ── Section 1: Available Contexts ─────────────────────────────────
        ctx_card = QGroupBox("Available Contexts")
        ctx_card.setStyleSheet(_CARD_SS)
        ctx_layout = QVBoxLayout(ctx_card)
        ctx_layout.setSpacing(10)

        self.ctx_table = QTableWidget(0, 3)
        self.ctx_table.setHorizontalHeaderLabels(["Name", "Type", "Actions"])
        
        # Expand columns proportionally instead of fixing widths to prevent clipping
        self.ctx_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.ctx_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.ctx_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.ctx_table.horizontalHeader().setStretchLastSection(True)
        
        # Smooth scrolling
        self.ctx_table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.ctx_table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.ctx_table.verticalScrollBar().setSingleStep(10)
        
        self.ctx_table.verticalHeader().setVisible(False)
        self.ctx_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.ctx_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.ctx_table.setAlternatingRowColors(True)
        
        # Add internal spacing and prevent harsh clipping
        self.ctx_table.setContentsMargins(0, 0, 12, 0)
        
        self.ctx_table.setStyleSheet("""
            QTableWidget {
                background: #1C1E27;
                border: 1px solid rgba(255,255,255,0.06);
                border-radius: 8px;
                gridline-color: rgba(255,255,255,0.04);
                color: #E0E0E0;
                font-size: 12px;
            }
            QTableWidget::item { padding: 6px 10px; }
            QTableWidget::item:alternate { background: rgba(255,255,255,0.02); }
            QTableWidget::item:selected { background: rgba(27,198,212,0.15); border-left: 3px solid #1BC6D4; }
            QHeaderView::section {
                background: #16171D;
                color: #888;
                border: none;
                border-bottom: 1px solid rgba(255,255,255,0.08);
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 600;
            }
        """)
        ctx_layout.addWidget(self.ctx_table)
        root.addWidget(ctx_card)

        # ── Section 2: Manual Context Creation ───────────────────────────
        create_card = QGroupBox("Create Custom Context")
        create_card.setStyleSheet(_CARD_SS)
        form = QGridLayout(create_card)
        form.setSpacing(12)
        form.setColumnMinimumWidth(0, 140)

        form.addWidget(self._lbl("Display Name"), 0, 0)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Photoshop")
        self.name_input.setStyleSheet(_INPUT_SS)
        form.addWidget(self.name_input, 0, 1)

        form.addWidget(self._lbl("App / Process"), 1, 0)
        self.app_search = QLineEdit()
        self.app_search.setPlaceholderText("Search app... (e.g. notepad, chrome)")
        self.app_search.setStyleSheet(_INPUT_SS)
        form.addWidget(self.app_search, 1, 1)

        self.app_results = QListWidget()
        self.app_results.setMaximumHeight(150)
        self.app_results.setStyleSheet("""
            QListWidget {
                background: #1C1E27;
                border: 1px solid rgba(255,255,255,0.06);
                border-radius: 8px;
                color: #E0E0E0;
            }
            QListWidget::item { padding: 8px; }
            QListWidget::item:selected { background: rgba(27,198,212,0.15); border-left: 2px solid #1BC6D4; }
        """)
        form.addWidget(self.app_results, 2, 1)

        form.addWidget(self._lbl("Resolved Process"), 3, 0)
        self.proc_input = QLineEdit()
        self.proc_input.setPlaceholderText("e.g. photoshop.exe")
        self.proc_input.setStyleSheet(_INPUT_SS)
        form.addWidget(self.proc_input, 3, 1)

        create_btn = QPushButton("Add Context")
        create_btn.setStyleSheet(_BTN_PRIMARY)
        create_btn.clicked.connect(self._on_add_context)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(create_btn)
        form.addLayout(btn_row, 4, 0, 1, 2)
        
        # Wire up search connections
        self.app_search.textChanged.connect(self._update_app_search_results)
        self.app_results.currentItemChanged.connect(self._on_app_selected)

        root.addWidget(create_card)
        root.addStretch()

        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # Connect to registry signal for reactive refresh
        self.registry.config_changed.connect(self._refresh_table)
        self._refresh_table()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _lbl(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        l.setStyleSheet("color: #A0A0B0; font-size: 12px;")
        return l

    @Slot()
    def _refresh_table(self):
        """Rebuild the contexts table from the registry."""
        self.ctx_table.setRowCount(0)
        contexts = self.registry.get_all_contexts()  # [(id, type), ...]
        for ctx_id, ctx_type in contexts:
            row = self.ctx_table.rowCount()
            self.ctx_table.insertRow(row)

            name_item = QTableWidgetItem(ctx_id)
            name_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.ctx_table.setItem(row, 0, name_item)

            type_item = QTableWidgetItem(ctx_type)
            type_item.setFlags(Qt.ItemIsEnabled)
            type_item.setForeground(Qt.GlobalColor.gray)
            self.ctx_table.setItem(row, 1, type_item)

            # Action buttons
            if ctx_id == "GLOBAL":
                # GLOBAL context cannot be renamed or deleted
                locked = QLabel("  System Default")
                locked.setStyleSheet("color: #555; font-size: 11px;")
                self.ctx_table.setCellWidget(row, 2, locked)
            else:
                btn_widget = QWidget()
                btn_layout = QHBoxLayout(btn_widget)
                btn_layout.setContentsMargins(12, 4, 12, 4)
                btn_layout.setSpacing(6)

                rename_btn = QPushButton("Rename")
                rename_btn.setStyleSheet(_BTN_RENAME_SM)
                rename_btn.clicked.connect(lambda _, cid=ctx_id: self._on_rename(cid))

                delete_btn = QPushButton("Delete")
                delete_btn.setStyleSheet(_BTN_DANGER_SM)
                delete_btn.clicked.connect(lambda _, cid=ctx_id: self._on_delete(cid))

                btn_layout.addWidget(rename_btn)
                # Adding spacer to match user's layout expectations for horizontal expansion
                btn_layout.addStretch()
                btn_layout.addWidget(delete_btn)
                
                self.ctx_table.setCellWidget(row, 2, btn_widget)

            self.ctx_table.setRowHeight(row, 50)

    def _on_rename(self, ctx_id: str):
        new_name, ok = QInputDialog.getText(
            self, "Rename Context",
            f"Enter new name for '{ctx_id}':",
            text=ctx_id
        )
        if not ok or not new_name.strip():
            return
        new_name = new_name.strip()
        if not self.registry.rename_context(ctx_id, new_name):
            QMessageBox.warning(
                self, "Duplicate Name",
                f"A context named '{new_name}' already exists.\n"
                "Please choose a different name."
            )

    def _on_delete(self, ctx_id: str):
        reply = QMessageBox.question(
            self, "Delete Context",
            f"Delete context '{ctx_id}'?\n\n"
            "All gesture, chain, and motion mappings referencing this context will also be removed.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.registry.delete_context_by_name(ctx_id)

    @Slot()
    def _on_add_context(self):
        name = self.name_input.text().strip()
        proc = self.proc_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Field", "Display Name is required.")
            return
        success = self.registry.add_context(name, proc)
        if not success:
            QMessageBox.warning(
                self, "Duplicate Name",
                f"A context named '{name}' already exists.\n"
                "Please choose a different name."
            )
            return
        self.name_input.clear()
        self.proc_input.clear()
        self.app_search.clear()
        self.app_results.clear()

    def _update_app_search_results(self, text: str):
        self.app_results.clear()
        if not text.strip():
            return
        results = self.app_scanner.search(text)
        for app in results:
            item = QListWidgetItem(app["display"])
            item.setData(Qt.UserRole, app["path"])
            self.app_results.addItem(item)
        if self.app_results.count() > 0:
            self.app_results.setCurrentRow(0)

    def _on_app_selected(self, current, previous):
        if current:
            full_path = current.data(Qt.UserRole)
            if full_path:
                import os
                basename = os.path.basename(full_path)
                self.proc_input.setText(basename)
