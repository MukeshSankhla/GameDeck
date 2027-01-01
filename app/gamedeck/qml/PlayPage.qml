import QtQuick
import "."
Item {
    id: page
    property int index: 0
    property string wanted: ""
    readonly property var games: Lib.games
    readonly property var game: games.length ? games[Math.min(index, games.length - 1)] : null
    property var states: []
    signal options(var game)
    function refreshStates() { states = game ? Lib.states(game.path) : [] }
    onGameChanged: refreshStates()
    onGamesChanged: { const i = games.findIndex(g => g.path === wanted); index = i >= 0 ? i : 0 }
    Connections { target: Lib; function onRunningChanged() { page.refreshStates() } }
    function played(s) { return s < 60 ? "Not played yet" : s < 3600 ? Math.floor(s / 60) + " min played" : (s / 3600).toFixed(1) + " h played" }
    function focusFirst() { (game ? playBtn : scanBtn).forceActiveFocus() }

    // ---- selected game
    Item {
        id: hero
        visible: page.game !== null
        width: parent.width
        anchors.top: parent.top; anchors.bottom: shelf.top; anchors.bottomMargin: Theme.u(20)
        Cover { id: art; game: page.game; height: Math.min(parent.height, Theme.u(480)); width: Math.round(height * 0.7); anchors.verticalCenter: parent.verticalCenter; big: true }
        Column {
            anchors.left: art.right; anchors.leftMargin: Theme.u(36); anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: Theme.u(14)
            Txt {
                width: parent.width; text: page.game ? page.game.title : ""
                size: 42; font.weight: Font.Bold; wrapMode: Text.Wrap; maximumLineCount: 2; lineHeight: 1.05
            }
            Txt {
                width: parent.width; color: Theme.dim
                text: page.game ? [page.game.region, page.game.serial, (page.game.size / 1e9).toFixed(1) + " GB " + page.game.format, page.played(page.game.seconds)].filter(x => x).join("   ") : ""
            }
            Item { width: 1; height: Theme.u(6) }
            Row {
                spacing: Theme.u(10)
                Btn {
                    id: playBtn
                    readonly property bool on: page.game && Lib.running === page.game.path
                    primary: true; size: 18; implicitHeight: Theme.u(56); implicitWidth: Theme.u(150)
                    text: on ? "Stop" : "Play"
                    enabled: Lib.running === "" || on
                    onClicked: on ? Lib.stop() : Lib.play(page.game.path, "")
                }
                Btn {
                    visible: page.states.length > 0
                    size: 16; implicitHeight: Theme.u(56); enabled: Lib.running === ""
                    text: page.states.length ? "Resume " + page.states[0].slot.toLowerCase() : ""
                    onClicked: Lib.play(page.game.path, page.states[0].path)
                }
                Btn { size: 16; implicitHeight: Theme.u(56); text: "Options"; onClicked: page.options(page.game) }
                Btn {
                    size: 16; implicitHeight: Theme.u(56)
                    text: page.game && page.game.favourite ? "Favourite ★" : "Favourite ☆"
                    onClicked: Lib.toggleFavourite(page.game.path)
                }
            }
            Txt {
                visible: text !== ""
                width: parent.width; color: Theme.accent; size: 14
                text: Lib.emulator === "" ? "PCSX2 is not installed yet. Open System, then Emulator."
                    : Lib.bios.length === 0 ? "PCSX2 needs a BIOS from your PS2. Open System, then Emulator." : ""
            }
        }
    }
    Column {
        visible: page.game === null
        anchors.centerIn: hero
        spacing: Theme.u(14)
        Txt { text: Lib.busy ? "Looking for games" : "No games found"; size: 30; font.weight: Font.Bold; anchors.horizontalCenter: parent.horizontalCenter }
        Txt { text: "Put disc images you own in " + Lib.folders[0]; color: Theme.dim; anchors.horizontalCenter: parent.horizontalCenter }
        Btn { id: scanBtn; text: "Scan again"; anchors.horizontalCenter: parent.horizontalCenter; onClicked: Lib.rescan() }
    }

    // ---- everything else
    Flickable {
        id: shelf
        anchors.bottom: parent.bottom
        width: parent.width; height: page.games.length + Lib.launchers.length > 1 ? Theme.u(176) : 0
        visible: height > 0
        contentWidth: strip.implicitWidth + Theme.u(8)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        Row {
            id: strip
            x: Theme.u(4); y: Theme.u(4)
            spacing: Theme.u(14)
            Repeater {
                model: page.games
                Tap {
                    required property var modelData
                    required property int index
                    width: Theme.u(116); height: Theme.u(166)
                    onClicked: { page.wanted = modelData.path; page.index = index }
                    onActiveFocusChanged: if (activeFocus) { page.wanted = modelData.path; page.index = index }
                    Keys.onReturnPressed: Lib.play(modelData.path, "")
                    Cover { anchors.fill: parent; game: parent.modelData }
                    Rectangle { visible: page.index === parent.index; anchors.bottom: parent.bottom; width: parent.width; height: Theme.u(5); color: Theme.text }
                }
            }
            Repeater {
                model: Lib.launchers
                Tap {
                    required property var modelData
                    width: Theme.u(116); height: Theme.u(166)
                    enabled: Lib.running === ""
                    onClicked: Lib.launch(modelData.name, modelData.command, modelData.slot)
                    Rectangle { anchors.fill: parent; radius: Theme.u(8); color: "transparent"; border.color: Theme.line; border.width: Theme.u(1.5) }
                    Column {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: Theme.u(12)
                        Txt { text: parent.parent.modelData.name; width: parent.width; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
                        Txt { text: parent.parent.modelData.slot < 0 ? "App" : Ui.slotNames[parent.parent.modelData.slot] + " mode"; size: 12; color: Theme.dim; width: parent.width }
                    }
                }
            }
        }
    }
}
