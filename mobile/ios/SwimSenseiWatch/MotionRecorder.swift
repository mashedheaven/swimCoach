import CoreMotion
import Foundation
import WatchKit

/// Records the wrist's accelerometer and gyroscope during a swim, 30 times a second, so the server can
/// tell the stroke every second and measure the stroke rate (sensing/wrist_motion.py). HealthKit's own
/// swim tracking keeps running alongside; this adds the raw motion it doesn't share.
/// Plain accelerometer/gyroscope access needs no permission prompt.
final class MotionRecorder: @unchecked Sendable {
    static let rate = 30.0
    private let manager = CMMotionManager()
    private let queue: OperationQueue = {
        let q = OperationQueue()
        q.maxConcurrentOperationCount = 1
        q.qualityOfService = .userInitiated
        return q
    }()
    private let lock = NSLock()
    private var times = Data()    // int32 LE: ms since the first sample
    private var values = Data()   // int16 LE: ax, ay, az (0.01 m/s²), gx, gy, gz (0.001 rad/s)
    private var firstTimestamp: TimeInterval?
    private var startDate: Date?

    var isAvailable: Bool { manager.isDeviceMotionAvailable }

    func start() {
        guard manager.isDeviceMotionAvailable, !manager.isDeviceMotionActive else { return }
        lock.lock()
        times = Data(); values = Data(); firstTimestamp = nil; startDate = nil
        lock.unlock()
        manager.deviceMotionUpdateInterval = 1 / Self.rate
        manager.startDeviceMotionUpdates(to: queue) { [weak self] motion, _ in
            if let motion { self?.append(motion) }
        }
    }

    private func append(_ m: CMDeviceMotion) {
        lock.lock(); defer { lock.unlock() }
        if firstTimestamp == nil {
            firstTimestamp = m.timestamp
            // CoreMotion counts from boot; pin the first sample to the wall clock (videos are matched by time)
            startDate = Date(timeIntervalSinceNow: m.timestamp - ProcessInfo.processInfo.systemUptime)
        }
        var ms = Int32(clamping: Int(((m.timestamp - (firstTimestamp ?? m.timestamp)) * 1000).rounded())).littleEndian
        times.append(Data(bytes: &ms, count: 4))
        // The model was trained on Android watches: m/s² including gravity, with the opposite sign to CoreMotion's g.
        let g = 9.80665
        let acc = [m.gravity.x + m.userAcceleration.x, m.gravity.y + m.userAcceleration.y,
                   m.gravity.z + m.userAcceleration.z].map { -$0 * g / 0.01 }
        let gyro = [m.rotationRate.x, m.rotationRate.y, m.rotationRate.z].map { $0 / 0.001 }
        for x in acc + gyro {
            var i = Int16(clamping: x.isFinite ? Int(x.rounded()) : 0).littleEndian
            values.append(Data(bytes: &i, count: 2))
        }
    }

    /// Stops recording and packs the samples for upload (nil if there are under 5 seconds of them,
    /// e.g. in the simulator, which has no motion sensors).
    func stop() -> MotionPayload? {
        if manager.isDeviceMotionActive { manager.stopDeviceMotionUpdates() }
        lock.lock(); defer { lock.unlock() }
        guard let startDate, times.count / 4 >= Int(5 * Self.rate),
              let t = try? (times as NSData).compressed(using: .zlib) as Data,   // Apple's zlib = raw DEFLATE
              let v = try? (values as NSData).compressed(using: .zlib) as Data else { return nil }
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let device = WKInterfaceDevice.current()
        return MotionPayload(t0: f.string(from: startDate), encoding: "deflate-raw",
                             t: t.base64EncodedString(), v: v.base64EncodedString(), accScale: 0.01, gyroScale: 0.001,
                             wrist: device.wristLocation == .left ? "left" : "right",
                             crown: device.crownOrientation == .left ? "left" : "right")
    }
}
