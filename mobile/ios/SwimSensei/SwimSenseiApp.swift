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
        Group {
            if session.restoring {
                ProgressView("Loading…").frame(maxWidth: .infinity, maxHeight: .infinity).background(PoolTiles().ignoresSafeArea())
            } else if session.user == nil {
                LoginView()
            } else {
                DeckTabs()
            }
        }
        // The deck is drawn light and the login screen deep blue whatever the phone is set to. Without this,
        // dark mode puts white titles on the light tiles.
        .preferredColorScheme(session.restoring || session.user != nil ? .light : .dark)
    }
}

/// The four tabs under a floating frosted-glass bar. Each tab keeps its own navigation stack alive,
/// so switching tabs doesn't lose your place (same as TabView).
struct DeckTabs: View {
    enum Tab: String, CaseIterable { case home = "Home", analyze = "Analyze", watch = "Watch", settings = "Settings" }
    @State private var tab: Tab = .home

    /// Space the bar covers. Every scrolling page leaves this much room at its end (see poolDeck).
    static let barHeight: CGFloat = 76

    var body: some View {
        ZStack {
            page(.home) { DashboardView() }
            page(.analyze) { AnalyzeView() }
            page(.watch) { WatchSwimsView() }
            page(.settings) { SettingsView() }
            // Only the bar stays behind the keyboard; the pages still move the field being typed in into view.
            VStack { Spacer(); FloatingTabBar(selection: $tab) }.ignoresSafeArea(.keyboard)
        }
    }

    private func page<Content: View>(_ t: Tab, @ViewBuilder _ content: () -> Content) -> some View {
        NavigationStack { content() }
            .environment(\.tabIsSelected, tab == t)
            .opacity(tab == t ? 1 : 0)
            .allowsHitTesting(tab == t)
            .accessibilityHidden(tab != t)
    }
}

private struct TabIsSelectedKey: EnvironmentKey { static let defaultValue = true }

extension EnvironmentValues {
    /// False on the tabs behind the one on screen. They stay alive, so `.task` alone wouldn't run again on return.
    var tabIsSelected: Bool {
        get { self[TabIsSelectedKey.self] }
        set { self[TabIsSelectedKey.self] = newValue }
    }
}

struct FloatingTabBar: View {
    @Binding var selection: DeckTabs.Tab

    private func icon(_ t: DeckTabs.Tab) -> String {
        switch t { case .home: return "house"; case .analyze: return "video.badge.plus"; case .watch: return "applewatch"; case .settings: return "gearshape" }
    }

    var body: some View {
        HStack(spacing: 4) {
            ForEach(DeckTabs.Tab.allCases, id: \.self) { t in
                let on = t == selection
                Button { selection = t } label: {
                    VStack(spacing: 3) {
                        Image(systemName: icon(t)).font(.system(size: 20, weight: on ? .semibold : .regular))
                        Text(t.rawValue).font(.system(size: 11, weight: .bold))
                    }
                    .frame(maxWidth: .infinity, minHeight: 50)
                    .foregroundStyle(on ? Theme.pool : Theme.ink.opacity(0.8))
                    .background(on ? Theme.pool.opacity(0.14) : .clear, in: Capsule())
                    .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(on ? .isSelected : [])
            }
        }
        .padding(6)
        .glass(cornerRadius: 32)
        .padding(.horizontal, 16)
        .padding(.bottom, 8)
    }
}

enum Theme {
    // Pool deck: tiles, deep water, lane-rope yellow. Text tones pass AA on the tiles and on glass.
    static let ink = Color(hex: 0x08202B)
    static let deep = Color(hex: 0x0A3A52)
    static let pool = Color(hex: 0x0B6BA3)
    static let poolLight = Color(hex: 0xDCEBF0)
    static let tile = Color(hex: 0xE4F2F6)
    static let lane = Color(hex: 0xFFD23F)
    static let muted = Color(hex: 0x456270)
    static let good = Color(hex: 0x10774F)
    static let watch = Color(hex: 0x9A5800)
    static let fix = Color(hex: 0xBB3328)

    /// Score bands: the ring and the score text share them.
    static func score(_ v: Double?) -> Color {
        guard let v else { return muted }
        return v >= 80 ? good : v >= 60 ? pool : Color(hex: 0xE3622B)
    }

    static func level(_ l: String?) -> Color {
        switch l { case "Expert": return good; case "Beginner": return Color(hex: 0xC24E1C); default: return pool }
    }

    static func stroke(_ s: String?) -> Color {
        switch s {
        case "freestyle": return Color(red: 0.16, green: 0.47, blue: 0.84)
        case "breaststroke": return Color(red: 0.92, green: 0.41, blue: 0.20)
        case "butterfly": return Color(red: 0.11, green: 0.69, blue: 0.48)
        // magenta, not purple: purple sits too close to the freestyle blue for colour-blind eyes
        case "backstroke": return Color(red: 0.71, green: 0.09, blue: 0.62)
        case "rest": return Color(hex: 0xC3CFD4)
        default: return .gray
        }
    }

    /// Fixed order, so a stroke keeps its place and colour everywhere.
    static let strokeOrder = ["freestyle", "breaststroke", "backstroke", "butterfly"]

    static func severity(_ s: String?) -> Color {
        switch s { case "fix": return fix; case "watch": return watch; default: return good }
    }
}

extension Color {
    init(hex: UInt32, opacity: Double = 1) {
        self.init(.sRGB, red: Double((hex >> 16) & 0xFF) / 255, green: Double((hex >> 8) & 0xFF) / 255, blue: Double(hex & 0xFF) / 255, opacity: opacity)
    }
}
