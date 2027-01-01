import QtQuick
import "."
Sheet {
    id: root
    property int action: 0
    property var done: null
    property int group: 0
    readonly property int kind: action >> 12
    readonly property bool isKey: kind === 1 || kind === 9
    readonly property int mods: isKey ? (action >> 8) & 15 : 0
    sheetWidth: Theme.u(980)
    z: 60
    function choose(label, a, cb) {
        title = label; action = a; done = cb
        group = ({0: 0, 4: 0, 5: 0, 11: 0, 1: 1, 9: 1, 2: 2, 3: 2, 10: 2, 6: 3, 7: 4, 8: 5})[a >> 12]
        show()
    }
    function pick(a) {
        const turbo = kind >= 9
        if (a >> 12 === 1 && (a & 255)) a = Ui.withMods(a, mods)
        action = turbo ? Ui.withTurbo(a, true) : a
    }
    Seg {
        id: tabs
        options: Ui.catalogue.map((g, i) => ({label: g.name, value: i}))
        value: root.group
        onPicked: (v) => root.group = v
    }
    Row {
        id: modRow
        visible: root.group === 1
        anchors.top: tabs.bottom; anchors.topMargin: Theme.u(12)
        spacing: Theme.u(8)
        Txt { text: "With"; color: Theme.dim; height: Theme.u(40) }
        Repeater {
            model: [["Ctrl", 1], ["Shift", 2], ["Alt", 4], ["Super", 8]]
            Btn {
                required property var modelData
                text: modelData[0]; implicitHeight: Theme.u(40); primary: root.mods & modelData[1]
                onClicked: root.action = Ui.withMods(root.isKey ? root.action : 0x1000, root.mods ^ modelData[1])
            }
        }
    }
    Scroll {
        anchors.top: modRow.visible ? modRow.bottom : tabs.bottom; anchors.topMargin: Theme.u(12)
        anchors.bottom: foot.top; anchors.bottomMargin: Theme.u(12)
        width: parent.width
        Flow {
            width: parent.width; spacing: Theme.u(8)
            Repeater {
                model: Ui.catalogue[root.group].items
                Btn {
                    required property var modelData
                    readonly property bool on: root.isKey ? (root.action & 255) !== 0 && (modelData.value >> 12) === 1 && (modelData.value & 255) === (root.action & 255)
                        : Ui.withTurbo(root.action, false) === modelData.value
                    visible: !(root.group === 1 && (modelData.value & 255) === 0)
                    implicitWidth: Math.max(Theme.u(52), Theme.u(modelData.label.length * 9 + 30))
                    text: root.group === 5 ? Ui.macroNames[modelData.value & 3] : modelData.label
                    primary: on
                    onClicked: root.pick(modelData.value)
                }
            }
        }
    }
    Item {
        id: foot
        anchors.bottom: parent.bottom; width: parent.width; height: Theme.u(52)
        Row {
            anchors.verticalCenter: parent.verticalCenter; spacing: Theme.u(12)
            Toggle { anchors.verticalCenter: parent.verticalCenter; on: root.kind >= 9; enabled: [1, 2, 4, 9, 10, 11].includes(root.kind); onToggled: (v) => root.action = Ui.withTurbo(root.action, v) }
            Txt { text: "Turbo, repeats while held"; color: Theme.dim; size: 14; anchors.verticalCenter: parent.verticalCenter }
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: Theme.u(4); anchors.verticalCenter: parent.verticalCenter; spacing: Theme.u(10)
            Btn { text: "Do nothing"; onClicked: { root.done(0); root.hide() } }
            Btn { text: "Use " + Ui.describe(root.action); primary: true; onClicked: { root.done(root.action); root.hide() } }
        }
    }
}
