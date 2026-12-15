"""Exercise the isolated greeter without accessing system authentication."""
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from preview import open_preview


def item_named(parent, name):
    if parent.objectName() == name:
        return parent
    for child in parent.childItems():
        result = item_named(child, name)
        if result is not None:
            return result
    return None


view = open_preview()
view.show()
QTest.qWait(150)
root = view.rootObject()
assert root is not None
assert root.property("realm") == "celestial"
assert item_named(root, "celestial").property("checked")

output = Path("/tmp/chaacux-login-screens")
output.mkdir(exist_ok=True)
for realm in ("terrestrial", "xibalba", "celestial"):
    button = item_named(root, realm)
    center = button.mapToScene(button.boundingRect().center())
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=QPoint(round(center.x()), round(center.y())))
    QTest.qWait(120)
    assert root.property("realm") == realm
    assert button.property("checked")
    assert root.property("artworkReady")
    assert view.grabWindow().save(str(output / f"{realm}.png"))

password = item_named(root, "password")
password.forceActiveFocus()
QTest.keyClick(view, Qt.Key.Key_A)
QTest.keyClick(view, Qt.Key.Key_Return)
QTest.qWait(100)
assert not password.property("text")
assert root.property("feedback")
xibalba = item_named(root, "xibalba")
xibalba.forceActiveFocus()
QTest.keyClick(view, Qt.Key.Key_Space)
assert root.property("realm") == "xibalba"
assert xibalba.property("checked")
for width, height in ((800, 600), (640, 480), (480, 600)):
    view.resize(width, height)
    QTest.qWait(50)
    panel = item_named(root, "panel")
    controls = item_named(root, "realmControls")
    assert panel.y() + panel.height() < controls.y()
    assert xibalba.width() >= 24 and xibalba.height() >= 24
view.close()
for realm in ("terrestrial", "xibalba"):
    start = open_preview(realm)
    assert start.rootObject().property("realm") == realm
    start.close()
fallback = open_preview("unknown")
assert fallback.rootObject().property("realm") == "celestial"
fallback.close()
print("Mouse and keyboard switching, artwork, default and fallback, compact layout, and demo login passed.")
