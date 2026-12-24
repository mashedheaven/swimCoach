import SwiftUI

struct SettingsView: View {
    @EnvironmentObject var session: Session
    @State private var server = AppSettings.serverURL
    @State private var status: String?

    var body: some View {
        Form {
            Group {
                Section("Account") {
                    LabeledContent("Name", value: session.user?.name ?? "")
                    LabeledContent("Email", value: session.user?.email ?? "")
                    Button("Log out", role: .destructive) { session.logout() }
                }
                Section {
                    TextField("Server", text: $server)
                        .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                    Button("Save and test") {
                        AppSettings.serverURL = server
                        Task {
                            do { _ = try await APIClient.shared.me(); status = "Connected" }
                            catch { status = error.localizedDescription }
                        }
                    }
                    if let status { Text(status).font(.caption).foregroundStyle(.secondary) }
                } header: { Text("Server") } footer: {
                    Text("Run the SwimSensei backend on your Mac (./run_local.sh) and use its Wi-Fi address, e.g. http://192.168.1.20:5001.")
                }
                Section("About") {
                    Text("Feedback supplements, never replaces, a qualified coach. It is not medical advice.").font(.caption)
                }
            }
            .listRowBackground(GlassRow())
        }
        .poolDeck()
        .navigationTitle("Settings")
    }
}
