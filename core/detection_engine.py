"""
Detection engine for SignMind X.
Runs in a separate thread to handle frame capture and processing.
"""

import cv2
import numpy as np
import time
import json
import os
from collections import deque
from PySide6.QtCore import QThread, Signal, QMutex, QWaitCondition
from .camera_manager import CameraManager
from .hand_detector import HandDetector
from .gesture_matcher import GestureMatcher
from .motion_detector import MotionDetector


class DetectionEngine(QThread):
    """
    Worker thread for capturing frames and running detection.
    Emits processed frames via signals.
    """
    frame_ready = Signal(np.ndarray)  # Signal to send frame to UI
    detection_stopped = Signal()
    gesture_triggered = Signal(str)
    motion_triggered = Signal(str) # Emits direction: UP, DOWN, LEFT, RIGHT
    capture_progress = Signal(int, int) # Signal (current_count, required_frames)
    # Feedback layer signals
    chain_status_changed = Signal(str, list)  # (status, buffer)
    confidence_updated = Signal(float)        # 0.0 – 1.0
    state_changed = Signal(str)               # READY / COOLDOWN / WAIT_RELEASE

    def __init__(self) -> None:
        super().__init__()
        self._is_running = False
        self._mutex = QMutex()
        self._camera_manager = CameraManager()  # Singleton instance
        self.hand_detector = None  # Initialized in run
        self._gesture_matcher = GestureMatcher()
        self.matcher = self._gesture_matcher # maintain alias for existing UI hooks
        self._motion_detector = MotionDetector()
        
        self.last_stable_vector = None
        self.last_recognized_gesture = None
        
        # Gesture Stability Window
        self.gesture_stability_window = deque(maxlen=5)
        # To store distance for debug printing
        self.last_match_distance = None

        # Execution State Machine Attributes
        self.current_state = "READY"
        self.last_execution_time = 0.0
        self.EXECUTION_COOLDOWN_MS = 250
        self.cooldown_start_time = 0
        self.cooldown_duration = 0.7  # 700 milliseconds
        self.last_executed_gesture = None
        self.require_release = False
        
        # Release detection attributes
        self.release_frame_count = 0
        self.required_release_frames = 3
        self.release_distance_margin = 0.15
        self.current_distance = None

        # Training Mode Attributes
        self.training_mode = False
        self.capture_buffer = []
        self.training_gesture_id = None
        self.required_frames = 30
        
        # Temporal Smoothing
        self.landmark_buffer = deque(maxlen=3)
        self.use_smoothing = False
        
        self.motion_mode = False
        
        # --- Chain Engine State ---
        self.settings_path = "config/system_settings.json"

        if os.path.exists(self.settings_path):
            with open(self.settings_path, "r") as f:
                settings = json.load(f)
        else:
            settings = {}

        self.terminator_gesture_id = settings.get("terminator_gesture")
        self.pending_chain_window_ms = settings.get("pending_chain_window_ms", 1300)
        self.chain_timeout_ms = 1500          # total chain window
        self.chain_grace_ms = 600             # grace before timeout countdown
        self.chain_last_progress_time = 0     # track last valid gesture progress

        self.chain_buffer = []
        self.chain_state = "READY"
        self.chain_start_time = None

    def start_engine(self) -> None:
        """Start the detection thread safely."""
        self._mutex.lock()
        if not self._is_running:
            self._is_running = True
            self.start()  # QThread.start()
        self._mutex.unlock()

    def stop(self) -> None:
        """Alias for stop_engine to satisfy safety hooks."""
        self.stop_engine()

    def reload_templates(self) -> None:
        """Hot-reload gesture templates without restarting the engine thread.
        Safe to call from the main thread — matcher's load_templates() replaces
        in-memory state atomically between detection cycles."""
        try:
            self._gesture_matcher.load_templates()
            print("[DetectionEngine] Gesture templates reloaded.")
        except Exception as e:
            print(f"[DetectionEngine] Error reloading templates: {e}")

    def stop_engine(self) -> None:
        """Stop the detection thread safely."""
        self._mutex.lock()
        self._is_running = False
        self._mutex.unlock()
        
        # Wait for thread to finish
        self.wait()
        
        # Emit signal that detection has fully stopped
        self.detection_stopped.emit()

    def _trigger_static_action(self, gesture_id: str) -> None:
        current_time = time.time() * 1000
        if current_time - self.last_execution_time < self.EXECUTION_COOLDOWN_MS:
            return
            
        print(f"[ACTION] Static: {gesture_id}")
        self.gesture_triggered.emit(gesture_id)
        self.last_execution_time = current_time

    def _trigger_chain_action(self, chain_list: list) -> None:
        current_time = time.time() * 1000
        if current_time - self.last_execution_time < self.EXECUTION_COOLDOWN_MS:
            return
            
        print(f"[ACTION] Chain: {chain_list}")
        chain_id = "->".join(chain_list)
        self.gesture_triggered.emit(chain_id)
        self.last_execution_time = current_time
        
    def _reset_chain_state(self) -> None:
        self.chain_buffer = []
        self.chain_state = "READY"
        self.chain_start_time = None
        self.chain_last_progress_time = 0

    def _is_chain_start(self, gesture_id):
        from .chain_registry import ChainRegistry

        registry = ChainRegistry()

        for chain in registry._chains:
            sequence = chain.get("sequence", [])
            if sequence and sequence[0] == gesture_id:
                return True

        return False

    def _is_valid_chain_progress(self, sequence):
        from .chain_registry import ChainRegistry
        registry = ChainRegistry()

        for chain in registry._chains:
            full_sequence = chain.get("sequence", [])
            if sequence == full_sequence[:len(sequence)]:
                return True
        return False

    def _is_exact_chain_match(self, sequence):
        from .chain_registry import ChainRegistry
        registry = ChainRegistry()

        for chain in registry._chains:
            if chain.get("sequence") == sequence:
                return True
        return False

    def _notify_chain_timeout(self) -> None:
        print("[CHAIN] Abandoned (Timeout)")

    def capture_template(self, gesture_id: str) -> None:
        """
        Initiate the 30-frame capture sequence for a new template.
        """
        self.training_mode = True
        self.capture_buffer = []
        self.training_gesture_id = gesture_id
        # Explicit initialization of progress UI
        self.capture_progress.emit(0, self.required_frames)
        print(f"Started training for: {gesture_id}")

    def run(self) -> None:
        """Main thread loop."""
        print("DetectionEngine: Thread started.")
        
        # Initialize HandDetector inside the thread
        if self.hand_detector is None:
             self.hand_detector = HandDetector()

        while True:
            self._mutex.lock()
            if not self._is_running:
                self._mutex.unlock()
                break
            self._mutex.unlock()

            # Grab frame from CameraManager
            ret, frame = self._camera_manager.get_frame()
            
            if not self._camera_manager.is_opened() or not ret or frame is None:
                print("[CAMERA] Frame read failed. Attempting recovery...")
                self._camera_manager._recover_camera()
                continue
            
            if ret and frame is not None:
                # Process frame with HandDetector
                annotated_frame, landmarks_vector = self.hand_detector.process(frame)
                
                wrist_pos = self.hand_detector.last_wrist_position
                
                # --- MOTION MODE OVERRIDE ---
                if self.motion_mode:
                    
                    if wrist_pos:
                        direction = self._motion_detector.process([wrist_pos[0], wrist_pos[1]])
                    else:
                        direction = self._motion_detector.process(None)
                        
                    if direction:
                        current_time = time.time() * 1000
                        if current_time - self.last_execution_time >= self.EXECUTION_COOLDOWN_MS:
                            self.motion_triggered.emit(direction)
                            self.last_execution_time = current_time
                        
                    if self._is_running:
                        self.frame_ready.emit(annotated_frame)
                    continue
                # -----------------------------
                
                # Check if a hand is detected
                if landmarks_vector is not None:
                    # Update last stable vector
                    self.last_stable_vector = landmarks_vector

                    if self.use_smoothing:
                        self.landmark_buffer.append(landmarks_vector)
                        
                        if len(self.landmark_buffer) == self.landmark_buffer.maxlen:
                            # Weighted smoothing (recent frames slightly stronger)
                            weights = np.array([0.2, 0.3, 0.5])
                            stacked = np.array(self.landmark_buffer)
                            smoothed = np.average(stacked, axis=0, weights=weights)
                            landmarks_vector = smoothed.tolist()
                            self.last_stable_vector = landmarks_vector
                    
                    # Match gesture directly on raw vector first
                    # IMPORTANT: We need distance even if match fails for release logic
                    # match() returns None if threshold not met, but we need distance anyway.
                    # Current match() returns (None, distance) if no match.
                    raw_gesture_id, distance = self._gesture_matcher.match(landmarks_vector)

                    self.current_distance = distance

                    # Emit confidence (0.0 – 1.0) for UI feedback
                    threshold = self._gesture_matcher.threshold
                    if threshold > 0 and distance != float('inf'):
                        confidence = max(0.0, 1.0 - (distance / threshold))
                    else:
                        confidence = 0.0
                    self.confidence_updated.emit(confidence)

                    # Store distance if matched
                    if raw_gesture_id:
                        self.last_match_distance = distance
                    
                    # Add to stability window (append None if no match)
                    self.gesture_stability_window.append(raw_gesture_id)
                else:
                    self.last_stable_vector = None
                    self.current_distance = float('inf') # No hand means infinite distance
                    self.gesture_stability_window.append(None)
                    
                    # Reset motion mode tracking effectively
                    self._motion_detector.process(None)
                    self.gesture_stability_window.append(None)
                
                # Determine stable gesture
                stable_gesture = None
                # Check if any gesture appears at least 3 times in the window of 5
                # We iterate through unique non-None items in the window
                current_window = list(self.gesture_stability_window)
                for gid in set(current_window):
                    if gid is not None and current_window.count(gid) >= 3:
                        stable_gesture = gid
                        break

                # ------------------------------------------------------------------
                # TRAINING MODE LOGIC
                # ------------------------------------------------------------------
                if self.training_mode:
                    # Action execution disabled during active multi-template training
                    pass
                else:
                    current_time_s = time.time()

                    if self.current_state == "READY":
                        current_time = int(current_time_s * 1000)
                        
                        # Evaluate timeouts first regardless of current gesture
                        if self.chain_state == "PENDING_CHAIN":
                            if current_time - self.chain_start_time > self.pending_chain_window_ms:
                                print("[CHAIN] Pending expired → Static")
                                first = self.chain_buffer[0]
                                self._trigger_static_action(first)
                                self._reset_chain_state()
                                
                                self.last_executed_gesture = first
                                self.current_state = "COOLDOWN"
                                self.cooldown_start_time = time.time()
                                self.require_release = True
                                print("[STATE] READY → COOLDOWN")
                                self.state_changed.emit("COOLDOWN")
                                self.chain_status_changed.emit("reset", [])
                                stable_gesture = None
                        
                        elif self.chain_state == "CHAIN_ACTIVE":
                            elapsed = current_time - self.chain_last_progress_time
                            
                            # Allow grace window before enforcing timeout
                            if elapsed > (self.chain_timeout_ms + self.chain_grace_ms):
                                print("[CHAIN] Timeout reset → WAIT_RELEASE")
                                self._notify_chain_timeout()
                                self._reset_chain_state()

                                # Force release before allowing new gesture
                                self.current_state = "WAIT_RELEASE"
                                self.state_changed.emit("WAIT_RELEASE")
                                self.chain_status_changed.emit("reset", [])
                                stable_gesture = None

                        if stable_gesture is not None:
                            # --- TERMINATOR ---
                            if self.terminator_gesture_id and stable_gesture == self.terminator_gesture_id:
                                if self.chain_state == "CHAIN_ACTIVE":
                                    if self._is_exact_chain_match(self.chain_buffer):
                                        print(f"[CHAIN] Completed: {self.chain_buffer}")
                                        self._trigger_chain_action(self.chain_buffer)
                                        
                                        action_str = "->".join(self.chain_buffer)
                                        self.last_executed_gesture = action_str
                                        self.current_state = "COOLDOWN"
                                        self.cooldown_start_time = time.time()
                                        self.require_release = True
                                        print("[STATE] READY → COOLDOWN")
                                        self.state_changed.emit("COOLDOWN")
                                        self.chain_status_changed.emit("completed", self.chain_buffer.copy())
                                    else:
                                        print("[CHAIN] Terminator but sequence mismatch")
                                
                                self._reset_chain_state()
                            
                            # --- READY STATE ---
                            elif self.chain_state == "READY":
                                if self._is_chain_start(stable_gesture):
                                    self.chain_buffer = [stable_gesture]
                                    self.chain_state = "PENDING_CHAIN"
                                    self.chain_start_time = current_time
                                    self.chain_last_progress_time = current_time
                                    print(f"[CHAIN] Pending: {self.chain_buffer}")
                                    self.chain_status_changed.emit("pending", self.chain_buffer.copy())
                                else:
                                    # Only trigger static if NOT chain start
                                    self._trigger_static_action(stable_gesture)

                                    self.last_executed_gesture = stable_gesture
                                    self.current_state = "COOLDOWN"
                                    self.cooldown_start_time = time.time()
                                    self.require_release = True
                                    print("[STATE] READY → COOLDOWN")
                                    self.state_changed.emit("COOLDOWN")
                            
                            # --- PENDING_CHAIN ---
                            elif self.chain_state == "PENDING_CHAIN":
                                if stable_gesture != self.chain_buffer[0]:
                                    self.chain_buffer.append(stable_gesture)
                                    self.chain_state = "CHAIN_ACTIVE"
                                    self.chain_start_time = current_time
                                    self.chain_last_progress_time = current_time
                                    print(f"[CHAIN] Active: {self.chain_buffer}")
                                    self.chain_status_changed.emit("active", self.chain_buffer.copy())
                            
                            # --- CHAIN_ACTIVE ---
                            elif self.chain_state == "CHAIN_ACTIVE":
                                # If new gesture different from last
                                if stable_gesture != self.chain_buffer[-1]:
                                    if self._is_valid_chain_progress(self.chain_buffer + [stable_gesture]):
                                        self.chain_buffer.append(stable_gesture)
                                        self.chain_start_time = current_time
                                        self.chain_last_progress_time = current_time
                                        print(f"[CHAIN] Added: {self.chain_buffer}")
                                        self.chain_status_changed.emit("active", self.chain_buffer.copy())
                                    else:
                                        print("[CHAIN] Invalid continuation")
                                        self.chain_status_changed.emit("invalid", self.chain_buffer.copy())
                                        self._reset_chain_state()
                                        self.chain_status_changed.emit("reset", [])
                                        self.current_state = "WAIT_RELEASE"
                                        self.state_changed.emit("WAIT_RELEASE")
                                        self.release_frame_count = 0
                                        self.require_release = True
                                        stable_gesture = None
                                        print("[STATE] CHAIN_ACTIVE → WAIT_RELEASE")

                    elif self.current_state == "COOLDOWN":
                        if current_time_s - self.cooldown_start_time >= self.cooldown_duration:
                            # Transition to WAIT_RELEASE
                            self.current_state = "WAIT_RELEASE"
                            self.state_changed.emit("WAIT_RELEASE")
                            print("[STATE] COOLDOWN → WAIT_RELEASE")

                    elif self.current_state == "WAIT_RELEASE":
                        # Release condition: Distance based logic
                        # Calculate release threshold based on match threshold
                        release_threshold = self._gesture_matcher.threshold + self.release_distance_margin

                        # If current distance is large enough (or hand lost)
                        if self.current_distance > release_threshold:
                             self.release_frame_count += 1
                        else:
                             self.release_frame_count = 0

                        # Check if released for enough frames
                        if self.release_frame_count >= self.required_release_frames:
                            # Transition back to READY
                            self.current_state = "READY"
                            self.state_changed.emit("READY")
                            self.require_release = False
                            self.release_frame_count = 0
                            print("[STATE] WAIT_RELEASE → READY")

                # Emit the annotated frame
                self.frame_ready.emit(annotated_frame)
            else:
                # Avoid busy loop if camera is not ready or failing
                time.sleep(0.01)
                
            # Cap frame rate slightly to avoid 100% CPU usage if camera is fast
            time.sleep(1/30)

        print("DetectionEngine: Thread stopped.")
