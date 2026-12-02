import Cocoa

class ClockView: NSView {

    let label = NSTextField(labelWithString: "")
    var fontSize: CGFloat = 32

    override init(frame frameRect: NSRect) {
        super.init(frame: frameRect)

        wantsLayer = true
        layer?.backgroundColor = NSColor(
            red: 0xF4/255.0,
            green: 0xF5/255.0,
            blue: 0xF4/255.0,
            alpha: 1.0
        ).cgColor

        label.alignment = .center
        label.isBordered = false
        label.drawsBackground = false
        label.font = .systemFont(ofSize: fontSize, weight: .regular)

        addSubview(label)

        updateTime()

        Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in
            self.updateTime()
        }
    }

    required init?(coder: NSCoder) {
        fatalError()
    }

    override func layout() {
        super.layout()
        label.frame = bounds
    }

    func updateTime() {
        let formatter = DateFormatter()
        formatter.dateFormat = "HH:mm"
        label.stringValue = formatter.string(from: Date())
    }

    func increaseSize() {
        fontSize += 2
        label.font = .systemFont(ofSize: fontSize)
    }

    func decreaseSize() {
        fontSize = max(10, fontSize - 2)
        label.font = .systemFont(ofSize: fontSize)
    }
}
class ClockWindow: NSWindow {

    let clockView: ClockView
    private var dragStartLocation: NSPoint?

    init() {
        clockView = ClockView(frame: NSRect(x: 0, y: 0, width: 180, height: 60))

        super.init(
            contentRect: NSRect(x: 500, y: 500, width: 180, height: 60),
            styleMask: [.borderless],
            backing: .buffered,
            defer: false
        )

        contentView = clockView

        backgroundColor = NSColor(
            red: 0xF4/255.0,
            green: 0xF5/255.0,
            blue: 0xF4/255.0,
            alpha: 1.0
        )

        isOpaque = true
        hasShadow = false

        level = .floating

        isMovableByWindowBackground = true

        makeKeyAndOrderFront(nil)
    }

    override var canBecomeKey: Bool { true }

    override func mouseDown(with event: NSEvent) {
        dragStartLocation = event.locationInWindow
    }

    override func mouseDragged(with event: NSEvent) {

        guard let start = dragStartLocation else { return }

        let currentLocation = event.locationInWindow

        let dx = currentLocation.x - start.x
        let dy = currentLocation.y - start.y

        var frame = self.frame
        frame.origin.x += dx
        frame.origin.y += dy

        setFrame(frame, display: true)
    }

    override func keyDown(with event: NSEvent) {

        switch event.charactersIgnoringModifiers {

        case "+":
            clockView.increaseSize()

        case "-":
            clockView.decreaseSize()

        case "q":
            NSApplication.shared.terminate(nil)

        default:
            break
        }
    }
}
class AppDelegate: NSObject, NSApplicationDelegate {

    var window: ClockWindow!

    func applicationDidFinishLaunching(_ notification: Notification) {
        window = ClockWindow()
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()

app.delegate = delegate
app.setActivationPolicy(.regular)
app.activate(ignoringOtherApps: true)
app.run()
