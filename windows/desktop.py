"""Prueba de Windows: abre Omnia Desktop con PySide6 (sustituye a ui/omnia-ui)."""
import os
import sys
from pathlib import Path

os.environ["QML_XHR_ALLOW_FILE_READ"] = "1"
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

from PySide6.QtCore import QUrl
from PySide6.QtGui import QColor, QPalette
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

root = Path(__file__).resolve().parent.parent
token = Path(os.environ["LOCALAPPDATA"]) / "omnia" / "run" / "token"
# Api.qml antepone «file://»: la barra inicial forma file:///C:/...
app = QApplication(sys.argv + ["--token", "/" + token.as_posix()])
# El estilo Basic pinta claro por defecto (el campo de carpetas salía blanco)
palette = QPalette()
for role, color in (("Window", "#0B0F14"), ("Base", "#121A24"), ("Button", "#1A2431"), ("Text", "#E8EEF5"),
                    ("WindowText", "#E8EEF5"), ("ButtonText", "#E8EEF5"), ("Highlight", "#4DA3FF"), ("Mid", "#2A3646")):
    palette.setColor(getattr(QPalette.ColorRole, role), QColor(color))
app.setPalette(palette)
engine = QQmlApplicationEngine()
engine.load(QUrl.fromLocalFile(str(root / "ui" / "qml" / "manager-window.qml")))
sys.exit(app.exec() if engine.rootObjects() else 1)
