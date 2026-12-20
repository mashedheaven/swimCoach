import SwiftUI
import WatchKit

@main
struct SwimSenseiWatchApp: App {
    @StateObject private var model = WatchModel()
    @StateObject private var workout = WorkoutManager()

    var body: some Scene {
        WindowGroup {
            NavigationStack {
                if model.paired { HomeView() } else { PairingView() }
            }
            .environmentObject(model)
            .environmentObject(workout)
            .tint(.cyan)
        }
    }
}

@MainActor
final class WatchModel: ObservableObject {
    @Published var paired = TokenStore.token != nil
    @Published var summary: WatchSummary?
    @Published var error: String?
    @Published var pending = 0

    func refresh() async {
        do {
            summary = try await APIClient.shared.watchSummary()
            error = nil
        } catch APIError.unauthorized {
            unpair()
        } catch {
            self.error = error.localizedDescription
        }
        pending = await PendingUploads.shared.flush()
    }

    func paired(token: String) {
        TokenStore.token = token
        paired = true
    }

    func unpair() {
        TokenStore.token = nil
        paired = false
        summary = nil
    }

    /// "Unlink this watch": revoke the link on the server too, so the phone stops listing this watch.
    /// If the server can't be reached the watch still signs out; the phone's Watch tab can unlink it later.
    func unlink() async {
        try? await APIClient.shared.unlinkThisDevice()
        unpair()
    }
}

/// TV-style pairing: show a code, the swimmer types it into the phone or web app, the watch collects its token.
struct PairingView: View {
    @EnvironmentObject var model: WatchModel
    @State private var code: DeviceCode?
    @State private var deadline: Date?
    @State private var error: String?
    @State private var showServer = false

    var body: some View {
        ScrollView {
            VStack(spacing: 8) {
                Image(systemName: "figure.pool.swim").font(.title2).foregroundStyle(Deck.cyan)
                if let code {
                    Text("Enter this code in the SwimSensei app")
                        .font(.footnote).multilineTextAlignment(.center)
                    Text(code.code)
                        .font(.system(size: 30, weight: .semibold, design: .monospaced))
                        .minimumScaleFactor(0.6).lineLimit(1)
                        .accessibilityLabel(code.code.map(String.init).joined(separator: " "))
                    Text("Watch tab → Link a watch").font(.caption2).foregroundStyle(.secondary)
                    if let deadline {
                        TimelineView(.periodic(from: .now, by: 1)) { ctx in
                            HStack(spacing: 6) {
                                ProgressView().tint(Deck.cyan).scaleEffect(0.6).frame(width: 16, height: 16)
                                Text("Waiting · \(Fmt.duration(max(0, deadline.timeIntervalSince(ctx.date)))) left")
                            }
                            .font(.caption2).foregroundStyle(Deck.grey)
                        }
                        .padding(.top, 4)
                    }
                } else if let error {
                    Text(error).font(.footnote).foregroundStyle(.red).multilineTextAlignment(.center)
                    Button("Try again") { Task { await run() } }
                } else {
                    ProgressView("Getting a code…")
                }
                Button("Server") { showServer = true }.font(.caption2).buttonStyle(.plain).foregroundStyle(.secondary).padding(.top, 6)
            }
        }
        .navigationTitle("SwimSensei")
        .task { await run() }
        .sheet(isPresented: $showServer) { ServerSettingsView() }
    }

    private func run() async {
        error = nil
        do {
            let c = try await APIClient.shared.requestDeviceCode(platform: "apple_watch", name: WKInterfaceDevice.current().name)
            code = c
            let deadline = Date().addingTimeInterval(TimeInterval(c.expiresIn))
            self.deadline = deadline
            while Date() < deadline, !Task.isCancelled {
                try await Task.sleep(for: .seconds(Double(c.interval ?? 3)))
                let r = try await APIClient.shared.pollDeviceToken(c)
                if r.status == "linked", let t = r.token { model.paired(token: t); return }
            }
            code = nil
            error = "The code expired."
        } catch is CancellationError {
        } catch {
            code = nil
            self.error = error.localizedDescription
        }
    }
}

struct ServerSettingsView: View {
    @State private var server = AppSettings.serverURL
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        Form {
            TextField("Server", text: $server)
            Button("Save") { AppSettings.serverURL = server; dismiss() }
            Text("Your Mac's Wi-Fi address, e.g. http://192.168.1.20:5001").font(.caption2)
        }
    }
}
