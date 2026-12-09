"""Prueba de Windows: abre Omnia Desktop con PySide6 (sustituye a ui/omnia-ui)."""
import os
import sys
from pathlib import Path

os.environ["QML_XHR_ALLOW_FILE_READ"] = "1"
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

root = Path(__file__).resolve().parent.parent
token = Path(os.environ["LOCALAPPDATA"]) / "omnia" / "run" / "token"
# Api.qml antepone «file://»: la barra inicial forma file:///C:/...
app = QApplication(sys.argv + ["--token", "/" + token.as_posix()])
engine = QQmlApplicationEngine()
engine.load(QUrl.fromLocalFile(str(root / "ui" / "qml" / "manager-window.qml")))
sys.exit(app.exec() if engine.rootObjects() else 1)
