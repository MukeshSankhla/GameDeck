import QtQuick
// Directional focus. Lives in QML on purpose: walking live items from Python
// crashes, because PySide can hold on to items the scene has destroyed.
QtObject {
    id: nav
    required property Item content // the window's contentItem

    function key(e) {
        const d = ({})
        d[Qt.Key_Up] = [0, -1]; d[Qt.Key_Down] = [0, 1]; d[Qt.Key_Left] = [-1, 0]; d[Qt.Key_Right] = [1, 0]
        const v = d[e.key]
        if (!v) return false
        move(v[0], v[1])
        e.accepted = true
        return true
    }
    function usable(i) { return i && i.visible && i.enabled && i.opacity > 0.05 }
    function collect(item, out) {
        for (const c of item.children) {
            if (!usable(c)) continue
            if (c.navStop === true) out.push(c)
            collect(c, out)
        }
    }
    // The topmost open sheet keeps focus inside itself
    function scope() {
        let best = null
        for (const c of content.children)
            if (c.visible && c.navScope === true && (!best || c.z >= best.z)) best = c
        return best || content
    }
    function centre(i) { return i.mapToItem(null, i.width / 2, i.height / 2) }
    function move(dx, dy) {
        const items = []
        collect(scope(), items)
        if (!items.length) return
        const cur = items.find(i => i.activeFocus)
        let best = null, score = 1e9
        if (!cur) {
            for (const i of items) {
                const c = centre(i), s = Math.floor(c.y / 40) * 10000 + c.x
                if (!best || s < score) { best = i; score = s }
            }
        } else {
            const o = centre(cur), ow = cur.width / 2, oh = cur.height / 2
            for (const i of items) {
                if (i === cur) continue
                const c = centre(i), vx = c.x - o.x, vy = c.y - o.y
                const along = vx * dx + vy * dy, side = Math.abs(dx ? vy : vx)
                // Overlap on the cross axis beats raw distance
                const off = Math.max(0, side - (dx ? i.height / 2 + oh * 0.5 : i.width / 2 + ow * 0.5))
                const edge = along - (dx ? i.width / 2 + ow : i.height / 2 + oh)
                if (along <= 4 || edge < -12) continue
                const s = Math.max(0, edge) + off * 2.5 + side * 0.15
                if (s < score) { best = i; score = s }
            }
        }
        if (!best) return
        best.forceActiveFocus(Qt.TabFocusReason)
        reveal(best)
    }
    function reveal(item) {
        for (let f = item.parent; f; f = f.parent) {
            if (!(f instanceof Flickable)) continue
            const p = item.mapToItem(f, 0, 0)
            const fit = (at, size, view, now, total) => {
                const pad = Math.min(24, view / 8)
                if (at < pad) return Math.max(0, now + at - pad)
                if (at + size > view - pad) return Math.min(Math.max(0, total - view), now + at + size - view + pad)
                return now
            }
            f.contentY = fit(p.y, item.height, f.height, f.contentY, f.contentHeight)
            f.contentX = fit(p.x, item.width, f.width, f.contentX, f.contentWidth)
        }
    }
}
