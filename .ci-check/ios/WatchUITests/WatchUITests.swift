import XCTest

/// Drives the real Apple Watch app against recorded server responses. Test use only.
final class WatchUITests: XCTestCase {
    private let app = XCUIApplication()
    private let out = URL(fileURLWithPath: (ProcessInfo.processInfo.environment["SIMULATOR_HOST_HOME"] ?? NSTemporaryDirectory()) + "/ui-out")
    private var n = 0, part = "a"

    override func setUp() {
        continueAfterFailure = true
        try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
    }
    private func log(_ s: String) {
        let url = out.appendingPathComponent("results.txt"), line = Data("[watch] \(s)\n".utf8)
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func check(_ ok: Bool, _ what: String) { log((ok ? "PASS  " : "FAIL  ") + what); if !ok { shot("FAIL") } }
    private func shot(_ name: String) {
        n += 1
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: out.appendingPathComponent(String(format: "watch-%@%02d-%@.png", part, n, name)))
    }
    private func any(_ part: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", part)).firstMatch
    }

    func testA_PairLookUnlink() {
        app.launch()
        check(any("Enter this code").waitForExistence(timeout: 60), "an unlinked watch shows a pairing code"); shot("pairing")
        check(any("Pool swim").waitForExistence(timeout: 60), "it opens Home once the code is linked"); sleep(3); shot("home")
        for i in 2...3 { app.swipeUp(); sleep(1); shot("home-\(i)") }
        let week = app.buttons.matching(NSPredicate(format: "label CONTAINS 'This week'")).firstMatch
        check(week.exists, "Home links to this week's totals")
        log("info  the row reads \"\(week.label)\"")
        check(week.label.contains("1 swim") && !week.label.contains("1 swims"), "one swim reads \"1 swim\"")
        week.tap(); sleep(2); shot("week")
        let unlink = any("Unlink this watch")
        for _ in 0..<4 where !unlink.isHittable { app.swipeUp() }
        unlink.tap(); sleep(5); shot("after-unlinking")
        check(any("Enter this code").exists || any("Getting a code").exists, "unlinking goes back to the pairing code")
    }

    /// Health asks on the first swim: an intro with "Review", then switches for writing ("Next") and for reading ("Done").
    /// Those pages belong to another process and aren't typed as buttons, so look for their text, in the app and in the system.
    private let system = XCUIApplication(bundleIdentifier: "com.apple.Carousel")
    private func find(_ label: String, exact: Bool = false) -> XCUIElement? {
        let p = NSPredicate(format: exact ? "label ==[c] %@" : "label CONTAINS[c] %@", label)
        for a in [app, system] {
            let e = a.descendants(matching: .any).matching(p).firstMatch
            if e.exists && e.isHittable { return e }
        }
        return nil
    }
    private func nudge() {   // scrolls a quarter of the screen; a swipe goes past the switch on the small watches
        let c = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.7))
        c.press(forDuration: 0.05, thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.42)), withVelocity: .slow, thenHoldForDuration: 0.3); sleep(1)
    }
    private func allowHealth() {
        let end = Date().addingTimeInterval(20)
        while Date() < end && !any("bpm").exists && !any("answering").exists && find("Health Access") == nil && find("Review") == nil { sleep(1) }
        if any("bpm").exists || any("answering").exists { return }
        for _ in 0..<4 {
            if let b = find("Review") { b.tap(); log("info  Health: Review"); sleep(4); break }
            app.swipeUp()
        }
        for page in 1...4 {
            if any("bpm").exists { return }
            shot("health-\(page)")
            if find("historical data") != nil {   // new in watchOS 27: Done stays off until one is chosen
                for _ in 0..<6 {
                    if let all = find("Full History") { all.tap(); log("info  Health: full history"); sleep(1); break }
                    app.swipeUp()
                }
            }
            for _ in 0..<6 where find("All Requested Data") == nil && page < 3 { nudge() }
            if let all = find("All Requested Data") { all.tap(); log("info  Health: all on, page \(page)"); sleep(1); shot("health-\(page)-on") }
            var pressed = false
            for _ in 0..<10 where !pressed {
                for name in ["Next", "Done", "Allow", "Continue"] where !pressed {
                    if let b = find(name, exact: true) { b.tap(); pressed = true; log("info  Health: \(name)") }
                }
                if !pressed { app.swipeUp() }
            }
            sleep(4)
            if !pressed { shot("health-\(page)-stuck"); log("info  Health: no way on; app: \(texts(app)) // system: \(texts(system))"); return }
        }
    }
    /// All labels from one snapshot: reading them one by one fails when the page changes meanwhile.
    private func labels(_ a: XCUIApplication) -> [String] {
        guard let root = try? a.snapshot() else { return [] }
        var out: [String] = [], todo: [XCUIElementSnapshot] = [root]
        while !todo.isEmpty { let e = todo.removeFirst(); if !e.label.isEmpty { out.append(e.label) }; todo = e.children + todo }
        return out
    }
    private func texts(_ a: XCUIApplication) -> String { labels(a).prefix(30).joined(separator: " | ") }

    func testB_Swim() {
        part = "b"; app.launch()
        guard any("Pool swim").waitForExistence(timeout: 90) else { return check(false, "Home opens again after linking again") }
        any("Pool swim").tap(); sleep(2); shot("pool-length")
        app.buttons["Start"].firstMatch.tap(); sleep(6); shot("after-start")
        allowHealth()
        guard any("bpm").waitForExistence(timeout: 20) else { shot("not-started"); return check(false, "a pool swim starts") }
        sleep(12); shot("live"); check(true, "a pool swim starts")
        log("info  \"Water lock\" shown while swimming: \(any("Water lock").exists)")
        app.swipeUp(); sleep(2); shot("controls")
        any("Pause").tap(); sleep(3); shot("paused"); check(any("Resume").exists, "it pauses")
        any("Resume").tap(); sleep(2); check(any("Pause").exists, "and resumes")
        any("End").tap(); check(any("Swim saved").waitForExistence(timeout: 40), "ending shows the summary"); sleep(3); shot("summary")
        app.swipeUp(); sleep(1); shot("summary-2")
        any("Done").tap(); sleep(4); shot("home-after"); check(any("Pool swim").exists, "Done returns to Home")
    }

    private func clock() -> String { labels(app).last { $0.range(of: "^[0-9]+:[0-9][0-9]$", options: .regularExpression) != nil } ?? "?" }
    private func seconds(_ c: String) -> Int { c.split(separator: ":").compactMap { Int($0) }.reduce(0) { $0 * 60 + $1 } }
    /// One short swim from Home to Home. How long does saving take, and is the time in the summary the swim's own?
    private func swim(_ name: String, _ letter: String, launch: Bool = true, _ steps: () -> Void) {
        part = letter; if launch { app.launch() }
        guard any("Pool swim").waitForExistence(timeout: 90) else { return check(false, "\(name): Home opens") }
        any("Pool swim").tap(); sleep(2); app.buttons["Start"].firstMatch.tap(); sleep(4)
        if !any("bpm").exists { allowHealth() }
        guard any("bpm").waitForExistence(timeout: 40) else {
            shot("not-started"); check(any("answering").exists, "\(name): Health is stuck, and the app says so")
            let e = app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'answering'")).firstMatch, title = app.staticTexts["Pool length"].firstMatch
            check(e.exists && e.frame.height > 24, "\(name): the message has two lines (\(e.exists ? Int(e.frame.height) : 0) points high)")
            log("info  \(name), message \(e.exists ? "\(e.frame)" : "none"), picker \(app.pickers.firstMatch.exists ? "\(app.pickers.firstMatch.frame)" : "?"), title \(title.exists ? "\(title.frame)" : "?"), screen \(app.frame.size)")
            return log("info  \(name), not started: \(texts(app))")
        }
        sleep(8); shot("live"); app.swipeUp(); sleep(2); steps()
        let one = clock(); sleep(4); let two = clock(), paused = any("Resume").exists; check(paused ? two == one : two != one, "\(name): the clock beside Pause and End \(paused ? "stands still while paused" : "runs") (\(one), 4 s later \(two))")
        let before = clock(); any("End").tap(); let t = Date()
        let ok = any("Swim saved").waitForExistence(timeout: 60), took = Int(Date().timeIntervalSince(t)); sleep(1); shot("end")
        check(ok, "\(name): the swim is saved (after \(took) s)")
        guard ok else { return }
        let after = clock(); check(abs(seconds(after) - seconds(before)) <= 4, "\(name): its time is the swim's own (\(before) when tapping End, \(after) in the summary)")
        for _ in 0..<3 where !any("Done").isHittable { app.swipeUp() }
        log("info  \(name), summary: \(texts(app))"); check(!any("Back").exists, "\(name): no way back but Done")
        shot("end-2"); any("Done").tap(); sleep(4); check(any("Pool swim").exists, "\(name): Done returns to Home")
    }
    private func pauseAndResume() { any("Pause").tap(); sleep(8); shot("paused"); check(any("Resume").exists, "it pauses"); any("Resume").tap(); sleep(4) }
    func testC_PlainSwim() { swim("plain", "c") {} }
    /// The app stays open, with a rest in between.
    func testF_SwimsInARow() {
        swim("first", "f") {}; sleep(45)
        swim("second", "g", launch: false) { pauseAndResume() }; sleep(45)
        if any("Pool length").exists && !any("Pool swim").exists { app.buttons.firstMatch.tap(); sleep(3) }   // it didn't start: back to Home
        swim("third", "h", launch: false) { any("Pause").tap(); sleep(8); check(any("Resume").exists, "it pauses again") }
    }
    func testD_PausedSwim() { swim("paused and resumed", "d") { pauseAndResume() } }
    func testE_EndWhilePaused() { swim("ended while paused", "e") { any("Pause").tap(); sleep(8); check(any("Resume").exists, "it pauses again") } }
}
