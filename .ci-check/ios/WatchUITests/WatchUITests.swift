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
    private func allowHealth() {
        let end = Date().addingTimeInterval(20)
        while Date() < end && !any("bpm").exists && find("Health Access") == nil && find("Review") == nil { sleep(1) }
        for _ in 0..<4 {
            if let b = find("Review") { b.tap(); log("info  Health: Review"); sleep(4); break }
            app.swipeUp()
        }
        for page in 1...3 {
            if any("bpm").exists { return }
            shot("health-\(page)")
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
    private func texts(_ a: XCUIApplication) -> String {
        a.descendants(matching: .any).allElementsBoundByIndex.map(\.label).filter { !$0.isEmpty }.prefix(25).joined(separator: " | ")
    }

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

    /// Three short swims in a row, the second one paused and resumed first. How long does saving take?
    func testC_Swims() {
        part = "c"; app.launch()
        guard any("Pool swim").waitForExistence(timeout: 90) else { return check(false, "Home opens once linked") }
        for (i, pause) in [(1, false), (2, true), (3, false)] {
            let begin = any("Pool swim")
            for _ in 0..<4 where !begin.isHittable { app.swipeDown() }
            begin.tap(); sleep(2); app.buttons["Start"].firstMatch.tap(); sleep(4)
            if i == 1 { allowHealth() }
            guard any("bpm").waitForExistence(timeout: 30) else { shot("swim\(i)-not-started"); return check(false, "swim \(i) starts") }
            sleep(9); app.swipeUp(); sleep(2)
            if pause { any("Pause").tap(); sleep(3); any("Resume").tap(); sleep(3) }
            any("End").tap(); let t = Date(), ok = any("Swim saved").waitForExistence(timeout: 75)
            check(ok, "swim \(i)\(pause ? ", paused and resumed," : "") is saved (waited \(Int(Date().timeIntervalSince(t))) s)"); sleep(2); shot("swim\(i)-end")
            if ok {
                app.swipeUp(); sleep(1); shot("swim\(i)-end-2"); any("Done").tap(); sleep(4)
                check(any("Pool swim").exists, "swim \(i): Done returns to Home")
            } else { app.terminate(); app.launch(); _ = any("Pool swim").waitForExistence(timeout: 60); sleep(2) }
        }
        log("info  this week on Home: \(app.buttons.matching(NSPredicate(format: "label CONTAINS 'This week'")).firstMatch.label)")
    }
}
