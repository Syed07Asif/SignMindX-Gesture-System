"""
Entry point for SignMind X application.
"""

import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow


def main():
    """Main application loop."""
    print("SignMind X: Starting application...")
    
    app = QApplication(sys.argv)
    
    # Phase 5: Global font upgrade — Inter with Segoe UI fallback
    from PySide6.QtGui import QFont, QFontDatabase
    QFontDatabase.addApplicationFont("assets/fonts/Inter-Regular.ttf")
    QFontDatabase.addApplicationFont("assets/fonts/Inter-SemiBold.ttf")
    preferred = QFont("Inter", 10)
    preferred.setStyleHint(QFont.StyleHint.SansSerif)
    app.setFont(preferred)

    import ui.main_window

    # Create and show main window
    window = MainWindow()
    ui.main_window.main_window_instance = window
    window.show()
    
    print("SignMind X: Application running.")
    sys.exit(app.exec())



if __name__ == "__main__":
    main()
