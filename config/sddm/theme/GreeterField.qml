import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.TextField {
    id: control

    required property color surface
    required property color fieldSurface
    required property color borderColor
    required property color accent
    required property color limestone
    property real unit: 1

    activeFocusOnTab: true
    selectByMouse: true
    font.pixelSize: Math.round(12 * unit)
    color: limestone
    selectionColor: accent
    selectedTextColor: surface
    leftPadding: Math.round(9 * unit)
    rightPadding: leftPadding
    topPadding: Math.round(3 * unit)
    bottomPadding: topPadding

    background: Rectangle {
        radius: Math.round(4 * control.unit)
        color: control.fieldSurface
        border.color: control.activeFocus ? control.limestone : control.borderColor
        border.width: control.activeFocus ? Math.max(2, Math.round(2 * control.unit)) : 1
    }
}
