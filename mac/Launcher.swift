import Cocoa
import CoreImage

if CommandLine.arguments.contains("--qr") {
    let code = CIFilter(name: "CIQRCodeGenerator")!
    code.setValue(FileHandle.standardInput.readDataToEndOfFile(), forKey: "inputMessage")
    let image = code.outputImage!.transformed(by: CGAffineTransform(scaleX: 8, y: 8))
    let cg = CIContext().createCGImage(image, from: image.extent)!
    let png = NSBitmapImageRep(cgImage: cg).representation(using: .png, properties: [:])!
    FileHandle.standardOutput.write(png)
    exit(0)
}

final class Launcher: NSObject, NSApplicationDelegate {
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    var worker: Process?
    var link: URL?
    var menu = NSMenu()
    func applicationDidFinishLaunching(_ notification: Notification) {
        item.button?.title = "Network Demon"
        for (label,handler) in [("Open Network Demon",#selector(show)),("Live contacts",#selector(live)),
                                ("Saved review",#selector(review)),("Quit Network Demon",#selector(quit))] {
            let entry = NSMenuItem(title:label,action:handler,keyEquivalent:"")
            entry.target = self
            menu.addItem(entry)
        }
        item.menu = menu
        start(UserDefaults.standard.string(forKey:"ledger") ?? "auto")
    }
    @objc func show() {
        if let url = link { NSWorkspace.shared.open(url) }
    }
    @objc func live(){ start("live") }
    @objc func review(){ start("review") }
    @objc func quit(){ NSApp.terminate(nil) }
    func stop() {
        link = nil
        if let p = worker, p.isRunning {
            p.terminationHandler = nil
            p.terminate()
            p.waitUntilExit()
        }
        worker = nil
    }
    func applicationWillTerminate(_ notification: Notification){ stop() }
    func fail(_ message: String) {
        let alert=NSAlert()
        alert.messageText="Network Demon could not start"
        alert.informativeText=message
        alert.runModal()
        NSApp.terminate(nil)
    }
    func start(_ mode: String) {
        stop()
        let p = Process()
        let resources=Bundle.main.resourceURL!
        let settings=NSDictionary(contentsOf:resources.appendingPathComponent("Runtime.plist"))!
        let out=Pipe()
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = settings["path"] as? String
        env["ND_SERVER"] = settings["server"] as? String
        env["ND_RULES"] = settings["rules"] as? String
        env["ND_QR"] = Bundle.main.executableURL!.path
        env.removeValue(forKey:"ND_TELEGRAM_TOKEN")
        p.executableURL = URL(fileURLWithPath:settings["python"] as! String)
        p.currentDirectoryURL=resources
        p.arguments=["-B","-E","-s","-m","network_demon.workspace","--ledger",mode]
        p.environment=env
        p.standardOutput=out
        p.standardError=FileHandle.nullDevice
        p.standardInput=FileHandle.nullDevice
        do { try p.run() } catch { fail(error.localizedDescription);return }
        worker=p
        let line=String(decoding:out.fileHandleForReading.availableData,as:UTF8.self).trimmingCharacters(in:.whitespacesAndNewlines)
        guard line.hasPrefix("http://127.0.0.1:18765/nd-"), let url=URL(string:line) else {
            fail("Check that port 18765 is free and the local Python environment is available.")
            return
        }
        link=url
        UserDefaults.standard.set(mode,forKey:"ledger")
        p.terminationHandler={ [weak self] process in
            DispatchQueue.main.async {
                if self?.worker === process { self?.fail("The local service stopped. Reopen the app.") }
            }
        }
        show()
    }
}
let app=NSApplication.shared
let delegate=Launcher()
app.delegate=delegate
app.run()
