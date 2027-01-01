import QtQuick
import "."
Rectangle {
    id: root
    property var game
    property bool big: false
    radius: Theme.u(8)
    color: img.status === Image.Ready ? Theme.raised : Theme.accent
    clip: true
    Image { id: img; anchors.fill: parent; source: root.game ? root.game.cover : ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.height: 720 }
    Txt {
        visible: img.status !== Image.Ready
        anchors.fill: parent; anchors.margins: Theme.u(root.big ? 24 : 12);
        verticalAlignment: Text.AlignBottom
        color: Theme.ink
        text: root.game ? root.game.title : ""
        size: root.big ? 27 : 13
        font.weight: Font.Bold
        wrapMode: Text.Wrap
    }
}
