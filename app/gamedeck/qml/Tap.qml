import QtQuick
import "."
// Base of every control: touch, mouse, keyboard and gamepad focus in one place.
Item {
    id: root
    signal clicked()
    property bool navStop: true
    property real radius: Theme.u(8)
    readonly property bool down: area.pressed
    readonly property bool hovered: area.containsMouse
    activeFocusOnTab: true
    opacity: enabled ? 1 : 0.4
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
    Keys.onSpacePressed: clicked()
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: { root.forceActiveFocus(Qt.MouseFocusReason); root.clicked() }
    }
    Rectangle {
        z: 10
        anchors.fill: parent
        anchors.margins: -Theme.u(3)
        radius: root.radius + Theme.u(3)
        color: "transparent"
        border.width: Math.max(2, Theme.u(2))
        border.color: Theme.text
        visible: root.activeFocus
    }
}
