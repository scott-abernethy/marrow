// Draws docs/themes.png, which shows every built-in theme by name. Run it on a Mac, after a build,
// when a theme is added or changed: `swift tools/themes.swift`
import AppKit

let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().path
let source = try String(contentsOfFile: root + "/app/marrow/themes.blood", encoding: .utf8)
let table = source.components(separatedBy: "const BUILT_IN")[1].components(separatedBy: "\n]")[0]
let names = table.matches(of: #/\("([a-z-]+)", [A-Z_]+\)/#).map { String($0.1) }.filter { $0 != "dark" && $0 != "light" }

let files = FileManager.default
let temp = NSTemporaryDirectory() + "marrow-themes-\(ProcessInfo.processInfo.processIdentifier)"
defer { try? files.removeItem(atPath: temp) }

func write(_ path: String, _ text: String) throws {
    try files.createDirectory(atPath: (path as NSString).deletingLastPathComponent, withIntermediateDirectories: true)
    try text.write(toFile: path, atomically: true, encoding: .utf8)
}

/// Runs the real app in one theme, with no window and a home folder of its own.
func shoot(_ name: String) throws -> NSImage {
    let home = temp + "/" + name
    try write(home + "/.config/marrow/config.toml", "theme = \"\(name)\"\n")
    try write(home + "/colours", """
        for b in 3 9; do for i in 1 2 3 4 5 6; do printf "\\033[${b}${i}mcolour\\033[0m "; done; echo; done
        for i in 1 2 3 4 5 6; do printf "\\033[4${i}m      \\033[0m "; done; echo

        """)
    let lines = ["size 480 300", "idle", "type sh colours", "enter", "idle", "type echo hello; false", "enter", "idle", "wait 100", "shot \(home)/a.png"]
    try write(home + "/script", lines.joined(separator: "\n") + "\n")
    let p = Process()
    p.executableURL = URL(fileURLWithPath: root + "/app/build/marrow")
    p.arguments = ["drive", home + "/script"]
    p.currentDirectoryURL = URL(fileURLWithPath: home)
    p.environment = ["HOME": home, "PATH": "/usr/bin:/bin", "TMPDIR": temp, "MARROW_STORE": home + "/store", "LANG": "en_US.UTF-8", "SHELL": "/bin/zsh"]
    try p.run()
    p.waitUntilExit()
    guard p.terminationStatus == 0, let image = NSImage(contentsOfFile: home + "/a.png") else { fatalError("no picture of \(name)") }
    return image
}

let (across, w, h, gap) = (4, 480, 300, 12)
let down = (names.count + across - 1) / across
let sheet = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: across * (w + gap) - gap, pixelsHigh: down * (h + gap) - gap, bitsPerSample: 8,
    samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: sheet)
NSGraphicsContext.current!.imageInterpolation = .high
for (i, name) in names.enumerated() {
    let image = try shoot(name)
    let box = NSRect(x: i % across * (w + gap), y: (down - 1 - i / across) * (h + gap), width: w, height: h)
    NSGraphicsContext.saveGraphicsState()
    NSBezierPath(roundedRect: box, xRadius: 10, yRadius: 10).addClip()
    image.draw(in: box)
    NSGraphicsContext.restoreGraphicsState()
    let ground = NSBitmapImageRep(data: image.tiffRepresentation!)!.colorAt(x: 4, y: 4)!.usingColorSpace(.deviceRGB)!
    let dark = ground.redComponent + ground.greenComponent + ground.blueComponent < 1.5
    let text = NSAttributedString(string: name, attributes: [.font: NSFont.systemFont(ofSize: 34, weight: .bold), .foregroundColor: dark ? NSColor.white : NSColor.black])
    text.draw(at: NSPoint(x: box.midX - text.size().width / 2, y: box.minY + 82))
}
try sheet.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: root + "/docs/themes.png"))
print("Drew \(names.count) themes in docs/themes.png")
