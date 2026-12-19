import Foundation
import Security

/// Server address and session, shared by the iPhone and Apple Watch apps.
enum AppSettings {
    /// The iOS Simulator reaches the Mac's backend at localhost. On a real iPhone/Watch set the Mac's LAN IP,
    /// e.g. http://192.168.1.20:5001 (the backend listens on 0.0.0.0:5001).
    static let defaultServer = "http://localhost:5001"

    static var serverURL: String {
        get { UserDefaults.standard.string(forKey: "serverURL") ?? defaultServer }
        set { UserDefaults.standard.set(newValue.trimmingCharacters(in: .whitespacesAndNewlines), forKey: "serverURL") }
    }
}

/// The auth token lives in the Keychain, not UserDefaults.
enum TokenStore {
    private static let service = "com.swimsensei.token"
    private static let fallbackKey = "token.unsignedBuildFallback"

    static var token: String? {
        get {
            let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                    kSecReturnData as String: true, kSecMatchLimit as String: kSecMatchLimitOne]
            var out: AnyObject?
            guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data else {
                return UserDefaults.standard.string(forKey: fallbackKey)
            }
            return String(data: d, encoding: .utf8)
        }
        set {
            let base: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service]
            SecItemDelete(base as CFDictionary)
            UserDefaults.standard.removeObject(forKey: fallbackKey)
            guard let newValue, let d = newValue.data(using: .utf8) else { return }
            var add = base
            add[kSecValueData as String] = d
            add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
            if SecItemAdd(add as CFDictionary, nil) != errSecSuccess {
                // Unsigned simulator builds have no Keychain access; signed device builds always use the Keychain.
                UserDefaults.standard.set(newValue, forKey: fallbackKey)
            }
        }
    }
}

enum APIError: LocalizedError {
    case unauthorized(String)
    case rejected(String)       // 4xx: the server refused this request; retrying won't help
    case server(String)
    case network(String)
    case badURL

    var errorDescription: String? {
        switch self {
        case .unauthorized(let m), .rejected(let m), .server(let m): return m
        case .network(let m): return "Can't reach the SwimSensei server (\(m)). Check the server address in Settings."
        case .badURL: return "The server address in Settings isn't a valid URL."
        }
    }
}

final class APIClient {
    static let shared = APIClient()
    private let session: URLSession

    init() {
        let cfg = URLSessionConfiguration.default
        cfg.timeoutIntervalForRequest = 30
        cfg.timeoutIntervalForResource = 15 * 60   // video uploads
        session = URLSession(configuration: cfg)
    }

    func url(_ path: String) throws -> URL {
        let base = AppSettings.serverURL.hasSuffix("/") ? String(AppSettings.serverURL.dropLast()) : AppSettings.serverURL
        guard let u = URL(string: base + path) else { throw APIError.badURL }
        return u
    }

    /// Absolute URL for a media path the API returns (e.g. /api/media/feedback_frames/…/frame.jpg).
    func mediaURL(_ path: String) -> URL? {
        if path.hasPrefix("http") { return URL(string: path) }
        guard var u = try? url(path) else { return nil }
        if let t = TokenStore.token, var c = URLComponents(url: u, resolvingAgainstBaseURL: false) {
            c.queryItems = [URLQueryItem(name: "token", value: t)]
            u = c.url ?? u
        }
        return u
    }

    func send<T: Decodable>(_ path: String, method: String = "GET", body: [String: Any]? = nil,
                            auth: Bool = true, accept: Set<Int> = []) async throws -> T {
        var req = URLRequest(url: try url(path))
        req.httpMethod = method
        if let body {
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        if auth, let t = TokenStore.token { req.setValue("Bearer \(t)", forHTTPHeaderField: "Authorization") }
        return try await perform(req, accept: accept)
    }

    func perform<T: Decodable>(_ req: URLRequest, accept: Set<Int> = []) async throws -> T {
        let data: Data, resp: URLResponse
        do { (data, resp) = try await session.data(for: req) } catch { throw APIError.network(error.localizedDescription) }
        return try decode(data, resp, accept: accept)
    }

    private func decode<T: Decodable>(_ data: Data, _ resp: URLResponse, accept: Set<Int>) throws -> T {
        let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
        if !(200..<300).contains(code) && !accept.contains(code) {
            let msg = (try? JSONSerialization.jsonObject(with: data) as? [String: Any])?["error"] as? String
                ?? HTTPURLResponse.localizedString(forStatusCode: code)
            if code == 401 { throw APIError.unauthorized(msg) }
            if (400..<500).contains(code) { throw APIError.rejected(msg) }
            throw APIError.server(msg)
        }
        do { return try JSONDecoder().decode(T.self, from: data) }
        catch { throw APIError.server("Unexpected reply from the server: \(error.localizedDescription)") }
    }

    /// Multipart upload streamed from a temp file, so a 300 MB video never sits in memory.
    func uploadVideo(fileURL: URL, strokeHint: String?, recordedAt: Date? = nil) async throws -> JobStart {
        let boundary = "SwimSensei-\(UUID().uuidString)"
        let bodyURL = FileManager.default.temporaryDirectory.appendingPathComponent("upload-\(UUID().uuidString).multipart")
        FileManager.default.createFile(atPath: bodyURL.path, contents: nil)
        let out = try FileHandle(forWritingTo: bodyURL)
        func w(_ s: String) { out.write(s.data(using: .utf8)!) }
        if let strokeHint, !strokeHint.isEmpty {
            w("--\(boundary)\r\nContent-Disposition: form-data; name=\"stroke\"\r\n\r\n\(strokeHint)\r\n")
        }
        if let recordedAt {   // lets the server find the watch swim this was filmed during
            w("--\(boundary)\r\nContent-Disposition: form-data; name=\"recorded_at\"\r\n\r\n\(ISO8601DateFormatter().string(from: recordedAt))\r\n")
        }
        let name = fileURL.lastPathComponent.isEmpty ? "swim.mov" : fileURL.lastPathComponent
        w("--\(boundary)\r\nContent-Disposition: form-data; name=\"file\"; filename=\"\(name)\"\r\nContent-Type: video/quicktime\r\n\r\n")
        let input = try FileHandle(forReadingFrom: fileURL)
        while let chunk = try input.read(upToCount: 4 << 20), !chunk.isEmpty { out.write(chunk) }
        try input.close()
        w("\r\n--\(boundary)--\r\n")
        try out.close()
        defer { try? FileManager.default.removeItem(at: bodyURL) }

        var req = URLRequest(url: try url("/api/analyze"))
        req.httpMethod = "POST"
        req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        if let t = TokenStore.token { req.setValue("Bearer \(t)", forHTTPHeaderField: "Authorization") }
        let data: Data, resp: URLResponse
        do { (data, resp) = try await session.upload(for: req, fromFile: bodyURL) } catch { throw APIError.network(error.localizedDescription) }
        return try decode(data, resp, accept: [])
    }
}

// MARK: - Endpoints

extension APIClient {
    func login(email: String, password: String) async throws -> AuthResponse {
        try await send("/api/login", method: "POST", body: ["email": email, "password": password], auth: false)
    }
    func signup(name: String, email: String, password: String) async throws {
        let _: StatusResponse = try await send("/api/signup", method: "POST", body: ["name": name, "email": email, "password": password], auth: false)
    }
    func me() async throws -> User { (try await send("/api/me") as MeResponse).user }
    func history() async throws -> [HistoryRow] { (try await send("/api/videos") as HistoryResponse).videos }
    func analysis(_ id: Int) async throws -> Analysis { try await send("/api/analysis/\(id)") }
    func job(_ id: String) async throws -> JobStatus { try await send("/api/jobs/\(id)") }
    func deleteVideo(_ id: Int) async throws { let _: StatusResponse = try await send("/api/videos/\(id)", method: "DELETE") }
    func setStroke(_ id: Int, stroke: String) async throws -> StrokeConfirmResponse {
        try await send("/api/analysis/\(id)/stroke", method: "POST", body: ["stroke": stroke], accept: [202])
    }
    func swimSessions() async throws -> [SwimSession] { (try await send("/api/swim_sessions") as SwimSessionsResponse).sessions }
    func watchSummary() async throws -> WatchSummary { try await send("/api/watch/summary") }
    func devices() async throws -> [LinkedDevice] { (try await send("/api/devices") as DevicesResponse).devices }
    func unlinkDevice(_ id: Int) async throws { let _: StatusResponse = try await send("/api/devices/\(id)", method: "DELETE") }
    /// Called by a watch with its own device token: revokes that watch's link.
    func unlinkThisDevice() async throws { let _: StatusResponse = try await send("/api/device", method: "DELETE") }
    func linkDevice(code: String) async throws { let _: StatusResponse = try await send("/api/device/link", method: "POST", body: ["code": code]) }
    func requestDeviceCode(platform: String, name: String) async throws -> DeviceCode {
        try await send("/api/device/code", method: "POST", body: ["platform": platform, "device_name": name], auth: false)
    }
    func pollDeviceToken(_ c: DeviceCode) async throws -> DeviceTokenResponse {
        try await send("/api/device/token", method: "POST", body: ["device_id": c.deviceId, "poll_secret": c.pollSecret],
                       auth: false, accept: [202])
    }
    /// Uploads a swim (with the wrist's motion if recorded) and returns the server's view of it,
    /// which includes the style and stroke rate read from the motion.
    @discardableResult
    func uploadSwim(_ s: SwimSession, motion: MotionPayload? = nil) async throws -> SwimSession? {
        var body = (try JSONSerialization.jsonObject(with: JSONEncoder().encode(s)) as? [String: Any]) ?? [:]
        if let motion { body["motion"] = try JSONSerialization.jsonObject(with: JSONEncoder().encode(motion)) }
        var req = URLRequest(url: try url("/api/swim_sessions"))
        req.httpMethod = "POST"
        req.httpBody = try JSONSerialization.data(withJSONObject: body)
        req.timeoutInterval = 180   // an hour's motion is a couple of MB
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let t = TokenStore.token { req.setValue("Bearer \(t)", forHTTPHeaderField: "Authorization") }
        let r: SwimUploadResponse = try await perform(req)
        return r.session
    }
    func deleteSwim(_ id: Int) async throws { let _: StatusResponse = try await send("/api/swim_sessions/\(id)", method: "DELETE") }
}
