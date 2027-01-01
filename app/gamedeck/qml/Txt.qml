import QtQuick
import "."
Text {
    property real size: 15
    color: Theme.text
    font.pixelSize: Theme.u(size)
    elide: Text.ElideRight
    verticalAlignment: Text.AlignVCenter
    textFormat: Text.PlainText
}
