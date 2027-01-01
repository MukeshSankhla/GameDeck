import QtQuick
import QtQuick.Layouts
import "."
Window {
    id: win
    property int page: 0
    property QtObject navigator
    signal quitApp()
    signal minimizeApp()
    // For tests: Python must never hold live items (see Nav.qml)
    readonly property string focusLabel: activeFocusItem && activeFocusItem.text !== undefined ? String(activeFocusItem.text) : ""
    readonly property bool focusUsable: activeFocusItem !== null && activeFocusItem.navStop === true
    width: 1280; height: 720
    minimumWidth: 800; minimumHeight: 480
    title: "GameDeck"
    color: Theme.bg
    visible: !startHidden
    visibility: startHidden ? Window.Hidden : startWindowed || !Ui.prefs.fullscreen ? Window.Windowed : Window.FullScreen
    Binding { target: Theme; property: "unit"; value: Math.min(win.width / 1280, win.height / 720) * Ui.prefs.scale }
    Binding { target: Theme; property: "shell"; value: Ui.prefs.shell }
    Connections { target: Ui; function onNotify(text) { toast.say(text) } }
    function go(i) { page = (i + 3) % 3; if (page === 1) Deck.edit(Deck.mode); stack.children[page].focusFirst() }
    onClosing: if (!Ui.prefs.background) quitApp()
    Component.onCompleted: play.focusFirst()

    Item {
        id: root
        anchors.fill: parent
        focus: true
        Keys.onPressed: (e) => {
            if (e.key === Qt.Key_PageUp) win.go(win.page - 1)
            else if (e.key === Qt.Key_PageDown) win.go(win.page + 1)
            else if (e.key === Qt.Key_Escape && win.page !== 0) win.go(0)
            else { nav.key(e); return }
            e.accepted = true
        }
        Item {
            id: bar
            x: Theme.u(36); width: parent.width - Theme.u(72); height: Theme.u(84)
            Row {
                anchors.verticalCenter: parent.verticalCenter; spacing: Theme.u(28)
                Repeater {
                    model: ["Play", "Controls", "System"]
                    Tap {
                        required property string modelData
                        required property int index
                        width: pt.implicitWidth; height: Theme.u(44); radius: Theme.u(4)
                        onClicked: win.go(index)
                        Txt { id: pt; height: parent.height; text: parent.modelData; size: 23; font.weight: Font.Bold; color: win.page === parent.index ? Theme.text : Theme.dim }
                    }
                }
            }
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: Theme.u(20)
                Seg {
                    enabled: Deck.status === "ready"
                    value: Deck.status === "ready" ? Deck.mode : -1
                    options: Ui.slotNames.map((n, i) => ({label: n, value: i}))
                    onPicked: (v) => { Deck.setMode(v); if (win.page === 1) Deck.edit(v) }
                }
                Txt { visible: Sys.stats.battery >= 0; height: Theme.u(44); color: Theme.dim; text: Sys.stats.battery + " %" + (Sys.stats.charging ? " ⚡" : "") }
                Txt { visible: Sys.stats.temp > 0; height: Theme.u(44); color: Sys.stats.temp > 88 ? Theme.danger : Theme.dim; text: Sys.stats.temp + " °C" }
                Txt { height: Theme.u(44); text: Sys.stats.time; font.weight: Font.Medium }
                Row {
                    spacing: Theme.u(4)
                    IconBtn { objectName: "minimizeButton"; text: "Minimize"; onClicked: win.minimizeApp() }
                    IconBtn { objectName: "quitButton"; text: "Quit"; cross: true; onClicked: win.quitApp() }
                }
            }
        }
        Item {
            id: stack
            x: Theme.u(36); width: parent.width - Theme.u(72)
            anchors.top: bar.bottom; anchors.topMargin: Theme.u(8); anchors.bottom: parent.bottom; anchors.bottomMargin: Theme.u(24)
            PlayPage { id: play; anchors.fill: parent; visible: win.page === 0; onOptions: (g) => gameSheet.openFor(g) }
            ControlsPage { id: controls; anchors.fill: parent; visible: win.page === 1 }
            SystemPage { id: system; anchors.fill: parent; visible: win.page === 2; onQuit: win.quitApp() }
        }
    }
    Nav { id: nav; content: win.contentItem }
    GameSheet { id: gameSheet }
    ActionPicker { id: picker }
    Rectangle {
        id: toast
        function say(t) { tt.text = t; opacity = 1; off.restart() }
        z: 90
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: Theme.u(28)
        width: Math.min(tt.implicitWidth + Theme.u(40), parent.width - Theme.u(80)); height: tt.implicitHeight + Theme.u(24)
        radius: Theme.u(8); color: Theme.text; opacity: 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 140 } }
        Txt { id: tt; anchors.centerIn: parent; width: Math.min(implicitWidth, win.width - Theme.u(120)); color: Theme.bg; wrapMode: Text.Wrap; maximumLineCount: 3; font.weight: Font.Medium }
        Timer { id: off; interval: 4200; onTriggered: toast.opacity = 0 }
    }
}
