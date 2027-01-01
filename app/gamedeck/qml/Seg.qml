import QtQuick
import "."
// Segmented choice. `options`: [{label, value}]
Rectangle {
    id: root
    property var options: []
    property var value
    property real cell: 0
    signal picked(var value)
    implicitHeight: Theme.u(44)
    implicitWidth: row.implicitWidth + Theme.u(8)
    radius: Theme.u(10)
    color: Theme.panel
    border.color: Theme.line
    Row {
        id: row
        anchors.fill: parent
        anchors.margins: Theme.u(4)
        Repeater {
            model: root.options
            Tap {
                required property var modelData
                readonly property bool on: root.value === modelData.value
                radius: Theme.u(7)
                height: row.height
                width: root.cell > 0 ? Theme.u(root.cell) : t.implicitWidth + Theme.u(26)
                onClicked: root.picked(modelData.value)
                Rectangle { anchors.fill: parent; radius: parent.radius; color: parent.on ? Theme.accent : parent.hovered ? Theme.raised : "transparent" }
                Txt {
                    id: t
                    anchors.centerIn: parent
                    text: parent.modelData.label
                    size: 14
                    font.weight: Font.Medium
                    color: parent.on ? Theme.ink : Theme.dim
                }
            }
        }
    }
}
