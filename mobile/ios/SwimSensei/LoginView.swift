import SwiftUI

struct LoginView: View {
    @EnvironmentObject var session: Session
    @State private var signingUp = false
    @State private var name = ""
    @State private var email = ""
    @State private var password = ""
    @State private var busy = false
    @State private var error: String?
    @State private var showServer = false
    @State private var server = AppSettings.serverURL

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 18) {
                    VStack(spacing: 8) {
                        RoundedRectangle(cornerRadius: 26, style: .continuous).fill(Theme.lane)
                            .frame(width: 84, height: 84)
                            .overlay(Image(systemName: "figure.pool.swim").font(.system(size: 44, weight: .semibold)).foregroundStyle(Theme.ink))
                            .accessibilityHidden(true)
                        Text("SwimSensei").font(.system(size: 38, weight: .heavy, design: .rounded)).foregroundStyle(.white).padding(.top, 12)
                        Text("Your AI swim coach").font(.body).foregroundStyle(Color(hex: 0xBFDCE8))
                    }
                    .padding(.top, 40)
                    LaneRope(floats: 16, height: 5).padding(.horizontal, 40)

                    Picker("", selection: $signingUp) {
                        Text("Log in").tag(false)
                        Text("Sign up").tag(true)
                    }
                    .pickerStyle(.segmented)
                    .padding(4)
                    .glass(cornerRadius: 20, dark: true)

                    VStack(alignment: .leading, spacing: 14) {
                        if signingUp { field("Name") { TextField("", text: $name).textContentType(.name) } }
                        field("Email") {
                            TextField("", text: $email)
                                .textContentType(.emailAddress).keyboardType(.emailAddress)
                                .textInputAutocapitalization(.never).autocorrectionDisabled()
                        }
                        field("Password") { SecureField("", text: $password).textContentType(signingUp ? .newPassword : .password) }
                    }
                    .padding(18)
                    // Nearly solid: frosted glass turns grey over the deep end, too dark for the labels.
                    .background(.white.opacity(0.92), in: RoundedRectangle(cornerRadius: 24, style: .continuous))

                    if let error { ErrorBanner(message: error) }

                    Button {
                        Task { await submit() }
                    } label: {
                        HStack { if busy { ProgressView().tint(Theme.ink) } else { Text(signingUp ? "Create account" : "Log in") } }
                            .font(.headline).frame(maxWidth: .infinity, minHeight: 54)
                            .foregroundStyle(Theme.ink)
                            .background(Theme.lane, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                    }
                    .disabled(busy || email.isEmpty || password.isEmpty || (signingUp && name.isEmpty))
                    .opacity(busy || email.isEmpty || password.isEmpty || (signingUp && name.isEmpty) ? 0.6 : 1)

                    DisclosureGroup(isExpanded: $showServer) {
                        VStack(alignment: .leading, spacing: 6) {
                            TextField("http://192.168.1.20:5001", text: $server)
                                .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                                .padding(12).background(.white, in: RoundedRectangle(cornerRadius: 12)).foregroundStyle(Theme.ink)
                                .environment(\.colorScheme, .light)   // dark mode's placeholder is white, unreadable here
                                .onSubmit { AppSettings.serverURL = server }
                            Text("Your Mac's address on Wi-Fi, port 5001. The simulator can use http://localhost:5001.")
                                .font(.caption).foregroundStyle(Color(hex: 0xBFDCE8))
                        }
                        .padding(.top, 8)
                    } label: {
                        Label("Server", systemImage: "server.rack").font(.headline).foregroundStyle(.white)
                    }
                    .tint(Color(hex: 0xBFDCE8))
                    .padding(.horizontal, 16).padding(.vertical, 14)
                    .glass(cornerRadius: 18, dark: true)
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 32)
            }
            .background { PoolTiles(deep: true).ignoresSafeArea() }
        }
    }

    private func field<F: View>(_ label: String, @ViewBuilder _ input: () -> F) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(label).font(.subheadline.weight(.bold)).foregroundStyle(Theme.deep)
            input()
                .padding(.horizontal, 14).frame(minHeight: 48)
                .background(.white, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).strokeBorder(Color(hex: 0xC9DFE6)))
                .foregroundStyle(Theme.ink)
                .accessibilityLabel(label)
        }
    }

    private func submit() async {
        AppSettings.serverURL = server
        busy = true; error = nil
        defer { busy = false }
        do {
            if signingUp { try await session.signup(name: name, email: email, password: password) }
            else { try await session.login(email: email, password: password) }
        } catch {
            self.error = error.localizedDescription
        }
    }
}
