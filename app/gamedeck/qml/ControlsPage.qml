import QtQuick
import "."
Item {
    id: page
    property string target: "A"
    function focusFirst() { slots.children[0].forceActiveFocus() }
    Item {
        id: left
        anchors.left: parent.left; anchors.right: side.left; anchors.rightMargin: Theme.u(28)
        height: parent.height
        Row {
            id: slots
            spacing: Theme.u(22)
            Repeater {
                model: Ui.slotNames
                Tap {
                    required property string modelData
                    required property int index
                    readonly property bool on: Deck.editSlot === index
                    width: name.implicitWidth; height: Theme.u(40); radius: Theme.u(4)
                    onClicked: Deck.edit(index)
                    Txt { id: name; text: parent.modelData; height: parent.height; size: 19; font.weight: Font.DemiBold; color: parent.on ? Theme.text : Theme.dim }
                    Rectangle { visible: parent.on; anchors.bottom: parent.bottom; width: parent.width; height: Theme.u(3); color: Theme.accent }
                }
            }
        }
        Btn {
            anchors.right: parent.right
            implicitHeight: Theme.u(40)
            readonly property bool on: Deck.mode === Deck.editSlot
            text: on ? "In use" : "Use this mode"; enabled: !on && Deck.status === "ready"
            onClicked: Deck.setMode(Deck.editSlot)
        }
        DeckView {
            id: deck
            width: Math.min(parent.width, (parent.height - Theme.u(130)) / 0.461)
            height: implicitHeight
            anchors.horizontalCenter: parent.horizontalCenter
            y: slots.height + (tools.y - slots.height - height) / 2
            selected: page.target
            onPicked: (n) => page.target = n
        }
        Row {
            id: tools
            anchors.bottom: parent.bottom
            spacing: Theme.u(10)
            Btn { text: Deck.testing ? "Stop test" : "Test"; primary: Deck.testing; enabled: Deck.status === "ready"; onClicked: Deck.testing = !Deck.testing }
            Btn { text: "Presets"; onClicked: presets.show() }
            Btn { text: "Combos and timing"; onClicked: chords.show() }
            Btn { text: "Macros"; onClicked: macros.show() }
        }
        Txt {
            anchors.right: parent.right; anchors.verticalCenter: tools.verticalCenter
            size: 13; color: Deck.testing ? Theme.accent : Theme.dim
            text: Deck.testing ? "Buttons are muted. Hold B to finish." : Deck.status === "ready" ? "Saved to the controller" : ""
        }
    }
    Rectangle {
        id: side
        anchors.right: parent.right
        width: Theme.u(360); height: parent.height; radius: Theme.u(12); color: Theme.panel
        Inspector { anchors.fill: parent; anchors.margins: Theme.u(16); anchors.rightMargin: Theme.u(8); target: page.target }
    }

    Sheet {
        id: presets
        parent: page.Window.contentItem
        title: "Presets for " + Ui.slotNames[Deck.editSlot]
        sheetWidth: Theme.u(720)
        Scroll {
            anchors.fill: parent
            Setting {
                label: "Mode name"
                Field { id: modeName; text: Ui.slotNames[Deck.editSlot]; onAccepted: (t) => Ui.renameSlot(Deck.editSlot, t) }
                Btn { text: "Rename"; onClicked: Ui.renameSlot(Deck.editSlot, modeName.text) }
            }
            Setting {
                label: "Swap sticks"; hint: "Trades what the two sticks and their clicks do in this mode."
                Btn { text: "Swap"; onClicked: { Deck.swapSticks(); presets.hide() } }
            }
            Setting {
                label: "Save current layout"
                Field { id: presetName; placeholder: "Preset name"; onAccepted: (t) => { Ui.savePreset(t); text = "" } }
                Btn { text: "Save"; enabled: presetName.text !== ""; onClicked: { Ui.savePreset(presetName.text); presetName.text = "" } }
            }
            Repeater {
                model: Ui.presets
                Setting {
                    required property var modelData
                    required property int index
                    label: modelData.name; hint: modelData.builtin ? "Built in" : ""
                    Btn { visible: !parent.parent.modelData.builtin; text: "Delete"; danger: true; onClicked: Ui.deletePreset(parent.parent.index) }
                    Btn { text: "Load"; onClicked: { Ui.loadPreset(parent.parent.index); presets.hide() } }
                }
            }
        }
    }
    Sheet {
        id: chords
        parent: page.Window.contentItem
        title: "Combos and timing"
        sheetWidth: Theme.u(820)
        Scroll {
            anchors.fill: parent; spacing: Theme.u(12)
            Txt { text: "Press two buttons together for another action. Mode and sensitivity changes need a short hold."; color: Theme.dim; size: 14; width: parent.width; wrapMode: Text.Wrap }
            Repeater {
                model: 4
                Row {
                    id: cr
                    required property int index
                    readonly property var c: Deck.profile.chords[index]
                    readonly property bool unset: c.a === c.b
                    width: parent.width; spacing: Theme.u(8)
                    Btn { implicitWidth: Theme.u(104); text: cr.unset ? "Pick" : Ui.buttonNames[cr.c.a]; onClicked: Deck.setChord(cr.index, "a", (cr.c.a + 1) % 14) }
                    Txt { text: "+"; color: Theme.dim; height: Theme.u(44) }
                    Btn { implicitWidth: Theme.u(104); text: cr.unset ? "Pick" : Ui.buttonNames[cr.c.b]; onClicked: Deck.setChord(cr.index, "b", (cr.c.b + 1) % 14) }
                    ActionRow { width: parent.width - Theme.u(250); label: "Action"; action: cr.c.act; onPicked: (a) => Deck.setChord(cr.index, "act", a) }
                }
            }
            Item { width: 1; height: Theme.u(8) }
            Slide { width: parent.width; label: "Hold counts after"; from: 150; to: 1000; step: 10; value: Deck.profile.hold_ms; suffix: " ms"; onMoved: (v) => Deck.setTiming("hold_ms", v) }
            Slide { width: parent.width; label: "Double tap within"; from: 120; to: 500; step: 10; value: Deck.profile.double_ms; suffix: " ms"; onMoved: (v) => Deck.setTiming("double_ms", v) }
        }
    }
    Sheet {
        id: macros
        parent: page.Window.contentItem
        property int which: 0
        readonly property var steps: Deck.macros[which]
        function put(f) { const s = steps.map(x => ({act: x.act, wait: x.wait})); f(s); Deck.setMacro(which, s) }
        title: "Macros"
        sheetWidth: Theme.u(820)
        Seg { id: mt; options: Ui.macroNames.map((n, i) => ({label: n, value: i})); value: macros.which; onPicked: (v) => macros.which = v }
        Scroll {
            anchors.top: mt.bottom; anchors.topMargin: Theme.u(14); anchors.bottom: parent.bottom; width: parent.width; spacing: Theme.u(10)
            Setting {
                label: "Name"
                Field { id: mname; text: Ui.macroNames[macros.which]; onAccepted: (t) => Ui.renameMacro(macros.which, t) }
                Btn { text: "Rename"; onClicked: Ui.renameMacro(macros.which, mname.text) }
            }
            Repeater {
                model: macros.steps
                Row {
                    id: sr
                    required property var modelData
                    required property int index
                    width: parent.width; spacing: Theme.u(8)
                    ActionRow { width: parent.width - Theme.u(392); label: "Step " + (sr.index + 1); action: sr.modelData.act; onPicked: (a) => macros.put(s => s[sr.index].act = a) }
                    Txt { text: "then wait"; color: Theme.dim; size: 14; height: Theme.u(46); width: Theme.u(68) }
                    Btn { text: "−"; implicitWidth: Theme.u(44); onClicked: macros.put(s => s[sr.index].wait = Math.max(0, s[sr.index].wait - 50)) }
                    Txt { text: sr.modelData.wait + " ms"; width: Theme.u(74); height: Theme.u(46); horizontalAlignment: Text.AlignHCenter; size: 14 }
                    Btn { text: "+"; implicitWidth: Theme.u(44); onClicked: macros.put(s => s[sr.index].wait = Math.min(2550, s[sr.index].wait + 50)) }
                    Btn { text: "Remove"; danger: true; implicitWidth: Theme.u(100); onClicked: macros.put(s => s.splice(sr.index, 1)) }
                }
            }
            Btn { text: "Add step"; enabled: macros.steps.length < 8; onClicked: picker.choose("New step", 0x1004, (a) => { if (a) macros.put(s => s.push({act: a, wait: 50})) }) }
            Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.dim; text: "Up to 8 steps, stored on the controller. Assign a macro to any button from its action list." }
        }
    }
}
