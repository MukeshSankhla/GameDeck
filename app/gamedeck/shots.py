"""Developer aid: `gamedeck --demo --windowed --shots DIR` saves one image per screen."""
from PySide6.QtCore import QMetaObject, QObject, QTimer


def capture(window, folder, app):
    folder.mkdir(parents=True, exist_ok=True)
    sheets = [c for c in window.findChildren(QObject) if c.property("sheetWidth") is not None]

    def page(i):
        QMetaObject.invokeMethod(window, "close") if i is None else window.setProperty("page", i)

    def section(i):
        window.setProperty("page", 2)
        next(c for c in window.findChildren(QObject) if c.metaObject().indexOfProperty("section") >= 0).setProperty("section", i)

    def controls(target):
        window.setProperty("page", 1)
        next(c for c in window.findChildren(QObject) if c.metaObject().indexOfProperty("target") >= 0
             and c.metaObject().className().startswith("ControlsPage")).setProperty("target", target)

    def sheet(i, on):
        QMetaObject.invokeMethod(sheets[i], "show" if on else "hide")
    steps = [("play", lambda: page(0)), ("controls-button", lambda: controls("A")),
             ("controls-stick", lambda: controls("stick0"))]
    steps += [(f"system-{i}", lambda i=i: section(i)) for i in range(5)]
    for i in range(len(sheets)):
        steps += [(f"sheet-{i}", lambda i=i: sheet(i, True)), (None, lambda i=i: sheet(i, False))]

    def run(k=0):
        if k == len(steps):
            app.quit()
            return
        name, fn = steps[k]
        fn()

        def snap():
            if name:
                window.grabWindow().save(str(folder / f"{name}.png"))
            run(k + 1)
        QTimer.singleShot(350, snap)
    run()
