import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: greeter
    implicitWidth: 1440
    implicitHeight: 810

    readonly property var themes: ({
        celestial: { name: qsTr("Celestial"), accent: "#EAC978", surface: "#162A39",
                     field: "#223D50", sky: "#283E53", horizon: "#C4AB79" },
        terrestrial: { name: qsTr("Terrestrial"), accent: "#7BC4A5", surface: "#142821",
                       field: "#203B31", sky: "#263C3F", horizon: "#A7A99B" },
        xibalba: { name: qsTr("Xibalba"), accent: "#DF8F64", surface: "#231E30",
                   field: "#352C43", sky: "#101824", horizon: "#343246" }
    })
    readonly property var realmIds: ["celestial", "terrestrial", "xibalba"]
    property string realm: {
        const defaultRealm = config.stringValue("Realm");
        return realmIds.indexOf(defaultRealm) >= 0 ? defaultRealm : "celestial";
    }
    readonly property var theme: themes[realm]
    readonly property bool artworkReady: artwork.status === Image.Ready
    readonly property color limestone: "#F1E8D6"
    readonly property bool compact: width < 740 || height < 660
    readonly property int inset: compact ? 20 : Math.round(width * 0.044)
    property date now: new Date()
    property string feedback
    property bool signingIn: false

    function submit() {
        if (signingIn || account.text.trim().length === 0 || session.currentIndex < 0)
            return;
        feedback = "";
        signingIn = true;
        const secret = password.text;
        password.clear();
        sddm.login(account.text.trim(), secret, session.currentIndex);
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            greeter.signingIn = false;
            greeter.feedback = qsTr("Sign-in failed. Check your account and password, then try again.");
            password.forceActiveFocus();
        }
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: greeter.now = new Date()
    }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: greeter.theme.sky }
            GradientStop { position: 0.65; color: greeter.theme.horizon }
        }
    }

    Image {
        id: artwork
        objectName: "artwork"
        anchors { bottom: parent.bottom; left: parent.left; right: parent.right }
        height: parent.height
        fillMode: Image.PreserveAspectCrop
        source: Qt.resolvedUrl("art/" + greeter.realm + ".jpg")
    }

    Rectangle {
        anchors { bottom: parent.bottom; left: parent.left; right: parent.right }
        height: realmControls.height + greeter.inset + 32
        gradient: Gradient {
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 1; color: "#E4101719" }
        }
    }

    component RealmButton: Button {
        id: button
        property bool filled: false
        implicitHeight: 42
        horizontalPadding: 14
        palette.buttonText: filled || checked ? greeter.theme.surface : greeter.limestone
        palette.highlight: greeter.theme.accent
        font.family: "Cantarell"
        font.pixelSize: greeter.compact ? 13 : 15
        font.bold: filled || checked
        contentItem: Text {
            text: button.text
            font: button.font
            color: button.enabled ? button.palette.buttonText : "#B6B0A3"
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 4
            color: !button.enabled ? "#4A474D" : (button.filled || button.checked) ? greeter.theme.accent
                : button.hovered ? greeter.theme.field : greeter.theme.surface
            border.width: button.visualFocus || button.checked ? 2 : 1
            border.color: button.visualFocus && (button.filled || button.checked) ? "#FFFFFF" : greeter.theme.accent
        }
    }

    Column {
        x: greeter.inset
        y: greeter.compact ? 14 : Math.round(greeter.height * 0.088)
        spacing: greeter.compact ? 7 : 14
        Text {
            text: sddm.hostName.toUpperCase()
            color: greeter.limestone
            font { family: "Cantarell"; pixelSize: greeter.compact ? 16 : 22; bold: true }
        }
        Rectangle { width: 44; height: 3; color: greeter.theme.accent }
        Text {
            text: Qt.formatTime(greeter.now, "HH:mm")
            color: greeter.limestone
            font { family: "Nimbus Roman"; pixelSize: greeter.compact ? 42 : 74 }
        }
        Text {
            text: Qt.formatDate(greeter.now, "dddd, d MMMM")
            color: greeter.limestone
            font { family: "Cantarell"; pixelSize: greeter.compact ? 14 : 19 }
        }
    }

    Rectangle {
        id: panelShadow
        x: panel.x + 4
        y: panel.y + 5
        width: panel.width
        height: panel.height
        radius: panel.radius
        color: "#77090E13"
    }

    Rectangle {
        id: panel
        objectName: "panel"
        anchors.right: parent.right
        anchors.rightMargin: greeter.inset
        y: greeter.width < 560 ? 124 : greeter.compact ? 24 : Math.round(greeter.height * 0.132)
        width: Math.min(396, parent.width - greeter.inset * 2)
        height: form.implicitHeight + padding * 2
        readonly property int padding: greeter.compact ? 16 : 29
        color: greeter.theme.surface
        border.color: greeter.theme.accent
        radius: 8

        Rectangle {
            x: panel.padding
            width: 68
            height: 3
            color: greeter.theme.accent
        }

        ColumnLayout {
            id: form
            x: panel.padding
            y: panel.padding
            width: parent.width - panel.padding * 2
            spacing: greeter.compact ? 7 : 12

            Label {
                text: qsTr("Sign in")
                color: greeter.limestone
                font { family: "Nimbus Roman"; pixelSize: greeter.compact ? 29 : 42 }
            }
            Label { text: qsTr("Account"); color: greeter.limestone; font.pixelSize: 14; font.bold: true }
            TextField {
                id: account
                Layout.fillWidth: true
                implicitHeight: greeter.compact ? 34 : 42
                text: userModel.lastUser
                Accessible.name: qsTr("Account")
                color: greeter.limestone
                font.pixelSize: 16
                selectionColor: greeter.theme.accent
                selectedTextColor: greeter.theme.surface
                background: Rectangle {
                    radius: 4
                    color: greeter.theme.field
                    border.color: greeter.theme.accent
                    border.width: account.activeFocus ? 2 : 1
                }
                onAccepted: password.forceActiveFocus()
            }
            Label { text: qsTr("Password"); color: greeter.limestone; font.pixelSize: 14; font.bold: true }
            TextField {
                id: password
                objectName: "password"
                Layout.fillWidth: true
                implicitHeight: greeter.compact ? 38 : 50
                focus: true
                Accessible.name: qsTr("Password")
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                color: greeter.limestone
                font.pixelSize: 16
                selectionColor: greeter.theme.accent
                selectedTextColor: greeter.theme.surface
                enabled: !greeter.signingIn
                background: Rectangle {
                    radius: 4
                    color: greeter.theme.field
                    border.color: greeter.theme.accent
                    border.width: password.activeFocus ? 2 : 1
                }
                onAccepted: greeter.submit()
            }
            Label {
                Layout.fillWidth: true
                visible: text.length > 0
                text: greeter.feedback
                color: "#FFD8C8"
                wrapMode: Text.WordWrap
            }
            RealmButton {
                Layout.fillWidth: true
                filled: true
                enabled: !greeter.signingIn && account.text.trim().length > 0 && session.currentIndex >= 0
                text: greeter.signingIn ? qsTr("Signing in…") : qsTr("Sign in")
                onClicked: greeter.submit()
            }
            RowLayout {
                Layout.fillWidth: true
                Label { text: qsTr("Session"); color: greeter.limestone }
                ComboBox {
                    id: session
                    Layout.fillWidth: true
                    Accessible.name: qsTr("Session")
                    model: sessionModel
                    textRole: "name"
                    currentIndex: Number.isInteger(sessionModel.lastIndex) && sessionModel.lastIndex >= 0 && sessionModel.lastIndex < count
                                  ? sessionModel.lastIndex : count > 0 ? 0 : -1
                    palette.button: greeter.theme.field
                    palette.buttonText: greeter.limestone
                    palette.highlight: greeter.theme.accent
                    palette.highlightedText: greeter.theme.surface
                    palette.base: greeter.theme.surface
                    palette.text: greeter.limestone
                    indicator: Text {
                        x: session.width - width - 12
                        y: (session.height - height) / 2
                        text: "⌄"
                        font.pixelSize: 18
                        color: greeter.theme.accent
                    }
                }
            }
        }
    }

    Row {
        id: realmControls
        objectName: "realmControls"
        anchors { left: parent.left; bottom: parent.bottom; margins: greeter.inset }
        spacing: greeter.compact ? 5 : 8
        z: 1

        ButtonGroup { id: realmGroup }
        Repeater {
            model: greeter.realmIds
            delegate: RealmButton {
                required property string modelData
                objectName: modelData
                text: greeter.themes[modelData].name
                horizontalPadding: greeter.compact ? 9 : 14
                checkable: true
                checked: greeter.realm === modelData
                ButtonGroup.group: realmGroup
                onClicked: greeter.realm = modelData
            }
        }
    }

    RealmButton {
        anchors { right: parent.right; bottom: parent.bottom; margins: greeter.inset }
        visible: greeter.width >= 470 && (sddm.canReboot || sddm.canPowerOff)
        text: qsTr("Power")
        onClicked: powerMenu.open()
        Menu {
            id: powerMenu
            y: -height - 5
            MenuItem { text: qsTr("Restart"); enabled: sddm.canReboot; onTriggered: sddm.reboot() }
            MenuItem { text: qsTr("Shut down"); enabled: sddm.canPowerOff; onTriggered: sddm.powerOff() }
        }
    }
}
