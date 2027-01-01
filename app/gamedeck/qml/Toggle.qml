import QtQuick
import "."
Tap {
    id: root
    property bool on: false
    signal toggled(bool value)
    implicitWidth: Theme.u(52); implicitHeight: Theme.u(30)
    radius: height / 2
    onClicked: toggled(!on)
    Rectangle {
        anchors.fill: parent; radius: height / 2
        color: root.on ? Theme.accent : Theme.raised
        border.color: root.on ? Theme.accent : Theme.line
        Rectangle {
            width: height; height: parent.height - Theme.u(8); radius: height / 2
            y: Theme.u(4); x: root.on ? parent.width - width - Theme.u(4) : Theme.u(4)
            color: root.on ? Theme.ink : Theme.dim
            Behavior on x { NumberAnimation { duration: 110 } }
        }
    }
}
