import QtQuick
import "."
// Stick travel against output, with the live position on the curve.
Canvas {
    id: root
    property var stick
    property real live: 0 // raw deflection
    implicitHeight: Theme.u(92)
    onStickChanged: requestPaint()
    onLiveChanged: requestPaint()
    onWidthChanged: requestPaint()
    function f(raw) {
        const s = stick, outer = Math.max(s.outer * 2, s.deadzone + 20)
        if (raw <= s.deadzone) return 0
        const m = Math.min(1, (raw - s.deadzone) / (outer - s.deadzone)), l = s.linear / 100
        const c = l * m + (1 - l) * m * m
        return s.role >= 4 ? s.anti / 100 + (1 - s.anti / 100) * c : c
    }
    onPaint: {
        const c = getContext("2d"), pad = 6
        c.reset()
        c.fillStyle = Theme.bg; c.fillRect(0, 0, width, height)
        c.strokeStyle = Theme.accent; c.lineWidth = 2; c.beginPath()
        const X = r => pad + r / 512 * (width - 2 * pad), Y = v => height - pad - v * (height - 2 * pad)
        for (let r = 0; r <= 512; r += 4) r ? c.lineTo(X(r), Y(f(r))) : c.moveTo(X(r), Y(f(r)))
        c.stroke()
        if (live > 4) { c.fillStyle = Theme.text; c.beginPath(); c.arc(X(Math.min(512, live)), Y(f(live)), 5, 0, 7); c.fill() }
    }
}
