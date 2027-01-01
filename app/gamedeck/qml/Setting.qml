import QtQuick
import "."
// One settings row: text on the left, any control on the right.
Item {
    id: root
    property string label
    property string hint
    default property alias content: slot.data
    width: parent ? parent.width : 0
    implicitHeight: Math.max(Theme.u(60), col.implicitHeight + Theme.u(20), slot.childrenRect.height + Theme.u(16))
    Column {
        id: col
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width - slot.width - Theme.u(20)
        spacing: Theme.u(2)
        Txt { text: root.label; width: parent.width }
        Txt { text: root.hint; visible: root.hint !== ""; size: 13; color: Theme.dim; width: parent.width; wrapMode: Text.Wrap }
    }
    Row { id: slot; anchors.right: parent.right; anchors.rightMargin: Theme.u(4); anchors.verticalCenter: parent.verticalCenter; spacing: Theme.u(8) }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line; opacity: 0.6 }
}
