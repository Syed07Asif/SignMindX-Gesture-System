import time
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton, QMessageBox, QLineEdit
)

MAX_VECTORS = 12

class TrainingWindow(QDialog):
    def __init__(self, engine, template_registry, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.template_registry = template_registry
        
        self.setWindowTitle("Multi-Template Gesture Training")
        self.setFixedSize(350, 200)
        
        self.training_stage = 1
        self.total_stages = 5
        self.captured_vectors = []
        
        layout = QVBoxLayout()
        
        self.gesture_name_input = QLineEdit()
        self.gesture_name_input.setPlaceholderText("Enter unique gesture name...")
        layout.addWidget(QLabel("Gesture Name:"))
        layout.addWidget(self.gesture_name_input)
        
        self.status_label = QLabel(f"Stage {self.training_stage}/{self.total_stages}")
        layout.addWidget(self.status_label)
        
        self.capture_btn = QPushButton("Capture Pose")
        self.capture_btn.clicked.connect(self._on_capture_btn_clicked)
        layout.addWidget(self.capture_btn)
        
        self.setLayout(layout)
        
    def showEvent(self, event):
        self.engine.training_mode = True
        super().showEvent(event)
        
    def closeEvent(self, event):
        self.engine.training_mode = False
        super().closeEvent(event)
        
    def _is_stable(self):
        return self.engine.last_stable_vector is not None

    def _on_capture_btn_clicked(self):
        vector = self.engine.last_stable_vector
        self.capture_stage(vector)

    def capture_stage(self, landmarks_vector):
        if landmarks_vector is None:
            QMessageBox.warning(self, "No Hand", "No hand detected in frame.")
            return

        # Require stable detection before capture
        if not self._is_stable():
            QMessageBox.warning(self, "Unstable", "Please hold your hand still.")
            return

        self.captured_vectors.append(landmarks_vector)
        print(f"Stage {self.training_stage}/5 captured")
        self.training_stage += 1

        if self.training_stage > self.total_stages:
            self.status_label.setText("Training Complete")
            self._complete_training()
        else:
            self.status_label.setText(f"Stage {self.training_stage}/{self.total_stages}")

    def _show_replace_improve_dialog(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Gesture Exists")
        msg.setText("This gesture already exists. What would you like to do?")
        
        improve_btn = msg.addButton("Improve (Combine)", QMessageBox.ActionRole)
        replace_btn = msg.addButton("Replace (Overwrite)", QMessageBox.ActionRole)
        cancel_btn = msg.addButton("Cancel", QMessageBox.RejectRole)
        
        msg.exec()
        
        if msg.clickedButton() == improve_btn:
            return "improve"
        elif msg.clickedButton() == replace_btn:
            return "replace"
        return "cancel"

    def _complete_training(self):
        gesture_id = self.gesture_name_input.text().strip()
        if not gesture_id:
            QMessageBox.warning(self, "Error", "Gesture name cannot be empty.")
            self.training_stage = 1
            self.captured_vectors = []
            self.status_label.setText(f"Stage {self.training_stage}/{self.total_stages}")
            return
            
        existing = self.template_registry.get_template(gesture_id)

        if existing:
            user_choice = self._show_replace_improve_dialog()

            if user_choice == "improve":
                existing_vectors = existing.get("vectors", [])
                combined = existing_vectors + self.captured_vectors
                existing["vectors"] = combined[:MAX_VECTORS]

            elif user_choice == "replace":
                existing["vectors"] = self.captured_vectors

            else:
                self.close()
                return

        else:
            self.template_registry.add_template({
                "id": gesture_id,
                "name": gesture_id,
                "vectors": self.captured_vectors,
                "threshold": self.template_registry.threshold,
                "created_at": time.time()
            })

        self.template_registry.save()
        print("Gesture saved successfully")
        self.close()
