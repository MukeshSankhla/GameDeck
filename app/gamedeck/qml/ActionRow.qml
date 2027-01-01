import QtQuick
import "."
// "Tap   Ctrl+C" - opens the picker
Tap {
    id: root
    property string label
    property int action: 0
    signal picked(int action)
    width: parent ? parent.width : 0
    implicitHeight: Theme.u(46)
    onClicked: picker.choose(label, action, (a) => root.picked(a))
    Rectangle { anchors.fill: parent; radius: root.radius; color: root.hovered ? Theme.line : Theme.raised }
    Txt { x: Theme.u(14); height: parent.height; text: root.label; color: Theme.dim; size: 14; width: Theme.u(100) }
    Txt { x: Theme.u(112); width: parent.width - x - Theme.u(14); height: parent.height; horizontalAlignment: Text.AlignRight; text: { Ui.macroNames; return Ui.describe(root.action) } font.weight: Font.Medium; color: root.action ? Theme.text : Theme.dim }
}
