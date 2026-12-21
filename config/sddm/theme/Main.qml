import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Controls.Basic as Basic
import QtMultimedia

Item {
    id: root
    width: 1024
    height: 576

    readonly property color canvas: "#050C0E"
    readonly property color surface: "#111619"
    readonly property color fieldSurface: "#182329"
    readonly property color borderSubtle: "#2D414B"
    readonly property color accent: "#5ABCE6"
    readonly property color copper: "#C48B59"
    readonly property color limestone: "#E5DDC9"
    readonly property color mutedLimestone: "#B4B0A4"

    readonly property real unit: Math.max(0.82, Math.min(2.2, width / 1024, height / 576))
    readonly property int margin: Math.max(12, Math.round(Math.min(48 * unit, width * 0.055)))
    readonly property bool compact: width < 560

    property bool animated: {
        const value = config.stringValue("Animated").trim().toLowerCase()
        return value !== "false" && value !== "0" && value !== "no" && value !== "off"
    }
    readonly property bool videoPlaying: player.playbackState === MediaPlayer.PlayingState
    readonly property bool hasVideo: player.hasVideo
    readonly property int videoPosition: player.position
    readonly property bool videoFailed: player.error !== MediaPlayer.NoError

    property date clock: new Date()
    property bool signingIn: false
    property string notice: ""
    property string powerAction: ""

    function px(value) { return Math.round(value * unit) }

    function reveal(control) {
        Qt.callLater(() => {
            if (!control.activeFocus || body.contentHeight <= body.height)
                return
            const top = control.mapToItem(body.contentItem, 0, 0).y
            const bottom = top + control.height
            if (top < body.contentY + px(6))
                body.contentY = Math.max(0, top - px(6))
            else if (bottom > body.contentY + body.height - px(6))
                body.contentY = Math.min(body.contentHeight - body.height, bottom - body.height + px(6))
        })
    }

    function signIn() {
        if (signingIn || session.currentIndex < 0)
            return
        if (!account.text.trim()) {
            notice = qsTr("Enter your account.")
            account.forceActiveFocus()
            return
        }
        signingIn = true
        notice = qsTr("Signing in…")
        sddm.login(account.text.trim(), password.text, session.currentIndex)
    }

    onAnimatedChanged: {
        if (animated)
            player.play()
        else
            player.pause()
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.clock = new Date()
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.signingIn = false
            root.notice = qsTr("Sign-in failed. Try again.")
            password.clear()
            password.forceActiveFocus()
        }
        function onLoginSucceeded() {
            root.signingIn = false
            password.clear()
            root.notice = qsTr("Sign-in accepted.")
        }
    }

    Rectangle {
        anchors.fill: parent
        color: root.canvas
    }

    Image {
        id: poster
        objectName: "poster"
        anchors.fill: parent
        source: Qt.resolvedUrl("artwork/poster.png")
        fillMode: Image.PreserveAspectCrop
        smooth: true
        mipmap: true
    }

    MediaPlayer {
        id: player
        objectName: "backdropPlayer"
        source: Qt.resolvedUrl("artwork/backdrop.mp4")
        loops: MediaPlayer.Infinite
        videoOutput: backdropVideo
    }

    VideoOutput {
        id: backdropVideo
        objectName: "backdropVideo"
        anchors.fill: parent
        fillMode: VideoOutput.PreserveAspectCrop
        visible: player.hasVideo && player.playbackState !== MediaPlayer.StoppedState && !root.videoFailed
    }

    // Subtle left obsidian gradient keeps the auth column anchored while leaving
    // the animated figure on the right completely unobstructed.
    Rectangle {
        visible: !root.compact
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: Math.round(parent.width * 0.54)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.alpha(root.canvas, 0.78) }
            GradientStop { position: 0.62; color: Qt.alpha(root.canvas, 0.34) }
            GradientStop { position: 1.0; color: Qt.alpha(root.canvas, 0.0) }
        }
    }

    // Narrow viewports crop toward the center; add a gentle overall scrim for legibility.
    Rectangle {
        visible: root.compact
        anchors.fill: parent
        color: Qt.alpha(root.canvas, 0.48)
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: Math.min(parent.height * 0.22, root.px(96))
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.alpha(root.canvas, 0.0) }
            GradientStop { position: 1.0; color: Qt.alpha(root.canvas, 0.88) }
        }
    }

    // Low, large glooming Moon with a gentle hover, partially eclipsed (~1/3)
    // by a dark silhouetted stepped Mayan pyramid behind the rising smoke.
    LunarHorizon {
        id: lunarHorizon
        anchors.fill: parent
        animated: root.animated
        unit: root.unit
        compact: root.compact
        canvasColor: root.canvas
        accent: root.accent
    }

    // Low-rising ambient smoke with neonized Maya-blue and ember highlights
    // emerging from the lower edge, kept behind the sign-in form and footer.
    RisingSmoke {
        id: risingSmoke
        anchors.fill: parent
        animated: root.animated
        unit: root.unit
        mayaBlue: root.accent
        copper: root.copper
    }

    Flickable {
        id: body
        objectName: "body"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: footer.top
        anchors.bottomMargin: root.px(8)
        contentWidth: width
        contentHeight: Math.max(height, authColumn.y + authColumn.height + root.px(12))
        flickableDirection: Flickable.VerticalFlick
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        clip: true

        Column {
            id: authColumn
            objectName: "authColumn"
            x: root.compact ? Math.round((body.width - width) / 2) : root.margin
            y: Math.max(root.px(root.compact ? 14 : 16), Math.round((body.height - height) / 2))
            width: root.compact
                   ? Math.min(body.width - 2 * root.margin, root.px(360))
                   : Math.min(root.px(304), Math.round(body.width * 0.42))
            spacing: root.px(root.compact ? 10 : 12)

            Column {
                id: identity
                objectName: "identity"
                width: parent.width
                spacing: root.px(root.compact ? 4 : 6)

                Text {
                    width: parent.width
                    text: sddm.hostName.toUpperCase()
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: root.mutedLimestone
                    font.pixelSize: root.px(12)
                    font.weight: Font.DemiBold
                    font.letterSpacing: root.px(1.6)
                }
                Rectangle {
                    width: root.px(36)
                    height: Math.max(1, root.px(2))
                    color: root.copper
                }
                Text {
                    text: Qt.formatTime(root.clock, "HH:mm")
                    color: root.limestone
                    font.family: "Noto Serif"
                    font.pixelSize: root.px(root.compact ? 38 : 48)
                }
                Text {
                    width: parent.width
                    text: Qt.formatDate(root.clock, qsTr("dddd, d MMMM"))
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: root.mutedLimestone
                    font.pixelSize: root.px(13)
                }
            }

            Rectangle {
                id: panel
                objectName: "panel"
                width: parent.width
                height: form.height + 2 * root.px(15)
                radius: root.px(6)
                color: root.surface
                border.color: root.borderSubtle
                border.width: 1

                Rectangle {
                    z: -1
                    x: root.px(4)
                    y: root.px(4)
                    width: parent.width
                    height: parent.height
                    radius: parent.radius
                    color: Qt.alpha("#020507", 0.78)
                }
                Rectangle {
                    x: root.px(18)
                    width: root.px(52)
                    height: Math.max(2, root.px(2))
                    color: root.accent
                }

                Column {
                    id: form
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: root.px(15)
                    spacing: root.px(6)

                    Item {
                        width: parent.width
                        height: Math.max(signInTitle.implicitHeight, userAvatar.height)

                        Text {
                            id: signInTitle
                            anchors.left: parent.left
                            anchors.right: userAvatar.left
                            anchors.rightMargin: root.px(10)
                            anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("Sign in")
                            color: root.limestone
                            font.family: "Noto Serif"
                            font.pixelSize: root.px(23)
                            elide: Text.ElideRight
                        }

                        AvatarMedallion {
                            id: userAvatar
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            unit: root.unit
                        }
                    }
                    Text {
                        text: qsTr("Account")
                        color: root.mutedLimestone
                        font.pixelSize: root.px(11)
                        font.weight: Font.DemiBold
                    }
                    GreeterField {
                        id: account
                        objectName: "account"
                        width: parent.width
                        height: root.px(30)
                        unit: root.unit
                        surface: root.surface
                        fieldSurface: root.fieldSurface
                        borderColor: root.borderSubtle
                        accent: root.accent
                        limestone: root.limestone
                        text: userModel.lastUser
                        Accessible.name: qsTr("Account")
                        inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
                        onAccepted: password.forceActiveFocus()
                        onActiveFocusChanged: root.reveal(this)
                    }
                    Text {
                        text: qsTr("Password")
                        color: root.mutedLimestone
                        font.pixelSize: root.px(11)
                        font.weight: Font.DemiBold
                    }
                    GreeterField {
                        id: password
                        objectName: "password"
                        width: parent.width
                        height: root.px(34)
                        unit: root.unit
                        surface: root.surface
                        fieldSurface: root.fieldSurface
                        borderColor: root.borderSubtle
                        accent: root.accent
                        limestone: root.limestone
                        Accessible.name: qsTr("Password")
                        echoMode: TextInput.Password
                        inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                        onAccepted: root.signIn()
                        onActiveFocusChanged: root.reveal(this)
                    }
                    GreeterButton {
                        id: submit
                        objectName: "submit"
                        width: parent.width
                        height: root.px(32)
                        unit: root.unit
                        surface: root.surface
                        accent: root.accent
                        limestone: root.limestone
                        text: qsTr("Sign in")
                        filled: true
                        enabled: !root.signingIn && session.currentIndex >= 0
                        onClicked: root.signIn()
                        onActiveFocusChanged: root.reveal(this)
                    }
                    Row {
                        width: parent.width
                        spacing: root.px(6)

                        Text {
                            id: sessionLabel
                            anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("Session")
                            color: root.mutedLimestone
                            font.pixelSize: root.px(10)
                        }
                        Basic.ComboBox {
                            id: session
                            objectName: "session"
                            width: parent.width - sessionLabel.width - parent.spacing
                            height: root.px(29)
                            model: sessionModel
                            textRole: "name"
                            currentIndex: count ? Math.max(0, Math.min(count - 1, sessionModel.lastIndex)) : -1
                            Accessible.name: qsTr("Session")
                            activeFocusOnTab: true
                            font.pixelSize: root.px(11)
                            leftPadding: root.px(8)
                            rightPadding: root.px(22)
                            onActiveFocusChanged: root.reveal(this)

                            contentItem: Text {
                                text: session.count ? session.displayText : qsTr("No sessions")
                                textFormat: Text.PlainText
                                font: session.font
                                color: root.limestone
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            indicator: Text {
                                x: session.width - width - root.px(9)
                                anchors.verticalCenter: parent.verticalCenter
                                text: session.popup.visible ? "▴" : "▾"
                                color: root.accent
                                font.pixelSize: root.px(12)
                            }
                            background: Rectangle {
                                radius: root.px(4)
                                color: root.fieldSurface
                                border.color: session.activeFocus ? root.limestone : root.borderSubtle
                                border.width: session.activeFocus ? Math.max(2, root.px(2)) : 1
                            }
                            delegate: Basic.ItemDelegate {
                                required property int index
                                required property string name
                                width: session.width
                                height: root.px(30)
                                highlighted: session.highlightedIndex === index
                                contentItem: Text {
                                    text: name
                                    textFormat: Text.PlainText
                                    color: root.limestone
                                    font: session.font
                                    verticalAlignment: Text.AlignVCenter
                                    elide: Text.ElideRight
                                }
                                background: Rectangle {
                                    color: parent.highlighted ? Qt.lighter(root.fieldSurface, 1.35) : root.surface
                                }
                            }
                            popup.objectName: "sessionPopup"
                            popup.background: Rectangle {
                                color: root.surface
                                border.color: root.accent
                                radius: root.px(4)
                            }
                        }
                    }
                    Text {
                        visible: text.length > 0
                        width: parent.width
                        text: root.notice
                        textFormat: Text.PlainText
                        wrapMode: Text.WordWrap
                        color: root.limestone
                        font.pixelSize: root.px(11)
                        Accessible.role: Accessible.StaticText
                    }
                }
            }
        }
    }

    Item {
        id: footer
        objectName: "footer"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: root.margin
        height: root.px(31)

        GreeterButton {
            id: motionToggle
            objectName: "motionToggle"
            anchors.left: parent.left
            height: footer.height
            unit: root.unit
            surface: root.surface
            accent: root.accent
            borderColor: root.borderSubtle
            limestone: root.limestone
            text: root.width < 320
                  ? (root.animated ? qsTr("Pause") : qsTr("Play"))
                  : (root.animated ? qsTr("Pause motion") : qsTr("Play motion"))
            Accessible.name: root.animated ? qsTr("Pause background animation") : qsTr("Play background animation")
            onClicked: root.animated = !root.animated
        }

        GreeterButton {
            id: power
            objectName: "power"
            anchors.right: parent.right
            height: footer.height
            unit: root.unit
            surface: root.surface
            accent: root.accent
            borderColor: root.borderSubtle
            limestone: root.limestone
            text: qsTr("Power")
            onClicked: powerMenu.open()

            Basic.Menu {
                id: powerMenu
                objectName: "powerMenu"
                y: -height - root.px(5)
                x: parent.width - width
                width: root.px(150)
                modal: true
                padding: root.px(4)
                Controls.Action {
                    text: qsTr("Restart")
                    enabled: sddm.canReboot
                    onTriggered: root.confirm("restart")
                }
                Controls.Action {
                    text: qsTr("Shut down")
                    enabled: sddm.canPowerOff
                    onTriggered: root.confirm("shutdown")
                }
                delegate: Basic.MenuItem {
                    font.pixelSize: root.px(12)
                    contentItem: Text {
                        text: parent.text
                        font: parent.font
                        color: parent.enabled ? root.limestone : Qt.darker(root.limestone, 1.7)
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        color: parent.highlighted ? root.fieldSurface : root.surface
                        border.color: root.limestone
                        border.width: parent.activeFocus ? 2 : 0
                    }
                }
                background: Rectangle {
                    radius: root.px(4)
                    color: root.surface
                    border.color: root.accent
                }
                onClosed: if (!confirmation.visible && !root.powerAction) power.forceActiveFocus()
            }
        }
    }

    function confirm(action) {
        root.powerAction = action
        Qt.callLater(() => confirmation.open())
    }

    Basic.Popup {
        id: confirmation
        objectName: "confirmation"
        anchors.centerIn: Controls.Overlay.overlay
        width: Math.min(root.width - 2 * root.margin, root.px(300))
        padding: root.px(16)
        modal: true
        focus: true
        closePolicy: Basic.Popup.CloseOnEscape

        background: Rectangle {
            color: root.surface
            border.color: root.accent
            radius: root.px(6)
        }
        contentItem: Column {
            spacing: root.px(12)
            Text {
                width: parent.width
                text: root.powerAction === "restart" ? qsTr("Restart this computer?") : qsTr("Shut down this computer?")
                font.pixelSize: root.px(14)
                color: root.limestone
                wrapMode: Text.WordWrap
            }
            Row {
                spacing: root.px(8)
                GreeterButton {
                    id: cancel
                    objectName: "cancelPower"
                    unit: root.unit
                    surface: root.surface
                    accent: root.accent
                    borderColor: root.borderSubtle
                    limestone: root.limestone
                    text: qsTr("Cancel")
                    onClicked: confirmation.close()
                }
                GreeterButton {
                    objectName: "confirmPower"
                    unit: root.unit
                    surface: root.surface
                    accent: root.copper
                    borderColor: root.copper
                    limestone: root.limestone
                    text: root.powerAction === "restart" ? qsTr("Restart") : qsTr("Shut down")
                    filled: true
                    onClicked: {
                        const action = root.powerAction
                        confirmation.close()
                        if (action === "restart" && sddm.canReboot)
                            sddm.reboot()
                        else if (action === "shutdown" && sddm.canPowerOff)
                            sddm.powerOff()
                    }
                }
            }
        }
        onOpened: cancel.forceActiveFocus()
        onClosed: {
            root.powerAction = ""
            power.forceActiveFocus()
        }
    }

    Component.onCompleted: {
        if (root.animated)
            player.play()
        ;(account.text ? password : account).forceActiveFocus()
    }
}
