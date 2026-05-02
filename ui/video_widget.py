"""
Video display widget for SignMind X.
Handles rendering of camera frames using PySide6.
"""

import cv2
import numpy as np
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtCore import Qt, Slot


class VideoWidget(QWidget):
    """
    Widget to display camera feed.
    Maintains aspect ratio and handles BGR to RGB conversion.
    """

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        self._current_image: QImage = None
        # Set a minimum size
        self.setMinimumSize(320, 240)
        # Set background color to black
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("background-color: black;")
        
        # Setup status label
        self._status_label = QLabel(self)
        self._status_label.setAlignment(Qt.AlignCenter)
        self._status_label.setStyleSheet("color: white; font-size: 16px; font-weight: bold;")
        self._status_label.setText("Detection Stopped")
        self._status_label.hide() # Hidden initially or until stopped

        # Layout for centering the label
        layout = QVBoxLayout(self)
        layout.addWidget(self._status_label)
        layout.setAlignment(Qt.AlignCenter)
        self.setLayout(layout)

    @Slot(np.ndarray)
    def receive_frame(self, frame: np.ndarray) -> None:
        """
        Slot to receive a new frame from DetectionEngine.
        Converts numpy array to QImage and triggers update.
        """
        if frame is None:
            return

        # Hide status label when receiving frames
        if self._status_label.isVisible():
            self._status_label.hide()

        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Get dimensions
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        
        self._current_image = QImage(
            rgb_frame.data, 
            w, 
            h, 
            bytes_per_line, 
            QImage.Format_RGB888
        ).copy()
        
        # Trigger repaint
        self.update()

    @Slot()
    def clear_frame(self) -> None:
        """
        Clear the current frame and display status message.
        """
        self._current_image = None
        self._status_label.setText("Detection Stopped")
        self._status_label.show()
        self.update()

    def paintEvent(self, event) -> None:
        """Render the current image maintaining aspect ratio."""
        painter = QPainter(self)
        try:
            painter.fillRect(self.rect(), Qt.black)
            
            if self._current_image and not self._current_image.isNull():
                # Scale image to fit widget while maintaining aspect ratio
                scaled_image = self._current_image.scaled(
                    self.size(),
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                
                # Center the image
                x = (self.width() - scaled_image.width()) // 2
                y = (self.height() - scaled_image.height()) // 2
                
                painter.drawImage(x, y, scaled_image)
        finally:
            painter.end()
