import XCTest

/// Drives the real iPhone app against recorded server responses. Every check is written to results.txt as PASS or
/// FAIL and the run carries on, so one failure doesn't hide the rest. Test use only.
final class PhoneUITests: XCTestCase {
    private typealias Snap = XCUIElementSnapshot
    private let app = XCUIApplication()
    private let out = URL(fileURLWithPath: (ProcessInfo.processInfo.environment["SIMULATOR_HOST_HOME"] ?? NSTemporaryDirectory()) + "/ui-out")
    private var mode = "light", n = 0
    private let tabs = ["Home", "Analyze", "Watch", "Settings"]

    override func setUp() {
        continueAfterFailure = true
        try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
    }

    // MARK: helpers

    private func log(_ s: String) {
        let url = out.appendingPathComponent("results.txt"), line = Data("[\(mode)] \(s)\n".utf8)
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func check(_ ok: Bool, _ what: String) { log((ok ? "PASS  " : "FAIL  ") + what); if !ok { shot("FAIL") } }
    private func shot(_ name: String) {
        n += 1
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: out.appendingPathComponent(String(format: "%@-%02d-%@.png", mode, n, name)))
    }
    /// How often the app has asked the stand-in server for something.
    private func hits(_ path: String) -> Int {
        ((try? String(contentsOf: out.appendingPathComponent("requests.log"), encoding: .utf8)) ?? "").components(separatedBy: " \(path) ").count - 1
    }

    // One snapshot of the whole screen at a time: nothing can move between finding a thing and reading it.
    private func flat(_ s: Snap) -> [Snap] { [s] + s.children.flatMap(flat) }
    private func nodes() -> [Snap] { (try? app.snapshot()).map(flat) ?? [] }
    private func tap(_ f: CGRect) { app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: f.midX, dy: f.midY)).tap() }
    private func any(_ part: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", part)).firstMatch
    }
    private func tabFrame(_ name: String) -> CGRect? {
        let w = app.frame.width
        return nodes().filter { $0.elementType == .button && $0.label == name && $0.frame.width < w / 3 }.map(\.frame).max { $0.minY < $1.minY }
    }
    /// Scrolls a list row clear of the floating bar before tapping it, as a person would.
    private func openRow(_ part: String) {
        for _ in 0..<8 {
            guard let row = nodes().filter({ $0.label.contains(part) && !$0.frame.isEmpty }).map(\.frame).max(by: { $0.width < $1.width }) else { app.swipeUp(velocity: .slow); sleep(1); continue }
            if row.midY < (tabFrame("Settings")?.minY ?? app.frame.height) - 30 { tap(row); return }
            let c = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.7))
            c.press(forDuration: 0.05, thenDragTo: c.withOffset(CGVector(dx: 0, dy: -160)), withVelocity: .slow, thenHoldForDuration: 0.2); sleep(1)
        }
        log("info  no row with \(part) found")
    }
    private func open(_ name: String) { if let f = tabFrame(name) { tap(f) } else { log("info  no \(name) tab found") }; sleep(3) }

    /// Everything in the page with this title.
    private func page(_ title: String) -> [Snap] {
        guard let root = try? app.snapshot() else { return [] }
        var found: [Snap] = []
        func walk(_ s: Snap) {
            let bars = flat(s).filter { $0.elementType == .navigationBar }
            if bars.count == 1, bars[0].identifier == title || flat(bars[0]).contains(where: { $0.label == title }) { found = flat(s); return }
            if !bars.isEmpty { s.children.forEach(walk) }
        }
        walk(root); return found
    }
    /// Scrolls to the end and checks that the last text isn't hidden behind the bar.
    private func checkEndClearsBar(_ title: String, _ name: String) {
        for _ in 0..<7 { app.swipeUp(velocity: .fast) }
        sleep(1); shot("\(name)-end")
        guard let bar = tabFrame("Settings").map({ $0.minY - 6 }) else { return check(false, "\(name): the tab bar is on screen") }
        let all = page(title).filter { [.staticText, .button].contains($0.elementType) && !$0.label.isEmpty && !$0.frame.isEmpty }
        guard let last = all.filter({ !(tabs.contains($0.label) && $0.frame.minY >= bar - 2) }).max(by: { $0.frame.maxY < $1.frame.maxY })
        else { return check(false, "\(name): no text found at the end") }
        check(last.frame.maxY <= bar + 1, "\(name): its end scrolls clear of the tab bar (text ends at \(Int(last.frame.maxY)), bar starts at \(Int(bar)): \"\(last.label.prefix(50))\")")
    }
    private func start(_ m: String, signedIn: Bool) {
        mode = m; XCUIDevice.shared.orientation = .portrait
        app.launchArguments = signedIn ? ["-token.unsignedBuildFallback", "phone-token"] : []
        app.launch()
        if signedIn { check(any("Hi Alex").waitForExistence(timeout: 25), "it opens signed in"); sleep(2) }
        else if any("Hi Alex").waitForExistence(timeout: 5) { open("Settings"); app.buttons["Log out"].firstMatch.tap(); sleep(2) }
    }

    // MARK: tests

    private func checkOneTabBar(_ where_: String) {
        let bar = app.tabBars.firstMatch
        check(!(bar.exists && bar.isHittable), "only the app's own tab bar shows \(where_)")
    }
    /// Last, because iOS then offers to save the password in a sheet over the app.
    private func logIn() {
        check(any("Your AI swim coach").waitForExistence(timeout: 20), "logging out returns to login"); shot("login")
        let email = app.textFields.element(boundBy: 0), pw = app.secureTextFields.firstMatch
        email.tap(); email.typeText("test@example.com"); pw.tap(); pw.typeText("Test1234\n"); sleep(1)
        if let b = nodes().filter({ $0.elementType == .button && $0.label == "Log in" }).map(\.frame).max(by: { $0.minY < $1.minY }) { tap(b) }
        check(any("Hi Alex").waitForExistence(timeout: 20), "logging in opens Home"); sleep(2); shot("logged-in")
    }

    private func walkthrough(_ m: String) {
        start(m, signedIn: true)
        sleep(1); shot("home"); checkOneTabBar("on Home")
        let behind = nodes().filter { ["Choose a video", "Link a watch", "Save and test"].contains($0.label) }.map(\.label)
        check(behind.isEmpty, "VoiceOver on Home doesn't reach the other tabs (found: \(behind.isEmpty ? "nothing" : behind.joined(separator: ", ")))")
        checkEndClearsBar("SwimSensei", "home")
        for _ in 0..<5 { app.swipeDown(velocity: .fast) }

        // An analysis, opened from the list (a pushed page).
        openRow("freestyle_with_watch")
        check(any("Normal postures").waitForExistence(timeout: 15), "an analysis opens"); sleep(4); shot("analysis")
        for i in 2...4 { app.swipeUp(); sleep(1); shot("analysis-\(i)") }
        let title = nodes().first { $0.elementType == .navigationBar && $0.identifier.contains("freestyle") }?.identifier ?? "?"
        checkEndClearsBar(title, "analysis"); checkOneTabBar("on an analysis")
        open("Settings"); open("Home")
        check(nodes().contains { $0.elementType == .navigationBar && $0.identifier == title }, "Home still shows the open analysis after a look at another tab"); shot("analysis-kept")
        app.navigationBars.buttons.element(boundBy: 0).tap(); sleep(3)

        // Coming back to a tab reloads it, as the system tab bar did.
        open("Watch"); shot("watch")
        check(nodes().contains { $0.label == "Linked devices" || $0.label == "LINKED DEVICES" }, "the Watch tab lists linked watches")
        checkEndClearsBar("Watch", "watch")
        let home = hits("/api/watch/summary"), swims = hits("/api/swim_sessions")
        open("Home"); sleep(1); check(hits("/api/watch/summary") > home, "Home reloads when you come back to it"); shot("home-again")
        open("Watch"); sleep(1); check(hits("/api/swim_sessions") > swims, "Watch reloads when you come back to it")

        open("Analyze"); shot("analyze"); checkEndClearsBar("Analyse a swim", "analyze")
        open("Settings"); shot("settings"); checkEndClearsBar("Settings", "settings")
        for _ in 0..<3 { app.swipeDown(velocity: .fast) }
        app.buttons["Log out"].firstMatch.tap(); logIn()
    }

    func testDark() { walkthrough("dark") }
    func testLight() { walkthrough("light") }

    /// Typing in the lowest field, on its side, where the keyboard takes most of the screen.
    func testKeyboard() {
        start("keyboard", signedIn: true)
        open("Settings"); XCUIDevice.shared.orientation = .landscapeLeft; sleep(3)
        let field = app.textFields.firstMatch
        func clear() -> Bool { field.exists && field.frame.minY > 30 && field.frame.maxY < (tabFrame("Settings")?.minY ?? 0) - 6 }
        for _ in 0..<8 where !clear() {
            let c = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.65))
            c.press(forDuration: 0.05, thenDragTo: c.withOffset(CGVector(dx: 0, dy: -110)), withVelocity: .slow, thenHoldForDuration: 0.2); sleep(1)
        }
        shot("before"); check(clear(), "on its side, the server field can be scrolled clear of the bar"); tap(field.frame); sleep(3); shot("typing")
        let kb = app.keyboards.firstMatch
        if kb.exists {
            let f = field.frame, k = kb.frame
            check(f.maxY <= k.minY && f.minY >= 0, "the server field stays above the keyboard (field \(Int(f.minY))–\(Int(f.maxY)), keyboard starts at \(Int(k.minY)))")
            if let t = tabFrame("Settings") { check(t.minY >= k.minY, "the tab bar stays behind the keyboard") }
        } else { log("info  no on-screen keyboard here") }
        XCUIDevice.shared.orientation = .portrait; sleep(1)
    }

    /// Correcting, confirming, linking a watch, and analysing a clip from Photos.
    func testActions() {
        start("actions", signedIn: true)
        openRow("freestyle_with_watch"); _ = any("Normal postures").waitForExistence(timeout: 15); sleep(2)
        any("Wrong stroke?").tap(); sleep(2); shot("which-stroke")
        check(app.buttons["Butterfly"].firstMatch.exists, "\"Wrong stroke?\" offers the other strokes")
        app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.13)).tap(); sleep(2)
        any("Yes, correct").tap()
        check(any("You confirmed Freestyle").waitForExistence(timeout: 10), "confirming the stroke shows it as confirmed"); shot("confirmed")

        open("Watch")
        let code = app.textFields.firstMatch; code.tap(); code.typeText("ZZZZZZ"); app.buttons["Link"].firstMatch.tap()
        check(any("wrong or has expired").waitForExistence(timeout: 8), "a wrong watch code is explained"); shot("wrong-code")
        code.tap(); code.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 8) + "ABCDEF"); app.buttons["Link"].firstMatch.tap()
        check(any("Watch linked").waitForExistence(timeout: 8), "the right code links the watch"); shot("linked")
        code.typeText("\n"); sleep(2)      // puts the keyboard away

        // The system's picker belongs to another process: tap where the only clip is drawn, until the picker closes.
        open("Analyze"); any("Choose a video").tap()
        func listed() -> Bool { nodes().contains { $0.label.lowercased().contains(".mp4") || $0.label.lowercased().contains(".mov") } }
        for i in 0..<6 where !listed() {
            sleep(6); shot("picker-\(i)")
            if !any("Choose a video").isHittable { app.coordinate(withNormalizedOffset: CGVector(dx: 0.16, dy: 0.43)).tap(); sleep(3) }
        }
        shot("picked"); check(listed(), "the picked video is listed")
        let s = app.switches.firstMatch.frame; tap(CGRect(x: s.maxX - 40, y: s.minY, width: 24, height: s.height)); sleep(1); shot("consent")
        for _ in 0..<2 { app.swipeUp() }
        let go = app.buttons["Analyse"].firstMatch; check(go.exists && go.isEnabled, "\"Analyse\" is enabled with a video and consent"); shot("ready"); go.tap(); sleep(3); shot("analysing")
        check(any("Normal postures").waitForExistence(timeout: 40), "the finished analysis opens by itself"); sleep(2); shot("analysed")
        check(app.navigationBars.buttons.element(boundBy: 0).exists, "with a way back")
    }
}
