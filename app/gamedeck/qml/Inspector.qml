import QtQuick
import "."
Scroll {
    id: root
    property string target: "A"
    readonly property bool isStick: target.startsWith("stick")
    readonly property int si: isStick ? Number(target[5]) : 0
    readonly property var stick: Deck.profile.sticks[si]
    readonly property int bi: isStick ? Ui.buttonNames.indexOf(si ? "RS" : "LS") : Ui.buttonNames.indexOf(target)
    readonly property var button: Deck.profile.buttons[bi]
    readonly property int role: stick.role
    readonly property var full: ({Up: "D-pad up", Down: "D-pad down", Left: "D-pad left", Right: "D-pad right", LS: "Left stick click", RS: "Right stick click", stick0: "Left stick", stick1: "Right stick"})
    spacing: Theme.u(10)
    onTargetChanged: contentY = 0

    Txt { text: root.full[root.target] || root.target + " button"; size: 21; font.weight: Font.DemiBold; height: Theme.u(34) }

    Flow {
        visible: root.isStick
        width: parent.width; spacing: Theme.u(6)
        Repeater {
            model: [["Off", 0], ["Mouse", 1], ["Scroll", 2], ["Keys", 3], ["Left stick", 4], ["Right stick", 5]]
            Btn { required property var modelData; text: modelData[0]; size: 14; implicitHeight: Theme.u(40); primary: root.role === modelData[1]; onClicked: Deck.setStick(root.si, "role", modelData[1]) }
        }
    }
    Curve {
        visible: root.isStick && root.role > 0; width: parent.width
        stick: root.stick
        live: Math.hypot(Deck.axes[root.si * 2], Deck.axes[root.si * 2 + 1])
    }
    component S: Slide { width: parent ? parent.width : 0; property string key; value: root.stick[key]; onMoved: (v) => Deck.setStick(root.si, key, v) }
    S { visible: root.isStick && root.role === 1; label: "Pointer speed"; key: "speed"; from: 10; to: 255; step: 5; shown: value * 10; suffix: " px/s" }
    S { visible: root.isStick && root.role === 2; label: "Scroll speed"; key: "speed"; from: 20; to: 250; step: 5; suffix: " %" }
    S { visible: root.isStick && root.role === 1; label: "Vertical speed"; key: "yscale"; from: 20; to: 200; step: 5; suffix: " %" }
    Setting {
        visible: root.isStick && root.role === 1; label: "Sensitivity level"
        Seg { value: Deck.options.sens[Deck.editSlot]; options: [1, 2, 3, 4].map(n => ({label: n, value: n - 1})); onPicked: (v) => Deck.setSensitivity(Deck.editSlot, v) }
    }
    S { visible: root.isStick && root.role > 0; label: "Dead zone"; key: "deadzone"; from: 10; to: 200; step: 5; shown: Math.round(value / 5.12); suffix: " %" }
    S { visible: root.isStick && root.role > 0; label: "Full at"; key: "outer"; from: 120; to: 255; shown: Math.round(value / 2.56); suffix: " % travel" }
    S { visible: root.isStick && (root.role === 1 || root.role > 3); label: "Response"; key: "linear"; from: 0; to: 100; step: 5; suffix: " % linear" }
    S { visible: root.isStick && root.role > 3; label: "Cancel game dead zone"; key: "anti"; from: 0; to: 50; suffix: " %" }
    S { visible: root.isStick && root.role > 0; label: "Smoothing"; key: "smoothing"; from: 10; to: 100; step: 5; value: 110 - root.stick.smoothing; shown: value - 10; suffix: " %"; onMoved: (v) => Deck.setStick(root.si, "smoothing", 110 - v) }
    Column {
        visible: root.isStick && root.role === 3
        width: parent.width; spacing: Theme.u(6)
        Repeater { model: ["Up", "Right", "Down", "Left"]; ActionRow { required property string modelData; required property int index; label: modelData; action: root.stick.dirs[index]; onPicked: (a) => Deck.setStick(root.si, "dir" + index, a) } }
        ActionRow { label: "Outer ring"; action: root.stick.outer_act; onPicked: (a) => Deck.setStick(root.si, "outer_act", a) }
        S { label: "Keys press at"; key: "key_on"; from: 10; to: 90; step: 5; suffix: " %" }
        S { label: "Outer ring at"; key: "outer_on"; from: 50; to: 100; step: 5; suffix: " %" }
    }
    Setting { visible: root.isStick && root.role > 0; label: "Invert sideways"; Toggle { on: root.stick.flags & 1; onToggled: Deck.setStick(root.si, "flags", root.stick.flags ^ 1) } }
    Setting { visible: root.isStick && root.role > 0; label: "Invert up and down"; Toggle { on: root.stick.flags & 2; onToggled: Deck.setStick(root.si, "flags", root.stick.flags ^ 2) } }
    Txt { visible: root.isStick; text: "Stick click"; color: Theme.dim; size: 14; height: Theme.u(30) }

    ActionRow { label: "Tap"; action: root.button.tap; onPicked: (a) => Deck.setButton(root.bi, "tap", a) }
    ActionRow { label: "Hold"; action: root.button.hold; onPicked: (a) => Deck.setButton(root.bi, "hold", a) }
    ActionRow { label: "Double tap"; action: root.button.double; onPicked: (a) => Deck.setButton(root.bi, "double", a) }
    Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.dim; text: root.button.hold || root.button.double ? "Tap fires on release, because this button also has a hold or double tap." : "Held for as long as you press it." }
}
