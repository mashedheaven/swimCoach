import SwiftUI

/// Swims recorded on a paired watch, plus pairing.
struct WatchSwimsView: View {
    @EnvironmentObject var session: Session
    @Environment(\.tabIsSelected) private var tabIsSelected
    @State private var sessions: [SwimSession] = []
    @State private var devices: [LinkedDevice] = []
    @State private var code = ""
    @State private var linking = false
    @State private var message: String?
    @State private var error: String?

    var body: some View {
        List {
            Group {
                Section {
                    HStack {
                        TextField("6-character code", text: $code)
                            .textInputAutocapitalization(.characters).autocorrectionDisabled()
                            .font(.title3.monospaced())
                        Button(linking ? "Linking…" : "Link") { Task { await link() } }
                            .buttonStyle(.borderedProminent)
                            .disabled(code.filter { $0.isLetter || $0.isNumber }.count != 6 || linking)
                    }
                    if let message { Label(message, systemImage: "checkmark.circle").foregroundStyle(Theme.good).font(.callout) }
                    if let error { ErrorBanner(message: error) }
                } header: { Text("Link a watch") } footer: {
                    Text("Open SwimSensei on your Apple Watch or Wear OS watch. It shows a 6-character code; enter it here. Swims you record on the watch appear below.")
                }

                if !devices.isEmpty {
                    Section("Linked devices") {
                        ForEach(devices) { d in
                            VStack(alignment: .leading) {
                                Label(d.name ?? "Watch", systemImage: d.platform == "wear_os" ? "applewatch.side.right" : "applewatch")
                                Text("Last seen \(Fmt.date(d.lastSeen ?? d.linkedAt))").font(.caption).foregroundStyle(.secondary)
                            }
                        }
                        .onDelete { idx in
                            let ids = idx.map { devices[$0].id }
                            Task { for id in ids { try? await APIClient.shared.unlinkDevice(id) }; await load() }
                        }
                    }
                }

                Section("Watch swims") {
                    if sessions.isEmpty {
                        Text("No watch swims yet. Start a pool swim in SwimSensei on your watch.").font(.callout).foregroundStyle(.secondary)
                    }
                    ForEach(sessions) { s in
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text(Fmt.date(s.startedAt)).font(.subheadline.weight(.semibold))
                                Spacer()
                                if let st = s.strokeStyle ?? s.motionStyle { StrokeBadge(stroke: st) }
                            }
                            HStack(spacing: 14) {
                                metric("Distance", Fmt.distance(s.distanceM))
                                metric("Time", Fmt.duration(s.durationS))
                                metric("Pace", Fmt.pace(s.pacePer100mS))
                            }
                            HStack(spacing: 14) {
                                metric("Laps", s.laps.map(String.init) ?? "–")
                                metric("Strokes/lap", s.strokesPerLap.map { String(format: "%.0f", $0) } ?? "–")
                                metric("Avg HR", s.avgHr.map { "\(Int($0.rounded())) bpm" } ?? "–")
                            }
                            // second-by-second strokes and stroke rate from the watch's accelerometer + gyroscope
                            if let m = s.motion, let segs = m.segments, !segs.isEmpty {
                                StrokeTimeline(segments: segs, timeByStyle: m.timeS).padding(.top, 2)
                                if let r = m.strokeRate {
                                    Text("Stroke rate \(Int(r.rounded()))/min · from wrist motion").font(.caption).foregroundStyle(.secondary)
                                }
                            }
                        }
                        .padding(.vertical, 4)
                    }
                    .onDelete { idx in   // removes the swim and its motion recording from the server
                        let ids = idx.compactMap { sessions[$0].serverId }
                        Task { for id in ids { try? await APIClient.shared.deleteSwim(id) }; await load() }
                    }
                }
            }
            .listRowBackground(GlassRow())
        }
        .poolDeck()
        .navigationTitle("Watch")
        .refreshable { await load() }
        .task(id: tabIsSelected) { if tabIsSelected { await load() } }
    }

    private func metric(_ t: String, _ v: String) -> some View {
        VStack(alignment: .leading) {
            Text(t).font(.caption2).foregroundStyle(.secondary)
            Text(v).font(.callout).monospacedDigit()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func load() async {
        do {
            async let s = APIClient.shared.swimSessions()
            async let d = APIClient.shared.devices()
            sessions = try await s
            devices = try await d
            error = nil
        } catch {
            if !Task.isCancelled { self.error = session.handle(error) }   // cancelled = you switched tabs
        }
    }

    private func link() async {
        linking = true; error = nil; message = nil
        defer { linking = false }
        do {
            try await APIClient.shared.linkDevice(code: code)
            message = "Watch linked. It will finish signing in within a few seconds."
            code = ""
            await load()
        } catch { self.error = session.handle(error) }
    }
}
