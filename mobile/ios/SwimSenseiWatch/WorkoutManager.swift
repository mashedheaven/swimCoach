import Foundation
import HealthKit
import WatchKit

/// Records a pool swim with HealthKit. The watch's own swim algorithms count laps, strokes and distance and
/// label each lap's stroke style (freestyle, backstroke, breaststroke, butterfly), the same data Apple's
/// Workout app records, so it also lands in the Health app. Alongside, MotionRecorder keeps the raw wrist
/// motion, which the server turns into a second-by-second stroke timeline and stroke rate.
@MainActor
final class WorkoutManager: NSObject, ObservableObject {
    enum Phase { case idle, running, paused, saving, finished }

    let store = HKHealthStore()
    private let motion = MotionRecorder()
    private var session: HKWorkoutSession?
    private var builder: HKLiveWorkoutBuilder?
    private var savedToHealth: HKLiveWorkoutBuilder?   // the last swim Health is done with
    private var startDate = Date()
    private var poolLength = 25.0

    @Published var phase: Phase = .idle
    @Published var distance: Double = 0
    @Published var strokes: Double = 0
    @Published var heartRate: Double = 0
    @Published var avgHeartRate: Double = 0
    @Published var maxHeartRate: Double = 0
    @Published var energy: Double = 0
    @Published var laps: [LapDetail] = []
    @Published var lastResult: SwimSession?
    @Published var uploaded: SwimSession?   // the server's view, with the stroke read from the wrist motion
    @Published var error: String?

    var elapsed: TimeInterval { builder?.elapsedTime ?? 0 }

    static let styleNames: [Int: String] = [2: "freestyle", 3: "backstroke", 4: "breaststroke", 5: "butterfly", 1: "mixed", 6: "kickboard"]

    func requestAuthorization() async throws {
        guard HKHealthStore.isHealthDataAvailable() else { throw APIError.server("Health data isn't available on this device") }
        let read: Set<HKObjectType> = [HKQuantityType(.heartRate), HKQuantityType(.distanceSwimming),
                                       HKQuantityType(.swimmingStrokeCount), HKQuantityType(.activeEnergyBurned),
                                       HKObjectType.workoutType()]
        let share: Set<HKSampleType> = [HKObjectType.workoutType(), HKQuantityType(.distanceSwimming),
                                        HKQuantityType(.swimmingStrokeCount), HKQuantityType(.activeEnergyBurned)]
        try await store.requestAuthorization(toShare: share, read: read)
    }

    func start(poolLength: Double) async {
        error = nil; session = nil
        do {
            try await requestAuthorization()
            let cfg = HKWorkoutConfiguration()
            cfg.activityType = .swimming
            cfg.swimmingLocationType = .pool
            cfg.locationType = .indoor
            cfg.lapLength = HKQuantity(unit: .meter(), doubleValue: poolLength)
            let s = try HKWorkoutSession(healthStore: store, configuration: cfg)
            let b = s.associatedWorkoutBuilder()
            b.dataSource = HKLiveWorkoutDataSource(healthStore: store, workoutConfiguration: cfg)
            s.delegate = self
            b.delegate = self
            session = s; builder = b
            self.poolLength = poolLength
            reset()
            startDate = Date()
            s.startActivity(with: startDate)
            try await b.beginCollection(at: startDate)
            motion.start()   // runs in the background with the workout session
            phase = .running
            WKInterfaceDevice.current().enableWaterLock()   // touchscreen off in the water; turn the crown to unlock
        } catch {
            session?.end()   // or a workout nobody sees would go on, and drain the battery
            self.error = error.localizedDescription
            phase = .idle
        }
    }

    func pause() { session?.pause() }
    func resume() { session?.resume() }

    func end() async {
        guard let session, let builder, phase == .running || phase == .paused else { return }
        phase = .saving
        let endDate = Date()
        let recording = motion.stop()
        // Health doesn't always answer. Give it ten seconds, then save the swim here with the numbers so far.
        Task { await saveToHealth(session, builder, endDate) }
        await wait(atMost: 10) { self.savedToHealth === builder }
        if savedToHealth !== builder { error = "Saved to SwimSensei, but Health didn't answer. It may be missing there." }
        session.end()
        let result = makeSession(endDate)
        lastResult = result
        phase = .finished
        uploaded = await PendingUploads.shared.add(result, motion: recording)
    }

    /// In the order Apple asks for: stop, wait until the session says it has stopped, finish the workout, and only then end the
    /// session (in `end`). Ending the session first can leave finishWorkout waiting for ever.
    private func saveToHealth(_ session: HKWorkoutSession, _ builder: HKLiveWorkoutBuilder, _ endDate: Date) async {
        session.stopActivity(with: endDate)
        await wait(atMost: 5) { session.state == .stopped || session.state == .ended }
        do {
            try await builder.endCollection(at: endDate)
            _ = try await builder.finishWorkout()   // saved to the Health app too
        } catch {
            self.error = "Saved to SwimSensei, but not to Health: \(error.localizedDescription)"
        }
        savedToHealth = builder
    }

    private func wait(atMost seconds: Double, until done: () -> Bool) async {
        let limit = Date().addingTimeInterval(seconds)
        while !done(), Date() < limit { try? await Task.sleep(for: .milliseconds(100)) }
    }

    private func reset() {
        distance = 0; strokes = 0; heartRate = 0; avgHeartRate = 0; maxHeartRate = 0; energy = 0; laps = []
        lastResult = nil; uploaded = nil
    }

    private func makeSession(_ endDate: Date) -> SwimSession {
        let styles = laps.compactMap(\.style).filter { $0 != "mixed" && $0 != "kickboard" }
        let dominant = Dictionary(grouping: styles, by: { $0 }).max { $0.value.count < $1.value.count }?.key
        let duration = builder?.elapsedTime(at: endDate) ?? endDate.timeIntervalSince(startDate)
        return SwimSession(
            clientId: UUID().uuidString, source: "apple_watch",
            startedAt: ISO8601DateFormatter().string(from: startDate), durationS: duration,
            distanceM: distance, poolLengthM: poolLength,
            laps: laps.isEmpty ? Int((distance / poolLength).rounded()) : laps.count,
            strokes: Int(strokes), avgHr: avgHeartRate > 0 ? avgHeartRate : nil, maxHr: maxHeartRate > 0 ? maxHeartRate : nil,
            calories: energy > 0 ? energy : nil, strokeStyle: dominant, lapsDetail: laps)
    }

    fileprivate func update(_ stats: HKStatistics) {
        switch stats.quantityType {
        case HKQuantityType(.distanceSwimming):
            distance = stats.sumQuantity()?.doubleValue(for: .meter()) ?? distance
        case HKQuantityType(.swimmingStrokeCount):
            strokes = stats.sumQuantity()?.doubleValue(for: .count()) ?? strokes
        case HKQuantityType(.activeEnergyBurned):
            energy = stats.sumQuantity()?.doubleValue(for: .kilocalorie()) ?? energy
        case HKQuantityType(.heartRate):
            let bpm = HKUnit.count().unitDivided(by: .minute())
            heartRate = stats.mostRecentQuantity()?.doubleValue(for: bpm) ?? heartRate
            avgHeartRate = stats.averageQuantity()?.doubleValue(for: bpm) ?? avgHeartRate
            maxHeartRate = stats.maximumQuantity()?.doubleValue(for: bpm) ?? maxHeartRate
        default: break
        }
    }

    fileprivate func updateLaps(_ events: [HKWorkoutEvent]) {
        laps = events.filter { $0.type == .lap }.map { e in
            let style = (e.metadata?[HKMetadataKeySwimmingStrokeStyle] as? NSNumber).flatMap { Self.styleNames[$0.intValue] }
            return LapDetail(t: e.dateInterval.start.timeIntervalSince(startDate), duration: e.dateInterval.duration, strokes: nil, style: style)
        }
    }
}

extension WorkoutManager: HKWorkoutSessionDelegate {
    nonisolated func workoutSession(_ s: HKWorkoutSession, didChangeTo to: HKWorkoutSessionState, from: HKWorkoutSessionState, date: Date) {
        Task { @MainActor in
            switch to {
            case .running: if self.phase == .paused { self.phase = .running }
            case .paused: if self.phase == .running { self.phase = .paused }   // not while it's being saved
            default: break
            }
        }
    }

    nonisolated func workoutSession(_ s: HKWorkoutSession, didFailWithError error: Error) {
        Task { @MainActor in self.error = error.localizedDescription }
    }
}

extension WorkoutManager: HKLiveWorkoutBuilderDelegate {
    nonisolated func workoutBuilder(_ b: HKLiveWorkoutBuilder, didCollectDataOf types: Set<HKSampleType>) {
        let stats = types.compactMap { $0 as? HKQuantityType }.compactMap { b.statistics(for: $0) }
        Task { @MainActor in stats.forEach(self.update) }
    }

    nonisolated func workoutBuilderDidCollectEvent(_ b: HKLiveWorkoutBuilder) {
        let events = b.workoutEvents
        Task { @MainActor in self.updateLaps(events) }
    }
}

/// Swims are queued on the watch and uploaded when the server is reachable, so a swim recorded with no Wi-Fi isn't lost.
actor PendingUploads {
    static let shared = PendingUploads()
    private let key = "pendingSwims"

    private var queue: [SwimSession] {
        get { (UserDefaults.standard.data(forKey: key)).flatMap { try? JSONDecoder().decode([SwimSession].self, from: $0) } ?? [] }
        set { UserDefaults.standard.set(try? JSONEncoder().encode(newValue), forKey: key) }
    }

    var count: Int { queue.count }

    // Wrist motion is a few MB per hour, too big for UserDefaults: one file per queued swim.
    private var motionDir: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("motion", isDirectory: true)
    }
    private func motionFile(_ s: SwimSession) -> URL? { s.clientId.map { motionDir.appendingPathComponent("\($0).json") } }
    private func loadMotion(_ s: SwimSession) -> MotionPayload? {
        motionFile(s).flatMap { try? Data(contentsOf: $0) }.flatMap { try? JSONDecoder().decode(MotionPayload.self, from: $0) }
    }
    private func dropMotion(_ s: SwimSession) { if let u = motionFile(s) { try? FileManager.default.removeItem(at: u) } }

    /// Queues a finished swim (and its wrist motion) and tries to upload. Returns the server's view of
    /// the swim if it went through now.
    func add(_ s: SwimSession, motion: MotionPayload? = nil) async -> SwimSession? {
        if let motion, let u = motionFile(s), let data = try? JSONEncoder().encode(motion) {
            try? FileManager.default.createDirectory(at: motionDir, withIntermediateDirectories: true)
            try? data.write(to: u, options: .atomic)
        }
        queue.append(s)
        return await upload().uploaded[s.clientId ?? ""]
    }

    @discardableResult
    func flush() async -> Int { await upload().remaining }

    private func upload() async -> (remaining: Int, uploaded: [String: SwimSession]) {
        var remaining: [SwimSession] = []
        var uploaded: [String: SwimSession] = [:]
        for s in queue {
            do {
                let server = try await APIClient.shared.uploadSwim(s, motion: loadMotion(s))
                if let id = s.clientId, let server { uploaded[id] = server }
                dropMotion(s)
            } catch APIError.rejected {   // the server refused it (e.g. invalid data): drop it, retrying won't help
                dropMotion(s)
            } catch { remaining.append(s) }
        }
        queue = remaining
        return (remaining.count, uploaded)
    }
}
