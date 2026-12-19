import SwiftUI

@main
struct SwimSenseiApp: App {
    @StateObject private var session = Session()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(session)
                .tint(Theme.pool)
                .task { await session.restore() }
        }
    }
}

@MainActor
final class Session: ObservableObject {
    @Published var user: User?
    @Published var restoring = true

    func restore() async {
        defer { restoring = false }
        guard TokenStore.token != nil else { return }
        user = try? await APIClient.shared.me()
        if user == nil { TokenStore.token = nil }
    }

    func login(email: String, password: String) async throws {
        let r = try await APIClient.shared.login(email: email, password: password)
        TokenStore.token = r.token
        user = r.user
    }

    func signup(name: String, email: String, password: String) async throws {
        try await APIClient.shared.signup(name: name, email: email, password: password)
        try await login(email: email, password: password)
    }

    func logout() {
        TokenStore.token = nil
        user = nil
    }

    /// Called when any request comes back 401.
    func handle(_ error: Error) -> String {
        if case APIError.unauthorized = error { logout() }
        return error.localizedDescription
    }
}

struct RootView: View {
    @EnvironmentObject var session: Session

    var body: some View {
        if session.restoring {
            ProgressView("Loading…")
        } else if session.user == nil {
            LoginView()
        } else {
            TabView {
                NavigationStack { DashboardView() }
                    .tabItem { Label("Home", systemImage: "house") }
                NavigationStack { AnalyzeView() }
                    .tabItem { Label("Analyze", systemImage: "video.badge.plus") }
                NavigationStack { WatchSwimsView() }
                    .tabItem { Label("Watch", systemImage: "applewatch") }
                NavigationStack { SettingsView() }
                    .tabItem { Label("Settings", systemImage: "gearshape") }
            }
        }
    }
}

enum Theme {
    static let pool = Color(red: 0.05, green: 0.42, blue: 0.64)
    static let poolLight = Color(red: 0.88, green: 0.95, blue: 0.99)
    static let good = Color(red: 0.11, green: 0.62, blue: 0.40)
    static let watch = Color(red: 0.85, green: 0.55, blue: 0.10)
    static let fix = Color(red: 0.80, green: 0.25, blue: 0.22)

    static func stroke(_ s: String?) -> Color {
        switch s {
        case "freestyle": return Color(red: 0.16, green: 0.47, blue: 0.84)
        case "breaststroke": return Color(red: 0.92, green: 0.41, blue: 0.20)
        case "butterfly": return Color(red: 0.11, green: 0.69, blue: 0.48)
        // magenta, not purple: purple sits too close to the freestyle blue for colour-blind eyes
        case "backstroke": return Color(red: 0.71, green: 0.09, blue: 0.62)
        case "rest": return Color(.systemGray4)
        default: return .gray
        }
    }

    /// Fixed order, so a stroke keeps its place and colour everywhere.
    static let strokeOrder = ["freestyle", "breaststroke", "backstroke", "butterfly"]

    static func severity(_ s: String?) -> Color {
        switch s { case "fix": return fix; case "watch": return watch; default: return good }
    }
}
