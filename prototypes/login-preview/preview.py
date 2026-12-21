"""Run the ChaacUX login design with mock accounts and no system actions."""
import argparse
from configparser import ConfigParser
from pathlib import Path

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView

THEME = Path(__file__).resolve().parent / "chaacux-realms"
app = QGuiApplication([])


class Configuration(QObject):
    def __init__(self, realm, parent):
        super().__init__(parent)
        config = ConfigParser()
        config.read([THEME / "theme.conf", THEME / "theme.conf.user"])
        self.realm = realm or config.get("General", "Realm", fallback="")

    @Slot(str, result=str)
    def stringValue(self, key):
        return self.realm if key == "Realm" else ""


class DemoGreeter(QObject):
    loginFailed = Signal()
    hostName = Property(str, lambda self: "CHAAC", constant=True)
    canReboot = Property(bool, lambda self: True, constant=True)
    canPowerOff = Property(bool, lambda self: True, constant=True)

    @Slot(str, str, int)
    def login(self, _account, _password, _session):
        QTimer.singleShot(80, self.loginFailed.emit)

    @Slot()
    def reboot(self):
        pass

    @Slot()
    def powerOff(self):
        pass


def open_preview(realm=None):
    view = QQuickView()
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    view.setTitle("ChaacUX login preview")
    context = view.rootContext()
    view.demo = DemoGreeter(view)
    for key, value in {
        "config": Configuration(realm, view),
        "sddm": view.demo,
        "userModel": {"lastUser": "zzz"},
        "sessionModel": [{"name": "Niri"}, {"name": "GNOME"}],
    }.items():
        context.setContextProperty(key, value)
    view.setSource(QUrl.fromLocalFile(THEME / "Main.qml"))
    view.resize(1440, 810)
    return view


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--realm", choices=("celestial", "terrestrial", "xibalba"))
    args = parser.parse_args()
    window = open_preview(args.realm)
    if window.status() == QQuickView.Status.Error:
        raise SystemExit(1)
    window.show()
    raise SystemExit(app.exec())
