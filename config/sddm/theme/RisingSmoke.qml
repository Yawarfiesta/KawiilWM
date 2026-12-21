import QtQuick

// Lightweight, low-rising volumetric smoke with neonized Maya-cyan and ember
// rim highlights. Each wisp paints a unique multi-puff smoke plume once at
// startup, then rises and drifts via GPU-composited transforms.
Item {
    id: smoke
    objectName: "risingSmoke"

    property bool animated: true
    property real unit: 1.0
    property color neonCyan: "#42E3FF"
    property color mayaBlue: "#5ABCE6"
    property color neonEmber: "#FF5E57"
    property color copper: "#C48B59"

    // Exposed for verification and seamless pause/resume.
    property real elapsed: 0.0
    readonly property bool motionActive: drift.running

    clip: true

    // Seamless low floor mist underglow (tall enough that gradients reach 0
    // alpha well before the top edge — no horizontal clipping seam).
    Canvas {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: Math.round(parent.height * 0.48)

        onPaint: {
            const ctx = getContext("2d")
            const w = width
            const h = height
            ctx.clearRect(0, 0, w, h)

            // Soft low atmospheric floor haze
            const baseHaze = ctx.createLinearGradient(0, 0, 0, h)
            baseHaze.addColorStop(0.0, "rgba(5, 12, 14, 0.0)")
            baseHaze.addColorStop(0.55, "rgba(18, 36, 46, 0.06)")
            baseHaze.addColorStop(0.84, "rgba(42, 120, 152, 0.10)")
            baseHaze.addColorStop(1.0, "rgba(66, 227, 255, 0.14)")
            ctx.fillStyle = baseHaze
            ctx.fillRect(0, 0, w, h)

            // Left/center cool cyan underglow (elliptical via scale so it never clips top)
            ctx.save()
            ctx.translate(w * 0.42, h * 1.02)
            ctx.scale(1.8, 0.72)
            const cyanR = h * 0.95
            const cyanGlow = ctx.createRadialGradient(0, 0, 0, 0, 0, cyanR)
            cyanGlow.addColorStop(0.0, "rgba(66, 227, 255, 0.13)")
            cyanGlow.addColorStop(0.45, "rgba(90, 188, 230, 0.05)")
            cyanGlow.addColorStop(1.0, "rgba(5, 12, 14, 0.0)")
            ctx.fillStyle = cyanGlow
            ctx.beginPath()
            ctx.arc(0, 0, cyanR, 0, Math.PI * 2)
            ctx.fill()
            ctx.restore()

            // Right-side warm neon ember underglow echoing Lady Chac's pedestal
            ctx.save()
            ctx.translate(w * 0.75, h * 1.02)
            ctx.scale(1.5, 0.68)
            const emberR = h * 0.92
            const emberGlow = ctx.createRadialGradient(0, 0, 0, 0, 0, emberR)
            emberGlow.addColorStop(0.0, "rgba(255, 92, 86, 0.14)")
            emberGlow.addColorStop(0.48, "rgba(196, 139, 89, 0.05)")
            emberGlow.addColorStop(1.0, "rgba(5, 12, 14, 0.0)")
            ctx.fillStyle = emberGlow
            ctx.beginPath()
            ctx.arc(0, 0, emberR, 0, Math.PI * 2)
            ctx.fill()
            ctx.restore()
        }
    }

    // Mix of low creeping smoke banks ("bank") and curling rising plumes ("plume").
    // Every wisp stays low (rise <= 0.30 of viewport height) and fades gently
    // well below the midpoint so the figure and sign-in panel stay clear.
    readonly property var wisps: [
        // Broad low smoke banks drifting near the floor
        { kind: "bank",  xFrac: 0.08, phase: 0.10, period: 20.0, rise: 0.21, sway: 26, peak: 0.56, scale0: 0.88, scale1: 1.34, tone: "cyan",  rot:  -7, seed: 101 },
        { kind: "bank",  xFrac: 0.28, phase: 0.48, period: 22.5, rise: 0.23, sway: 30, peak: 0.58, scale0: 0.92, scale1: 1.38, tone: "cyan",  rot:   6, seed: 211 },
        { kind: "bank",  xFrac: 0.50, phase: 0.82, period: 19.2, rise: 0.25, sway: 28, peak: 0.62, scale0: 0.90, scale1: 1.40, tone: "mix",   rot:  -8, seed: 307 },
        { kind: "bank",  xFrac: 0.72, phase: 0.26, period: 21.0, rise: 0.24, sway: 24, peak: 0.60, scale0: 0.92, scale1: 1.38, tone: "ember", rot:   8, seed: 409 },
        { kind: "bank",  xFrac: 0.92, phase: 0.64, period: 23.4, rise: 0.21, sway: 22, peak: 0.54, scale0: 0.86, scale1: 1.32, tone: "ember", rot:  -6, seed: 503 },

        // Rising curling smoke plumes with neon-lit crests
        { kind: "plume", xFrac: 0.14, phase: 0.35, period: 14.6, rise: 0.27, sway: 20, peak: 0.62, scale0: 0.78, scale1: 1.26, tone: "cyan",  rot: -10, seed: 613 },
        { kind: "plume", xFrac: 0.36, phase: 0.71, period: 15.8, rise: 0.29, sway: 24, peak: 0.64, scale0: 0.80, scale1: 1.28, tone: "cyan",  rot:   9, seed: 719 },
        { kind: "plume", xFrac: 0.48, phase: 0.15, period: 13.9, rise: 0.30, sway: 22, peak: 0.68, scale0: 0.82, scale1: 1.30, tone: "cyan",  rot:  -9, seed: 823 },
        { kind: "plume", xFrac: 0.60, phase: 0.54, period: 15.1, rise: 0.30, sway: 22, peak: 0.70, scale0: 0.80, scale1: 1.30, tone: "mix",   rot:  11, seed: 929 },
        { kind: "plume", xFrac: 0.70, phase: 0.04, period: 14.3, rise: 0.28, sway: 20, peak: 0.68, scale0: 0.78, scale1: 1.26, tone: "ember", rot:  -8, seed: 1031 },
        { kind: "plume", xFrac: 0.82, phase: 0.43, period: 16.0, rise: 0.27, sway: 18, peak: 0.62, scale0: 0.78, scale1: 1.24, tone: "ember", rot:   9, seed: 1123 },
        { kind: "plume", xFrac: 0.94, phase: 0.86, period: 15.4, rise: 0.24, sway: 16, peak: 0.56, scale0: 0.76, scale1: 1.22, tone: "mix",   rot:  -7, seed: 1229 }
    ]

    FrameAnimation {
        id: drift
        running: smoke.animated
        onTriggered: smoke.elapsed += Math.min(frameTime, 0.05)
    }

    Repeater {
        model: smoke.wisps

        Item {
            id: wisp
            required property var modelData
            required property int index

            readonly property real progress: ((smoke.elapsed / modelData.period) + modelData.phase) % 1.0
            readonly property real envelope: {
                if (progress < 0.24)
                    return progress / 0.24
                if (progress > 0.58)
                    return Math.max(0.0, (1.0 - progress) / 0.42)
                return 1.0
            }
            readonly property real smoothAlpha: envelope * envelope * (3.0 - 2.0 * envelope)

            readonly property real fitScale: Math.min(smoke.unit, Math.max(0.62, smoke.width / 820))
            readonly property real baseW: (modelData.kind === "bank" ? 320 : 230) * fitScale
            readonly property real baseH: (modelData.kind === "bank" ? 175 : 210) * fitScale

            width: Math.round(baseW)
            height: Math.round(baseH)

            x: Math.round(
                smoke.width * modelData.xFrac
                - width * 0.5
                + Math.sin(progress * Math.PI * 2.0 + index * 1.41) * modelData.sway * fitScale
            )
            y: Math.round(
                smoke.height
                - height * 0.42
                - progress * smoke.height * modelData.rise
            )

            scale: modelData.scale0 + (modelData.scale1 - modelData.scale0) * progress
            rotation: modelData.rot * (progress - 0.35)
            opacity: modelData.peak * smoothAlpha

            Canvas {
                anchors.fill: parent
                renderStrategy: Canvas.Cooperative

                onPaint: {
                    const ctx = getContext("2d")
                    const w = width
                    const h = height
                    ctx.clearRect(0, 0, w, h)

                    // Deterministic PRNG so each smoke wisp has its own organic cloud structure.
                    let state = wisp.modelData.seed >>> 0
                    function rand() {
                        state = (state * 1664525 + 1013904223) >>> 0
                        return state / 4294967296.0
                    }

                    const tone = wisp.modelData.tone
                    const neonA = tone === "ember" ? [255, 86, 80] : [56, 228, 255]
                    const neonB = tone === "cyan"
                        ? [92, 192, 238]
                        : (tone === "ember" ? [232, 146, 86] : [255, 96, 88])

                    function rgba(rgb, a) {
                        return "rgba(" + rgb[0] + "," + rgb[1] + "," + rgb[2] + "," + a.toFixed(4) + ")"
                    }

                    function puff(cx, cy, rx, ry, angle, rgb, aCore, aMid) {
                        ctx.save()
                        ctx.translate(cx, cy)
                        ctx.rotate(angle)
                        ctx.scale(1.0, ry / rx)
                        const g = ctx.createRadialGradient(0, 0, 0, 0, 0, rx)
                        g.addColorStop(0.0, rgba(rgb, aCore))
                        g.addColorStop(0.45, rgba(rgb, aMid))
                        g.addColorStop(1.0, rgba(rgb, 0.0))
                        ctx.fillStyle = g
                        ctx.beginPath()
                        ctx.arc(0, 0, rx, 0, Math.PI * 2)
                        ctx.fill()
                        ctx.restore()
                    }

                    const isBank = wisp.modelData.kind === "bank"
                    const steps = isBank ? 26 : 30

                    // 1. Volumetric smoke body: layered soft mist puffs along a curling spine.
                    for (let i = 0; i < steps; i++) {
                        const t = i / (steps - 1)
                        let cx, cy, rx, ry, rot
                        if (isBank) {
                            // Low rolling horizontal billow
                            cx = w * (0.20 + t * 0.60) + (rand() - 0.5) * w * 0.14
                            cy = h * (0.56 - Math.sin(t * Math.PI) * 0.16) + (rand() - 0.5) * h * 0.18
                            rx = w * (0.14 + Math.sin(t * Math.PI) * 0.12 + rand() * 0.06)
                            ry = rx * (0.52 + rand() * 0.24)
                            rot = (rand() - 0.5) * 0.7
                        } else {
                            // Curling upward copal plume (narrower at bottom, blooming as it rises)
                            const curl = Math.sin(t * Math.PI * 1.65 + (rand() - 0.5) * 0.35)
                            cx = w * (0.50 + curl * 0.16) + (rand() - 0.5) * w * (0.08 + t * 0.14)
                            cy = h * (0.80 - t * 0.56) + (rand() - 0.5) * h * 0.08
                            rx = w * (0.11 + t * 0.14 + rand() * 0.06)
                            ry = rx * (0.68 + rand() * 0.38)
                            rot = (rand() - 0.5) * 1.1
                        }

                        // Smoky cool slate/charcoal-mist core
                        const shade = 26 + Math.round(rand() * 26)
                        const smokeRgb = [shade, shade + 18, shade + 28]
                        const fadeEnds = Math.sin(t * Math.PI)
                        const density = (isBank ? 0.11 : 0.10) * (0.45 + 0.55 * fadeEnds)
                        puff(cx, cy, rx, ry, rot, smokeRgb, density, density * 0.42)

                        // Darker inner shadow pocket on a few puffs for billowy depth
                        if (i % 3 === 0) {
                            puff(
                                cx + rx * 0.14,
                                cy + ry * 0.16,
                                rx * 0.72,
                                ry * 0.68,
                                rot,
                                [8, 17, 22],
                                density * 0.85,
                                density * 0.30
                            )
                        }
                    }

                    // 2. Neonized accent highlights: additive rim-lit wisps catching the smoke crests.
                    ctx.save()
                    ctx.globalCompositeOperation = "lighter"
                    const highlights = isBank ? 14 : 18
                    for (let j = 0; j < highlights; j++) {
                        const t = j / (highlights - 1)
                        let hx, hy, hrx, hry, hrot
                        if (isBank) {
                            hx = w * (0.22 + t * 0.56) + (rand() - 0.5) * w * 0.10
                            hy = h * (0.49 - Math.sin(t * Math.PI) * 0.16) + (rand() - 0.5) * h * 0.10
                            hrx = w * (0.09 + Math.sin(t * Math.PI) * 0.08 + rand() * 0.04)
                            hry = hrx * (0.30 + rand() * 0.20)
                            hrot = (rand() - 0.5) * 0.55
                        } else {
                            const curl = Math.sin(t * Math.PI * 1.65)
                            // Rim-lit slightly offset along the curling ridge
                            hx = w * (0.48 + curl * 0.17) + (rand() - 0.5) * w * 0.09
                            hy = h * (0.78 - t * 0.54) - h * 0.025 + (rand() - 0.5) * h * 0.05
                            hrx = w * (0.07 + t * 0.08 + rand() * 0.035)
                            hry = hrx * (0.36 + rand() * 0.24)
                            hrot = curl * 0.55 + (rand() - 0.5) * 0.45
                        }

                        const rgb = (j % 3 === 0) ? neonB : neonA
                        const rimAlpha = (isBank ? 0.085 : 0.105) * (0.42 + 0.58 * Math.sin(t * Math.PI))
                        puff(hx, hy, hrx, hry, hrot, rgb, rimAlpha, rimAlpha * 0.34)
                    }
                    ctx.restore()

                    // 3. Soft elliptical edge vignette so wisps never clip against Canvas bounds.
                    ctx.save()
                    ctx.globalCompositeOperation = "destination-in"
                    ctx.translate(w * 0.5, h * 0.5)
                    ctx.scale(1.0, h / w)
                    const maskR = w * 0.49
                    const mask = ctx.createRadialGradient(0, 0, maskR * 0.38, 0, 0, maskR)
                    mask.addColorStop(0.0, "rgba(255, 255, 255, 1.0)")
                    mask.addColorStop(0.75, "rgba(255, 255, 255, 0.72)")
                    mask.addColorStop(1.0, "rgba(255, 255, 255, 0.0)")
                    ctx.fillStyle = mask
                    ctx.beginPath()
                    ctx.arc(0, 0, maskR, 0, Math.PI * 2)
                    ctx.fill()
                    ctx.restore()
                }
            }
        }
    }
}
