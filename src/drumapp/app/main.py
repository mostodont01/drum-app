import signal
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .. import config
from ..library import Library, State
from .backend import Backend

QML = Path(__file__).parent / "qml" / "Main.qml"


def create_engine(backend, fullscreen=False):
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"backend": backend, "kiosk": fullscreen})
    engine.load(str(QML))
    if not engine.rootObjects():
        raise RuntimeError("the window could not be created")
    return engine


def run(fullscreen=False):
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("drumapp")
    app.setDesktopFileName("drumapp")
    backend = Backend(Library(config.index_path()), State(config.state_path()), config.library_dir())
    engine = create_engine(backend, fullscreen)
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    tick = QTimer(interval=300)  # lets Python see the signals
    tick.timeout.connect(lambda: None)
    tick.start()
    code = app.exec()
    backend.player.stop()
    del engine
    return code
