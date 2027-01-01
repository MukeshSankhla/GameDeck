import QtQuick
import "."
Flickable {
    id: root
    default property alias content: col.data
    property alias spacing: col.spacing
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    contentHeight: col.implicitHeight + Theme.u(16)
    Column { id: col; x: Theme.u(4); y: Theme.u(4); width: root.width - Theme.u(20) }
    Rectangle {
        parent: root
        visible: root.contentHeight > root.height + 1
        anchors.right: parent.right
        width: Theme.u(4); radius: width / 2; color: Theme.line
        height: Math.max(Theme.u(30), root.height * root.height / root.contentHeight)
        y: (root.height - height) * root.contentY / Math.max(1, root.contentHeight - root.height)
    }
}
