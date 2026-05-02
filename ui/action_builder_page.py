import os
import uuid
import json
import keyboard
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton,
    QLabel, QLineEdit, QComboBox, QStackedWidget, QMessageBox,
    QFrame, QDialog, QDialogButtonBox, QSpinBox, QFormLayout, QListWidgetItem,
    QCompleter, QAbstractItemView
)
from PySide6.QtCore import Signal, Qt
from core.app_scanner import ApplicationScanner as _AppScanner        # macro dialog scanner
from core.application_scanner import ApplicationScanner                # system page (win32com)

# Singleton for macro AddStepDialog — scans once, caches for process lifetime
_scanner = _AppScanner()


# ---------------------------------------------------------------------------
# Step creation dialog
# ---------------------------------------------------------------------------

class AddStepDialog(QDialog):
    """Modal dialog for creating a single macro step."""

    STEP_TYPES = ["Keyboard", "Mouse Click", "Type Text", "Launch Application", "Delay"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Macro Step")
        self.setMinimumWidth(380)
        self._step_data = None

        layout = QVBoxLayout(self)

        # Step type selector
        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Step Type:"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(self.STEP_TYPES)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        type_row.addWidget(self.type_combo)
        layout.addLayout(type_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        layout.addWidget(sep)

        # Stacked input pages
        self.stack = QStackedWidget()

        # 0: Keyboard
        kb_page = QWidget()
        kb_form = QFormLayout(kb_page)
        self.kb_input = QLineEdit()
        self.kb_input.setPlaceholderText("ctrl+shift+s  or  ctrl, shift, s")
        kb_form.addRow("Keys:", self.kb_input)
        self.kb_hint = QLabel("")
        kb_form.addRow("", self.kb_hint)
        self.kb_input.textChanged.connect(self._validate_kb)
        self.stack.addWidget(kb_page)

        # 1: Mouse Click
        mouse_page = QWidget()
        mouse_form = QFormLayout(mouse_page)
        self.mouse_op_combo = QComboBox()
        self.mouse_op_combo.addItems(["Left Click", "Right Click", "Double Click", "Scroll Up", "Scroll Down"])
        mouse_form.addRow("Operation:", self.mouse_op_combo)
        self.stack.addWidget(mouse_page)

        # 2: Type Text
        text_page = QWidget()
        text_form = QFormLayout(text_page)
        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Text to type...")
        text_form.addRow("Text:", self.text_input)
        self.stack.addWidget(text_page)

        # 3: Launch Application — scored search via ApplicationScanner (win32com)
        launch_page = QWidget()
        launch_layout = QVBoxLayout(launch_page)
        launch_layout.setContentsMargins(0, 0, 0, 0)

        self._launch_scanner = ApplicationScanner()  # win32com, lazy scan

        self.app_search = QLineEdit()
        self.app_search.setPlaceholderText("Search app... (e.g. notepad, chrome)")
        launch_layout.addWidget(self.app_search)

        self.app_results = QListWidget()
        self.app_results.setMaximumHeight(160)
        launch_layout.addWidget(self.app_results)

        self.app_path_preview = QLineEdit()
        self.app_path_preview.setReadOnly(True)
        self.app_path_preview.setPlaceholderText("Resolved .exe path will appear here...")
        launch_layout.addWidget(self.app_path_preview)

        confirm_btn = QPushButton("\u2714 Select Application")
        confirm_btn.clicked.connect(self._confirm_launch_selection)
        launch_layout.addWidget(confirm_btn)

        self.app_search.textChanged.connect(self._populate_app_results)
        self.app_results.currentItemChanged.connect(self._on_launch_selected)
        self.stack.addWidget(launch_page)

        # 4: Delay
        delay_page = QWidget()
        delay_form = QFormLayout(delay_page)
        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(1, 30000)
        self.delay_spin.setValue(500)
        self.delay_spin.setSuffix(" ms")
        delay_form.addRow("Duration:", self.delay_spin)
        self.stack.addWidget(delay_page)

        layout.addWidget(self.stack)

        # Dialog buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_ok)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_type_changed(self, idx):
        self.stack.setCurrentIndex(idx)

    def _populate_app_results(self, query: str):
        """Scored search via ApplicationScanner. No disk I/O, no caching."""
        self.app_results.clear()
        if not query.strip():
            return
        results = self._launch_scanner.search(query)
        for app in results:
            item = QListWidgetItem(app["display"])
            item.setData(Qt.UserRole, app["path"])
            self.app_results.addItem(item)
        if self.app_results.count() > 0:
            self.app_results.setCurrentRow(0)

    def _on_launch_selected(self, current, previous):
        """Auto-fill path preview on selection."""
        if current:
            path = current.data(Qt.UserRole)
            if path and hasattr(self, "app_path_preview"):
                self.app_path_preview.setText(path)

    def _confirm_launch_selection(self):
        """Lock in the selected application."""
        selected = self.app_results.currentItem()
        if selected:
            self.app_path_preview.setText(selected.data(Qt.UserRole))


    def _validate_kb(self, text):
        text = text.strip()
        if not text:
            self.kb_hint.setText("")
            return
        try:
            keyboard.parse_hotkey(text.replace(",", "+").replace(" ", ""))
            self.kb_hint.setText("✓ Valid")
            self.kb_hint.setStyleSheet("color: green;")
        except Exception:
            self.kb_hint.setText("✗ Invalid format")
            self.kb_hint.setStyleSheet("color: red;")


    def _on_ok(self):
        idx = self.type_combo.currentIndex()
        if idx == 0:  # Keyboard
            raw = self.kb_input.text().strip()
            if not raw:
                QMessageBox.warning(self, "Error", "Keys cannot be empty.")
                return
            # Accept both + and , separators
            keys = [k.strip().lower() for k in raw.replace("+", ",").split(",") if k.strip()]
            self._step_data = {"type": "keyboard", "keys": keys}

        elif idx == 1:  # Mouse Click
            op_map = {
                "Left Click": "click", "Right Click": "right_click",
                "Double Click": "double_click", "Scroll Up": "scroll_up",
                "Scroll Down": "scroll_down"
            }
            op = op_map.get(self.mouse_op_combo.currentText(), "click")
            self._step_data = {"type": "mouse", "operation": op}

        elif idx == 2:  # Type Text
            text = self.text_input.text()
            if not text:
                QMessageBox.warning(self, "Error", "Text cannot be empty.")
                return
            self._step_data = {"type": "type_text", "text": text}

        elif idx == 3:  # Launch Application
            selected = self.app_results.currentItem()
            if selected:
                full_path = selected.data(Qt.UserRole)
                self._step_data = {"type": "launch", "path": full_path}
            elif hasattr(self, "app_path_preview") and self.app_path_preview.text().strip():
                self._step_data = {"type": "launch", "path": self.app_path_preview.text().strip()}
            else:
                QMessageBox.warning(self, "Error", "Search and select an application.")
                return

        elif idx == 4:  # Delay
            self._step_data = {"type": "delay", "ms": self.delay_spin.value()}

        self.accept()

    def get_step(self):
        return self._step_data


# ---------------------------------------------------------------------------
# Main Action Builder Page
# ---------------------------------------------------------------------------

class ActionBuilderPage(QWidget):
    """
    UI module for creating, configuring, and deleting actions (Keyboard, Mouse, System, Macro).
    """

    action_saved = Signal(dict)
    action_deleted = Signal(str)

    def __init__(self, action_registry):
        super().__init__()
        self.action_registry = action_registry
        self.app_scanner = ApplicationScanner()  # win32com Start Menu scanner
        self.selected_app_path = ""               # set by _confirm_app_selection
        self._init_ui()
        self.refresh_list()
        # React to registry changes (e.g. new gestures added)
        self.action_registry.config_changed.connect(self._on_registry_changed)

    def _on_registry_changed(self):
        """Refresh action list when registry changes externally."""
        self.refresh_list()

    def _init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(24, 20, 24, 20)
        main_layout.setSpacing(20)

        # ---- LEFT PANEL ----
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)

        list_label = QLabel("  Saved Actions")
        list_label.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #E0E0E0; letter-spacing: 0.3px;"
        )
        left_layout.addWidget(list_label)

        self.action_list = QListWidget()
        self.action_list.currentItemChanged.connect(self._on_action_selected)
        left_layout.addWidget(self.action_list)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        self.add_btn = QPushButton("+ Add Action")
        self.add_btn.clicked.connect(self._prepare_new_action)
        self.delete_btn = QPushButton("Delete Action")
        self.delete_btn.setProperty("class", "danger")
        self.delete_btn.clicked.connect(self._delete_selected_action)
        self.delete_btn.setEnabled(False)
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.delete_btn)
        left_layout.addLayout(btn_layout)

        # ---- RIGHT PANEL ----
        right_panel = QWidget()
        self.right_layout = QVBoxLayout(right_panel)
        self.right_layout.setContentsMargins(20, 0, 0, 0)
        self.right_layout.setSpacing(14)

        header_layout = QHBoxLayout()
        self.config_title = QLabel("Action Configuration")
        self.config_title.setStyleSheet("font-weight: 700; font-size: 16px; color: #C0C0CC;")
        header_layout.addWidget(self.config_title)
        header_layout.addStretch()
        self.right_layout.addLayout(header_layout)

        # Name
        name_layout = QHBoxLayout()
        name_label = QLabel("Name:")
        name_label.setFixedWidth(50)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Open Browser")
        name_layout.addWidget(name_label)
        name_layout.addWidget(self.name_input)
        self.right_layout.addLayout(name_layout)

        # Type
        type_layout = QHBoxLayout()
        type_label = QLabel("Type:")
        type_label.setFixedWidth(50)
        self.type_combo = QComboBox()
        self.type_combo.addItems(["keyboard", "mouse", "system", "macro"])
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        type_layout.addWidget(type_label)
        type_layout.addWidget(self.type_combo)
        self.right_layout.addLayout(type_layout)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: rgba(255,255,255,0.07);")
        self.right_layout.addWidget(line)

        self.stacked_widget = QStackedWidget()
        self._init_keyboard_page()   # index 0
        self._init_mouse_page()      # index 1
        self._init_system_page()     # index 2
        self._init_macro_page()      # index 3
        self.right_layout.addWidget(self.stacked_widget)

        self.right_layout.addSpacing(16)


        self.save_btn = QPushButton("Save Action")
        self.save_btn.setProperty("class", "primary")
        self.save_btn.clicked.connect(self._save_action)
        self.right_layout.addWidget(self.save_btn)

        right_panel.setEnabled(False)
        self.right_panel = right_panel

        main_layout.addWidget(left_panel, 1)
        main_layout.addWidget(right_panel, 2)


    # ---- Sub Pages ----

    def _init_keyboard_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Enter keys separated by '+': (e.g. ctrl+shift+esc)"))
        input_layout = QHBoxLayout()
        self.kb_input = QLineEdit()
        self.kb_input.setPlaceholderText("ctrl+c")
        self.kb_input.textChanged.connect(lambda text: self._validate_keys(text))
        input_layout.addWidget(self.kb_input)
        layout.addLayout(input_layout)
        self.kb_validation_label = QLabel("")
        layout.addWidget(self.kb_validation_label)
        layout.addStretch()
        self.stacked_widget.addWidget(page)

    def _init_mouse_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Select mouse action:"))
        self.mouse_combo = QComboBox()
        self.mouse_combo.addItems(["Left Click", "Right Click", "Double Click", "Scroll Up", "Scroll Down"])
        layout.addWidget(self.mouse_combo)
        layout.addStretch()
        self.stacked_widget.addWidget(page)

    def _init_system_page(self):
        """System (launch app) page — search-based, no file dialog."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Search and select an application:"))

        self.sys_app_search = QLineEdit()
        self.sys_app_search.setPlaceholderText("Type app name... (e.g. notepad, chrome)")
        layout.addWidget(self.sys_app_search)

        self.sys_app_results = QListWidget()
        self.sys_app_results.setMaximumHeight(150)
        layout.addWidget(self.sys_app_results)

        # Resolved path (read-only, auto-filled on selection)
        self.sys_path_input = QLineEdit()
        self.sys_path_input.setReadOnly(True)
        self.sys_path_input.setPlaceholderText("Resolved path will appear here...")
        layout.addWidget(self.sys_path_input)

        # Wire search
        self.sys_app_search.textChanged.connect(self._update_app_search_results)
        self.sys_app_results.currentItemChanged.connect(self._on_sys_app_selected)

        # Confirm selection button
        self.select_app_btn = QPushButton("\u2714 Select Application")
        self.select_app_btn.clicked.connect(self._confirm_app_selection)
        layout.addWidget(self.select_app_btn)

        layout.addStretch()
        self.stacked_widget.addWidget(page)

    def _update_app_search_results(self, text: str):
        """Scored search using ApplicationScanner (win32com). Called on every keystroke."""
        self.sys_app_results.clear()
        if not text.strip():
            return
        results = self.app_scanner.search(text)
        for app in results:
            item = QListWidgetItem(app["display"])
            item.setData(Qt.UserRole, app["path"])
            self.sys_app_results.addItem(item)
        if self.sys_app_results.count() > 0:
            self.sys_app_results.setCurrentRow(0)

    # Alias kept so any old internal calls still work
    def _populate_sys_results(self, query: str):
        self._update_app_search_results(query)

    def _on_sys_app_selected(self, current, previous):
        """Auto-fill resolved path when a result is selected."""
        if current:
            full_path = current.data(Qt.UserRole)
            if full_path:
                self.sys_path_input.setText(full_path)
                self.selected_app_path = full_path

    def _confirm_app_selection(self):
        """Explicit confirmation of app selection — validates and locks in the path."""
        selected = self.sys_app_results.currentItem()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please search and select an application first.")
            return
        self.selected_app_path = selected.data(Qt.UserRole)
        self.sys_path_input.setText(self.selected_app_path)
        QMessageBox.information(self, "Application Selected", f"✔ {selected.text()} selected.")


    def _init_macro_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(QLabel("Macro Steps:"))

        # Step list
        self.macro_step_list = QListWidget()
        self.macro_step_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.macro_step_list.setMinimumHeight(140)
        layout.addWidget(self.macro_step_list)

        # Step management buttons
        step_btn_row = QHBoxLayout()
        add_step_btn = QPushButton("＋ Add Step")
        add_step_btn.clicked.connect(self._add_macro_step)
        remove_step_btn = QPushButton("✕ Remove")
        remove_step_btn.clicked.connect(self._remove_macro_step)
        up_btn = QPushButton("▲ Up")
        up_btn.clicked.connect(self._move_step_up)
        down_btn = QPushButton("▼ Down")
        down_btn.clicked.connect(self._move_step_down)

        step_btn_row.addWidget(add_step_btn)
        step_btn_row.addWidget(remove_step_btn)
        step_btn_row.addWidget(up_btn)
        step_btn_row.addWidget(down_btn)
        layout.addLayout(step_btn_row)

        self.stacked_widget.addWidget(page)

    # ---- Macro Step Helpers ----

    @staticmethod
    def _step_to_display(step: dict) -> str:
        """Return a human-readable summary of a macro step."""
        t = step.get("type", "")
        if t == "keyboard":
            keys = step.get("keys", [])
            return "Keyboard: " + " + ".join(k.upper() for k in keys)
        elif t == "mouse":
            op_labels = {
                "click": "Left Click", "right_click": "Right Click",
                "double_click": "Double Click", "scroll_up": "Scroll Up",
                "scroll_down": "Scroll Down"
            }
            return "Mouse: " + op_labels.get(step.get("operation", ""), step.get("operation", ""))
        elif t == "type_text":
            preview = step.get("text", "")[:30]
            return f'Type: "{preview}"'
        elif t == "launch":
            app = step.get("path") or step.get("app", "")
            return f"Launch: {os.path.splitext(os.path.basename(app))[0]}"
        elif t == "delay":
            return f"Delay: {step.get('ms', step.get('delay', 0))} ms"
        elif "delay" in step:
            return f"Delay: {step['delay']} ms"
        return f"Step: {step}"

    def _add_macro_step(self):
        dlg = AddStepDialog(self)
        if dlg.exec() == QDialog.Accepted:
            step = dlg.get_step()
            if step:
                item = QListWidgetItem(self._step_to_display(step))
                item.setData(Qt.UserRole, step)
                self.macro_step_list.addItem(item)

    def _remove_macro_step(self):
        row = self.macro_step_list.currentRow()
        if row >= 0:
            self.macro_step_list.takeItem(row)

    def _move_step_up(self):
        row = self.macro_step_list.currentRow()
        if row > 0:
            item = self.macro_step_list.takeItem(row)
            self.macro_step_list.insertItem(row - 1, item)
            self.macro_step_list.setCurrentRow(row - 1)

    def _move_step_down(self):
        row = self.macro_step_list.currentRow()
        if row < self.macro_step_list.count() - 1:
            item = self.macro_step_list.takeItem(row)
            self.macro_step_list.insertItem(row + 1, item)
            self.macro_step_list.setCurrentRow(row + 1)

    def _get_macro_steps(self) -> list:
        steps = []
        for i in range(self.macro_step_list.count()):
            item = self.macro_step_list.item(i)
            step = item.data(Qt.UserRole)
            if step:
                steps.append(step)
        return steps

    def _load_macro_steps(self, steps: list):
        self.macro_step_list.clear()
        for step in steps:
            item = QListWidgetItem(self._step_to_display(step))
            item.setData(Qt.UserRole, step)
            self.macro_step_list.addItem(item)

    # ---- Validation ----

    def _validate_keys(self, text: str):
        text = text.strip()
        if not text:
            self.kb_validation_label.setText("Empty shortcut")
            self.kb_validation_label.setStyleSheet("color: red;")
            return False
        try:
            keyboard.parse_hotkey(text)
            self.kb_validation_label.setText("✓ Valid shortcut")
            self.kb_validation_label.setStyleSheet("color: green;")
            return True
        except Exception:
            self.kb_validation_label.setText("✗ Invalid shortcut format")
            self.kb_validation_label.setStyleSheet("color: red;")
            return False

    def _on_type_changed(self, index):
        self.stacked_widget.setCurrentIndex(index)

    # ---- List Management ----

    def refresh_list(self):
        """Reload the list of actions from the registry."""
        self.action_list.clear()
        for act_id, act in self.action_registry.actions.items():
            self.action_list.addItem(act.name)

    def refresh_actions_list(self):
        """Alias for refresh_list — called by MainWindow.refresh_all_pages."""
        self.refresh_list()

    def _on_action_selected(self, current, previous):
        if current is None:
            self.right_panel.setEnabled(False)
            self.delete_btn.setEnabled(False)
            return

        self.right_panel.setEnabled(True)
        self.delete_btn.setEnabled(True)
        self.config_title.setText("Edit Action")

        name = current.text()
        action = next((a for a in self.action_registry.actions.values() if a.name == name), None)
        if not action:
            return

        self.selected_action_id = action.id
        self.name_input.setText(action.name)

        type_idx = self.type_combo.findText(action.type)
        if type_idx >= 0:
            self.type_combo.setCurrentIndex(type_idx)

        if action.type == "keyboard":
            self.kb_input.setText("+".join(action.payload.get("keys", [])))
        elif action.type == "mouse":
            if "button" in action.payload:
                btn = action.payload["button"]
                if btn == "left": self.mouse_combo.setCurrentText("Left Click")
                elif btn == "right": self.mouse_combo.setCurrentText("Right Click")
                elif btn == "double": self.mouse_combo.setCurrentText("Double Click")
            elif "scroll" in action.payload:
                scr = action.payload["scroll"]
                if scr == "up": self.mouse_combo.setCurrentText("Scroll Up")
                elif scr == "down": self.mouse_combo.setCurrentText("Scroll Down")
            elif "operation" in action.payload:
                op_map = {
                    "click": "Left Click", "right_click": "Right Click",
                    "double_click": "Double Click", "scroll_up": "Scroll Up",
                    "scroll_down": "Scroll Down"
                }
                self.mouse_combo.setCurrentText(op_map.get(action.payload["operation"], "Left Click"))
        elif action.type == "system":
            self.sys_path_input.setText(action.payload.get("path", ""))
        elif action.type == "macro":
            self._load_macro_steps(action.payload.get("steps", []))

    def _prepare_new_action(self):
        self.action_list.clearSelection()
        self.selected_action_id = None
        self.right_panel.setEnabled(True)
        self.config_title.setText("New Action")
        self.name_input.clear()
        self.type_combo.setCurrentIndex(0)
        self.kb_input.clear()
        self.kb_validation_label.clear()
        self.mouse_combo.setCurrentIndex(0)
        self.sys_path_input.clear()
        self.macro_step_list.clear()

    # ---- Save & Delete ----

    def _save_action(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Action name cannot be empty.")
            return

        if self.selected_action_id is None:
            for act in self.action_registry.actions.values():
                if act.name.lower() == name.lower():
                    QMessageBox.warning(self, "Validation Error", "An action with this name already exists.")
                    return

        action_type = self.type_combo.currentText()
        payload = {}

        if action_type == "keyboard":
            text = self.kb_input.text().strip()
            if not self._validate_keys(text):
                QMessageBox.warning(self, "Validation Error", "Invalid keyboard shortcut.")
                return
            keys = [k.strip().lower() for k in text.split('+') if k.strip()]
            payload = {"keys": keys}

        elif action_type == "mouse":
            val = self.mouse_combo.currentText()
            op_map = {
                "Left Click": "click", "Right Click": "right_click",
                "Double Click": "double_click", "Scroll Up": "scroll_up",
                "Scroll Down": "scroll_down"
            }
            payload = {"operation": op_map.get(val, "click")}

        elif action_type == "macro":
            steps = self._get_macro_steps()
            if not steps:
                QMessageBox.warning(self, "Validation Error", "Macro must have at least one step.")
                return
            payload = {"steps": steps}

        elif action_type == "system":
            path = self.sys_path_input.text()
            if not path:
                QMessageBox.warning(self, "Validation Error", "Executable path is required.")
                return
            payload = {"path": path}

        action_id = self.selected_action_id if self.selected_action_id else f"action_{uuid.uuid4().hex[:8]}"
        action_dict = {"id": action_id, "name": name, "type": action_type, "payload": payload}

        self.action_registry.save_action(action_dict)
        self.refresh_list()
        self.action_saved.emit(action_dict)

        QMessageBox.information(self, "Success", f"Action '{name}' saved successfully.")

        items = self.action_list.findItems(name, Qt.MatchExactly)
        if items:
            self.action_list.setCurrentItem(items[0])

    def _delete_selected_action(self):
        current = self.action_list.currentItem()
        if not current or not self.selected_action_id:
            return

        name = current.text()
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete '{name}'?\nAny gesture mapped to it will also be unregistered.",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            success = self.action_registry.delete_action(self.selected_action_id)
            if success:
                self.action_deleted.emit(self.selected_action_id)
                self._prepare_new_action()
                self.right_panel.setEnabled(False)
                self.refresh_list()
                QMessageBox.information(self, "Success", "Action deleted successfully.")
            else:
                QMessageBox.warning(self, "Error", "Failed to delete action.")
