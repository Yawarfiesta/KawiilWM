import QtQuick

// Distant low, large glooming Moon with a gentle hover, partially eclipsed (~1/3)
// by a far silhouetted stepped Mayan pyramid, framed on the left and right by
// three atmospheric layers of jungle canopy, palms, and tropical undergrowth.
Item {
    id: horizon
    objectName: "lunarHorizon"

    property bool animated: true
    property real unit: 1.0
    property bool compact: false
    property color canvasColor: "#050C0E"
    property color accent: "#5ABCE6"

    // Exposed for verification and seamless pause/resume.
    property real elapsed: 0.0
    readonly property bool motionActive: hoverClock.running

    // Subtle sinusoidal levitation (few pixels over a slow 18s cycle).
    readonly property real hoverOffset: Math.sin(elapsed * Math.PI * 2.0 / 18.0) * 4.5 * unit
    readonly property real gloomPulse: 0.93 + 0.07 * Math.cos(elapsed * Math.PI * 2.0 / 14.0)

    clip: true

    // Distant Moon geometry: large and brooding, lifted high behind the distant
    // forested hill and temple overlooking the valley between the sign-in panel
    // and Lady Chac.
    readonly property real moonRadius: Math.round(Math.min(height * 0.164, width * 0.098))
    readonly property real moonCenterX: compact ? width * 0.50 : width * 0.458
    readonly property real moonCenterY: compact ? height * 0.73 : height * 0.415

    // Far Mayan pyramid geometry: perched atop the distant hill overlooking the
    // lowland jungle canopy, eclipsing roughly 1/3 of the hovering Moon.
    readonly property real pyramidCenterX: compact ? width * 0.525 : width * 0.470
    readonly property real pyramidBaseY: compact ? height * 0.89 : height * 0.595
    readonly property real pyramidWidth: Math.round(moonRadius * 1.42)
    readonly property real pyramidHeight: Math.round(moonRadius * 0.98)

    FrameAnimation {
        id: hoverClock
        running: horizon.animated
        onTriggered: horizon.elapsed += Math.min(frameTime, 0.05)
    }

    // 1. Low large glooming Moon + brooding atmospheric corona (gently hovering).
    Canvas {
        id: moonCanvas
        objectName: "gloomingMoon"
        readonly property int haloSpan: Math.max(120, Math.round(horizon.moonRadius * 4.4))
        width: haloSpan
        height: haloSpan
        x: Math.round(horizon.moonCenterX - width * 0.5)
        y: Math.round(horizon.moonCenterY - height * 0.5 + horizon.hoverOffset)
        opacity: (horizon.compact ? 0.60 : 0.90) * horizon.gloomPulse
        renderStrategy: Canvas.Cooperative

        onPaint: {
            const ctx = getContext("2d")
            const w = width
            const h = height
            const cx = w * 0.5
            const cy = h * 0.5
            const r = horizon.moonRadius
            ctx.clearRect(0, 0, w, h)

            // Broad eerie night-haze corona (gloom aura)
            const outerHalo = ctx.createRadialGradient(cx, cy, r * 0.78, cx, cy, r * 2.15)
            outerHalo.addColorStop(0.0, "rgba(166, 200, 210, 0.20)")
            outerHalo.addColorStop(0.28, "rgba(86, 162, 192, 0.10)")
            outerHalo.addColorStop(0.62, "rgba(26, 58, 72, 0.045)")
            outerHalo.addColorStop(1.0, "rgba(5, 12, 14, 0.0)")
            ctx.fillStyle = outerHalo
            ctx.beginPath()
            ctx.arc(cx, cy, r * 2.15, 0, Math.PI * 2)
            ctx.fill()

            ctx.save()
            ctx.beginPath()
            ctx.arc(cx, cy, r, 0, Math.PI * 2)
            ctx.clip()

            // Brooding muted limestone-silver disc with spherical limb darkening
            const disc = ctx.createRadialGradient(
                cx - r * 0.20, cy - r * 0.22, r * 0.06,
                cx, cy, r * 1.03
            )
            disc.addColorStop(0.0, "#C9C8BA")
            disc.addColorStop(0.42, "#9FA8A6")
            disc.addColorStop(0.74, "#5E727A")
            disc.addColorStop(0.92, "#2D414A")
            disc.addColorStop(1.0, "#122027")
            ctx.fillStyle = disc
            ctx.fillRect(cx - r, cy - r, r * 2, r * 2)

            // Deterministic lunar maria
            let state = 42071 >>> 0
            function rand() {
                state = (state * 1664525 + 1013904223) >>> 0
                return state / 4294967296.0
            }

            const maria = [
                { dx: -0.30, dy: -0.22, rx: 0.36, ry: 0.28, rot: -0.4, a: 0.30 },
                { dx:  0.10, dy: -0.30, rx: 0.28, ry: 0.22, rot:  0.3, a: 0.26 },
                { dx:  0.32, dy: -0.02, rx: 0.26, ry: 0.30, rot: -0.2, a: 0.32 },
                { dx: -0.04, dy: -0.04, rx: 0.32, ry: 0.24, rot:  0.5, a: 0.22 },
                { dx: -0.34, dy:  0.18, rx: 0.28, ry: 0.24, rot: -0.6, a: 0.28 },
                { dx:  0.12, dy:  0.22, rx: 0.30, ry: 0.22, rot:  0.2, a: 0.24 },
                { dx: -0.14, dy: -0.38, rx: 0.22, ry: 0.16, rot:  0.1, a: 0.22 }
            ]
            for (let i = 0; i < maria.length; i++) {
                const m = maria[i]
                ctx.save()
                ctx.translate(cx + m.dx * r, cy + m.dy * r)
                ctx.rotate(m.rot)
                ctx.scale(1.0, m.ry / m.rx)
                const mg = ctx.createRadialGradient(0, 0, 0, 0, 0, m.rx * r)
                mg.addColorStop(0.0, "rgba(18, 32, 40, " + m.a + ")")
                mg.addColorStop(0.58, "rgba(28, 46, 56, " + (m.a * 0.55) + ")")
                mg.addColorStop(1.0, "rgba(28, 46, 56, 0.0)")
                ctx.fillStyle = mg
                ctx.beginPath()
                ctx.arc(0, 0, m.rx * r, 0, Math.PI * 2)
                ctx.fill()
                ctx.restore()
            }

            // Subtle crater mottling
            for (let k = 0; k < 28; k++) {
                const ang = rand() * Math.PI * 2
                const dist = Math.sqrt(rand()) * r * 0.86
                const cr = r * (0.025 + rand() * 0.075)
                const sx = cx + Math.cos(ang) * dist
                const sy = cy + Math.sin(ang) * dist
                const dark = rand() > 0.38
                const cg = ctx.createRadialGradient(sx, sy, 0, sx, sy, cr)
                cg.addColorStop(0.0, dark ? "rgba(14, 26, 33, 0.18)" : "rgba(229, 221, 201, 0.10)")
                cg.addColorStop(1.0, "rgba(14, 26, 33, 0.0)")
                ctx.fillStyle = cg
                ctx.beginPath()
                ctx.arc(sx, sy, cr, 0, Math.PI * 2)
                ctx.fill()
            }

            // Atmospheric gloom extinction across the lower limb
            const lowVeil = ctx.createLinearGradient(0, cy - r, 0, cy + r)
            lowVeil.addColorStop(0.0, "rgba(5, 12, 14, 0.08)")
            lowVeil.addColorStop(0.55, "rgba(6, 18, 24, 0.22)")
            lowVeil.addColorStop(1.0, "rgba(5, 12, 14, 0.72)")
            ctx.fillStyle = lowVeil
            ctx.fillRect(cx - r, cy - r, r * 2, r * 2)

            // Soft irregular nocturnal haze veils drifting obliquely across the disc
            const hazeVeils = [
                { dx: -0.22, dy:  0.14, rx: 0.78, ry: 0.20, rot: -0.14, a: 0.22 },
                { dx:  0.26, dy: -0.18, rx: 0.66, ry: 0.16, rot: -0.09, a: 0.16 }
            ]
            for (let b = 0; b < hazeVeils.length; b++) {
                const v = hazeVeils[b]
                ctx.save()
                ctx.translate(cx + v.dx * r, cy + v.dy * r)
                ctx.rotate(v.rot)
                ctx.scale(1.0, v.ry / v.rx)
                const vg = ctx.createRadialGradient(0, 0, 0, 0, 0, v.rx * r)
                vg.addColorStop(0.0, "rgba(5, 13, 17, " + v.a + ")")
                vg.addColorStop(1.0, "rgba(5, 13, 17, 0.0)")
                ctx.fillStyle = vg
                ctx.beginPath()
                ctx.arc(0, 0, v.rx * r, 0, Math.PI * 2)
                ctx.fill()
                ctx.restore()
            }

            // Soft feathered outer edge so the Moon melts naturally into its corona
            const edgeFeather = ctx.createRadialGradient(cx, cy, r * 0.88, cx, cy, r)
            edgeFeather.addColorStop(0.0, "rgba(5, 12, 14, 0.0)")
            edgeFeather.addColorStop(0.75, "rgba(18, 36, 44, 0.18)")
            edgeFeather.addColorStop(1.0, "rgba(5, 12, 14, 0.55)")
            ctx.fillStyle = edgeFeather
            ctx.fillRect(cx - r, cy - r, r * 2, r * 2)

            ctx.restore()
        }
    }

    // 2. Distant forested Mayan hill / acropolis ridge supporting the perched
    // pyramid high above the lowland jungle valley.
    Canvas {
        id: hillCanvas
        objectName: "templeHill"
        anchors.fill: parent
        opacity: horizon.compact ? 0.72 : 0.96
        renderStrategy: Canvas.Cooperative

        onPaint: {
            const ctx = getContext("2d")
            const w = width
            const h = height
            ctx.clearRect(0, 0, w, h)

            const crestX = horizon.pyramidCenterX
            const crestY = horizon.pyramidBaseY - horizon.pyramidHeight * 0.08
            const shoulderW = horizon.pyramidWidth * 0.56
            const leftFootX = horizon.compact ? w * 0.02 : w * 0.20
            const rightFootX = horizon.compact ? w * 0.98 : w * 0.67
            const footY = horizon.compact ? h * 0.98 : h * 0.85

            // Natural asymmetric Mayan karst hill profile with rugged shoulders
            function hillYAt(x) {
                if (x >= crestX - shoulderW && x <= crestX + shoulderW)
                    return crestY
                if (x < crestX - shoulderW) {
                    const span = Math.max(1, (crestX - shoulderW) - leftFootX)
                    const t = Math.max(0, Math.min(1, ((crestX - shoulderW) - x) / span))
                    // Slight natural terrace shoulder on the left flank
                    const shelf = Math.sin(t * Math.PI * 2.2) * (footY - crestY) * 0.045
                    return crestY + Math.pow(t, 1.32) * (footY - crestY) + shelf
                }
                const span = Math.max(1, rightFootX - (crestX + shoulderW))
                const t = Math.max(0, Math.min(1, (x - (crestX + shoulderW)) / span))
                const shelf = Math.sin(t * Math.PI * 1.9 + 0.6) * (footY - crestY) * 0.04
                return crestY + Math.pow(t, 1.24) * (footY - crestY) + shelf
            }

            // Atmospheric misty hill mass
            ctx.beginPath()
            ctx.moveTo(leftFootX, h)
            const samples = 48
            for (let s = 0; s <= samples; s++) {
                const x = leftFootX + (s / samples) * (rightFootX - leftFootX)
                ctx.lineTo(x, hillYAt(x))
            }
            ctx.lineTo(rightFootX, h)
            ctx.closePath()

            const hillGrad = ctx.createLinearGradient(0, crestY, 0, footY)
            hillGrad.addColorStop(0.0, "#08141A")
            hillGrad.addColorStop(0.48, "#071116")
            hillGrad.addColorStop(1.0, "#050D12")
            ctx.fillStyle = hillGrad
            ctx.fill()

            // Dense forested canopy silhouette blanketing both slopes of the hill
            let state = 55109 >>> 0
            function rand() {
                state = (state * 1664525 + 1013904223) >>> 0
                return state / 4294967296.0
            }

            const slopeClusters = 34
            for (let i = 0; i < slopeClusters; i++) {
                const f = i / (slopeClusters - 1)
                const tx = leftFootX + f * (rightFootX - leftFootX)
                // Keep the flat temple summit platform clean directly under the pyramid
                if (Math.abs(tx - crestX) < shoulderW * 0.86)
                    continue
                const ty = hillYAt(tx)
                const distFromCrest = Math.abs(tx - crestX) / (w * 0.25)
                const rx = (10 + rand() * 14 + distFromCrest * 5) * horizon.unit
                const ry = rx * (0.62 + rand() * 0.34)
                ctx.fillStyle = i % 3 === 0 ? "#071217" : "#08151B"
                ctx.save()
                ctx.translate(tx, ty - ry * 0.22 + (rand() - 0.5) * 4)
                ctx.scale(1.0, ry / rx)
                ctx.beginPath()
                ctx.arc(0, 0, rx, 0, Math.PI * 2)
                ctx.fill()
                ctx.restore()

                // Occasional tiny distant emergent treetops / palm crowns along the upper ridge
                if (i % 5 === 1 && Math.abs(tx - crestX) > shoulderW * 0.95 && Math.abs(tx - crestX) < w * 0.16) {
                    const stemH = (10 + rand() * 8) * horizon.unit
                    const crownX = tx + (tx < crestX ? -3 : 3) * horizon.unit
                    const crownY = ty - stemH
                    ctx.strokeStyle = "#08151B"
                    ctx.lineWidth = Math.max(1.0, 1.3 * horizon.unit)
                    ctx.beginPath()
                    ctx.moveTo(tx, ty + 2)
                    ctx.lineTo(crownX, crownY)
                    ctx.stroke()
                    for (let a = 0; a < 5; a++) {
                        const ang = -Math.PI + (a / 4) * Math.PI + (rand() - 0.5) * 0.2
                        const fl = (6 + rand() * 4) * horizon.unit
                        ctx.beginPath()
                        ctx.moveTo(crownX, crownY)
                        ctx.quadraticCurveTo(
                            crownX + Math.cos(ang) * fl * 0.6,
                            crownY + Math.sin(ang) * fl * 0.5 - 1.5,
                            crownX + Math.cos(ang) * fl,
                            crownY + Math.sin(ang) * fl + fl * 0.35
                        )
                        ctx.stroke()
                    }
                }
            }

            // Soft moonlit atmospheric veil hugging the valley beneath the hill
            const valleyMist = ctx.createLinearGradient(0, crestY + (footY - crestY) * 0.45, 0, footY)
            valleyMist.addColorStop(0.0, "rgba(22, 52, 64, 0.0)")
            valleyMist.addColorStop(0.65, "rgba(20, 48, 60, 0.16)")
            valleyMist.addColorStop(1.0, "rgba(10, 26, 34, 0.0)")
            ctx.fillStyle = valleyMist
            ctx.fillRect(leftFootX, crestY, rightFootX - leftFootX, footY - crestY)

            // Soft fade along the base so the hillside melts naturally into the lower jungle
            ctx.save()
            ctx.globalCompositeOperation = "destination-in"
            const mask = ctx.createLinearGradient(0, crestY - 24, 0, footY + h * 0.06)
            mask.addColorStop(0.0, "rgba(255, 255, 255, 1.0)")
            mask.addColorStop(0.78, "rgba(255, 255, 255, 0.94)")
            mask.addColorStop(1.0, "rgba(255, 255, 255, 0.0)")
            ctx.fillStyle = mask
            ctx.fillRect(0, 0, w, h)
            ctx.restore()
        }
    }

    // 3. Distant silhouetted stepped Mayan pyramid softened by nocturnal haze,
    // perched on the hilltop to cover ~1/3 of the hovering Moon.
    Canvas {
        id: pyramidCanvas
        objectName: "mayanPyramid"
        width: Math.max(96, horizon.pyramidWidth)
        height: Math.max(72, horizon.pyramidHeight)
        x: Math.round(horizon.pyramidCenterX - width * 0.5)
        y: Math.round(horizon.pyramidBaseY - height)
        opacity: horizon.compact ? 0.78 : 0.96
        renderStrategy: Canvas.Cooperative

        onPaint: {
            const ctx = getContext("2d")
            const w = width
            const h = height
            const cx = w * 0.5
            ctx.clearRect(0, 0, w, h)

            const tiers = 9
            const templeTopY = h * 0.07
            const sanctuaryBottomY = h * 0.22
            const corniceY = sanctuaryBottomY - (sanctuaryBottomY - templeTopY) * 0.56
            const roofY = sanctuaryBottomY - (sanctuaryBottomY - templeTopY) * 0.75
            const baseY = h * 0.98
            const tierSpan = baseY - sanctuaryBottomY

            const topHalfW = w * 0.115
            const baseHalfW = w * 0.475

            function buildSilhouettePath() {
                ctx.beginPath()
                ctx.moveTo(cx - baseHalfW, baseY)

                for (let i = 0; i < tiers; i++) {
                    const f0 = i / tiers
                    const f1 = (i + 1) / tiers
                    const yBottom = baseY - f0 * tierSpan
                    const yTop = baseY - f1 * tierSpan
                    const hwOuter = baseHalfW - f0 * (baseHalfW - topHalfW)
                    const hwInner = baseHalfW - f1 * (baseHalfW - topHalfW)
                    const hwRiserTop = hwOuter - (hwOuter - hwInner) * 0.28

                    ctx.lineTo(cx - hwOuter, yBottom)
                    ctx.lineTo(cx - hwRiserTop, yTop)
                    ctx.lineTo(cx - hwInner, yTop)
                }

                const sanctHW = topHalfW * 0.78
                const roofOverhangHW = topHalfW * 0.87
                const combHW = topHalfW * 0.54

                ctx.lineTo(cx - sanctHW, sanctuaryBottomY)
                ctx.lineTo(cx - sanctHW, corniceY)
                ctx.lineTo(cx - roofOverhangHW, corniceY)
                ctx.lineTo(cx - roofOverhangHW, roofY)
                ctx.lineTo(cx - combHW, roofY)
                ctx.lineTo(cx - combHW * 0.85, templeTopY)
                ctx.lineTo(cx + combHW * 0.85, templeTopY)
                ctx.lineTo(cx + combHW, roofY)
                ctx.lineTo(cx + roofOverhangHW, roofY)
                ctx.lineTo(cx + roofOverhangHW, corniceY)
                ctx.lineTo(cx + sanctHW, corniceY)
                ctx.lineTo(cx + sanctHW, sanctuaryBottomY)

                for (let i = tiers - 1; i >= 0; i--) {
                    const f0 = i / tiers
                    const f1 = (i + 1) / tiers
                    const yBottom = baseY - f0 * tierSpan
                    const yTop = baseY - f1 * tierSpan
                    const hwOuter = baseHalfW - f0 * (baseHalfW - topHalfW)
                    const hwInner = baseHalfW - f1 * (baseHalfW - topHalfW)
                    const hwRiserTop = hwOuter - (hwOuter - hwInner) * 0.28

                    ctx.lineTo(cx + hwInner, yTop)
                    ctx.lineTo(cx + hwRiserTop, yTop)
                    ctx.lineTo(cx + hwOuter, yBottom)
                }

                ctx.closePath()
            }

            // Atmospheric distant obsidian-teal fill (slightly hazier than near foliage)
            buildSilhouettePath()
            const fillGrad = ctx.createLinearGradient(0, templeTopY, 0, baseY)
            fillGrad.addColorStop(0.0, "#08141A")
            fillGrad.addColorStop(0.55, "#071217")
            fillGrad.addColorStop(1.0, "#09181F")
            ctx.fillStyle = fillGrad
            ctx.fill()

            // Subtle distant grand stairway + sanctuary doorway
            ctx.save()
            buildSilhouettePath()
            ctx.clip()

            const stairTopHW = topHalfW * 0.34
            const stairBotHW = baseHalfW * 0.22
            ctx.beginPath()
            ctx.moveTo(cx - stairTopHW, sanctuaryBottomY)
            ctx.lineTo(cx + stairTopHW, sanctuaryBottomY)
            ctx.lineTo(cx + stairBotHW, baseY)
            ctx.lineTo(cx - stairBotHW, baseY)
            ctx.closePath()
            ctx.fillStyle = "rgba(18, 34, 42, 0.40)"
            ctx.fill()

            const doorW = topHalfW * 0.34
            const doorH = (sanctuaryBottomY - corniceY) * 0.80
            ctx.fillStyle = "#040A0D"
            ctx.fillRect(cx - doorW * 0.5, sanctuaryBottomY - doorH, doorW, doorH)
            ctx.restore()

            // Faint backlit moonlight rim on upper stepped edges facing the Moon
            ctx.save()
            const rimGrad = ctx.createLinearGradient(cx - baseHalfW, templeTopY, cx + baseHalfW * 0.7, baseY * 0.75)
            rimGrad.addColorStop(0.0, "rgba(174, 210, 222, 0.22)")
            rimGrad.addColorStop(0.48, "rgba(110, 168, 190, 0.10)")
            rimGrad.addColorStop(0.85, "rgba(5, 12, 14, 0.0)")
            buildSilhouettePath()
            ctx.strokeStyle = rimGrad
            ctx.lineWidth = Math.max(0.9, w * 0.005)
            ctx.stroke()
            ctx.restore()

            // Soften bottom edge into the distant valley mist
            ctx.save()
            ctx.globalCompositeOperation = "destination-in"
            const footMask = ctx.createLinearGradient(0, 0, 0, h)
            footMask.addColorStop(0.0, "rgba(255, 255, 255, 1.0)")
            footMask.addColorStop(0.78, "rgba(255, 255, 255, 1.0)")
            footMask.addColorStop(1.0, "rgba(255, 255, 255, 0.0)")
            ctx.fillStyle = footMask
            ctx.fillRect(0, 0, w, h)
            ctx.restore()
        }
    }

    // 3. Layered tropical Mayan jungle (far misty canopy, mid-ground ceiba trees
    // & arching palms, near scalloped bushes & ferns) flanking the left and right
    // of the Moon and distant temple while keeping Lady Chac clear.
    Canvas {
        id: jungleCanvas
        objectName: "jungleCanopy"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: Math.round(parent.height * 0.52)
        opacity: horizon.compact ? 0.72 : 0.98
        renderStrategy: Canvas.Cooperative

        onPaint: {
            const ctx = getContext("2d")
            const w = width
            const h = height
            ctx.clearRect(0, 0, w, h)

            let state = 91827 >>> 0
            function rand() {
                state = (state * 1664525 + 1013904223) >>> 0
                return state / 4294967296.0
            }

            // Helper: organic rainforest tree silhouette (trunk + billowing multi-lobe crown)
            function drawTree(cx, baseY, trunkH, crownW, crownH, fill, rimAlpha) {
                const topY = baseY - trunkH
                ctx.fillStyle = fill

                // Slight organic trunk flare at base
                ctx.beginPath()
                ctx.moveTo(cx - crownW * 0.09, baseY)
                ctx.quadraticCurveTo(cx - crownW * 0.04, baseY - trunkH * 0.5, cx - crownW * 0.045, topY + crownH * 0.15)
                ctx.lineTo(cx + crownW * 0.045, topY + crownH * 0.15)
                ctx.quadraticCurveTo(cx + crownW * 0.04, baseY - trunkH * 0.5, cx + crownW * 0.09, baseY)
                ctx.closePath()
                ctx.fill()

                // Multi-lobed tropical ceiba/rainforest canopy
                const lobes = 11
                for (let i = 0; i < lobes; i++) {
                    const f = i / (lobes - 1)
                    const lx = cx + (f - 0.5) * crownW * 0.92 + (rand() - 0.5) * crownW * 0.14
                    const arch = Math.sin(f * Math.PI)
                    const ly = topY - arch * crownH * 0.42 + (rand() - 0.5) * crownH * 0.24
                    const rx = crownW * (0.14 + arch * 0.12 + rand() * 0.06)
                    const ry = crownH * (0.26 + arch * 0.16 + rand() * 0.08)

                    ctx.save()
                    ctx.translate(lx, ly)
                    ctx.scale(1.0, ry / rx)
                    ctx.beginPath()
                    ctx.arc(0, 0, rx, 0, Math.PI * 2)
                    ctx.fill()
                    ctx.restore()
                }

                // Subtle cold moonlight edge sheen on crowns near the Moon
                if (rimAlpha > 0) {
                    const g = ctx.createRadialGradient(
                        cx, topY - crownH * 0.45, crownW * 0.05,
                        cx, topY - crownH * 0.15, crownW * 0.56
                    )
                    g.addColorStop(0.0, "rgba(146, 198, 214, " + rimAlpha + ")")
                    g.addColorStop(1.0, "rgba(146, 198, 214, 0.0)")
                    ctx.fillStyle = g
                    ctx.beginPath()
                    ctx.arc(cx, topY - crownH * 0.22, crownW * 0.52, Math.PI, Math.PI * 2)
                    ctx.fill()
                }
            }

            // Helper: curved tropical palm silhouette with feathered radiating fronds
            function drawPalm(baseX, baseY, heightPx, leanPx, frondLen, fill, rimColor) {
                const tipX = baseX + leanPx
                const tipY = baseY - heightPx
                const ctrlX = baseX + leanPx * 0.35
                const ctrlY = baseY - heightPx * 0.56

                // Tapered curved trunk
                ctx.strokeStyle = fill
                ctx.lineCap = "round"
                for (let seg = 0; seg < 8; seg++) {
                    const t0 = seg / 8
                    const t1 = (seg + 1) / 8
                    const x0 = (1 - t0) * (1 - t0) * baseX + 2 * (1 - t0) * t0 * ctrlX + t0 * t0 * tipX
                    const y0 = (1 - t0) * (1 - t0) * baseY + 2 * (1 - t0) * t0 * ctrlY + t0 * t0 * tipY
                    const x1 = (1 - t1) * (1 - t1) * baseX + 2 * (1 - t1) * t1 * ctrlX + t1 * t1 * tipX
                    const y1 = (1 - t1) * (1 - t1) * baseY + 2 * (1 - t1) * t1 * ctrlY + t1 * t1 * tipY
                    ctx.lineWidth = Math.max(1.5, (5.2 - t0 * 3.0) * horizon.unit)
                    ctx.beginPath()
                    ctx.moveTo(x0, y0)
                    ctx.lineTo(x1, y1)
                    ctx.stroke()
                }

                // 8 arching feathered fronds radiating from the crown
                const angles = [-2.78, -2.35, -1.92, -1.48, -1.04, -0.62, -0.22, 0.14]
                for (let f = 0; f < angles.length; f++) {
                    const ang = angles[f] + (rand() - 0.5) * 0.12
                    const len = frondLen * (0.82 + rand() * 0.28)
                    const ex = tipX + Math.cos(ang) * len
                    const ey = tipY + Math.sin(ang) * len + len * 0.34
                    const midX = tipX + Math.cos(ang) * len * 0.55
                    const midY = tipY + Math.sin(ang) * len * 0.55 - len * 0.10

                    // Main rachis spine
                    ctx.strokeStyle = fill
                    ctx.lineWidth = Math.max(1.1, 1.8 * horizon.unit)
                    ctx.beginPath()
                    ctx.moveTo(tipX, tipY)
                    ctx.quadraticCurveTo(midX, midY, ex, ey)
                    ctx.stroke()

                    // Hanging palm leaflets along the arching spine
                    const leaflets = 10
                    ctx.lineWidth = Math.max(0.9, 1.35 * horizon.unit)
                    for (let l = 2; l <= leaflets; l++) {
                        const t = l / (leaflets + 1)
                        const px = (1 - t) * (1 - t) * tipX + 2 * (1 - t) * t * midX + t * t * ex
                        const py = (1 - t) * (1 - t) * tipY + 2 * (1 - t) * t * midY + t * t * ey
                        const leafDrop = len * 0.22 * Math.sin(t * Math.PI)
                        const drift = (Math.cos(ang) >= 0 ? 1 : -1) * leafDrop * 0.28
                        ctx.beginPath()
                        ctx.moveTo(px, py)
                        ctx.lineTo(px + drift, py + leafDrop)
                        ctx.stroke()
                    }

                    if (rimColor) {
                        ctx.strokeStyle = rimColor
                        ctx.lineWidth = Math.max(0.7, 0.9 * horizon.unit)
                        ctx.beginPath()
                        ctx.moveTo(tipX, tipY)
                        ctx.quadraticCurveTo(midX, midY - 1, ex, ey - 1)
                        ctx.stroke()
                    }
                }
            }

            // Helper: low scalloped tropical bush / undergrowth bank
            function drawBushBank(xStart, xEnd, baseY, maxH, puffs, fill, fernCount) {
                ctx.fillStyle = fill
                ctx.beginPath()
                ctx.moveTo(xStart, h)
                ctx.lineTo(xStart, baseY)
                for (let i = 0; i <= puffs; i++) {
                    const t = i / puffs
                    const bx = xStart + t * (xEnd - xStart)
                    const envelope = Math.sin(t * Math.PI)
                    const bump = maxH * (0.28 + 0.72 * envelope) * (0.72 + rand() * 0.42)
                    const r = (xEnd - xStart) / (puffs * 1.15) * (0.85 + rand() * 0.45)
                    ctx.save()
                    ctx.translate(bx, baseY - bump * 0.42)
                    ctx.scale(1.0, 0.72)
                    ctx.beginPath()
                    ctx.arc(0, 0, Math.max(8, r), 0, Math.PI * 2)
                    ctx.fill()
                    ctx.restore()
                }

                // Ground fill beneath the scalloped bush domes
                ctx.beginPath()
                ctx.moveTo(xStart, h)
                ctx.lineTo(xStart, baseY - maxH * 0.18)
                ctx.quadraticCurveTo((xStart + xEnd) * 0.5, baseY - maxH * 0.55, xEnd, baseY - maxH * 0.16)
                ctx.lineTo(xEnd, h)
                ctx.closePath()
                ctx.fill()

                // Radiating broad jungle fern fronds poking out of the bush silhouettes
                ctx.strokeStyle = fill
                ctx.lineCap = "round"
                for (let f = 0; f < fernCount; f++) {
                    const ft = (f + 0.5) / fernCount
                    const fx = xStart + ft * (xEnd - xStart) + (rand() - 0.5) * 18
                    const fy = baseY - maxH * (0.25 + 0.35 * Math.sin(ft * Math.PI))
                    for (let b = -2; b <= 2; b++) {
                        const ang = -Math.PI * 0.5 + b * 0.38 + (rand() - 0.5) * 0.14
                        const flen = maxH * (0.42 + rand() * 0.28)
                        ctx.lineWidth = Math.max(1.2, 2.2 * horizon.unit)
                        ctx.beginPath()
                        ctx.moveTo(fx, fy)
                        ctx.quadraticCurveTo(
                            fx + Math.cos(ang) * flen * 0.55,
                            fy + Math.sin(ang) * flen * 0.72,
                            fx + Math.cos(ang) * flen,
                            fy + Math.sin(ang) * flen + flen * 0.24
                        )
                        ctx.stroke()
                    }
                }
            }

            const farFill = "#08161C"
            const midFill = "#050E13"
            const nearFill = "#03080B"

            // --- LAYER 1: Far misty rainforest horizon (flanking left & right of temple) ---
            // Left far canopy ridge
            drawBushBank(-w * 0.03, w * 0.445, h * 0.78, h * 0.32, 18, farFill, 0)
            drawTree(w * 0.09, h * 0.80, h * 0.28, w * 0.12, h * 0.22, farFill, 0.0)
            drawTree(w * 0.27, h * 0.80, h * 0.26, w * 0.11, h * 0.20, farFill, 0.04)
            drawTree(w * 0.38, h * 0.80, h * 0.21, w * 0.085, h * 0.17, farFill, 0.07)

            // Right far canopy ridge (stays low behind Lady Chac, rises gently toward far right)
            drawBushBank(w * 0.495, w * 1.03, h * 0.80, h * 0.24, 18, farFill, 0)
            drawTree(w * 0.54, h * 0.82, h * 0.19, w * 0.075, h * 0.15, farFill, 0.07)
            drawTree(w * 0.89, h * 0.82, h * 0.25, w * 0.11, h * 0.19, farFill, 0.0)
            drawTree(w * 0.97, h * 0.82, h * 0.30, w * 0.12, h * 0.22, farFill, 0.0)

            // --- LAYER 2: Mid-ground rainforest trees & arched Mayan palms ---
            if (!horizon.compact) {
                // Left jungle framing the Moon & temple
                drawTree(w * 0.04, h * 0.90, h * 0.38, w * 0.15, h * 0.26, midFill, 0.0)
                drawTree(w * 0.18, h * 0.90, h * 0.30, w * 0.13, h * 0.22, midFill, 0.0)
                drawPalm(w * 0.315, h * 0.92, h * 0.48, w * 0.032, h * 0.20, midFill, "rgba(130, 190, 210, 0.11)")
                drawPalm(w * 0.372, h * 0.90, h * 0.36, w * 0.026, h * 0.155, midFill, "rgba(146, 204, 222, 0.14)")
                drawTree(w * 0.345, h * 0.92, h * 0.22, w * 0.095, h * 0.16, midFill, 0.06)

                // Right-of-temple clearing cluster (carefully tucked left of Lady Chac's water)
                drawPalm(w * 0.532, h * 0.91, h * 0.38, -w * 0.022, h * 0.15, midFill, "rgba(140, 198, 216, 0.13)")
                drawTree(w * 0.558, h * 0.92, h * 0.20, w * 0.082, h * 0.15, midFill, 0.05)

                // Far-right jungle framing past Lady Chac's plinth
                drawPalm(w * 0.915, h * 0.92, h * 0.44, -w * 0.034, h * 0.19, midFill, "rgba(180, 118, 92, 0.08)")
                drawTree(w * 0.96, h * 0.92, h * 0.34, w * 0.13, h * 0.22, midFill, 0.0)
            } else {
                // Compact viewport: framing palms and trees on left & right edges
                drawPalm(w * 0.12, h * 0.94, h * 0.44, w * 0.05, h * 0.18, midFill, "rgba(140, 198, 216, 0.12)")
                drawPalm(w * 0.88, h * 0.94, h * 0.42, -w * 0.05, h * 0.17, midFill, "rgba(140, 198, 216, 0.12)")
                drawTree(w * 0.04, h * 0.94, h * 0.26, w * 0.22, h * 0.18, midFill, 0.0)
                drawTree(w * 0.96, h * 0.94, h * 0.26, w * 0.22, h * 0.18, midFill, 0.0)
            }

            // --- LAYER 3: Nearer dark bushes, shrubs & tropical ferns ---
            drawBushBank(-w * 0.02, w * 0.43, h * 0.96, h * 0.26, 15, nearFill, 7)
            drawBushBank(w * 0.51, w * 0.615, h * 0.96, h * 0.18, 7, nearFill, 3)
            drawBushBank(w * 0.83, w * 1.02, h * 0.96, h * 0.25, 10, nearFill, 5)

            // Soft feather along the very bottom so jungle melts cleanly into floor smoke
            ctx.save()
            ctx.globalCompositeOperation = "destination-in"
            const footFade = ctx.createLinearGradient(0, 0, 0, h)
            footFade.addColorStop(0.0, "rgba(255, 255, 255, 1.0)")
            footFade.addColorStop(0.86, "rgba(255, 255, 255, 1.0)")
            footFade.addColorStop(1.0, "rgba(255, 255, 255, 0.0)")
            ctx.fillStyle = footFade
            ctx.fillRect(0, 0, w, h)
            ctx.restore()
        }
    }
}
