import QtQuick
import "."
// Modal surface. Escape, B or a tap outside closes it.
Item {
    id: root
    property bool open: false
    property string title
    property real sheetWidth: Theme.u(880)
    property bool side: false
    property real sheetHeight: 0 // 0 fills the window
    default property alias content: body.data
    signal closed()
    property bool navScope: true
    property Item before: null
    anchors.fill: parent
    visible: open
    z: 50
    function show() { before = Window.activeFocusItem; open = true; closeBtn.forceActiveFocus() }
    function hide() { open = false; if (before) before.forceActiveFocus(); closed() }
    Keys.onEscapePressed: hide()
    Keys.onPressed: (e) => nav.key(e)
    Rectangle { anchors.fill: parent; color: "#000000"; opacity: 0.62; MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: root.hide(); onWheel: (w) => w.accepted = true } }
    Rectangle {
        width: Math.min(root.sheetWidth, parent.width - Theme.u(32))
        height: root.side ? parent.height : root.sheetHeight || parent.height - Theme.u(56)
        x: root.side ? parent.width - width : (parent.width - width) / 2
        anchors.verticalCenter: parent.verticalCenter
        radius: root.side ? 0 : Theme.u(14)
        color: Theme.panel
        border.color: Theme.line
        MouseArea { anchors.fill: parent }
        Txt { x: Theme.u(24); y: Theme.u(18); height: Theme.u(44); width: parent.width - closeBtn.width - Theme.u(60); text: root.title; size: 21; font.weight: Font.DemiBold }
        Btn { id: closeBtn; anchors.right: parent.right; anchors.rightMargin: Theme.u(18); y: Theme.u(18); text: "Close"; onClicked: root.hide() }
        Item { id: body; anchors.fill: parent; anchors.topMargin: Theme.u(78); anchors.leftMargin: Theme.u(24); anchors.rightMargin: Theme.u(24); anchors.bottomMargin: Theme.u(18) }
    }
}
