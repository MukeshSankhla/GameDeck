pragma Singleton
import QtQuick

// Colours follow the printed shell: warm black plastic plus one shell colour.
QtObject {
    property real unit: 1
    property string shell: "orange"
    readonly property var shells: ({
        orange: "#E8742C", grey: "#9AA0A6", blue: "#4F8FD0", green: "#6FA35B", red: "#D2564A"
    })
    readonly property color accent: shells[shell] || shells.orange
    readonly property color ink: "#15110E"
    readonly property color bg: "#141211"
    readonly property color panel: "#1D1A18"
    readonly property color raised: "#292522"
    readonly property color line: "#36312D"
    readonly property color text: "#F1ECE6"
    readonly property color dim: "#A39A91"
    readonly property color danger: "#E06C5C"
    function u(n) { return Math.round(n * unit) }
}
