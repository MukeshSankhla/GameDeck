import QtQuick
import "."
// Shown on the drawn screen: what each control does right now.
Item {
    id: root
    property var deck
    readonly property var roles: ({0: "Off", 1: "Mouse", 2: "Scroll", 3: "Keys", 4: "Left stick", 5: "Right stick"})
    readonly property real rowH: height / 8
    component Side: Column {
        id: side
        property var rows
        property bool mirror: false
        width: root.width / 2 - root.width * 0.02
        Repeater {
            model: side.rows
            Item {
                id: r
                required property string modelData
                readonly property bool stick: modelData.startsWith("stick")
                readonly property var b: stick ? null : root.deck.tapOf(modelData)
                readonly property bool sel: root.deck.selected === modelData
                readonly property bool lit: !stick && root.deck.isDown(modelData)
                width: side.width; height: root.rowH
                Rectangle { anchors.fill: parent; anchors.margins: 1; radius: height * 0.2; color: r.lit ? Theme.accent : r.sel ? Theme.raised : "transparent" }
                readonly property string what: {
                    if (stick) return root.roles[root.deck.profile.sticks[Number(modelData[5])].role]
                    Ui.macroNames // re-evaluate after a rename
                    const t = Ui.describe(b.tap)
                    return b.hold && b.hold !== b.tap ? t + ", hold " + Ui.describe(b.hold) : t
                }
                Text {
                    id: key
                    x: side.mirror ? parent.width - width - height * 0.2 : height * 0.2
                    height: parent.height; verticalAlignment: Text.AlignVCenter
                    text: r.stick ? "Stick" : ({LS: "Click", RS: "Click"})[r.modelData] || r.modelData
                    font.pixelSize: root.rowH * 0.44; font.weight: Font.DemiBold; color: r.lit ? Theme.ink : Theme.accent
                }
                Text {
                    x: side.mirror ? root.rowH * 0.2 : root.rowH * 1.9
                    width: parent.width - root.rowH * 2.1; height: parent.height
                    verticalAlignment: Text.AlignVCenter; horizontalAlignment: side.mirror ? Text.AlignRight : Text.AlignLeft
                    text: r.what; elide: Text.ElideRight; textFormat: Text.PlainText
                    font.pixelSize: root.rowH * 0.44; color: r.lit ? Theme.ink : Theme.text
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.deck.picked(r.modelData) }
            }
        }
    }
    Side { rows: ["ZL", "L", "stick0", "LS", "Up", "Left", "Right", "Down"] }
    Side { mirror: true; anchors.right: parent.right; rows: ["ZR", "R", "X", "Y", "A", "B", "stick1", "RS"] }
}
