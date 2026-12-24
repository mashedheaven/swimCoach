import SwiftUI

struct DashboardView: View {
    @EnvironmentObject var session: Session
    @State private var rows: [HistoryRow] = []
    @State private var summary: WatchSummary?
    @State private var error: String?
    @State private var loading = true

    private var latest: HistoryRow? { rows.last }
    private var scored: [Double] { rows.compactMap(\.score) }

    var body: some View {
        List {
            Group {
                if let error { ErrorBanner(message: error).listRowSeparator(.hidden) }
                Section {
                    HStack(spacing: 16) {
                        ScoreRing(value: latest?.score, size: 96)
                        VStack(alignment: .leading, spacing: 6) {
                            Text("Hi \(session.user?.name ?? "swimmer")").font(.title3.bold())
                            if let latest {
                                HStack { StrokeBadge(stroke: latest.confirmedStroke ?? latest.stroke); Text(latest.skillLevel ?? "").font(.caption).foregroundStyle(.secondary) }
                                Text("Latest analysis · \(Fmt.date(latest.uploadTime))").font(.caption).foregroundStyle(.secondary)
                            } else if !loading {
                                Text("Analyse your first swim to get a score.").font(.callout).foregroundStyle(.secondary)
                            }
                        }
                    }
                    .padding(.vertical, 4)
                    HStack(spacing: 10) {
                        StatTile(title: "Sessions", value: "\(rows.count)")
                        StatTile(title: "Average", value: scored.isEmpty ? "–" : pct(scored.reduce(0, +) / Double(scored.count)))
                        StatTile(title: "Watch swims", value: summary.map { "\($0.week.sessions)" } ?? "–", hint: "this week")
                    }
                    .fixedSize(horizontal: false, vertical: true)
                    .listRowInsets(EdgeInsets(top: 8, leading: 16, bottom: 8, trailing: 16))
                }
                if let cue = summary?.latestAnalysis?.topCue {
                    Section("Focus for your next swim") {
                        Label(cue, systemImage: "target").font(.callout)
                        if let d = summary?.latestAnalysis?.drill {
                            Label("\(d.name)\(d.reps.map { " · \($0)" } ?? "")", systemImage: "figure.pool.swim").font(.callout)
                        }
                    }
                }
                Section("Analyses") {
                    if rows.isEmpty && !loading {
                        NavigationLink("Analyse a swim video") { AnalyzeView() }
                    }
                    ForEach(rows.reversed()) { r in
                        NavigationLink(value: r.videoId) {
                            HStack {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(r.filename ?? "Video \(r.videoId)").lineLimit(1)
                                    HStack { StrokeBadge(stroke: r.confirmedStroke ?? r.stroke); Text(Fmt.date(r.uploadTime)).font(.caption).foregroundStyle(.secondary) }
                                }
                                Spacer()
                                Text(pct(r.score)).font(.system(.title3, design: .monospaced).weight(.semibold)).foregroundStyle(Theme.score(r.score))
                            }
                        }
                    }
                    .onDelete { idx in
                        let items = idx.map { Array(rows.reversed())[$0] }
                        Task {
                            for r in items { try? await APIClient.shared.deleteVideo(r.videoId) }
                            await load()
                        }
                    }
                }
            }
            .listRowBackground(GlassRow())
        }
        .poolDeck()
        .navigationTitle("SwimSensei")
        .navigationDestination(for: Int.self) { AnalysisDetailView(videoId: $0) }
        .overlay { if loading && rows.isEmpty { ProgressView() } }
        .refreshable { await load() }
        .task { await load() }   // again each time you come back to the tab
    }

    private func load() async {
        defer { loading = false }
        do {
            async let h = APIClient.shared.history()
            async let s = APIClient.shared.watchSummary()
            rows = try await h
            summary = try? await s
            error = nil
        } catch {
            if !Task.isCancelled { self.error = session.handle(error) }   // cancelled = you switched tabs
        }
    }
}
