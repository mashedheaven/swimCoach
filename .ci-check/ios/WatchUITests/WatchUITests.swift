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

    /// Health asks on the first swim: an intro with "Review", then a page of switches to write and one to read.
    private func allowHealth() {
        for step in 0..<6 {
            if any("bpm").exists { return }
            let review = app.buttons["Review"].firstMatch
            if review.exists { if !review.isHittable { app.swipeUp() }; review.tap(); log("info  Health: Review"); sleep(3); shot("health-\(step)"); continue }
            let all = app.switches.firstMatch
            if all.exists, "\(all.value ?? "")" == "0" { all.tap(); sleep(1) }
            var pressed = false
            for _ in 0..<14 where !pressed {
                for name in ["Next", "Done", "Allow"] where !pressed {
                    let b = app.buttons[name].firstMatch
                    if b.exists && b.isHittable { shot("health-\(step)-\(name)"); b.tap(); pressed = true; log("info  Health: \(name)") }
                }
                if !pressed { app.swipeUp() }
            }
            if !pressed { shot("health-\(step)-stuck"); log("info  Health: no button found; on screen: " + app.buttons.allElementsBoundByIndex.map(\.label).joined(separator: " | ")) }
            sleep(4)
        }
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
}
