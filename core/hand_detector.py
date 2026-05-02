"""
Hand detection module using MediaPipe.
Handles initialization and processing of frames to extract hand landmarks.
"""

import cv2
import mediapipe as mp
import numpy as np
from typing import Optional, Tuple, List


class HandDetector:
    """
    Wrapper for MediaPipe Hands to detect single hand landmarks.
    Maintains persistent MediaPipe instance for performance.
    """

    def __init__(self) -> None:
        """
        Initialize MediaPipe Hands with optimized settings for real-time tracking.
        """
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles

        # Initialize persistent Hands object
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6
        )
        self.last_wrist_position: Optional[Tuple[float, float]] = None

    def process(self, frame: np.ndarray) -> Tuple[np.ndarray, Optional[List[float]]]:
        """
        Process a BGR frame to detect hand landmarks.

        Args:
            frame: Input BGR image from OpenCV.

        Returns:
            Tuple containing:
            - annotated_frame: Frame with landmarks drawn (or original if no hand).
            - landmarks_vector: Flattened list of 63 normalized coordinates (x, y, z)
                                relative to wrist, or None if no hand detected.
        """
        if frame is None:
            return frame, None

        # Convert BGR to RGB for MediaPipe
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Set flag to writeable=False for performance
        rgb_frame.flags.writeable = False
        results = self.hands.process(rgb_frame)
        rgb_frame.flags.writeable = True

        landmarks_vector = None
        annotated_frame = frame.copy()
        self.last_wrist_position = None

        if results.multi_hand_landmarks:
            # We only asked for max_num_hands=1, so take the first one
            hand_landmarks = results.multi_hand_landmarks[0]

            # Draw landmarks on the frame
            self.mp_drawing.draw_landmarks(
                annotated_frame,
                hand_landmarks,
                self.mp_hands.HAND_CONNECTIONS,
                self.mp_drawing_styles.get_default_hand_landmarks_style(),
                self.mp_drawing_styles.get_default_hand_connections_style()
            )

            # Extract and normalize landmarks
            # Landmark 0 is the wrist
            wrist = hand_landmarks.landmark[0]
            wrist_x, wrist_y, wrist_z = wrist.x, wrist.y, wrist.z
            
            # Store absolute un-normalized wrist for Motion Mode tracking
            self.last_wrist_position = (wrist_x, wrist_y)

            landmarks_vector = []
            for lm in hand_landmarks.landmark:
                # Normalize relative to wrist
                norm_x = lm.x - wrist_x
                norm_y = lm.y - wrist_y
                norm_z = lm.z - wrist_z
                landmarks_vector.extend([norm_x, norm_y, norm_z])

        return annotated_frame, landmarks_vector
