import QtQuick
import "."
Rectangle {
    id: root
    property alias text: input.text
    property string placeholder
    signal accepted(string text)
    implicitWidth: Theme.u(220); implicitHeight: Theme.u(44)
    radius: Theme.u(8)
    color: Theme.bg
    border.width: input.activeFocus ? Theme.u(2) : 1
    border.color: input.activeFocus ? Theme.accent : Theme.line
    Txt { anchors.fill: parent; anchors.margins: Theme.u(12); text: root.placeholder; color: Theme.dim; visible: !input.text }
    TextInput {
        id: input
        property bool navStop: true
        anchors.fill: parent; anchors.leftMargin: Theme.u(12); anchors.rightMargin: Theme.u(12)
        verticalAlignment: TextInput.AlignVCenter
        activeFocusOnTab: true
        clip: true
        color: Theme.text
        selectionColor: Theme.accent
        font.pixelSize: Theme.u(15)
        onAccepted: root.accepted(text)
    }
}
