// Synthetic card and dark chat screenshot, with no external assets.
import AppKit

for dark in [false, true] {
    let image = NSImage(size: NSSize(width: 920, height: 460))
    image.lockFocus()
    (dark ? NSColor.black : NSColor.white).setFill()
    NSRect(x: 0, y: 0, width: 920, height: 460).fill()
    let lines = dark
        ? ["Messages", "Helen Moss", "helen@example.org", "Draft a reply about lunch."]
        : ["Helen Moss", "Engineering Director", "helen@example.org", "+44 7700 900123"]
    for (i, line) in lines.enumerated() {
        (line as NSString).draw(at: NSPoint(x: 60, y: 340 - i * 85), withAttributes: [
            .font: NSFont.systemFont(ofSize: i == 0 ? 48 : 36),
            .foregroundColor: dark ? NSColor.white : NSColor.black])
    }
    image.unlockFocus()
    try image.tiffRepresentation!.write(to: URL(fileURLWithPath:
        dark ? "runs/batch4/chat.tiff" : "runs/batch4/card.tiff"))
}
