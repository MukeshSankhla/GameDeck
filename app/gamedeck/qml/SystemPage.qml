import QtQuick
import QtQuick.Dialogs
import "."
Item {
    id: page
    property int section: 0
    signal quit()
    readonly property var modeOptions: Ui.slotNames.map((n, i) => ({label: n, value: i}))
    function focusFirst() { nav.children[section].forceActiveFocus() }
    function ask(text, label, cb) { confirm.body = text; confirm.action = label; confirm.cb = cb; confirm.show() }
    readonly property var statusText: ({ready: "Connected", searching: "Looking for the controller", missing: "Not found on USB", outdated: "Connected, but the firmware is too old for this app", denied: "Found, but this user may not open it"})

    Column {
        id: nav
        width: Theme.u(190); spacing: Theme.u(4)
        Repeater {
            model: ["Controller", "Emulator", "Auto switch", "Sound and power", "App"]
            Tap {
                required property string modelData
                required property int index
                width: nav.width; height: Theme.u(46)
                onClicked: page.section = index
                Rectangle { anchors.fill: parent; radius: parent.radius; color: page.section === parent.index ? Theme.raised : "transparent" }
                Txt { x: Theme.u(14); height: parent.height; text: parent.modelData; font.weight: Font.Medium; color: page.section === parent.index ? Theme.text : Theme.dim }
            }
        }
    }
    Item {
        id: pane
        anchors.left: nav.right; anchors.leftMargin: Theme.u(36); anchors.right: parent.right; height: parent.height

        Scroll {
            anchors.fill: parent; visible: page.section === 0
            Setting {
                label: page.statusText[Deck.status] || Deck.status
                hint: Deck.firmware ? "Firmware " + Deck.firmware : Deck.status === "denied" ? "Run the installer again, then log out and back in." : ""
                Btn { text: Deck.status === "outdated" ? "Install firmware 6" : "Reinstall firmware"; primary: Deck.status === "outdated"; enabled: Deck.status === "ready" || Deck.status === "outdated"
                    onClicked: page.ask("The controls stop working for about 15 seconds while the firmware is written. Keep the deck powered.", "Write firmware", () => Deck.updateFirmware()) }
            }
            Setting { label: "Stick centres"; hint: Deck.options.stored_centre ? "Saved. Let go of both sticks before saving again." : "Measured at every start. Save them if the sticks drift. Let go of both sticks first."
                Btn { visible: Deck.options.stored_centre; text: "Forget"; onClicked: Deck.calibrate(false) }
                Btn { text: "Save centres"; enabled: Deck.status === "ready"; onClicked: Deck.calibrate(true) } }
            Setting { label: "Sticks swapped"; hint: "Turn this over if the left stick acts as the right one."; Toggle { on: Deck.options.sticks_swapped; onToggled: (v) => Deck.setOption("sticks_swapped", v) } }
            Setting { label: "Stick clicks swapped"; hint: "Turn this over if clicking the left stick acts as clicking the right one."; Toggle { on: Deck.options.clicks_swapped; onToggled: (v) => Deck.setOption("clicks_swapped", v) } }
            Setting { label: "D-pad turned around"; hint: "Turn this over if up acts as down and left acts as right."; Toggle { on: Deck.options.dpad_turned; onToggled: (v) => Deck.setOption("dpad_turned", v) } }
            Setting { label: "Stick directions turned around"; hint: "For a stick that moves the opposite way on both axes."
                Btn { size: 14; text: "Left stick"; primary: Deck.options.left_turned; onClicked: Deck.setOption("left_turned", !Deck.options.left_turned) }
                Btn { size: 14; text: "Right stick"; primary: Deck.options.right_turned; onClicked: Deck.setOption("right_turned", !Deck.options.right_turned) } }
            Setting { label: "Start in"; Seg { value: Deck.options.boot_mode; options: [{label: "Last used", value: 255}].concat(page.modeOptions); onPicked: (v) => Deck.setOption("boot_mode", v) } }
            Setting { label: "Volume double tap visits"; hint: "Double tap a volume key to change mode without this app."
                Repeater { model: Ui.slotNames
                    Btn { required property string modelData; required property int index; size: 14; text: modelData; primary: (Deck.options.cycle_mask >> index) & 1
                        onClicked: { const m = Deck.options.cycle_mask ^ (1 << index); if (m) Deck.setOption("cycle_mask", m) } } } }
            Setting { label: "Blink the board light on mode change"; Toggle { on: Deck.options.led; onToggled: (v) => Deck.setOption("led", v) } }
            Item { width: parent.width; height: Theme.u(68); Slide { y: Theme.u(10); width: parent.width; label: "Button debounce. Raise it if presses register twice."; from: 2; to: 30; value: Deck.options.debounce; suffix: " ms"; onMoved: (v) => Deck.setOption("debounce", v) } }
            Setting { label: "Factory settings"; hint: "Erases all four modes, macros and calibration on the controller."
                Btn { text: "Reset controller"; danger: true; enabled: Deck.status === "ready"; onClicked: page.ask("All four modes, macros and stick calibration on the controller go back to factory settings. Presets saved in the app stay.", "Reset controller", () => Deck.factoryReset()) } }
        }

        Scroll {
            anchors.fill: parent; visible: page.section === 1
            Setting { label: Lib.emulator ? "PCSX2 is installed" : "PCSX2 is not installed"; hint: Lib.emulator || "Downloads the current stable release from the PCSX2 project on GitHub."
                Btn { visible: !Lib.emulator || Lib.installProgress >= 0; primary: true; enabled: Lib.installProgress < 0; text: Lib.installProgress >= 0 ? "Downloading " + Math.round(Lib.installProgress * 100) + " %" : "Install PCSX2"; onClicked: Lib.installEmulator() } }
            Setting { label: Lib.bios.length ? "BIOS found" : "No BIOS yet"; hint: Lib.bios.length ? Lib.bios.join(", ") : "Copy the BIOS dumped from your own PS2 into " + Lib.biosFolder
                Btn { text: "Check again"; onClicked: Lib.refreshEmulator() } }
            Repeater { model: Lib.folders
                Setting { required property string modelData; label: "Game folder"; hint: modelData; Btn { text: "Remove"; onClicked: Lib.removeFolder(parent.parent.modelData) } } }
            Setting { label: "Games"; hint: Lib.busy ? "Scanning" : Lib.games.length + " found"; Btn { text: "Scan again"; enabled: !Lib.busy; onClicked: Lib.rescan() } Btn { text: "Add folder"; onClicked: folder.open() } }
            Setting { label: "Mode while playing"; hint: "Returns to your previous mode when the game closes."; Seg { value: Ui.prefs.ps2_slot; options: page.modeOptions; onPicked: (v) => Ui.setPref("ps2_slot", v) } }
            Setting { label: "PlayStation buttons"; hint: Ui.prefs.ps2_by_position ? "B is Cross, A is Circle, Y is Square, X is Triangle, as placed on a DualShock." : "A is Cross, B is Circle, X is Square, Y is Triangle."
                Seg { value: Ui.prefs.ps2_by_position; options: [{label: "By position", value: true}, {label: "By letter", value: false}]; onPicked: (v) => Ui.setPref("ps2_by_position", v) } }
            Txt { text: "Defaults for every game"; size: 13; color: Theme.dim; height: Theme.u(44) }
            GameSettings { width: parent.width }
        }

        Scroll {
            anchors.fill: parent; visible: page.section === 2
            property int slot: 2
            id: auto
            Setting { label: "Switch mode when a program starts"; hint: "Uses the program's process name, such as steam or farcry5. Your previous mode comes back when it closes." }
            Setting { label: "New rule"
                Field { id: proc; placeholder: "Process name" }
                Seg { value: auto.slot; options: page.modeOptions; onPicked: (v) => auto.slot = v }
                Btn { text: "Add"; enabled: proc.text !== ""; onClicked: { Rules.add(proc.text, auto.slot); proc.text = "" } } }
            Repeater { model: Rules.rules
                Setting { required property var modelData; label: modelData.process; hint: Ui.slotNames[modelData.slot] + (Rules.active === modelData.process ? ", active now" : ""); Btn { text: "Remove"; onClicked: Rules.remove(parent.parent.modelData.process) } } }
            Item { width: 1; height: Theme.u(24) }
            Setting { label: "App tiles on Play"; hint: "Start any program from the Play page in the mode you choose." }
            Setting { label: "New tile"
                Field { id: an; placeholder: "Name"; implicitWidth: Theme.u(130) }
                Field { id: ac; placeholder: "Command"; implicitWidth: Theme.u(180) }
                Seg { value: auto.slot; options: page.modeOptions; onPicked: (v) => auto.slot = v }
                Btn { text: "Add"; onClicked: { Lib.addLauncher(an.text, ac.text, auto.slot); an.text = ac.text = "" } } }
            Repeater { model: Lib.launchers
                Setting { required property var modelData; visible: !modelData.fixed; label: modelData.name; hint: modelData.command; Btn { text: "Remove"; onClicked: Lib.removeLauncher(parent.parent.modelData.name) } } }
        }

        Scroll {
            anchors.fill: parent; visible: page.section === 3; spacing: Theme.u(6)
            Slide { visible: Sys.volume >= 0; width: parent.width; label: "Volume"; to: 150; value: Sys.volume; suffix: " %"; onMoved: (v) => Sys.setVolume(v) }
            Slide { visible: Sys.brightness >= 0; width: parent.width; label: "Brightness"; from: 5; value: Sys.brightness; suffix: " %"; onMoved: (v) => Sys.setBrightness(v) }
            Setting { visible: Sys.powerProfiles.length > 0; label: "Power profile"; Seg { value: Sys.powerProfile; options: Sys.powerProfiles.map(n => ({label: ({"power-saver": "Power saver", balanced: "Balanced", performance: "Performance"})[n] || n, value: n})); onPicked: (v) => Sys.setPowerProfile(v) } }
            Setting { visible: Sys.powerProfiles.indexOf("performance") >= 0; label: "Performance while playing"; hint: "Goes back to your profile when the game closes."; Toggle { on: Ui.prefs.boost; onToggled: (v) => Ui.setPref("boost", v) } }
            Setting { label: "Processor"; hint: Sys.stats.temp ? "Around 95 °C the chip slows itself down." : ""; Txt { text: Sys.stats.cpu + " %" + (Sys.stats.temp ? "   " + Sys.stats.temp + " °C" : "") } }
            Setting { label: "Memory in use"; Txt { text: Sys.stats.ram + " %" } }
            Setting { label: "Free storage"; Txt { text: Sys.stats.disk + " GB" } }
            Setting { label: "Power"
                Btn { text: "Sleep"; onClicked: Sys.power("suspend") }
                Btn { text: "Restart"; onClicked: page.ask("The deck restarts now. Unsaved work in other apps is lost.", "Restart", () => Sys.power("reboot")) }
                Btn { text: "Shut down"; onClicked: page.ask("The deck turns off now. Unsaved work in other apps is lost.", "Shut down", () => Sys.power("poweroff")) } }
        }

        Scroll {
            anchors.fill: parent; visible: page.section === 4
            Setting { label: "Shell colour"; hint: "Match the plastic you printed."
                Repeater { model: Object.keys(Theme.shells)
                    Tap { required property string modelData; width: Theme.u(40); height: width; radius: width / 2; onClicked: Ui.setPref("shell", modelData)
                        Rectangle { anchors.fill: parent; radius: width / 2; color: Theme.shells[parent.modelData]; border.width: Theme.shell === parent.modelData ? Theme.u(3) : 0; border.color: Theme.text } } } }
            Setting { label: "Interface size"; Seg { value: Ui.prefs.scale; options: [{label: "Small", value: 0.88}, {label: "Normal", value: 1}, {label: "Large", value: 1.14}]; onPicked: (v) => Ui.setPref("scale", v) } }
            Setting { label: "Full screen"; Toggle { on: Ui.prefs.fullscreen; onToggled: (v) => Ui.setPref("fullscreen", v) } }
            Setting { label: "Keep running when closed"; hint: "Needed for auto switch. Reopen from the top bar or the app menu."; Toggle { on: Ui.prefs.background; onToggled: (v) => Ui.setPref("background", v) } }
            Setting { label: "Start with the deck"; Toggle { on: Ui.autostart; onToggled: (v) => Ui.setAutostart(v) } }
            Setting { label: "Back up modes, macros and presets"; hint: "Reads and writes gamedeck-profiles.json in your home folder."
                Btn { text: "Export"; onClicked: Ui.exportProfiles() }
                Btn { text: "Import"; onClicked: page.ask("This replaces all four modes, macros and saved presets with the ones in the file.", "Import", () => Ui.importProfiles()) } }
            Setting { label: "Quit GameDeck"; Btn { text: "Quit"; onClicked: page.quit() } }
        }
    }
    FolderDialog { id: folder; onAccepted: Lib.addFolder(selectedFolder.toString()) }
    Sheet {
        id: confirm
        property string body
        property string action
        property var cb
        parent: page.Window.contentItem
        title: action + "?"
        sheetWidth: Theme.u(560)
        sheetHeight: Theme.u(190) + ct.implicitHeight
        Txt { id: ct; width: parent.width; text: confirm.body; wrapMode: Text.Wrap; size: 16; lineHeight: 1.25 }
        Btn { anchors.top: ct.bottom; anchors.topMargin: Theme.u(24); text: confirm.action; primary: true; implicitHeight: Theme.u(50); onClicked: { confirm.hide(); confirm.cb() } }
    }
}
