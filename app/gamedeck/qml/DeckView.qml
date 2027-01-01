import QtQuick
import "."
// The deck itself, in the proportions of the printed shell. Everything lights
// up live and every control can be picked for editing.
Item {
    id: root
    property string selected: "A"          // button name, or "stick0" / "stick1"
    property int bits: Deck.buttons
    property var axes: Deck.axes
    property var profile: Deck.profile
    signal picked(string name)
    readonly property var names: Ui.buttonNames
    function isDown(n) { return (bits >> names.indexOf(n)) & 1 }
    function tapOf(n) { return profile.buttons[names.indexOf(n)] }
    readonly property real w: width
    readonly property real bodyH: width * 0.416
    implicitHeight: bodyH + width * 0.045
    readonly property color plastic: "#1B1918"

    component Key: Tap {
        id: k
        property string name
        property string glyph: name
        property real glyphSize: height * 0.5
        property color base: root.plastic
        readonly property bool lit: root.isDown(name)
        readonly property bool sel: root.selected === name
        radius: height / 2
        onClicked: root.picked(name)
        Rectangle {
            anchors.fill: parent; radius: k.radius
            color: k.lit ? Theme.text : k.base
            border.width: k.sel ? Math.max(2, root.w * 0.004) : 0; border.color: Theme.text
        }
        Text { anchors.centerIn: parent; text: k.glyph; font.pixelSize: Math.max(8, k.glyphSize); font.weight: Font.Bold; color: k.lit ? Theme.ink : Theme.accent }
    }

    // shoulders sit behind the shell
    Repeater {
        model: [{n: "ZL", x: 0.018, w: 0.064}, {n: "L", x: 0.086, w: 0.064}, {n: "R", x: 0.85, w: 0.064}, {n: "ZR", x: 0.918, w: 0.064}]
        Key { required property var modelData; name: modelData.n; x: root.w * modelData.x; width: root.w * modelData.w; height: root.w * 0.055; radius: root.w * 0.012; glyph: ""; base: Theme.raised
            Text { text: parent.name; anchors.horizontalCenter: parent.horizontalCenter; y: root.w * 0.008; font.pixelSize: root.w * 0.017; font.weight: Font.Bold; color: parent.lit ? Theme.ink : Theme.text } }
    }
    Repeater { // volume keys
        model: [{b: 15, x: 0.672}, {b: 14, x: 0.752}]
        Rectangle { required property var modelData; x: root.w * modelData.x; y: root.w * 0.03; width: root.w * 0.054; height: root.w * 0.03; radius: root.w * 0.005; color: (root.bits >> modelData.b) & 1 ? Theme.text : Theme.accent }
    }

    Item {
        id: body
        y: root.w * 0.04; width: root.w; height: root.bodyH
        Rectangle { anchors.fill: parent; radius: root.w * 0.075; color: Theme.accent }
        Rectangle { // screen bezel
            x: root.w * 0.16; width: root.w * 0.68; height: parent.height; color: "#0D0C0B"
            Bindings { anchors.fill: parent; anchors.margins: root.w * 0.018; deck: root }
        }

        // ---- sticks
        Repeater {
            model: [{i: 0, cy: 0.26, cx: 0.082, click: "LS"}, {i: 1, cy: 0.595, cx: 0.918, click: "RS"}]
            Tap {
                id: st
                required property var modelData
                readonly property real ax: Math.max(-1, Math.min(1, (root.axes[modelData.i * 2] || 0) / 460))
                readonly property real ay: Math.max(-1, Math.min(1, (root.axes[modelData.i * 2 + 1] || 0) / 460))
                width: root.w * 0.108; height: width; radius: width / 2
                x: root.w * modelData.cx - width / 2; y: body.height * modelData.cy - height / 2
                onClicked: root.picked("stick" + modelData.i)
                Rectangle { anchors.fill: parent; radius: width / 2; color: Qt.darker(Theme.accent, 1.35)
                    border.width: root.selected === "stick" + st.modelData.i ? Math.max(2, root.w * 0.004) : 0; border.color: Theme.text }
                Rectangle {
                    width: parent.width * 0.78; height: width; radius: width / 2
                    x: (parent.width - width) / 2 + st.ax * width * 0.16; y: (parent.height - height) / 2 + st.ay * width * 0.16
                    color: root.isDown(st.modelData.click) ? Theme.text : root.plastic
                    Rectangle { anchors.centerIn: parent; width: parent.width * 0.72; height: width; radius: width / 2; color: "transparent"; border.color: "#2E2A27"; border.width: Math.max(1, root.w * 0.002) }
                }
            }
        }

        // ---- d-pad
        Item {
            x: root.w * 0.082 - width / 2; y: body.height * 0.595 - height / 2; width: root.w * 0.126; height: width
            readonly property real a: width / 3
            Key { name: "Up"; glyph: "▲"; x: parent.a; width: parent.a; height: parent.a; radius: root.w * 0.006; glyphSize: height * 0.45 }
            Key { name: "Left"; glyph: "◀"; y: parent.a; width: parent.a; height: parent.a; radius: root.w * 0.006; glyphSize: height * 0.45 }
            Key { name: "Right"; glyph: "▶"; x: parent.a * 2; y: parent.a; width: parent.a; height: parent.a; radius: root.w * 0.006; glyphSize: height * 0.45 }
            Key { name: "Down"; glyph: "▼"; x: parent.a; y: parent.a * 2; width: parent.a; height: parent.a; radius: root.w * 0.006; glyphSize: height * 0.45 }
            Rectangle { x: parent.a; y: parent.a; width: parent.a; height: parent.a; color: root.plastic }
        }

        // ---- face buttons
        Item {
            x: root.w * 0.918 - width / 2; y: body.height * 0.26 - height / 2; width: root.w * 0.126; height: width
            readonly property real d: root.w * 0.045
            Key { name: "X"; x: (parent.width - width) / 2; width: parent.d; height: width }
            Key { name: "B"; x: (parent.width - width) / 2; y: parent.height - height; width: parent.d; height: width }
            Key { name: "Y"; y: (parent.height - height) / 2; width: parent.d; height: width }
            Key { name: "A"; x: parent.width - width; y: (parent.height - height) / 2; width: parent.d; height: width }
        }
    }
}
