import QtQuick
import "."
// Window button in the top bar. Drawn from bars so it stays sharp at any size.
Tap {
    id: root
    property string text // what it does, for screen readers
    property bool cross: false
    readonly property color ink: hovered || activeFocus ? Theme.text : Theme.dim
    implicitWidth: Theme.u(44); implicitHeight: Theme.u(44)
    Accessible.role: Accessible.Button
    Accessible.name: text
    Rectangle { anchors.fill: parent; radius: root.radius; color: Theme.raised; visible: root.hovered || root.down }
    Repeater {
        model: root.cross ? [45, -45] : [0]
        Rectangle {
            required property real modelData
            anchors.centerIn: parent
            width: Theme.u(root.cross ? 20 : 16); height: Math.max(2, Theme.u(2)); radius: height / 2
            rotation: modelData; color: root.ink; antialiasing: true
        }
    }
}
