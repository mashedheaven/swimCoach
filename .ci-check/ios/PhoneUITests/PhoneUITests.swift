import XCTest

/// Drives the real iPhone app against recorded server responses. Every check is written to results.txt as PASS or
/// FAIL and the run carries on, so one failure doesn't hide the rest. Test use only.
final class PhoneUITests: XCTestCase {
    private let app = XCUIApplication()
    private let out = URL(fileURLWithPath: (ProcessInfo.processInfo.environment["SIMULATOR_HOST_HOME"] ?? NSTemporaryDirectory()) + "/ui-out")
    private var mode = "light", n = 0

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
    private func any(_ part: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", part)).firstMatch
    }
    /// A tab in the floating bar: a narrow button near the bottom.
    private func tab(_ name: String) -> XCUIElement {
        let s = app.frame
        let all = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", name)).allElementsBoundByIndex
        return all.filter { $0.frame.width < s.width / 3 && $0.frame.minY > s.height * 0.6 }.max { $0.frame.minY < $1.frame.minY } ?? app.buttons[name].firstMatch
    }
    private func open(_ name: String) { tab(name).tap(); sleep(2) }
    private var barTop: CGFloat { tab("Settings").frame.minY - 6 }
    private func lowestButton(_ name: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label == %@", name)).allElementsBoundByIndex.max { $0.frame.minY < $1.frame.minY } ?? app.buttons[name].firstMatch
    }
    /// Scrolls to the end and checks that the last text isn't hidden behind the bar.
    private func checkEndClearsBar(_ page: String) {
        for _ in 0..<9 { app.swipeUp(velocity: .fast) }
        sleep(1); shot("\(page)-end")
        let bar = barTop, tabs = ["Home", "Analyze", "Watch", "Settings"]
        let texts = app.staticTexts.allElementsBoundByIndex.filter { !$0.frame.isEmpty && !(tabs.contains($0.label) && $0.frame.minY >= bar) }
        guard let last = texts.max(by: { $0.frame.maxY < $1.frame.maxY }) else { return check(false, "\(page): no text found at the end") }
        check(last.frame.maxY <= bar, "\(page): its end scrolls clear of the tab bar (text ends at \(Int(last.frame.maxY)), bar starts at \(Int(bar)): \"\(last.label.prefix(50))\")")
    }
    /// The number under a stat tile's title.
    private func tile(_ title: String) -> String {
        let f = app.staticTexts[title].firstMatch.frame
        return app.staticTexts.allElementsBoundByIndex.filter { abs($0.frame.minX - f.minX) < 4 && $0.frame.minY > f.minY && $0.frame.minY < f.maxY + 20 }
            .min { $0.frame.minY < $1.frame.minY }?.label ?? "?"
    }
    private func dismissPasswordPrompt() {
        for owner in [app, XCUIApplication(bundleIdentifier: "com.apple.springboard")] {
            let b = owner.buttons["Not Now"]; if b.waitForExistence(timeout: 3) { b.tap(); sleep(1) }
        }
    }
    private func start(_ m: String) {
        mode = m; XCUIDevice.shared.orientation = .portrait
        XCUIDevice.shared.appearance = m == "dark" ? .dark : .light
        app.launch()
        if any("Your AI swim coach").waitForExistence(timeout: 20) == false, tab("Settings").exists {   // still signed in
            open("Settings"); app.buttons["Log out"].firstMatch.tap(); sleep(2)
        }
    }
    private func signIn(photos: Bool) {
        check(any("Your AI swim coach").waitForExistence(timeout: 20), "the login screen appears")
        if photos { shot("login") }
        let email = app.textFields.element(boundBy: 0), pw = app.secureTextFields.firstMatch
        email.tap(); email.typeText("test@example.com")
        if photos { shot("login-keyboard") }
        pw.tap(); pw.typeText("Test1234\n"); sleep(1)
        lowestButton("Log in").tap(); dismissPasswordPrompt()
        check(any("Hi Alex").waitForExistence(timeout: 20), "logging in opens Home"); sleep(2)
    }

    // MARK: tests

    private func walkthrough(_ m: String) {
        start(m); signIn(photos: true); shot("home")
        log("info  bar buttons read as: " + ["Home", "Analyze", "Watch", "Settings"].map { "\"\(tab($0).label)\"" }.joined(separator: " "))
        checkEndClearsBar("home")
        for _ in 0..<4 { app.swipeDown(velocity: .fast) }

        // An analysis, opened from the list (a pushed page).
        any("freestyle_with_watch").tap()
        check(any("Normal postures").waitForExistence(timeout: 15), "an analysis opens"); sleep(3); shot("analysis")
        app.swipeUp(); sleep(1); shot("analysis-2"); app.swipeUp(); sleep(1); shot("analysis-3")
        checkEndClearsBar("analysis")
        app.navigationBars.buttons.element(boundBy: 0).tap(); sleep(3)

        // Coming back to a tab reloads it. The stand-in server counts loads in the "Watch swims" number.
        let before = tile("Watch swims"); open("Watch"); shot("watch")
        check(any("Linked devices").exists || any("LINKED DEVICES").exists, "the Watch tab lists linked watches")
        checkEndClearsBar("watch")
        open("Home"); sleep(2); let after = tile("Watch swims")
        check(before != after && after != "?", "Home reloads when you come back to it (\(before) → \(after))"); shot("home-again")

        open("Analyze"); shot("analyze"); checkEndClearsBar("analyze")
        open("Settings"); shot("settings")
        app.buttons["Log out"].firstMatch.tap()
        check(any("Your AI swim coach").waitForExistence(timeout: 10), "logging out returns to login")
    }

    func testDark() { walkthrough("dark") }
    func testLight() { walkthrough("light") }

    /// Typing in the lowest field, on its side, where the keyboard takes most of the screen.
    func testKeyboard() {
        start("light"); mode = "keyboard"; signIn(photos: false)
        open("Settings"); XCUIDevice.shared.orientation = .landscapeLeft; sleep(2)
        let field = app.textFields.firstMatch
        for _ in 0..<4 where !field.isHittable { app.swipeUp() }
        shot("before"); field.tap(); sleep(2); shot("typing")
        let kb = app.keyboards.firstMatch
        if kb.exists {
            check(field.frame.maxY <= kb.frame.minY, "the server field stays above the keyboard (field ends at \(Int(field.frame.maxY)), keyboard starts at \(Int(kb.frame.minY)))")
            check(tab("Settings").frame.minY >= kb.frame.minY, "the tab bar stays behind the keyboard")
        } else { log("info  no on-screen keyboard here") }
        XCUIDevice.shared.orientation = .portrait
    }

    /// Correcting, confirming, enlarging a frame, linking a watch, and analysing a clip from Photos.
    func testActions() {
        start("light"); mode = "actions"; signIn(photos: false)
        any("freestyle_with_watch").tap(); _ = any("Normal postures").waitForExistence(timeout: 15)
        any("Wrong stroke?").tap(); sleep(1); shot("which-stroke")
        check(app.buttons["Butterfly"].firstMatch.exists, "\"Wrong stroke?\" offers the other strokes")
        if app.buttons["Cancel"].firstMatch.exists { app.buttons["Cancel"].firstMatch.tap() } else { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.08)).tap() }
        sleep(1); any("Yes, correct").tap()
        check(any("You confirmed Freestyle").waitForExistence(timeout: 10), "confirming the stroke shows it as confirmed")

        open("Watch")
        let code = app.textFields.firstMatch; code.tap(); code.typeText("ZZZZZZ"); app.buttons["Link"].firstMatch.tap()
        check(any("wrong or has expired").waitForExistence(timeout: 8), "a wrong watch code is explained"); shot("wrong-code")
        code.tap(); code.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 8) + "ABCDEF"); app.buttons["Link"].firstMatch.tap()
        check(any("Watch linked").waitForExistence(timeout: 8), "the right code links the watch"); shot("linked")

        open("Analyze")
        any("Choose a video").tap(); sleep(5); shot("picker")
        let clip = app.images.matching(NSPredicate(format: "label CONTAINS 'ideo'")).firstMatch
        if clip.exists { clip.tap() } else { app.coordinate(withNormalizedOffset: CGVector(dx: 0.17, dy: 0.42)).tap() }
        sleep(4); shot("picked")
        app.switches.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.93, dy: 0.5)).tap(); sleep(1)
        let go = lowestButton("Analyse"); check(go.isEnabled, "\"Analyse\" is enabled with a video and consent"); go.tap(); sleep(3); shot("analysing")
        check(any("Normal postures").waitForExistence(timeout: 40), "the finished analysis opens by itself"); sleep(1); shot("analysed")
        check(app.navigationBars.buttons.element(boundBy: 0).exists, "with a way back")
    }
}
