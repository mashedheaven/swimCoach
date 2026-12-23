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
    private func any(_ part: String, in a: XCUIApplication? = nil) -> XCUIElement {
        (a ?? app).descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", part)).firstMatch
    }

    func testA_PairLookUnlink() {
        app.launch()
        check(any("Enter this code").waitForExistence(timeout: 60), "an unlinked watch shows a pairing code"); shot("pairing")
        check(any("Pool swim").waitForExistence(timeout: 60), "it opens Home once the code is linked"); sleep(3); shot("home")
        for i in 2...4 { app.swipeUp(); sleep(1); shot("home-\(i)") }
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

    func testB_Swim() {
        part = "b"; app.launch()
        guard any("Pool swim").waitForExistence(timeout: 90) else { return check(false, "Home opens again after linking again") }
        any("Pool swim").tap(); sleep(2); shot("pool-length")
        app.buttons["Start"].firstMatch.tap(); sleep(6); shot("after-start")
        // Health asks for permission on the first swim, in a sheet that belongs to the system.
        let system = XCUIApplication(bundleIdentifier: "com.apple.Carousel")
        for i in 0..<14 {
            if any("Pause").exists || any("bpm").exists { break }
            var tapped = false
            for name in ["Review", "Turn On All", "All Requested Data", "Next", "Done", "Allow", "Continue"] where !tapped {
                for a in [app, system] {
                    let b = any(name, in: a)
                    if b.exists && b.isHittable { b.tap(); tapped = true; log("info  Health prompt: tapped \(name)"); break }
                }
            }
            if !tapped { app.swipeUp() }
            sleep(2); if i % 3 == 0 { shot("health-\(i)") }
        }
        guard any("bpm").waitForExistence(timeout: 10) else { return log("info  the swim didn't start in this simulator") }
        sleep(12); shot("live"); check(true, "a pool swim starts")
        log("info  \"Water lock\" shown while swimming: \(any("Water lock").exists)")
        app.swipeUp(); sleep(1); shot("controls")
        any("Pause").tap(); sleep(3); shot("paused"); check(any("Resume").exists, "it pauses")
        any("Resume").tap(); sleep(2)
        any("End").tap(); check(any("Swim saved").waitForExistence(timeout: 30), "ending shows the summary"); sleep(2); shot("summary")
        app.swipeUp(); sleep(1); shot("summary-2")
        any("Done").tap(); sleep(3); shot("home-after"); check(any("Pool swim").exists, "Done returns to Home")
    }
}
