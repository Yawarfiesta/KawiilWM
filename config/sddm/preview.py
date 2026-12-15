#!/usr/bin/env python3
"""Open the KawiilWM greeter in a regular window with inert SDDM substitutes."""

import argparse
from pathlib import Path
import sys
import tempfile

from PySide6 import QtMultimedia  # noqa: F401 - register QtMultimedia QML types
from PySide6.QtCore import (
    QAbstractListModel, QModelIndex, QObject, Property, QSettings, QSize,
    Qt, QTimer, QUrl, Signal, Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView

from stage import DEFAULT_VIDEO, stage


class ThemeConfig(QObject):
    def __init__(self, directory, parent=None):
        super().__init__(parent)
        self.defaults = QSettings(str(directory / "theme.conf"), QSettings.Format.IniFormat)
        self.overrides = QSettings(str(directory / "theme.conf.user"), QSettings.Format.IniFormat)

    @Slot(str, result=str)
    def stringValue(self, name):
        return self.overrides.value(name, self.defaults.value(name, "", str), str)


class PreviewSessions(QAbstractListModel):
    names = ("Hyprland", "GNOME", "GNOME Classic")
    name_role = Qt.ItemDataRole.UserRole + 1

    @Property(int, constant=True)
    def lastIndex(self):
        return 0

    def roleNames(self):
        return {self.name_role: b"name"}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.names)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and role in (self.name_role, Qt.ItemDataRole.DisplayRole):
            return self.names[index.row()]


class PreviewUser(QObject):
    @Property(str, constant=True)
    def lastUser(self):
        return "demo"


class PreviewSddm(QObject):
    loginSucceeded = Signal()
    loginFailed = Signal()
    simulatedPower = Signal(str)

    @Property(str, constant=True)
    def hostName(self):
        return "KAWIIL"

    @Property(bool, constant=True)
    def canReboot(self):
        return True

    @Property(bool, constant=True)
    def canPowerOff(self):
        return True

    @Slot(str, str, int)
    def login(self, account, password, session):
        outcome = self.loginSucceeded if account and password and session >= 0 else self.loginFailed
        QTimer.singleShot(220, outcome.emit)

    @Slot()
    def reboot(self):
        self.simulatedPower.emit("restart")

    @Slot()
    def powerOff(self):
        self.simulatedPower.emit("shut down")


def load_view(directory: Path, width: int, height: int) -> QQuickView:
    view = QQuickView()
    view.setTitle("KawiilWM — simulated greeter")
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    size = QSize(width, height)
    view.setMinimumSize(size)
    view.setMaximumSize(size)
    view.resize(width, height)
    proxy = PreviewSddm(view)
    proxy.simulatedPower.connect(lambda name: view.setTitle(f"KawiilWM preview — simulated {name}"))
    for key, value in {
        "config": ThemeConfig(directory, view),
        "sddm": proxy,
        "sessionModel": PreviewSessions(view),
        "userModel": PreviewUser(view),
    }.items():
        value.setObjectName(key)
        view.rootContext().setContextProperty(key, value)
    view.setSource(QUrl.fromLocalFile(str(directory / "Main.qml")))
    return view


def dimensions(value: str) -> tuple[int, int]:
    try:
        width, height = map(int, value.lower().split("x"))
        if width < 280 or height < 245:
            raise ValueError
    except ValueError as error:
        raise argparse.ArgumentTypeError("Expected WIDTHxHEIGHT, at least 280x245") from error
    return width, height


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", type=Path, help="Open an already staged theme (including its .user override)")
    parser.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument("--size", type=dimensions, default=(1024, 576))
    args = parser.parse_args()
    app = QGuiApplication([sys.argv[0]])
    with tempfile.TemporaryDirectory(prefix="kawiilwm-sddm-preview-") as scratch:
        theme = args.theme.expanduser().resolve() if args.theme else Path(scratch) / "theme"
        if not args.theme:
            try:
                stage(args.video.expanduser(), theme)
            except (OSError, RuntimeError) as error:
                print(f"preview.py: {error}", file=sys.stderr)
                return 1
        view = load_view(theme, *args.size)
        if view.status() != QQuickView.Status.Ready:
            return 1
        view.show()
        return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
