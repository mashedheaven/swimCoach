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
        .background { PoolTiles().ignoresSafeArea() }
        .foregroundStyle(Theme.ink)
        .navigationTitle(a?.filename ?? "Analysis")
        .navigationBarTitleDisplayMode(.inline)
        .task { if a == nil { a = preloaded }; await load() }
        .sheet(item: $zoomed) { f in FrameSheet(frame: f) }
    }

    @ViewBuilder private func content(_ a: Analysis) -> some View {
        // Score card: ring, the stroke as the headline, level and how sure the classifier is.
        VStack(spacing: 10) {
            ScoreRing(value: a.scores.overall, size: 150)
            Text(a.stroke.capitalized).font(.system(size: 30, weight: .heavy, design: .rounded))
            HStack(spacing: 8) {
                if let s = a.skillLevel { LevelBadge(level: s) }
                Text("\(Int((a.classification.confidence * 100).rounded()))%\(a.watch?.fused != nil ? " · video + watch" : "")")
                    .font(.footnote).foregroundStyle(Theme.muted)
            }
            if let m = a.feedback?.message, !m.isEmpty {
                Text(m).font(.subheadline).foregroundStyle(Color(hex: 0x22404C)).multilineTextAlignment(.center)
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity)
        .glass(cornerRadius: 28)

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
            section("Coaching") {
                ForEach(Array(cues.enumerated()), id: \.element.id) { i, c in
                    HStack(alignment: .top, spacing: 12) {
                        Text("\(i + 1)").font(.system(.caption, design: .monospaced).weight(.semibold)).foregroundStyle(.white)
                            .frame(width: 28, height: 28).background(Theme.pool, in: Circle())
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 8) {
                                Text(c.label ?? "Tip").font(.subheadline.weight(.bold))
                                SeverityChip(severity: c.severity)
                            }
                            Text(c.message ?? "").font(.callout).foregroundStyle(Color(hex: 0x22404C))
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
                                        placeholder: { SkeletonBlock(cornerRadius: 0) }
                                        .frame(width: 200, height: 112).clipped()
                                    Text(String(format: "%.1f s%@", f.time, f.anomaly == true ? " · unusual" : ""))
                                        .font(.system(.caption, design: .monospaced).weight(.semibold))
                                        .foregroundStyle(f.anomaly == true ? Theme.watch : Theme.ink)
                                        .padding(.horizontal, 10).padding(.bottom, 8)
                                }
                            }
                            .background(.white)
                            .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
                            .buttonStyle(.plain)
                        }
                    }
                }
            }
        }

        if let drills = a.drills, !drills.isEmpty {
            section("Drills for you") {
                ForEach(drills) { d in
                    HStack(spacing: 12) {
                        Image(systemName: "figure.pool.swim").foregroundStyle(Theme.pool).accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(d.name).font(.subheadline.weight(.bold))
                            Text([d.focus, d.reps].compactMap { $0 }.joined(separator: " · ")).font(.footnote).foregroundStyle(Theme.muted)
                        }
                    }
                }
            }
        }

        if let w = a.warnings, !w.isEmpty {
            section("Notes") { ForEach(w, id: \.self) { Text($0).font(.footnote).foregroundStyle(Theme.muted) } }
        }
    }

    @ViewBuilder private func strokeCheck(_ a: Analysis) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            if let r = reanalysing {
                HStack { ProgressView(); Text(r).font(.callout) }
            } else if let c = a.confirmedStroke {
                Label("You confirmed \(c.capitalized)", systemImage: "checkmark.seal").font(.callout.weight(.semibold)).foregroundStyle(Theme.good)
            } else {
                Text("Is **\(a.stroke.capitalized)** right? (\(Int(a.classification.confidence * 100))% confidence)").font(.callout)
                HStack(spacing: 8) {
                    Button { Task { await confirm(a.stroke) } } label: { Text("Yes, correct").frame(maxWidth: .infinity, minHeight: 36) }
                        .buttonStyle(.borderedProminent).buttonBorderShape(.roundedRectangle(radius: 14))
                    Button { showCorrection = true } label: { Text("Wrong stroke?").frame(maxWidth: .infinity, minHeight: 36) }
                        .buttonStyle(.bordered).buttonBorderShape(.roundedRectangle(radius: 14)).tint(Theme.ink)
                }
            }
        }
        .padding(.horizontal, 16).padding(.vertical, 14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glass(cornerRadius: 22)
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

    /// Small caps label over a glass group, like the grouped lists on the other tabs.
    private func section<C: View>(_ title: String, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title.uppercased()).font(.caption.weight(.bold)).tracking(0.7).foregroundStyle(Theme.muted).padding(.horizontal, 6)
            VStack(alignment: .leading, spacing: 12) { c() }
                .padding(.horizontal, 16).padding(.vertical, 14)
                .frame(maxWidth: .infinity, alignment: .leading)
                .glass(cornerRadius: 22)
        }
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
