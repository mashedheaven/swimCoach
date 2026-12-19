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
            Form {
                Section {
                    VStack(spacing: 6) {
                        Image(systemName: "figure.pool.swim").font(.system(size: 44)).foregroundStyle(Theme.pool)
                        Text("SwimSensei").font(.largeTitle.bold())
                        Text("Your AI swim coach").foregroundStyle(.secondary)
                    }
                    .frame(maxWidth: .infinity)
                    .listRowBackground(Color.clear)
                }
                Picker("", selection: $signingUp) {
                    Text("Log in").tag(false)
                    Text("Sign up").tag(true)
                }
                .pickerStyle(.segmented)
                .listRowBackground(Color.clear)

                Section {
                    if signingUp { TextField("Name", text: $name).textContentType(.name) }
                    TextField("Email", text: $email)
                        .textContentType(.emailAddress).keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                    SecureField("Password", text: $password).textContentType(signingUp ? .newPassword : .password)
                }
                if let error { Section { ErrorBanner(message: error) } }
                Section {
                    Button {
                        Task { await submit() }
                    } label: {
                        HStack { Spacer(); if busy { ProgressView() } else { Text(signingUp ? "Create account" : "Log in").bold() }; Spacer() }
                    }
                    .disabled(busy || email.isEmpty || password.isEmpty || (signingUp && name.isEmpty))
                }
                Section {
                    DisclosureGroup("Server", isExpanded: $showServer) {
                        TextField("http://192.168.1.20:5001", text: $server)
                            .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                            .onSubmit { AppSettings.serverURL = server }
                        Text("Your Mac's address on Wi-Fi, port 5001. The simulator can use http://localhost:5001.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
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
