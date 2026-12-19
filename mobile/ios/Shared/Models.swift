import Foundation

// JSON shapes of the SwimSensei API (backend/api/endpoints.py, backend/api/devices.py).
// Every field the backend may omit is optional so a newer server never breaks an older app.

struct User: Codable, Hashable {
    let id: Int
    let name: String?
    let email: String?
}

struct AuthResponse: Codable {
    let token: String
    let user: User
}

struct MeResponse: Codable { let user: User }

struct HistoryResponse: Codable { let videos: [HistoryRow] }

struct HistoryRow: Codable, Identifiable, Hashable {
    var id: Int { videoId }
    let videoId: Int
    let filename: String?
    let stroke: String?
    let uploadTime: String?
    let score: Double?
    let skillLevel: String?
    let confidence: Double?
    let confirmedStroke: String?
    let thumbnail: String?

    enum CodingKeys: String, CodingKey {
        case videoId = "video_id", filename, stroke, uploadTime = "upload_time", score
        case skillLevel = "skill_level", confidence, confirmedStroke = "confirmed_stroke", thumbnail
    }
}

struct Scores: Codable, Hashable {
    let overall: Double?
    let technique: Double?
    let consistency: Double?
    let efficiency: Double?
    let confidence: Double?
    let anomalyFree: Double?
    enum CodingKeys: String, CodingKey { case overall, technique, consistency, efficiency, confidence, anomalyFree = "anomaly_free" }
}

struct Metrics: Codable, Hashable {
    let strokeRate: Double?
    let referenceStrokeRate: Double?
    let anomalyRate: Double?
    let strokeRateSource: String?   // "watch" | "video"
}

/// What a SwimSensei watch felt while the video was filmed (backend/services/watch_motion.evidence).
struct WatchEvidence: Codable, Hashable {
    let probabilities: [String: Double]?
    let style: String?
    let confidence: Double?
    let swimmingFraction: Double?
    let strokeRate: Double?
    let source: String?             // apple_watch | wear_os
    let aligned: Bool?
    let fused: FusedStroke?
    let suggests: String?           // the watch synced later and disagrees: offer to re-analyse as this
    enum CodingKeys: String, CodingKey {
        case probabilities, style, confidence, swimmingFraction = "swimming_fraction", strokeRate = "stroke_rate"
        case source, aligned, fused, suggests
    }
}

struct FusedStroke: Codable, Hashable {
    let stroke: String
    let confidence: Double
    let note: String?
}

struct Cue: Codable, Hashable, Identifiable {
    var id: String { (feature ?? label ?? "") + (message ?? "") }
    let feature: String?
    let label: String?
    let severity: String?
    let message: String?
    let bodyPart: String?
    enum CodingKeys: String, CodingKey { case feature, label, severity, message, bodyPart = "body_part" }
}

struct FeedbackBlock: Codable, Hashable {
    let message: String?
    let suggestions: [String]?
    let cues: [Cue]?
}

struct Classification: Codable, Hashable {
    let stroke: String
    let confidence: Double
    let probabilities: [String: Double]?
    let source: String?
}

struct Frame: Codable, Hashable, Identifiable {
    var id: String { url }
    let url: String
    let time: Double
    let anomaly: Bool?
    let notes: [String]?
}

struct Drill: Codable, Hashable, Identifiable {
    var id: String { name }
    let name: String
    let description: String?
    let reps: String?
    let focus: String?
}

struct Analysis: Codable, Hashable {
    let videoId: Int?
    let filename: String?
    let stroke: String
    let strokeSource: String?
    let scores: Scores
    let metrics: Metrics?
    let feedback: FeedbackBlock?
    let skillLevel: String?
    let classification: Classification
    let frames: [Frame]?
    let drills: [Drill]?
    let warnings: [String]?
    let confirmedStroke: String?
    let poseOk: Bool?
    let watch: WatchEvidence?

    enum CodingKeys: String, CodingKey {
        case videoId = "video_id", filename, stroke, strokeSource = "stroke_source", scores, metrics, feedback
        case skillLevel, classification, frames, drills, warnings, confirmedStroke = "confirmed_stroke", poseOk = "pose_ok"
        case watch
    }
}

struct JobStart: Codable { let jobId: String; enum CodingKeys: String, CodingKey { case jobId = "job_id" } }

struct JobStatus: Codable {
    let status: String          // running | done | error
    let stage: String?
    let stageProgress: Double?
    let error: String?
    let tips: [String]?
    let result: Analysis?
    enum CodingKeys: String, CodingKey { case status, stage, stageProgress = "stage_progress", error, tips, result }
}

struct StrokeConfirmResponse: Codable {
    let status: String          // confirmed | reanalysing
    let stroke: String
    let jobId: String?
    enum CodingKeys: String, CodingKey { case status, stroke, jobId = "job_id" }
}

// MARK: - Watch & devices

struct LapDetail: Codable, Hashable {
    var t: Double
    var duration: Double
    var strokes: Int?
    var style: String?
}

struct SwimSession: Codable, Hashable, Identifiable {
    var id: String { clientId ?? String(serverId ?? 0) }
    var serverId: Int?
    var clientId: String?
    var source: String
    var startedAt: String
    var durationS: Double
    var distanceM: Double?
    var poolLengthM: Double?
    var laps: Int?
    var strokes: Int?
    var avgHr: Double?
    var maxHr: Double?
    var calories: Double?
    var strokeStyle: String?
    var lapsDetail: [LapDetail]?
    var pacePer100mS: Double?
    var strokesPerLap: Double?
    /// What the server read from the wrist's accelerometer and gyroscope (nil until uploaded with motion).
    var motion: MotionSummary?
    var motionStyle: String?

    enum CodingKeys: String, CodingKey {
        case serverId = "id", clientId = "client_id", source, startedAt = "started_at", durationS = "duration_s"
        case distanceM = "distance_m", poolLengthM = "pool_length_m", laps, strokes, avgHr = "avg_hr", maxHr = "max_hr"
        case calories, strokeStyle = "stroke_style", lapsDetail = "laps_detail", pacePer100mS = "pace_per_100m_s"
        case strokesPerLap = "strokes_per_lap", motion, motionStyle = "motion_style"
    }
}

/// One stretch of the swim in a single style, from the wrist motion (sensing/wrist_motion.py).
struct MotionSegment: Codable, Hashable {
    let start: Double
    let end: Double
    let style: String
    let confidence: Double?
    let strokeRate: Double?
    enum CodingKeys: String, CodingKey { case start, end, style, confidence, strokeRate = "stroke_rate" }
}

struct MotionSummary: Codable, Hashable {
    let style: String?
    let probabilities: [String: Double]?
    let timeS: [String: Double]?
    let swimTimeS: Double?
    let strokeRate: Double?
    let segments: [MotionSegment]?
    enum CodingKeys: String, CodingKey {
        case style, probabilities, timeS = "time_s", swimTimeS = "swim_time_s", strokeRate = "stroke_rate", segments
    }
}

/// The wrist's accelerometer + gyroscope as uploaded with a swim. Format: sensing/wrist_motion.decode_payload.
struct MotionPayload: Codable {
    let t0: String          // wall-clock time of the first sample, ISO-8601
    let encoding: String    // "deflate-raw"
    let t: String           // base64 int32 LE: ms since t0
    let v: String           // base64 int16 LE: n × [ax, ay, az, gx, gy, gz]
    let accScale: Double    // m/s² per count
    let gyroScale: Double   // rad/s per count
    let wrist: String?
    let crown: String?
    enum CodingKeys: String, CodingKey {
        case t0, encoding, t, v, accScale = "acc_scale", gyroScale = "gyro_scale", wrist, crown
    }
}

struct SwimUploadResponse: Decodable {
    let status: String?
    let session: SwimSession?
    let motionError: String?
    enum CodingKeys: String, CodingKey { case status, session, motionError = "motion_error" }
}

struct SwimSessionsResponse: Codable { let sessions: [SwimSession] }

struct LatestAnalysis: Codable, Hashable {
    let videoId: Int?
    let stroke: String?
    let score: Double?
    let skillLevel: String?
    let topCue: String?
    let strokeRate: Double?
    let drill: Drill?
    enum CodingKeys: String, CodingKey {
        case videoId = "video_id", stroke, score, skillLevel = "skill_level", topCue = "top_cue", strokeRate = "stroke_rate", drill
    }
}

struct WeekTotals: Codable, Hashable {
    let sessions: Int
    let distanceM: Double
    let durationS: Double
    enum CodingKeys: String, CodingKey { case sessions, distanceM = "distance_m", durationS = "duration_s" }
}

struct WatchSummary: Codable, Hashable {
    struct Who: Codable, Hashable { let name: String? }
    let user: Who
    let latestAnalysis: LatestAnalysis?
    let week: WeekTotals
    let lastSwim: SwimSession?
    enum CodingKeys: String, CodingKey { case user, latestAnalysis = "latest_analysis", week, lastSwim = "last_swim" }
}

struct DeviceCode: Codable {
    let deviceId: String
    let pollSecret: String
    let code: String
    let expiresIn: Int
    let interval: Int?
    enum CodingKeys: String, CodingKey { case deviceId = "device_id", pollSecret = "poll_secret", code, expiresIn = "expires_in", interval }
}

struct DeviceTokenResponse: Codable {
    let status: String          // pending | linked | expired
    let token: String?
    let user: User?
    let error: String?
}

struct LinkedDevice: Codable, Identifiable, Hashable {
    let id: Int
    let name: String?
    let platform: String?
    let linkedAt: String?
    let lastSeen: String?
    enum CodingKeys: String, CodingKey { case id, name, platform, linkedAt = "linked_at", lastSeen = "last_seen" }
}

struct DevicesResponse: Codable { let devices: [LinkedDevice] }

struct StatusResponse: Codable { let status: String? }

// MARK: - Formatting helpers shared by phone and watch

enum Fmt {
    /// "1 lap", "3 laps"
    static func count(_ n: Int, _ noun: String) -> String { "\(n) \(noun)\(n == 1 ? "" : "s")" }
    static func duration(_ s: Double) -> String {
        let t = Int(s.rounded())
        return t >= 3600 ? String(format: "%d:%02d:%02d", t / 3600, t % 3600 / 60, t % 60) : String(format: "%d:%02d", t / 60, t % 60)
    }
    static func pace(_ secPer100: Double?) -> String {
        guard let p = secPer100, p > 0 else { return "–" }
        return duration(p) + " /100m"
    }
    static func distance(_ m: Double?) -> String {
        guard let m else { return "–" }
        return m >= 1000 ? String(format: "%.2f km", m / 1000) : "\(Int(m)) m"
    }
    static func date(_ iso: String?) -> String {
        guard let iso else { return "" }
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let d = f.date(from: iso) ?? ISO8601DateFormatter().date(from: iso)
        guard let d else { return String(iso.prefix(10)) }
        return d.formatted(date: .abbreviated, time: .shortened)
    }
}
