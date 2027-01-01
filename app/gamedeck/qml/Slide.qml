import QtQuick
import "."
// Label, slider and value on one row. Left/right adjusts when focused.
Item {
    id: root
    property string label
    property string hint
    property real from: 0
    property real to: 100
    property real step: 1
    property real value: 0
    property string suffix: ""
    property real shown: value
    signal moved(real value)
    implicitHeight: Theme.u(hint ? 66 : 50)
    implicitWidth: Theme.u(320)
    function put(v) {
        v = Math.max(from, Math.min(to, Math.round(v / step) * step))
        if (v !== value) moved(v)
    }
    Txt { id: l; text: root.label; size: 14; width: parent.width - num.width - Theme.u(8) }
    Txt { id: num; anchors.right: parent.right; text: root.shown + root.suffix; size: 14; color: Theme.dim }
    Item {
        id: track
        property bool navStop: true
        activeFocusOnTab: true
        Keys.onLeftPressed: root.put(root.value - root.step * Math.max(1, Math.round((root.to - root.from) / root.step / 40)))
        Keys.onRightPressed: root.put(root.value + root.step * Math.max(1, Math.round((root.to - root.from) / root.step / 40)))
        y: l.height + Theme.u(2)
        width: parent.width; height: Theme.u(28)
        readonly property real f: Math.max(0, Math.min(1, (root.value - root.from) / (root.to - root.from)))
        Rectangle { y: parent.height / 2 - height / 2; width: parent.width; height: Theme.u(4); radius: height / 2; color: Theme.line }
        Rectangle { y: parent.height / 2 - height / 2; width: knob.x + knob.width / 2; height: Theme.u(4); radius: height / 2; color: Theme.accent }
        Rectangle {
            id: knob
            width: Theme.u(20); height: width; radius: width / 2
            x: track.f * (track.width - width); y: parent.height / 2 - height / 2
            color: Theme.text
            border.width: track.activeFocus ? Theme.u(4) : 0
            border.color: Theme.accent
        }
        MouseArea {
            anchors.fill: parent
            preventStealing: true
            function go(x) { root.put(root.from + (x - knob.width / 2) / (width - knob.width) * (root.to - root.from)) }
            onPressed: (m) => { track.forceActiveFocus(); go(m.x) }
            onPositionChanged: (m) => go(m.x)
        }
    }
    Txt { visible: root.hint; anchors.bottom: parent.bottom; width: parent.width; text: root.hint; size: 12; color: Theme.dim }
}
