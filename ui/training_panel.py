import time
import numpy as np
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QProgressBar, QMessageBox
)
from PySide6.QtCore import Slot, Signal, QTimer, Qt
from ui.video_widget import VideoWidget

class TrainingPanel(QWidget):
    training_cancelled = Signal()
    training_completed = Signal()

    def __init__(self, engine, gesture_matcher, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.gesture_matcher = gesture_matcher
        
        self.total_stages = 5
        self.current_stage = 1
        self.captured_vectors = []
        self.stage_samples = []  # Accumulates 30 raw frames per stage
        
        self.state = "IDLE" 
        self.target_gesture_name = ""
        self.stage_vector = None
        
        # Premium Minimal UI styling
        self.setStyleSheet("""
            QWidget { 
                background-color: #121212; 
                color: #FFFFFF; 
                font-family: 'Segoe UI', Arial, sans-serif; 
            }
            QLabel { font-size: 14px; }
            QLabel#title { font-size: 24px; font-weight: bold; margin-bottom: 5px; }
            QLabel#stage { font-size: 16px; color: #BBBBBB; }
            QLabel#instruction { font-size: 15px; color: #4CAF50; margin: 10px 0px; }
            QLabel#name { font-size: 18px; font-weight: bold; color: #88CCFF; margin-bottom: 5px; }
            QProgressBar { 
                border: 1px solid #333333; 
                border-radius: 4px; 
                text-align: center; 
                background: #222222; 
                height: 18px;
            }
            QProgressBar::chunk { 
                background-color: #FFFFFF; 
                border-radius: 3px; 
            }
            QPushButton { 
                background-color: #333333; 
                color: white; 
                border: none; 
                padding: 12px 24px; 
                border-radius: 6px; 
                font-size: 14px; 
            }
            QPushButton:hover { background-color: #444444; }
            QPushButton:disabled { background-color: #222222; color: #666666; }
            QPushButton#primary { background-color: #FFFFFF; color: #000000; font-weight: bold; }
            QPushButton#primary:hover { background-color: #DDDDDD; }
            QPushButton#primary:disabled { background-color: #555555; color: #AAAAAA; }
            QPushButton#danger { background-color: #AA3333; }
            QPushButton#danger:hover { background-color: #CC4444; }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(10)
        
        # Header Area
        header_layout = QHBoxLayout()
        title = QLabel("Gesture Training")
        title.setObjectName("title")
        self.stage_label = QLabel(f"Stage {self.current_stage} / {self.total_stages}")
        self.stage_label.setObjectName("stage")
        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(self.stage_label)
        layout.addLayout(header_layout)
        
        self.name_label = QLabel("Gesture: ...")
        self.name_label.setObjectName("name")
        layout.addWidget(self.name_label)
        
        self.instruction_label = QLabel("Click start to begin capturing...")
        self.instruction_label.setObjectName("instruction")
        layout.addWidget(self.instruction_label)
        
        # Live Camera Preview
        self.video_widget = VideoWidget()
        layout.addWidget(self.video_widget, stretch=1)
        
        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)
        
        # Controls Area
        controls_layout = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.clicked.connect(self.cancel_training)
        
        self.recapture_btn = QPushButton("Re-Capture")
        self.recapture_btn.clicked.connect(self.start_stage)
        self.recapture_btn.setEnabled(False)
        
        self.continue_btn = QPushButton("Continue")
        self.continue_btn.setObjectName("primary")
        self.continue_btn.clicked.connect(self.next_stage)
        self.continue_btn.setEnabled(False)
        
        controls_layout.addWidget(self.cancel_btn)
        controls_layout.addStretch()
        controls_layout.addWidget(self.recapture_btn)
        controls_layout.addWidget(self.continue_btn)
        
        layout.addLayout(controls_layout)
        
        # State capturing properties
        self.capture_time_required = 1.5 # 1.5 seconds validation
        self.capture_timer = QTimer(self)
        self.capture_timer.setInterval(50) # 50ms accumulator
        self.capture_timer.timeout.connect(self._on_tick)
        self.current_capture_time = 0.0
        
        self.engine.frame_ready.connect(self.video_widget.receive_frame)
        self.engine.detection_stopped.connect(self.video_widget.clear_frame)

    @Slot(str)
    def start_training(self, gesture_name: str):
        """Entry point called by main window string validation"""
        self.target_gesture_name = gesture_name
        self.name_label.setText(f"Gesture: {gesture_name}")
        self.current_stage = 1
        self.captured_vectors = []
        self.cancel_btn.setEnabled(True)
        self.engine.training_mode = True
        self.start_stage()
        
    @Slot()
    def start_stage(self):
        """Reset validation logic for the active stage loop"""
        self.stage_label.setText(f"Stage {self.current_stage} / {self.total_stages}")
        self.progress_bar.setValue(0)
        self.recapture_btn.setEnabled(False)
        self.continue_btn.setEnabled(False)
        self.state = "AWAIT_HAND"
        self.instruction_label.setText("Position your hand and hold steady...")
        self.instruction_label.setStyleSheet("color: #4CAF50;")
        self.status_label.setText("")
        self.current_capture_time = 0.0
        self.stage_vector = None
        self.stage_samples = []  # Clear accumulation buffer for this stage
        self.capture_timer.start()
        
    @Slot()
    def _on_tick(self):
        """Polls engine every 50 ms. Accumulates 30 stable frames then computes mean vector."""
        REQUIRED_SAMPLES = 30  # 30 consecutive stable frames per spec

        if self.state not in ["AWAIT_HAND", "CAPTURING"]:
            return

        vector = self.engine.last_stable_vector
        if vector is not None:
            if self.state == "AWAIT_HAND":
                self.state = "CAPTURING"
                self.instruction_label.setText("Hold steady...")
                self.stage_samples = []

            self.stage_samples.append(list(vector))

            progress = int((len(self.stage_samples) / REQUIRED_SAMPLES) * 100)
            self.progress_bar.setValue(min(progress, 100))

            if len(self.stage_samples) >= REQUIRED_SAMPLES:
                # Compute 30-frame mean vector (63D)
                mean_vec = np.mean(self.stage_samples, axis=0).tolist()
                self._capture_success(mean_vec)
        else:
            if self.state == "CAPTURING":
                self.state = "AWAIT_HAND"
                self.stage_samples = []  # Reset on hand loss
                self.instruction_label.setText("Hand lost. Position your hand and hold steady...")
                self.instruction_label.setStyleSheet("color: #FF9800;")
                self.current_capture_time = 0.0
                self.progress_bar.setValue(0)
                
    def _capture_success(self, vector):
        self.state = "CAPTURED"
        self.capture_timer.stop()
        self.stage_vector = vector
        self.progress_bar.setValue(100)
        self.instruction_label.setText("Stage Captured! Re-capture or Continue.")
        self.instruction_label.setStyleSheet("color: #00BCD4;")
        self.recapture_btn.setEnabled(True)
        self.continue_btn.setEnabled(True)
        
    @Slot()
    def next_stage(self):
        if self.state != "CAPTURED":
            return
            
        self.captured_vectors.append(self.stage_vector)
        self.current_stage += 1
        
        if self.current_stage > self.total_stages:
            self._finish_training()
        else:
            self.start_stage()
            
    def _show_replace_improve_dialog(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Gesture Exists")
        msg.setText(f"Gesture '{self.target_gesture_name}' already exists. What would you like to do?")
        
        improve_btn = msg.addButton("Improve (Combine)", QMessageBox.ActionRole)
        replace_btn = msg.addButton("Replace (Overwrite)", QMessageBox.ActionRole)
        cancel_btn = msg.addButton("Cancel", QMessageBox.RejectRole)
        msg.exec()
        
        if msg.clickedButton() == improve_btn:
            return "improve"
        elif msg.clickedButton() == replace_btn:
            return "replace"
        return "cancel"
        
    def _finish_training(self):
        self.state = "TRAINING_COMPLETE"
        self.instruction_label.setText("All stages captured!")
        self.status_label.setText("Saving gesture...")
        self.recapture_btn.setEnabled(False)
        self.continue_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        
        existing = self.gesture_matcher.get_template(self.target_gesture_name)
        
        MAX_VECTORS = 5  # Authoritative 5-stage cap
        
        if existing:
            user_choice = self._show_replace_improve_dialog()
            if user_choice == "improve":
                arrays = existing.get("templates", existing.get("vectors", []))
                if "vector" in existing and not arrays:
                    arrays = [existing["vector"]]
                    
                combined = arrays + self.captured_vectors
                existing["templates"] = combined[:MAX_VECTORS]
                
                # Clean up legacy keys
                if "vectors" in existing: del existing["vectors"]
                if "vector" in existing: del existing["vector"]
                
            elif user_choice == "replace":
                existing["templates"] = self.captured_vectors
                if "vectors" in existing: del existing["vectors"]
                if "vector" in existing: del existing["vector"]
            else:
                self.cancel_training()
                return
        else:
            self.gesture_matcher.add_template({
                "id": self.target_gesture_name,
                "name": self.target_gesture_name,
                "templates": self.captured_vectors,
                "threshold": self.gesture_matcher.threshold,
                "created_at": time.time()
            })
            
        self.gesture_matcher.save()
        self.status_label.setText("Gesture Saved Successfully!")
        self.status_label.setStyleSheet("color: #4CAF50; font-weight: bold;")
        self.engine.training_mode = False
        
        QTimer.singleShot(1500, self.training_completed.emit)
        
    @Slot()
    def cancel_training(self):
        self.capture_timer.stop()
        self.engine.training_mode = False
        self.cancel_btn.setEnabled(True) 
        self.training_cancelled.emit()
