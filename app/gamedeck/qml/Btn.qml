import QtQuick
import "."
Tap {
    id: root
    property string text
    property bool primary: false
    property bool danger: false
    property real size: 15
    implicitHeight: Theme.u(44)
    implicitWidth: label.implicitWidth + Theme.u(32)
    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: root.primary ? Theme.accent : Theme.raised
        opacity: root.down ? 0.75 : root.hovered ? 0.9 : 1
    }
    Txt {
        id: label
        anchors.fill: parent
        anchors.leftMargin: Theme.u(12); anchors.rightMargin: Theme.u(12)
        horizontalAlignment: Text.AlignHCenter
        text: root.text
        size: root.size
        font.weight: root.primary ? Font.DemiBold : Font.Medium
        color: root.primary ? Theme.ink : root.danger ? Theme.danger : Theme.text
    }
}
