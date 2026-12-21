import QtQuick

// KawiilWM Mayan avatar medallion embedded in the sign-in card header:
// recessed obsidian disc, weathered bronze sun-tooth ring, and muted
// patinated-jade user avatar SVG centered inside.
Item {
    id: medallion
    objectName: "avatarMedallion"

    property real unit: 1.0
    property color obsidian: "#0D1316"
    property color bronze: "#9E7A5B"
    property color antiquedGold: "#A89678"
    property color patinatedJade: "#5B8780"
    property url source: Qt.resolvedUrl("artwork/avatar.svg")

    width: Math.round(68 * unit)
    height: width

    Canvas {
        anchors.fill: parent
        renderStrategy: Canvas.Cooperative

        onPaint: {
            const ctx = getContext("2d")
            const w = width
            const h = height
            const cx = w * 0.5
            const cy = h * 0.5
            const s = Math.min(w, h) / 72.0
            ctx.clearRect(0, 0, w, h)

            ctx.save()
            ctx.translate(cx, cy)
            ctx.scale(s, s)

            // Recessed obsidian medallion body + muted bronze outer rim
            ctx.beginPath()
            ctx.arc(0, 0, 35.2, 0, Math.PI * 2)
            ctx.fillStyle = medallion.obsidian
            ctx.fill()
            ctx.strokeStyle = Qt.alpha(medallion.bronze, 0.52)
            ctx.lineWidth = 0.95
            ctx.stroke()

            // Subtle patinated inner halo ring
            ctx.beginPath()
            ctx.arc(0, 0, 27.6, 0, Math.PI * 2)
            ctx.strokeStyle = Qt.alpha(medallion.patinatedJade, 0.26)
            ctx.lineWidth = 0.75
            ctx.stroke()

            // Muted antiqued-brass concentric rings
            ctx.strokeStyle = Qt.alpha(medallion.antiquedGold, 0.50)
            ctx.lineWidth = 0.8
            ctx.beginPath()
            ctx.arc(0, 0, 30.2, 0, Math.PI * 2)
            ctx.stroke()
            ctx.beginPath()
            ctx.arc(0, 0, 25.0, 0, Math.PI * 2)
            ctx.stroke()

            // 24-tooth Mayan sun ring (engraved look)
            ctx.save()
            ctx.strokeStyle = Qt.alpha(medallion.antiquedGold, 0.46)
            ctx.lineWidth = 0.7
            for (let i = 0; i < 24; i++) {
                ctx.beginPath()
                ctx.moveTo(-1.7, -31.6)
                ctx.lineTo(0, -34.6)
                ctx.lineTo(1.7, -31.6)
                ctx.closePath()
                ctx.stroke()
                ctx.rotate(Math.PI * 2 / 24)
            }
            ctx.restore()

            // 36 beaded inner dots
            ctx.save()
            ctx.fillStyle = Qt.alpha(medallion.antiquedGold, 0.58)
            for (let j = 0; j < 36; j++) {
                ctx.beginPath()
                ctx.arc(0, -23.0, j % 9 === 0 ? 1.0 : 0.58, 0, Math.PI * 2)
                ctx.fill()
                ctx.rotate(Math.PI * 2 / 36)
            }
            ctx.restore()

            ctx.restore()
        }
    }

    Image {
        id: portrait
        objectName: "avatarImage"
        anchors.centerIn: parent
        width: Math.round(parent.width * 0.58)
        height: width
        source: medallion.source
        sourceSize.width: Math.max(96, width * 2)
        sourceSize.height: Math.max(96, height * 2)
        fillMode: Image.PreserveAspectFit
        smooth: true
        mipmap: true
        opacity: 0.86
        visible: status === Image.Ready
    }
}
