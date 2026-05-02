import sys
from PySide6.QtWidgets import QApplication, QPushButton

app = QApplication(sys.argv)
btn = QPushButton("Test")
btn.setStyleSheet("""
QPushButton {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #0B9CA8, stop:1 #1BC6D4
    );
}
""")
print(btn.styleSheet())
btn.show()
QTimer.singleShot(1000, app.quit)
app.exec()
