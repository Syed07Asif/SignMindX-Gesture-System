from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QListWidget, QListWidgetItem,
    QPushButton, QHeaderView, QMessageBox, QGroupBox, QScrollArea, QTabWidget,
    QAbstractItemView, QLineEdit, QComboBox, QSlider, QLabel
)
from PySide6.QtCore import Slot, Signal, Qt
from core.action_registry import ActionRegistry
import json
import os

class ConfigurationPage(QWidget):
    """
    Production-Grade Configuration UI.
    Provides full CRUD operations for Gestures, Static Maps, Chain Maps, and Motion Maps.
    Displays human-readable names to users while keeping raw IDs internally.
    """
    config_updated = Signal()

    def __init__(self, action_registry: ActionRegistry):
        super().__init__()
        self.action_registry = action_registry
        self.context_display_names = {}
        self.gesture_display_names = {}
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        self.tabs = QTabWidget()
        
        # 1. Gesture Manager
        self.gesture_manager_tab = QWidget()
        self.tabs.addTab(self.gesture_manager_tab, "Gesture Manager")
        self._setup_gesture_manager_tab()
        
        # 2. Static Mappings
        self.static_tab = QWidget()
        self._setup_static_manager(self.static_tab)
        self.tabs.addTab(self.static_tab, "Static Maps")
        
        # 3. Chain Mappings
        self.chain_tab = QWidget()
        self._setup_chain_manager(self.chain_tab)
        self.tabs.addTab(self.chain_tab, "Chain Maps")
        
        # 4. Motion Mappings
        self.motion_tab = QWidget()
        self._setup_motion_manager(self.motion_tab)
        self.tabs.addTab(self.motion_tab, "Motion Maps")
        
        # 5. Capture History
        self.capture_tab = QWidget()
        self._setup_capture_manager(self.capture_tab)
        self.tabs.addTab(self.capture_tab, "Captured Websites")

        self.chain_manager_tab = QWidget()
        self.tabs.addTab(self.chain_manager_tab, "Chain Manager")
        self._setup_chain_manager_tab()
        
        # 6. System Diagnostics
        self.diagnostics_tab = QWidget()
        self._setup_diagnostics_manager(self.diagnostics_tab)
        self.tabs.addTab(self.diagnostics_tab, "System Diagnostics")
        
        self.tabs.currentChanged.connect(self._on_tab_changed)
        main_layout.addWidget(self.tabs)
        
        self.refresh_all_tables()

    # ---------------------------------------------------------
    # UI Setups
    # ---------------------------------------------------------
    def _setup_gesture_manager_tab(self):
        layout = QVBoxLayout(self.gesture_manager_tab)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.gesture_table = QTableWidget()
        self.gesture_table.setColumnCount(2)
        self.gesture_table.setHorizontalHeaderLabels(
            ["Gesture ID", "Delete"]
        )
        self.gesture_table.setAlternatingRowColors(True)
        self.gesture_table.verticalHeader().setVisible(False)
        self.gesture_table.verticalHeader().setDefaultSectionSize(42)
        self.gesture_table.horizontalHeader().setFixedHeight(44)
        self.gesture_table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )

        layout.addWidget(self.gesture_table)

        self._load_gesture_manager_table()

    def _setup_static_manager(self, parent: QWidget):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        self.static_table = QTableWidget(0, 4)
        self.static_table.setHorizontalHeaderLabels(["Gesture", "Context", "Action", "Options"])
        self.static_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.static_table.horizontalHeader().setFixedHeight(44)
        self.static_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.static_table.setAlternatingRowColors(True)
        self.static_table.verticalHeader().setVisible(False)
        self.static_table.verticalHeader().setDefaultSectionSize(42)
        self.static_table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )
        layout.addWidget(self.static_table)

    def _setup_chain_manager(self, parent: QWidget):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        self.chain_maps_table = QTableWidget(0, 4)
        self.chain_maps_table.setHorizontalHeaderLabels(["Sequence", "Context", "Action", "Options"])
        self.chain_maps_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.chain_maps_table.horizontalHeader().setFixedHeight(44)
        self.chain_maps_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.chain_maps_table.setAlternatingRowColors(True)
        self.chain_maps_table.verticalHeader().setVisible(False)
        self.chain_maps_table.verticalHeader().setDefaultSectionSize(42)
        self.chain_maps_table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )
        layout.addWidget(self.chain_maps_table)

    def _setup_motion_manager(self, parent: QWidget):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        self.motion_table = QTableWidget(0, 6)
        self.motion_table.setHorizontalHeaderLabels(["Context", "LEFT", "RIGHT", "UP", "DOWN", "Options"])
        self.motion_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.motion_table.horizontalHeader().setFixedHeight(44)
        self.motion_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.motion_table.setAlternatingRowColors(True)
        self.motion_table.verticalHeader().setVisible(False)
        self.motion_table.verticalHeader().setDefaultSectionSize(42)
        self.motion_table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )
        layout.addWidget(self.motion_table)

    def _setup_capture_manager(self, parent: QWidget):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        self.capture_table = QTableWidget(0, 4)
        self.capture_table.setHorizontalHeaderLabels(["Website", "Browser", "Captured At", "Actions"])
        self.capture_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.capture_table.horizontalHeader().setFixedHeight(44)
        self.capture_table.setAlternatingRowColors(True)
        self.capture_table.verticalHeader().setVisible(False)
        self.capture_table.verticalHeader().setDefaultSectionSize(42)
        self.capture_table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )
        layout.addWidget(self.capture_table)



    def _setup_diagnostics_manager(self, parent: QWidget):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # Raw Variable Counts
        self.diag_actions_lbl = QLabel("Actions Loaded: 0")
        self.diag_static_lbl = QLabel("Static Maps Loaded: 0")
        self.diag_chain_lbl = QLabel("Chain Maps Loaded: 0")
        self.diag_motion_lbl = QLabel("Motion Configs Loaded: 0")
        self.diag_context_lbl = QLabel("Contexts Loaded: 0")
        self.diag_website_lbl = QLabel("Website Captures Loaded: 0")

        layout.addWidget(self.diag_actions_lbl)
        layout.addWidget(self.diag_static_lbl)
        layout.addWidget(self.diag_chain_lbl)
        layout.addWidget(self.diag_motion_lbl)
        layout.addWidget(self.diag_context_lbl)
        layout.addWidget(self.diag_website_lbl)

        refresh_btn = QPushButton("Memory Dump / Refresh Diagnostics")
        refresh_btn.clicked.connect(self._refresh_diagnostics)
        layout.addWidget(refresh_btn)
        layout.addSpacing(20)

    def _refresh_diagnostics(self):
        try:
            a_len = len(self.action_registry.get_all_actions())
            s_len = len(self.action_registry.get_all_static_mappings())
            c_len = len(self.action_registry.get_all_chain_mappings())
            m_len = len(self.action_registry.get_all_motion_mappings())
            ctx_len = len(self.action_registry.get_all_contexts())
            w_len = len(self.action_registry.get_website_captures())
            
            self.diag_actions_lbl.setText(f"Actions Loaded: {a_len}")
            self.diag_static_lbl.setText(f"Static Maps Loaded: {s_len}")
            self.diag_chain_lbl.setText(f"Chain Maps Loaded: {c_len}")
            self.diag_motion_lbl.setText(f"Motion Configs Loaded: {m_len}")
            self.diag_context_lbl.setText(f"Contexts Loaded: {ctx_len}")
            self.diag_website_lbl.setText(f"Website Captures Loaded: {w_len}")
        except Exception as e:
            print(f"Diagnostics refresh error: {e}")

    # ---------------------------------------------------------
    # Data Loaders
    # ---------------------------------------------------------
    def refresh_all_tables(self):
        self._cache_display_mappings()
        self._load_gesture_manager_table()
        self._load_static_maps()
        self._load_chain_maps()
        self._load_motion_maps()
        self._refresh_diagnostics()

    def _load_gesture_manager_table(self):
        self.gesture_table.clearContents()
        self.gesture_table.setRowCount(0)

        gestures = self.action_registry.get_all_gesture_ids()

        for gesture_id in gestures:
            row = self.gesture_table.rowCount()
            self.gesture_table.insertRow(row)

            self.gesture_table.setItem(row, 0, QTableWidgetItem(gesture_id))

            delete_btn = QPushButton("Delete")
            delete_btn.setProperty("class", "danger")
            delete_btn.clicked.connect(
                lambda _, g=gesture_id:
                self._delete_gesture(g)
            )

            self.gesture_table.setCellWidget(row, 1, delete_btn)

    def _cache_display_mappings(self):
        """Preloads contexts and gesture names for rapid UI formatting."""
        self.context_display_names = {"GLOBAL": "Global"}
        for ctx_id, ctx_type in self.action_registry.get_all_contexts():
            self.context_display_names[ctx_id] = ctx_id
            
        self.gesture_display_names = {}
        for gid, name in self.action_registry.get_all_gestures():
            self.gesture_display_names[gid] = name

    def _populate_context_dropdown(self, combo: QComboBox):
        combo.clear()
        for ctx_id, ctx_type in self.action_registry.get_all_contexts():
            combo.addItem(ctx_id)

    def refresh_context_dropdowns(self):
        """Repopulate all context combo boxes from live registry. No caching."""
        if hasattr(self, "new_chain_context"):
            current = self.new_chain_context.currentText()
            self._populate_context_dropdown(self.new_chain_context)
            # Restore previous selection if still valid
            idx = self.new_chain_context.findText(current)
            if idx >= 0:
                self.new_chain_context.setCurrentIndex(idx)
        if hasattr(self, "new_chain_action"):
            self._populate_action_dropdown(self.new_chain_action)

    def _populate_action_dropdown(self, combo: QComboBox):
        combo.clear()
        for action in self.action_registry.get_all_actions():
            combo.addItem(action.name)

    def _get_action_name(self, action_id: str) -> str:
        if not action_id: 
            return "Unknown Action"
        action = self.action_registry.get_action(action_id)
        if not action:
            return "Unknown Action"
        else:
            return action.name
        
    def _get_context_name(self, context_id: str) -> str:
        ctx_upper = context_id.upper()
        if ctx_upper == "UNIVERSAL": return "Global"
        return self.context_display_names.get(ctx_upper, context_id)
        
    def _get_gesture_name(self, gesture_id: str) -> str:
        return self.gesture_display_names.get(gesture_id, gesture_id)

    def refresh_capture_table(self):
        history = self.action_registry.get_website_captures()

        self.capture_table.setRowCount(len(history))

        for i, entry in enumerate(history):
            # Support both old schema (website/browser) and new schema (window_title/process_name)
            website = entry.get("website") or entry.get("window_title", "")
            browser = entry.get("browser") or entry.get("process_name", "")
            self.capture_table.setItem(i, 0, QTableWidgetItem(website))
            self.capture_table.setItem(i, 1, QTableWidgetItem(browser))
            self.capture_table.setItem(i, 2, QTableWidgetItem(entry.get("timestamp", "")))

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(4)

            convert_btn = QPushButton("Convert")
            convert_btn.setFixedHeight(28)
            convert_btn.clicked.connect(lambda checked, idx=i: self._convert_website(idx))

            rename_btn = QPushButton("Rename")
            rename_btn.setFixedHeight(28)
            rename_btn.setStyleSheet(
                "QPushButton { background: rgba(27,198,212,0.12); color: #1BC6D4;"
                " border: 1px solid rgba(27,198,212,0.3); border-radius: 6px; font-size: 11px; }"
                "QPushButton:hover { background: rgba(27,198,212,0.25); }"
            )
            rename_btn.clicked.connect(lambda checked, w=website: self._rename_capture(w))

            delete_btn = QPushButton("Delete")
            delete_btn.setFixedHeight(28)
            delete_btn.setStyleSheet(
                "QPushButton { background: rgba(185,28,28,0.15); color: #F87171;"
                " border: 1px solid rgba(239,68,68,0.3); border-radius: 6px; font-size: 11px; }"
                "QPushButton:hover { background: rgba(220,38,38,0.30); }"
            )
            delete_btn.clicked.connect(lambda checked, w=website: self._delete_capture(w))

            action_layout.addWidget(convert_btn)
            action_layout.addWidget(rename_btn)
            action_layout.addWidget(delete_btn)
            self.capture_table.setCellWidget(i, 3, action_widget)


    def _convert_website(self, index):
        captures = self.action_registry.get_website_captures()
        if index >= len(captures):
            return

        entry = captures[index]
        website_name = entry.get("window_title", "")
        browser = entry.get("process_name", "")

        clean_name = website_name.split(" ")[0].strip()
        context_id = clean_name.upper().replace(".", "").replace("-", "_")

        new_context = {
            "id": context_id,
            "display_name": clean_name,
            "browser": browser,
            "title_keyword": clean_name
        }

        # Validate against existing frameworks directly inside ActionRegistry natively mapping array configurations safely
        for existing_id, _ in self.action_registry.get_all_contexts():
            if existing_id == context_id:
                QMessageBox.warning(self, "Warning", f"Context '{context_id}' already exists.")
                return

        self.action_registry.save_context("Website", new_context)

        try:
            main_window = self.window()
            main_window.context_manager_page.load_all_contexts()
            main_window.context_manager_page._refresh_context_dropdowns()
        except Exception as e:
            print(f"Error updating context manager: {e}")

        QMessageBox.information(self, "Success", f"Context '{context_id}' created successfully!")

    def _on_tab_changed(self, index):
        if self.tabs.tabText(index) == "Captured Websites":
            self.refresh_capture_table()

    def _rename_capture(self, window_title: str):
        from PySide6.QtWidgets import QInputDialog
        new_name, ok = QInputDialog.getText(
            self, "Rename Website Capture",
            f"Enter new label for '{window_title}':",
            text=window_title
        )
        if not ok or not new_name.strip():
            return
        success = self.action_registry.rename_website_capture(window_title, new_name.strip())
        if success:
            self.refresh_capture_table()
        else:
            QMessageBox.warning(self, "Error", "Could not rename entry. Entry not found.")

    def _delete_capture(self, window_title: str):
        reply = QMessageBox.question(
            self, "Delete Captured Website",
            f"Remove '{window_title}' from captured websites?\n\n"
            "(The associated context, if any, will NOT be deleted.)",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.action_registry.delete_website_capture(window_title)
            self.refresh_capture_table()


    def _load_gestures(self):
        self.gesture_table.blockSignals(True)
        self.gesture_table.setRowCount(0)
        
        try:
            gestures = self.action_registry.get_all_gestures()
            self.gesture_table.setRowCount(len(gestures))
            for i, (gid, name) in enumerate(gestures):
                name_item = QTableWidgetItem(name)
                id_item = QTableWidgetItem(gid)
                id_item.setFlags(id_item.flags() & ~Qt.ItemIsEditable) # ID cannot be edited
                
                self.gesture_table.setItem(i, 0, name_item)
                self.gesture_table.setItem(i, 1, id_item)
                
                del_btn = QPushButton("Delete")
                del_btn.setProperty("class", "danger")
                del_btn.clicked.connect(lambda checked, _gid=gid: self._delete_gesture(_gid))
                self.gesture_table.setCellWidget(i, 2, del_btn)
                
            self.gesture_table.resizeColumnsToContents()
            self.gesture_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        except Exception as e:
            print(f"Error loading gestures: {e}")
        finally:
            self.gesture_table.blockSignals(False)

    def _load_static_maps(self):
        """
        Loads static gesture mappings into table.
        Prevents ghost rows and tuple crashes.
        """

        self.static_table.blockSignals(True)
        self.static_table.clearContents()
        self.static_table.setRowCount(0)

        try:
            mappings = self.action_registry.get_static_mappings()

            for (gesture_id, context), action_id in mappings.items():
                if not self.action_registry.get_action(action_id): continue

                row = self.static_table.rowCount()
                self.static_table.insertRow(row)

                gesture_name = self._get_gesture_name(str(gesture_id))
                action_name = self.action_registry.get_action_name(action_id)

                self.static_table.setItem(row, 0, QTableWidgetItem(gesture_name))
                self.static_table.setItem(row, 1, QTableWidgetItem(str(context)))
                self.static_table.setItem(row, 2, QTableWidgetItem(action_name))

                delete_btn = QPushButton("Delete")
                delete_btn.setProperty("class", "danger")
                delete_btn.clicked.connect(
                    lambda _, g=gesture_id, c=context:
                    self._delete_static_mapping(g, c)
                )

                self.static_table.setCellWidget(row, 3, delete_btn)

        except Exception as e:
            print("[ERROR] Static map load:", e)

        finally:
            self.static_table.blockSignals(False)

    def _load_chain_maps(self):
        self._cache_display_mappings()
        self.chain_maps_table.blockSignals(True)
        self.chain_maps_table.setRowCount(0)
        
        try:
            chains = self.action_registry.get_all_chain_mappings()
            
            for c in chains:
                aid = c.get("action_id", "")
                if not self.action_registry.get_action(aid): continue
                
                row = self.chain_maps_table.rowCount()
                self.chain_maps_table.insertRow(row)
                
                seq = c.get("sequence", [])
                
                # Convert the entire sequence array into pretty names
                pretty_seq_arr = [self._get_gesture_name(g) for g in seq]
                seq_str = " -> ".join(pretty_seq_arr)
                
                self._set_readonly_item(self.chain_maps_table, row, 0, seq_str)
                self._set_readonly_item(self.chain_maps_table, row, 1, self._get_context_name(c.get("context", "GLOBAL")))
                self._set_readonly_item(self.chain_maps_table, row, 2, self._get_action_name(aid))
                
                del_btn = QPushButton("Delete")
                del_btn.setProperty("class", "danger")
                del_btn.clicked.connect(lambda checked, _seq=seq: self._delete_chain_map_by_sequence(_seq))
                self.chain_maps_table.setCellWidget(row, 3, del_btn)
                
            self.chain_maps_table.resizeColumnsToContents()
            self.chain_maps_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        except Exception as e:
            print(f"Error loading chain maps from registry: {e}")
        finally:
            self.chain_maps_table.blockSignals(False)

    def _load_motion_maps(self):
        self._cache_display_mappings()
        self.motion_table.blockSignals(True)
        self.motion_table.setRowCount(0)
        
        try:
            mot_mappings = self.action_registry.get_motion_mappings()
            
            for m in mot_mappings:
                row = self.motion_table.rowCount()
                self.motion_table.insertRow(row)
                
                ctx = m.get("context", "GLOBAL")
                self._set_readonly_item(self.motion_table, row, 0, self._get_context_name(ctx), raw_id=ctx)
                self._set_readonly_item(self.motion_table, row, 1, self._get_action_name(m.get("LEFT", "")))
                self._set_readonly_item(self.motion_table, row, 2, self._get_action_name(m.get("RIGHT", "")))
                self._set_readonly_item(self.motion_table, row, 3, self._get_action_name(m.get("UP", "")))
                self._set_readonly_item(self.motion_table, row, 4, self._get_action_name(m.get("DOWN", "")))
                
                del_btn = QPushButton("Delete Context")
                del_btn.setProperty("class", "danger")
                del_btn.clicked.connect(lambda checked, _ctx=ctx: self._delete_motion_context(_ctx))
                self.motion_table.setCellWidget(row, 5, del_btn)
                
            self.motion_table.resizeColumnsToContents()
            self.motion_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        except Exception as e:
            print(f"Error loading motion maps from registry: {e}")
        finally:
            self.motion_table.blockSignals(False)

    def _set_readonly_item(self, table: QTableWidget, row: int, col: int, text: str, raw_id: str | None = None):
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        if raw_id:
            item.setData(Qt.UserRole, raw_id)
        table.setItem(row, col, item)

    # ---------------------------------------------------------
    # Modifiers
    # ---------------------------------------------------------
    @Slot(QTableWidgetItem)
    def _on_gesture_name_changed(self, item: QTableWidgetItem):
        if item is None: return
        row = item.row()
        if row < 0: return
        if item.column() != 0: return
        
        gid_item = self.gesture_table.item(row, 1)
        if not gid_item: return
        
        gid = gid_item.data(Qt.UserRole)
        
        # Fallback if raw identifier is somehow lost
        if not gid:
            gid = gid_item.text()
        new_name = item.text()
        
        self.action_registry.save_gesture(gid, new_name)
        self.config_updated.emit()

    def _delete_gesture(self, gesture_id):
        self.action_registry.delete_gesture(gesture_id)
        self._load_gesture_manager_table()
        self._load_static_maps()

    def refresh_chain_builder_gestures(self):
        """Rebuild gesture_combo from live registry. No caching. Called on gesture change."""
        if not hasattr(self, "gesture_combo"):
            return
        gestures = self.action_registry.get_all_gestures()
        self.gesture_combo.blockSignals(True)
        self.gesture_combo.clear()
        for gid, name in gestures:
            self.gesture_combo.addItem(name, gid)
        self.gesture_combo.blockSignals(False)

    def _delete_static_map_by_id(self, gesture_id: str):
        reply = QMessageBox.question(self, "Confirm Delete", "Delete all static mappings for this gesture?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No: return
        
        # Deleting all mappings linked to the isolated gesture_id
        self.action_registry.delete_gesture(gesture_id)
        self._load_static_maps()
        self.refresh_all_tables()
        self.config_updated.emit()

    def _delete_chain_map_by_sequence(self, sequence: list, context: str = "GLOBAL"):
        reply = QMessageBox.question(self, "Confirm Delete", "Delete this chain mapping?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No: return
        
        self.action_registry.delete_chain_mapping(sequence, context)

    def _delete_motion_context(self, context: str):
        reply = QMessageBox.question(self, "Confirm Delete", f"Delete all motion mappings for context '{context}'?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No: return
        
        self.action_registry.delete_motion_context(context)

    def _setup_chain_manager_tab(self):

        layout = QVBoxLayout(self.chain_manager_tab)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # -- SEC 5: Chain Timeout Control --
        timeout_layout = QHBoxLayout()
        timeout_label = QLabel("Chain Timeout (ms):")
        self.timeout_val_label = QLabel("1500")
        self.chain_timeout_slider = QSlider(Qt.Horizontal)
        self.chain_timeout_slider.setRange(300, 2000)
        self.chain_timeout_slider.setValue(1500)
        self.chain_timeout_slider.valueChanged.connect(self._on_timeout_changed)
        
        timeout_layout.addWidget(timeout_label)
        timeout_layout.addWidget(self.chain_timeout_slider)
        timeout_layout.addWidget(self.timeout_val_label)
        layout.addLayout(timeout_layout)
        
        # Divider
        from PySide6.QtWidgets import QFrame
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line)

        # --- QListWidget Chain Builder ---
        builder_layout = QHBoxLayout()
        
        sequence_layout = QVBoxLayout()
        self.chain_sequence_list = QListWidget()
        self.chain_sequence_list.setFixedHeight(120)
        sequence_layout.addWidget(self.chain_sequence_list)
        
        btn_layout = QHBoxLayout()
        self.gesture_combo = QComboBox()
        self.refresh_chain_builder_gestures()
        btn_layout.addWidget(self.gesture_combo)
        
        add_btn = QPushButton("Add Gesture")
        add_btn.setProperty("class", "primary")
        add_btn.clicked.connect(self._add_gesture_to_chain)
        btn_layout.addWidget(add_btn)
        
        remove_btn = QPushButton("Remove Selected")
        remove_btn.setProperty("class", "danger")
        remove_btn.clicked.connect(self._remove_gesture_from_chain)
        btn_layout.addWidget(remove_btn)
        
        clear_btn = QPushButton("Clear Sequence")
        clear_btn.setProperty("class", "danger")
        clear_btn.clicked.connect(self.chain_sequence_list.clear)
        btn_layout.addWidget(clear_btn)
        
        sequence_layout.addLayout(btn_layout)
        builder_layout.addLayout(sequence_layout)

        config_layout = QVBoxLayout()
        
        self.new_chain_context = QComboBox()
        self._populate_context_dropdown(self.new_chain_context)
        
        self.new_chain_action = QComboBox()
        self._populate_action_dropdown(self.new_chain_action)
        
        config_layout.addWidget(QLabel("Context:"))
        config_layout.addWidget(self.new_chain_context)
        config_layout.addWidget(QLabel("Action:"))
        config_layout.addWidget(self.new_chain_action)

        self.chain_save_btn = QPushButton("Create Chain")
        self.chain_save_btn.setProperty("class", "primary")
        self.chain_save_btn.clicked.connect(self._create_or_update_chain)
        config_layout.addStretch()
        config_layout.addWidget(self.chain_save_btn)

        # Hidden state for tracking active edits
        self.editing_chain_sequence = None
        self.editing_chain_context = None

        builder_layout.addLayout(config_layout)
        layout.addLayout(builder_layout)
        
        # ---------------------------------
        
        self.chain_table = QTableWidget()
        self.chain_table.setColumnCount(5)
        self.chain_table.setHorizontalHeaderLabels(
            ["Sequence", "Context", "Action Name", "Edit", "Delete"]
        )
        self.chain_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.chain_table.horizontalHeader().setFixedHeight(44)
        self.chain_table.verticalHeader().setVisible(False)
        self.chain_table.verticalHeader().setDefaultSectionSize(42)
        self.chain_table.setAlternatingRowColors(True)
        self.chain_table.setStyleSheet(
            "QTableWidget { alternate-background-color: rgba(255,255,255,0.025); }"
        )

        layout.addWidget(self.chain_table)

        self._load_chain_manager_table()

    def _add_gesture_to_chain(self):
        from PySide6.QtWidgets import QListWidgetItem
        gid = self.gesture_combo.currentData()
        name = self.gesture_combo.currentText()
        if not gid: return
        item = QListWidgetItem(name)
        item.setData(Qt.UserRole, gid)
        self.chain_sequence_list.addItem(item)
        
    def _remove_gesture_from_chain(self):
        for item in self.chain_sequence_list.selectedItems():
            self.chain_sequence_list.takeItem(self.chain_sequence_list.row(item))

    def _on_timeout_changed(self, value):
        self.timeout_val_label.setText(str(value))
        try:
            self.window().detection_engine.chain_timeout_ms = value
        except:
            pass

    def _create_or_update_chain(self):
        sequence = []
        for i in range(self.chain_sequence_list.count()):
            val = self.chain_sequence_list.item(i).data(Qt.UserRole)
            if val: sequence.append(val)

        if not sequence:
            QMessageBox.warning(self, "Error", "Sequence cannot be empty.")
            return
        context = self.new_chain_context.currentText()
        action_name = self.new_chain_action.currentText()

        action_id = self.action_registry.get_action_id_by_name(action_name)

        if not action_id:
            QMessageBox.warning(self, "Error", "Invalid action name selected.")
            return

        # Explicitly delete old mapping if we are in an update mode
        if self.editing_chain_sequence is not None:
             self.action_registry.delete_chain_mapping(
                 self.editing_chain_sequence, 
                 self.editing_chain_context
             )

        self.action_registry.save_chain_mapping(sequence, context, action_id)
        
        # Reset editing states natively
        self.editing_chain_sequence = None
        self.editing_chain_context = None
        self.chain_save_btn.setText("Create Chain")
        self.chain_sequence_list.clear()
        
        self._load_chain_manager_table()
        QMessageBox.information(self, "Success", "Chain mapping saved successfully.")

    def _load_chain_manager_table(self):

        self.chain_table.clearContents()
        self.chain_table.setRowCount(0)

        try:
            chains = self.action_registry.get_all_chain_mappings()

            for chain in chains:
                aid = chain.get("action_id", "")
                if not self.action_registry.get_action(aid): continue

                row = self.chain_table.rowCount()
                self.chain_table.insertRow(row)

                sequence_text = " -> ".join(chain["sequence"])

                self.chain_table.setItem(row, 0, QTableWidgetItem(sequence_text))
                self.chain_table.setItem(row, 1, QTableWidgetItem(chain.get("context", "GLOBAL")))
                action_name = self.action_registry.get_action_name(aid)
                
                self.chain_table.setItem(row, 2, QTableWidgetItem(action_name))

                edit_btn = QPushButton("Edit")
                edit_btn.clicked.connect(
                    lambda _, seq=chain["sequence"], ctx=chain.get("context", "GLOBAL"), act=action_name:
                    self._edit_chain(seq, ctx, act)
                )
                self.chain_table.setCellWidget(row, 3, edit_btn)

                delete_btn = QPushButton("Delete")
                delete_btn.setProperty("class", "danger")
                delete_btn.clicked.connect(
                    lambda _, seq=chain["sequence"], ctx=chain.get("context", "GLOBAL"):
                    self._delete_chain(seq, ctx)
                )
                self.chain_table.setCellWidget(row, 4, delete_btn)

        except Exception as e:
            print("[ERROR] Chain load:", e)

    def _edit_chain(self, sequence, context, action_name):
        from PySide6.QtWidgets import QListWidgetItem
        
        self.editing_chain_sequence = sequence
        self.editing_chain_context = context
        
        self.chain_sequence_list.clear()
        for gid in sequence:
            name = self._get_gesture_name(gid)
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, gid)
            self.chain_sequence_list.addItem(item)
            
        self.new_chain_context.setCurrentText(context)
        self.new_chain_action.setCurrentText(action_name)
        
        self.chain_save_btn.setText("Update Chain")

    def _delete_chain(self, sequence, context):
        self.action_registry.delete_chain_mapping(sequence, context)
        self._load_chain_manager_table()

    # -- SEC 6: Overwrite Protection on Static Mappings --
    def save_static_mapping_with_conflict_check(self, gesture_id, context, action_id):
        # 1. Check if same mapping exists
        mappings = self.action_registry.get_static_mappings()
        if (gesture_id, context) in mappings:
             reply = QMessageBox.question(
                 self,
                 "Mapping Conflict",
                 f"Mapping exists ({gesture_id} -> {context}). Overwrite?",
                 QMessageBox.Yes | QMessageBox.No
             )
             if reply == QMessageBox.No:
                 return False

        # 2. Hook Native Registry Save
        self.action_registry.save_static_mapping(gesture_id, context, action_id)
        self.config_updated.emit()
        return True

    def _delete_static_mapping(self, gesture_id: str, context: str):
        reply = QMessageBox.question(self, "Confirm Delete", "Delete this static mapping?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No: return
        
        self.action_registry.delete_static_mapping(gesture_id, context)
        self.config_updated.emit()
