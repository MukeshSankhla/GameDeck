import QtQuick
import "."
Sheet {
    id: root
    property string path: ""
    readonly property var game: Lib.games.find(g => g.path === path) || null
    property var states: []
    title: game ? game.title : ""
    sheetWidth: Theme.u(780)
    side: true
    function openFor(g) { path = g.path; states = Lib.states(path); nameField.text = g.title; show() }
    Scroll {
        anchors.fill: parent
        Txt { text: "Save states"; visible: root.states.length > 0; size: 13; color: Theme.dim; height: Theme.u(28) }
        Flow {
            width: parent.width; spacing: Theme.u(12); visible: root.states.length > 0
            bottomPadding: Theme.u(14)
            Repeater {
                model: root.states
                Tap {
                    required property var modelData
                    width: Theme.u(164); height: Theme.u(128)
                    onClicked: { root.hide(); Lib.play(root.path, modelData.path) }
                    Rectangle { width: parent.width; height: Theme.u(92); radius: Theme.u(8); color: Theme.raised; clip: true
                        Image { anchors.fill: parent; source: parent.parent.modelData.shot; fillMode: Image.PreserveAspectCrop; sourceSize.width: 328 } }
                    Txt { y: Theme.u(96); text: parent.modelData.slot; size: 14 }
                    Txt { y: Theme.u(96); anchors.right: parent.right; text: Qt.formatDateTime(new Date(parent.modelData.time * 1000), "d MMM hh:mm"); size: 12; color: Theme.dim; height: Theme.u(18) }
                }
            }
        }
        GameSettings { width: parent.width; path: root.path; values: root.game ? root.game.settings : ({}) }
        Setting {
            label: "Title"
            Field { id: nameField; implicitWidth: Theme.u(280); onAccepted: (t) => Lib.rename(root.path, t) }
            Btn { text: "Rename"; onClicked: Lib.rename(root.path, nameField.text) }
        }
        Setting {
            label: "Cover"; hint: "Downloads art for this disc's serial from a community collection on GitHub."
            Btn { text: "Get cover"; onClicked: Lib.fetchCover(root.path) }
        }
    }
}
