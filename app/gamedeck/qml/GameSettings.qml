import QtQuick
import "."
// Emulator options. With a path these are overrides, without one the defaults.
Column {
    id: root
    property string path: ""
    property var values: ({})
    readonly property var base: Lib.defaults
    function v(k) { return values[k] !== undefined ? values[k] : base[k] }
    function put(k, x) { Lib.setGameSetting(path, k, x) }
    Setting {
        label: "Speed"; hint: "Fast and Fastest skip PS2 CPU work. Some games stutter or glitch."
        Seg { value: root.v("preset"); options: [{label: "Accurate", value: "accurate"}, {label: "Balanced", value: "balanced"}, {label: "Fast", value: "fast"}, {label: "Fastest", value: "fastest"}]; onPicked: (x) => root.put("preset", x) }
    }
    Setting {
        label: "Resolution"; hint: "1× is the original PS2 resolution and the quickest."
        Seg { value: root.v("scale"); options: [1, 2, 3, 4].map(n => ({label: n + "×", value: n})); onPicked: (x) => root.put("scale", x) }
    }
    Setting {
        label: "Renderer"
        Seg { value: root.v("renderer"); options: [{label: "Auto", value: "auto"}, {label: "Vulkan", value: "vulkan"}, {label: "OpenGL", value: "opengl"}, {label: "Software", value: "software"}]; onPicked: (x) => root.put("renderer", x) }
    }
    Setting {
        label: "Screen shape"
        Seg { value: root.v("aspect"); options: [{label: "4:3", value: "4:3"}, {label: "16:9", value: "16:9"}, {label: "Stretch", value: "stretch"}]; onPicked: (x) => root.put("aspect", x) }
    }
    Setting { label: "Widescreen patches"; hint: "Widens the view in supported games instead of stretching it."; Toggle { on: root.v("widescreen"); onToggled: (x) => root.put("widescreen", x) } }
    Setting { label: "Skip PS2 startup screen"; Toggle { on: root.v("fast_boot"); onToggled: (x) => root.put("fast_boot", x) } }
    Setting { label: "VSync"; hint: "Stops tearing, adds a little delay."; Toggle { on: root.v("vsync"); onToggled: (x) => root.put("vsync", x) } }
    Setting { label: "Show speed in game"; Toggle { on: root.v("show_fps"); onToggled: (x) => root.put("show_fps", x) } }
}
