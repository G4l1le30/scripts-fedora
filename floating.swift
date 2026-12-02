import Cocoa

class FloatingWindow: NSWindow {

    var originalSize: NSSize = .zero

    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { true }

    override func keyDown(with event: NSEvent) {

        var frame = self.frame

        switch event.charactersIgnoringModifiers {

        case "=":
            frame.size.width *= 1.1
            frame.size.height *= 1.1

        case "-":
            frame.size.width *= 0.9
            frame.size.height *= 0.9

        case "0":
            frame.size = originalSize

        case "\u{1b}":
            NSApp.terminate(nil)

        default:
            super.keyDown(with: event)
            return
        }

        setFrame(frame, display: true)
    }
}

class DraggableImageView: NSImageView {

    private var dragOffset: NSPoint = .zero

    override func mouseDown(with event: NSEvent) {
        guard let window = self.window else { return }

        let mouse = NSEvent.mouseLocation

        dragOffset = NSPoint(
            x: mouse.x - window.frame.origin.x,
            y: mouse.y - window.frame.origin.y
        )
    }

    override func mouseDragged(with event: NSEvent) {
        guard let window = self.window else { return }

        let mouse = NSEvent.mouseLocation

        window.setFrameOrigin(
            NSPoint(
                x: mouse.x - dragOffset.x,
                y: mouse.y - dragOffset.y
            )
        )
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)

guard CommandLine.arguments.count > 1 else {
    fatalError("Usage: swift floating.swift image.png")
}

let image = NSImage(contentsOfFile: CommandLine.arguments[1])!

let imageView = DraggableImageView()
imageView.image = image
imageView.imageScaling = .scaleProportionallyUpOrDown

let window = FloatingWindow(
    contentRect: NSRect(
        x: 100,
        y: 100,
        width: image.size.width,
        height: image.size.height
    ),
    styleMask: [.borderless],
    backing: .buffered,
    defer: false
)

window.originalSize = image.size

window.contentView = imageView
window.backgroundColor = .clear
window.isOpaque = false
window.hasShadow = false
window.level = .floating

window.makeKeyAndOrderFront(nil)

app.activate(ignoringOtherApps: true)

app.run()
