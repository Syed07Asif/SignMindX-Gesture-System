"""
Stability filter for gesture detection.
Smoothes raw detection signals to prevent flickering.
"""

from collections import deque


class StabilityFilter:
    """
    Filters raw detection flags using a sliding window.
    Ensures a gesture is consistent before considering it valid.
    """

    def __init__(self, window_size: int = 5, required_consistency: int = 3) -> None:
        """
        Initialize the stability filter.

        Args:
            window_size: Number of frames to consider in history.
            required_consistency: Minimum number of positive detections required in window.
        """
        self._history = deque(maxlen=window_size)
        self._required_consistency = required_consistency

    def update(self, detection_flag: bool) -> bool:
        """
        Update the filter with a new detection result.

        Args:
            detection_flag: True if hand detected in current frame, False otherwise.

        Returns:
            bool: True if stable detection condition is met, False otherwise.
        """
        self._history.append(detection_flag)
        
        # Count positive detections in history
        positive_count = sum(self._history)
        
        return positive_count >= self._required_consistency
