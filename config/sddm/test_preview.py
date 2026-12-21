#!/usr/bin/env python3
"""Drive the staged KawiilWM QML greeter with Qt mouse and keyboard events."""

import argparse
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import tempfile

from PySide6.QtCore import QObject, QPointF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage
from PySide6.QtTest import QTest

from preview import load_view
from stage import DEFAULT_VIDEO, stage

K = Qt.Key
MOD = Qt.KeyboardModifier


@contextmanager
def opened(theme, size, warnings):
    view = load_view(theme, *size)
    view.engine().warnings.connect(lambda errors: warnings.extend(error.toString() for error in errors))
    assert view.rootObject(), view.errors()
    view.show()
    try:
        assert QTest.qWaitForWindowExposed(view, 4000), "Preview window did not open"
        QTest.qWait(180)
        assert (view.width(), view.height()) == size, (view.width(), view.height())
        yield view
    finally:
        view.close()
        view.deleteLater()
        QTest.qWait(50)


def find(view, name):
    item = view.rootObject().findChild(QObject, name)
    if item is not None:
        return item
    items = [view.rootObject()]
    while items:
        item = items.pop()
        if item.objectName() == name:
            return item
        items.extend(item.childItems())
    raise AssertionError(name)


def focused(view, name):
    assert view.activeFocusItem().objectName() == name, view.activeFocusItem().objectName()


def key(view, code, modifier=MOD.NoModifier):
    QTest.keyClick(view, code, modifier)
    QTest.qWait(40)


def mouse(view, name):
    item = find(view, name)
    point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, MOD.NoModifier, point)
    QTest.qWait(65)


def wait_until(predicate, timeout_ms=2500, step_ms=50):
    elapsed = 0
    while elapsed < timeout_ms:
        if predicate():
            return True
        QTest.qWait(step_ms)
        elapsed += step_ms
    return predicate()


def verify_staged_media(theme: Path):
    backdrop = theme / "artwork" / "backdrop.mp4"
    poster = theme / "artwork" / "poster.png"
    assert backdrop.is_file(), f"Missing staged backdrop: {backdrop}"
    assert poster.is_file(), f"Missing staged poster: {poster}"
    assert not QImage(str(poster)).isNull(), f"Unreadable poster: {poster}"

    if shutil.which("ffprobe"):
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "csv=p=0",
                str(backdrop),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        streams = [line.strip() for line in probe.stdout.splitlines() if line.strip()]
        assert "video" in streams, streams
        assert "audio" not in streams, f"Audio stream was not stripped: {streams}"


def backdrop_matches(view, theme):
    screen = view.grabWindow()
    assert not screen.isNull()
    assert abs(screen.width() / screen.height() - 16 / 9) < 0.005
    poster = QImage(str(theme / "artwork" / "poster.png"))
    assert not poster.isNull()

    def mean(image, cx, cy, radius):
        colors = [
            image.pixelColor(cx + dx, cy + dy).getRgb()[:3]
            for dx in range(-radius, radius + 1)
            for dy in range(-radius, radius + 1)
        ]
        return [sum(channel) / len(colors) for channel in zip(*colors)]

    # Sample the unobstructed right half (outside the left scrim and above the footer scrim).
    for x_fraction, y_fraction in ((0.64, 0.35), (0.72, 0.50), (0.88, 0.40)):
        sx = round(screen.width() * x_fraction)
        sy = round(screen.height() * y_fraction)
        px = round(poster.width() * x_fraction)
        py = round(poster.height() * y_fraction)
        actual = mean(screen, sx, sy, 3)
        expected = mean(poster, px, py, 6)
        assert max(abs(a - b) for a, b in zip(actual, expected)) < 32, (
            x_fraction,
            y_fraction,
            actual,
            expected,
        )
    return screen


def test_interactions(view, theme, screenshots):
    root = view.rootObject()
    assert root.property("animated") is True
    assert wait_until(
        lambda: root.property("hasVideo") and root.property("videoPlaying") and root.property("videoPosition") > 0
    ), (
        root.property("hasVideo"),
        root.property("videoPlaying"),
        root.property("videoPosition"),
        root.property("videoFailed"),
    )
    assert root.property("videoFailed") is False

    panel = find(view, "panel")
    auth_column = find(view, "authColumn")
    avatar = find(view, "avatarMedallion")
    avatar_image = find(view, "avatarImage")
    jungle = find(view, "jungleCanopy")
    assert panel.property("color") == QColor("#111619")
    assert panel.property("color").alpha() == 255
    assert auth_column.x() + auth_column.width() < root.width() * 0.48
    assert avatar.property("visible") is True
    assert avatar_image.property("visible") is True
    assert jungle.property("visible") is True

    screen = backdrop_matches(view, theme)
    if screenshots:
        assert screen.save(str(screenshots / "desktop-1024x576.png"))

    focused(view, "password")
    account = find(view, "account")
    password = find(view, "password")
    session = find(view, "session")

    key(view, K.Key_Backtab)
    focused(view, "account")
    key(view, K.Key_A, MOD.ControlModifier)
    for letter in (K.Key_S, K.Key_K, K.Key_Y):
        key(view, letter)
    key(view, K.Key_Return)
    focused(view, "password")
    for letter in (K.Key_M, K.Key_O, K.Key_C, K.Key_K):
        key(view, letter)
    assert password.property("displayText") != password.property("text")

    frame = view.grabWindow()
    scale = frame.width() / view.width()
    edge = password.mapToScene(QPointF(password.width() / 2, 1))
    assert frame.pixelColor(round(edge.x() * scale), round(edge.y() * scale)) == QColor("#E5DDC9")

    key(view, K.Key_Tab)
    focused(view, "submit")
    key(view, K.Key_Tab)
    focused(view, "session")
    key(view, K.Key_Space)
    assert find(view, "sessionPopup").property("visible"), "Session picker did not open by keyboard"
    QTest.qWait(120)
    key(view, K.Key_Down)
    assert session.property("highlightedIndex") == 1
    key(view, K.Key_Return)
    assert session.property("currentIndex") == 1, session.property("currentIndex")

    # Toggle motion off and back on while preserving form state.
    smoke = find(view, "risingSmoke")
    horizon = find(view, "lunarHorizon")
    assert smoke.property("motionActive") is True
    assert horizon.property("motionActive") is True
    assert wait_until(lambda: smoke.property("elapsed") > 0.0 and horizon.property("elapsed") > 0.0), (
        smoke.property("elapsed"),
        horizon.property("elapsed"),
    )

    key(view, K.Key_Tab)
    focused(view, "motionToggle")
    key(view, K.Key_Space)
    assert root.property("animated") is False
    assert wait_until(lambda: root.property("videoPlaying") is False)
    assert smoke.property("motionActive") is False
    assert horizon.property("motionActive") is False
    frozen_elapsed = smoke.property("elapsed")
    frozen_hover = horizon.property("elapsed")
    QTest.qWait(120)
    assert smoke.property("elapsed") == frozen_elapsed
    assert horizon.property("elapsed") == frozen_hover
    if screenshots:
        assert view.grabWindow().save(str(screenshots / "paused-1024x576.png"))
    assert (account.property("text"), password.property("text"), session.property("currentText")) == (
        "sky",
        "mock",
        "GNOME",
    )
    mouse(view, "motionToggle")
    assert root.property("animated") is True
    assert wait_until(lambda: root.property("videoPlaying") is True)
    assert smoke.property("motionActive") is True
    assert horizon.property("motionActive") is True
    assert wait_until(
        lambda: smoke.property("elapsed") > frozen_elapsed and horizon.property("elapsed") > frozen_hover
    )

    mouse(view, "submit")
    QTest.qWait(300)
    assert root.property("notice") == "Sign-in accepted."
    assert not password.property("text")
    mouse(view, "submit")
    QTest.qWait(300)
    assert root.property("notice") == "Sign-in failed. Try again."
    focused(view, "password")

    mouse(view, "power")
    assert find(view, "powerMenu").property("visible")
    key(view, K.Key_Down)
    key(view, K.Key_Return)
    assert find(view, "confirmation").property("visible")
    focused(view, "cancelPower")
    key(view, K.Key_Escape)
    assert not find(view, "confirmation").property("visible")
    focused(view, "power")
    assert "simulated restart" not in view.title()

    mouse(view, "power")
    key(view, K.Key_Down)
    key(view, K.Key_Return)
    key(view, K.Key_Tab)
    focused(view, "confirmPower")
    key(view, K.Key_Return)
    assert "simulated restart" in view.title()
    print("1024×576: video loop, unobstructed right backdrop, motion toggle, keyboard flow, and simulated actions passed")


def test_compact(view, screenshots):
    root = view.rootObject()
    body, auth_column, footer = (find(view, name) for name in ("body", "authColumn", "footer"))
    motion_toggle, power = find(view, "motionToggle"), find(view, "power")

    if not root.property("compact"):
        assert auth_column.x() + auth_column.width() < root.width() * 0.48
    else:
        assert auth_column.x() >= 0 and auth_column.x() + auth_column.width() <= root.width()

    assert motion_toggle.mapToScene(QPointF()).x() + motion_toggle.width() < power.mapToScene(QPointF()).x()
    assert body.height() < footer.y()

    focused(view, "password")
    key(view, K.Key_Tab)
    key(view, K.Key_Tab)
    focused(view, "session")
    session = find(view, "session")
    y = session.mapToScene(QPointF()).y()
    assert 0 <= y and y + session.height() <= body.height(), (y, session.height(), body.height())
    key(view, K.Key_Space)
    assert find(view, "sessionPopup").property("visible")
    key(view, K.Key_Escape)
    key(view, K.Key_Tab)
    focused(view, "motionToggle")
    if screenshots:
        assert view.grabWindow().save(str(screenshots / f"compact-{view.width()}x{view.height()}.png"))
    print(f"{view.width()}×{view.height()}: compact focus order, scrolling, popup, and footer fit passed")


def make_synthetic_video(target: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=24:duration=2",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-t",
            "2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(target),
        ],
        check=True,
    )
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument("--synthetic", action="store_true", help="Generate a short synthetic MP4 instead of using --video")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication(["kawiilwm-greeter-test"])
    warnings = []
    with tempfile.TemporaryDirectory(prefix="kawiilwm-sddm-test-") as scratch:
        scratch_dir = Path(scratch)
        video = make_synthetic_video(scratch_dir / "synthetic.mp4") if args.synthetic else args.video.expanduser()
        theme = scratch_dir / "theme"
        stage(video, theme)
        verify_staged_media(theme)
        with opened(theme, (1024, 576), warnings) as view:
            test_interactions(view, theme, args.screenshots)
        for size in ((640, 360), (360, 600), (280, 245)):
            with opened(theme, size, warnings) as view:
                test_compact(view, args.screenshots)
        override = theme / "theme.conf.user"
        for setting, expected in (("false", False), ("0", False), ("true", True), ("invalid", True)):
            override.write_text(f"[General]\nAnimated={setting}\n", encoding="utf-8")
            with opened(theme, (640, 360), warnings) as view:
                root = view.rootObject()
                assert root.property("animated") is expected, (setting, root.property("animated"))
                assert wait_until(lambda: root.property("videoPlaying") is expected), (
                    setting,
                    root.property("videoPlaying"),
                )
        print("theme.conf.user: Animated overrides and invalid-value fallback passed")
    assert not warnings, "\n".join(warnings)
    app.quit()


if __name__ == "__main__":
    main()
