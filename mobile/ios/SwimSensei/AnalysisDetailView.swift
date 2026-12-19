import SwiftUI

struct AnalysisDetailView: View {
    let videoId: Int
    var preloaded: Analysis? = nil

    @EnvironmentObject var session: Session
    @State private var a: Analysis?
    @State private var error: String?
    @State private var reanalysing: String?
    @State private var showCorrection = false
    @State private var zoomed: Frame?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if let error { ErrorBanner(message: error) }
                if let a { content(a) } else if error == nil { ProgressView().frame(maxWidth: .infinity).padding(.top, 60) }
            }
            .padding()
        }
        .navigationTitle(a?.filename ?? "Analysis")
        .navigationBarTitleDisplayMode(.inline)
        .task { if a == nil { a = preloaded }; await load() }
        .sheet(item: $zoomed) { f in FrameSheet(frame: f) }
    }

    @ViewBuilder private func content(_ a: Analysis) -> some View {
        HStack(spacing: 16) {
            ScoreRing(value: a.scores.overall)
            VStack(alignment: .leading, spacing: 6) {
                StrokeBadge(stroke: a.stroke)
                if let s = a.skillLevel { Text(s).font(.headline) }
                Text(a.feedback?.message ?? "").font(.caption).foregroundStyle(.secondary)
            }
        }

        strokeCheck(a)

        LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 10) {
            StatTile(title: "Technique", value: pct(a.scores.technique), hint: "vs expert ranges")
            StatTile(title: "Rhythm", value: pct(a.scores.consistency), hint: a.scores.consistency == nil ? "not measurable" : "consistency")
            StatTile(title: "Stroke rate", value: a.metrics?.strokeRate.map { "\(Int($0.rounded()))/min" } ?? "–",
                     hint: (a.metrics?.strokeRateSource == "watch" ? "by your watch · " : "")
                         + (a.metrics?.referenceStrokeRate.map { "experts ~\(Int($0))/min" } ?? ""))
            StatTile(title: "Normal postures", value: pct(a.scores.anomalyFree), hint: "anomaly-free frames")
        }

        if let w = a.watch, let probs = w.probabilities { watchSection(w, probs, a) }

        if let cues = a.feedback?.cues, !cues.isEmpty {
            section("What to work on") {
                ForEach(cues) { c in
                    HStack(alignment: .top, spacing: 10) {
                        Circle().fill(Theme.severity(c.severity)).frame(width: 10, height: 10).padding(.top, 5)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(c.label ?? "Tip").font(.subheadline.weight(.semibold))
                            Text(c.message ?? "").font(.callout).foregroundStyle(.secondary)
                        }
                    }
                }
            }
        } else if let s = a.feedback?.suggestions, !s.isEmpty {
            section("What to work on") { ForEach(s, id: \.self) { Label($0, systemImage: "target").font(.callout) } }
        }

        if let frames = a.frames, !frames.isEmpty {
            section("Annotated frames") {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 10) {
                        ForEach(frames) { f in
                            Button { zoomed = f } label: {
                                VStack(alignment: .leading, spacing: 4) {
                                    AsyncImage(url: APIClient.shared.mediaURL(f.url)) { img in img.resizable().scaledToFill() }
                                        placeholder: { Color(.secondarySystemBackground) }
                                        .frame(width: 160, height: 100).clipShape(RoundedRectangle(cornerRadius: 10))
                                    Text(String(format: "%.1f s%@", f.time, f.anomaly == true ? " · unusual" : ""))
                                        .font(.caption).foregroundStyle(f.anomaly == true ? Theme.watch : .secondary)
                                }
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
            }
        }

        if let drills = a.drills, !drills.isEmpty {
            section("Drills for you") {
                ForEach(drills) { d in
                    VStack(alignment: .leading, spacing: 2) {
                        Text(d.name).font(.subheadline.weight(.semibold))
                        if let f = d.focus { Text(f).font(.callout) }
                        if let r = d.reps { Text(r).font(.caption).foregroundStyle(.secondary) }
                    }
                }
            }
        }

        if let w = a.warnings, !w.isEmpty {
            section("Notes") { ForEach(w, id: \.self) { Text($0).font(.caption).foregroundStyle(.secondary) } }
        }
    }

    @ViewBuilder private func strokeCheck(_ a: Analysis) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            if let r = reanalysing {
                HStack { ProgressView(); Text(r).font(.callout) }
            } else if let c = a.confirmedStroke {
                Label("You confirmed \(c.capitalized)", systemImage: "checkmark.seal").font(.callout).foregroundStyle(Theme.good)
            } else {
                Text("Is \(a.stroke.capitalized) right? (\(Int(a.classification.confidence * 100))% confidence)").font(.callout)
                HStack {
                    Button("Yes, correct") { Task { await confirm(a.stroke) } }.buttonStyle(.borderedProminent)
                    Button("Wrong stroke?") { showCorrection = true }.buttonStyle(.bordered)
                }
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Theme.poolLight, in: RoundedRectangle(cornerRadius: 12))
        .confirmationDialog("Which stroke is it?", isPresented: $showCorrection) {
            ForEach(["freestyle", "breaststroke", "butterfly"].filter { $0 != a.stroke }, id: \.self) { s in
                Button(s.capitalized) { Task { await confirm(s) } }
            }
        } message: { Text("We'll re-analyse against the right expert reference and learn from your answer.") }
    }

    /// What a watch worn during the clip felt (its accelerometer + gyroscope), and how it changed the result.
    @ViewBuilder private func watchSection(_ w: WatchEvidence, _ probs: [String: Double], _ a: Analysis) -> some View {
        section("Your watch during this clip") {
            Text("Wrist motion says \((w.style ?? "–").capitalized)"
                 + (w.swimmingFraction.map { $0 < 0.95 ? " (swimming \(Int(($0 * 100).rounded()))% of the clip)" : "" } ?? ""))
                .font(.subheadline.weight(.semibold))
            ProbabilityBars(probabilities: probs)
            if let f = w.fused {
                Label("Video and watch combined: \(f.stroke.capitalized) \(Int((f.confidence * 100).rounded()))%",
                      systemImage: "applewatch").font(.callout)
                if let note = f.note { Text(note).font(.caption).foregroundStyle(.secondary) }
            }
            if let r = w.strokeRate {
                Text("Stroke rate \(Int(r.rounded()))/min, measured at the wrist").font(.caption).foregroundStyle(.secondary)
            }
            if w.aligned == false {
                Text("This video's time didn't line up with the swim, so this is the whole swim's average.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            if let s = w.suggests, a.confirmedStroke == nil, reanalysing == nil {
                Button("Re-analyse as \(s.capitalized)") { Task { await confirm(s) } }.buttonStyle(.borderedProminent)
            }
        }
    }

    private func section<C: View>(_ title: String, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(title).font(.headline)
            c()
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(.secondarySystemBackground), in: RoundedRectangle(cornerRadius: 14))
    }

    private func load() async {
        do { a = try await APIClient.shared.analysis(videoId); error = nil }
        catch { if a == nil { self.error = session.handle(error) } }
    }

    private func confirm(_ stroke: String) async {
        do {
            let r = try await APIClient.shared.setStroke(videoId, stroke: stroke)
            if let job = r.jobId {
                reanalysing = "Re-analysing as \(stroke)…"
                while true {
                    try await Task.sleep(for: .seconds(2))
                    let s = try await APIClient.shared.job(job)
                    if s.status == "done" { break }
                    if s.status == "error" { throw APIError.server(s.error ?? "Re-analysis failed") }
                    reanalysing = "\(s.stage ?? "Re-analysing")…"
                }
            }
            reanalysing = nil
            await load()
        } catch {
            reanalysing = nil
            self.error = session.handle(error)
        }
    }
}

private struct FrameSheet: View {
    let frame: Frame
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            AsyncImage(url: APIClient.shared.mediaURL(frame.url)) { $0.resizable().scaledToFit() } placeholder: { ProgressView() }
            Text(String(format: "t = %.1f s", frame.time)).font(.headline)
            ForEach(frame.notes ?? [], id: \.self) { Text($0).font(.callout) }
            Spacer()
        }
        .padding()
        .presentationDetents([.medium, .large])
    }
}
