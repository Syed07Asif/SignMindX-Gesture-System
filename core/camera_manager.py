"""
Camera management for SignMind X.
Handles OpenCV capture, thread safety, and resource management.
"""

import cv2
import threading
from typing import Optional, Tuple
import numpy as np


class CameraError(Exception):
    """Custom exception for camera errors."""
    pass


class CameraManager:
    """
    Singleton class for managing camera access.
    Thread-safe implementation using a lock.
    """
    _instance: Optional['CameraManager'] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> 'CameraManager':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(CameraManager, cls).__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, '_initialized', False):
            return
            
        self._cap: Optional[cv2.VideoCapture] = None
        self._is_running: bool = False
        self._camera_lock: threading.Lock = threading.Lock()
        self._device_id: int = 0
        self._width: int = 640
        self._height: int = 480
        self._initialized = True

    def start(self) -> None:
        """
        Start the camera capture.
        Prevents double start and raises CameraError if camera fails.
        """
        with self._camera_lock:
            if self._is_running:
                print("CameraManager: Already running.")
                return

            print(f"CameraManager: Starting camera (device={self._device_id})...")
            
            # Initialize VideoCapture
            self._cap = cv2.VideoCapture(self._device_id, cv2.CAP_ANY)
            
            if not self._cap.isOpened():
                self._cap = None
                raise CameraError(f"Could not open camera device {self._device_id}")

            # Set resolution
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
            
            # Verify if camera is actually readable
            ret, _ = self._cap.read()
            if not ret:
                self._cap.release()
                self._cap = None
                raise CameraError(f"Camera device {self._device_id} opened but returned no frame.")

            self._is_running = True
            print("CameraManager: Camera started successfully.")

    def stop(self) -> None:
        """
        Stop the camera capture and release resources.
        Safe to call multiple times.
        """
        with self._camera_lock:
            if not self._is_running:
                return

            print("CameraManager: Stopping camera...")
            self._is_running = False
            
            if self._cap:
                self._cap.release()
                self._cap = None
            
            print("CameraManager: Camera stopped.")

    def get_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """
        Retrieve the latest frame from the camera.
        Thread-safe.
        
        Returns:
            Tuple[bool, Optional[np.ndarray]]: (success, frame)
        """
        with self._camera_lock:
            if not self._is_running or self._cap is None:
                return False, None
            
            ret, frame = self._cap.read()
            if not ret or frame is None:
                return False, None
                
            return True, frame

    def is_opened(self) -> bool:
        """Check if camera is actually opened natively."""
        with self._camera_lock:
            return self._cap is not None and self._cap.isOpened()

    def _recover_camera(self):
        """Attempt to blindly release and reconnect the camera capture upon frame drops natively."""
        try:
            if hasattr(self, "_cap") and self._cap:
                self._cap.release()
        except Exception:
            pass

        import time
        time.sleep(1)  # allow OS to release device

        try:
            self._cap = cv2.VideoCapture(self._device_id, cv2.CAP_ANY)
            if self._cap.isOpened():
                self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
                self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
                print("[CAMERA] Successfully reconnected.")
            else:
                print("[CAMERA] Reconnect failed.")
        except Exception as e:
            print(f"[CAMERA] Recovery error: {e}")

    def is_running(self) -> bool:
        """Check if camera is currently running."""
        with self._camera_lock:
            return self._is_running
