import SwiftUI
import WatchKit

/// Watch palette: true black for OLED, cyan for SwimSensei, lane yellow for the clock, red for heart rate.
/// Stroke colours match the phone app's Theme.stroke, so a stroke looks the same on the wrist and the phone.
enum Deck {
    static let cyan = Color(red: 0.36, green: 0.83, blue: 0.96)
    static let yellow = Color(red: 1.0, green: 0.89, blue: 0.29)
    static let red = Color(red: 1.0, green: 0.35, blue: 0.37)
    static let green = Color(red: 0.18, green: 0.80, blue: 0.44)
    static let amber = Color(red: 1.0, green: 0.72, blue: 0.30)
    static let grey = Color(red: 0.60, green: 0.65, blue: 0.68)
    static let card = Color.white.opacity(0.10)

    static func stroke(_ s: String?) -> Color {
        switch s {
        case "freestyle": return Color(red: 0.16, green: 0.47, blue: 0.84)
        case "breaststroke": return Color(red: 0.92, green: 0.41, blue: 0.20)
        case "butterfly": return Color(red: 0.11, green: 0.69, blue: 0.48)
        case "backstroke": return Color(red: 0.71, green: 0.09, blue: 0.62)
        default: return Color(red: 0.76, green: 0.81, blue: 0.83)   // rest
        }
    }
}

/// One rounded block on the black face.
private struct DeckCard<C: View>: View {
    @ViewBuilder var content: () -> C
    var body: some View {
        VStack(alignment: .leading, spacing: 6, content: content)
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Deck.card, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
    }
}

/// The swim split into stretches of one stroke (grey = resting), read from the wrist motion on the server.
private struct StrokeBar: View {
    let segments: [MotionSegment]
    private var total: Double { max(1, (segments.last?.end ?? 0) - (segments.first?.start ?? 0)) }
    var body: some View {
        GeometryReader { geo in
            let gaps = CGFloat(max(0, segments.count - 1)) * 2
            HStack(spacing: 2) {
                ForEach(Array(segments.enumerated()), id: \.offset) { _, s in
                    Rectangle().fill(Deck.stroke(s.style == "rest" ? nil : s.style))
                        .frame(width: max(1, (geo.size.width - gaps) * CGFloat((s.end - s.start) / total)))
                }
            }
        }
        .frame(height: 12)
        .clipShape(Capsule())
        .accessibilityHidden(true)
    }
}

private struct MiniRing: View {
    let value: Double?
    var body: some View {
        ZStack {
            Circle().stroke(Color.white.opacity(0.16), lineWidth: 6)
            Circle().trim(from: 0, to: min(max((value ?? 0) / 100, 0), 1))
                .stroke(Deck.cyan, style: StrokeStyle(lineWidth: 6, lineCap: .round)).rotationEffect(.degrees(-90))
            Text(value.map { "\(Int($0.rounded()))" } ?? "–").font(.system(.title3, design: .monospaced).weight(.semibold))
        }
        .frame(width: 52, height: 52)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(value.map { "Score \(Int($0.rounded())) out of 100" } ?? "No score")
    }
}

struct HomeView: View {
    @EnvironmentObject var model: WatchModel
    @EnvironmentObject var workout: WorkoutManager
    @State private var poolLength = 25.0

    var body: some View {
        ScrollView {
            VStack(spacing: 10) {
                NavigationLink {
                    PoolSetupView(poolLength: $poolLength)
                } label: {
                    Label("Pool swim", systemImage: "figure.pool.swim")
                        .font(.headline).frame(maxWidth: .infinity, minHeight: 56)
                        .foregroundStyle(Color(red: 0, green: 0.14, blue: 0.19))
                        .background(Deck.cyan, in: Capsule())
                }
                .buttonStyle(.plain)

                if let a = model.summary?.latestAnalysis {
                    DeckCard {
                        HStack(spacing: 12) {
                            MiniRing(value: a.score)
                            VStack(alignment: .leading, spacing: 1) {
                                Text((a.stroke ?? "").capitalized).font(.headline)
                                Text(a.skillLevel ?? "").font(.footnote).foregroundStyle(Deck.grey)
                            }
                            .lineLimit(1).minimumScaleFactor(0.6)   // "Breaststroke" beside the ring on a 40 mm watch
                        }
                    }
                    if a.topCue != nil || a.drill != nil {
                        DeckCard {
                            if let cue = a.topCue { Text(cue).font(.footnote) }
                            if let d = a.drill {
                                Text("Drill: \(d.name)\(d.reps.map { " · \($0)" } ?? "")").font(.caption.weight(.bold)).foregroundStyle(Deck.cyan)
                            }
                        }
                    }
                }

                NavigationLink { WeekView() } label: {
                    DeckCard {
                        HStack {
                            Text("This week").font(.footnote.weight(.bold))
                            Spacer()
                            Text(model.summary.map { Fmt.count($0.week.sessions, "swim") } ?? "–").font(.footnote.monospacedDigit()).foregroundStyle(Deck.grey)
                            Image(systemName: "chevron.right").font(.caption2).foregroundStyle(Deck.grey)
                        }
                    }
                }
                .buttonStyle(.plain)

                if model.pending > 0 {
                    Text("\(Fmt.count(model.pending, "swim")) waiting to upload").font(.caption2).foregroundStyle(Deck.amber)
                }
                if let e = model.error { Text(e).font(.caption2).foregroundStyle(Deck.red) }
            }
        }
        .navigationTitle {
            Text("SwimSensei").foregroundStyle(Deck.cyan)
        }
        .task { await model.refresh() }
        .refreshable { await model.refresh() }
    }
}

/// The week's totals, uploads still waiting, and unlinking.
struct WeekView: View {
    @EnvironmentObject var model: WatchModel
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
            VStack(spacing: 10) {
                if let w = model.summary?.week {
                    let seconds = Int(w.durationS.rounded())
                    HStack(spacing: 6) {
                        tile("\(w.sessions)", w.sessions == 1 ? "swim" : "swims")
                        tile(String(format: "%.2f", w.distanceM / 1000), "km")
                        if seconds >= 3600 {   // without the seconds, or it's cut off on the small watches
                            tile(String(format: "%d:%02d", seconds / 3600, seconds % 3600 / 60), "hours")
                        } else {
                            tile(Fmt.duration(w.durationS), "min")
                        }
                    }
                    .fixedSize(horizontal: false, vertical: true)   // all as tall as the tallest
                }
                if model.pending > 0 {
                    Label("\(Fmt.count(model.pending, "swim")) waiting to upload", systemImage: "arrow.up.circle")
                        .font(.caption).foregroundStyle(Deck.amber)
                        .padding(12).frame(maxWidth: .infinity, alignment: .leading)
                        .background(Deck.amber.opacity(0.16), in: RoundedRectangle(cornerRadius: 20, style: .continuous))
                }
                Button(role: .destructive) { Task { await model.unlink() } } label: {
                    Text("Unlink this watch").font(.footnote.weight(.bold)).frame(maxWidth: .infinity, minHeight: 44)
                }
                .tint(Deck.red)
            }
        }
        .navigationTitle("This week")
        .refreshable { await model.refresh() }
        // Unlinked, here or from the phone: go back, where the pairing code now is.
        .onChange(of: model.paired) { _, paired in if !paired { dismiss() } }
    }

    private func tile(_ v: String, _ unit: String) -> some View {
        VStack(spacing: 2) {
            Text(v).font(.system(.title3, design: .monospaced).weight(.semibold)).minimumScaleFactor(0.5).lineLimit(1)
            Text(unit).font(.caption2).foregroundStyle(Deck.grey)
        }
        .padding(.horizontal, 4).padding(.vertical, 10)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Deck.card, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
    }
}

struct PoolSetupView: View {
    @Binding var poolLength: Double
    @EnvironmentObject var workout: WorkoutManager
    @Environment(\.dismiss) private var dismiss
    @State private var started = false

    var body: some View {
        VStack(spacing: 10) {
            Picker("Pool length", selection: $poolLength) {
                Text("25 m").tag(25.0)
                Text("50 m").tag(50.0)
                Text("25 yd").tag(22.86)
                Text("33⅓ m").tag(33.33)
            }
            .labelsHidden()
            .font(.system(.title3, design: .monospaced))
            .frame(minHeight: 30, maxHeight: 80)   // makes room for an error message
            Button {
                Task { await workout.start(poolLength: poolLength); started = workout.phase == .running }
            } label: {
                Label("Start", systemImage: "play.fill").font(.headline).frame(maxWidth: .infinity, minHeight: 44)
            }
            .tint(Deck.green)
            if let e = workout.error {
                Text(e).font(.caption2).foregroundStyle(Deck.red).multilineTextAlignment(.center)
                    .minimumScaleFactor(0.8).layoutPriority(1)
            }
        }
        .navigationTitle("Pool length")
        .navigationDestination(isPresented: $started) { LiveWorkoutView() }
        .onChange(of: started) { _, showing in
            // Done on the swim summary pops back here; carry on to the home screen.
            if !showing && workout.phase == .finished { dismiss() }
        }
    }
}

struct LiveWorkoutView: View {
    @EnvironmentObject var workout: WorkoutManager
    @EnvironmentObject var model: WatchModel

    var body: some View {
        Group {
            if workout.phase == .finished, let r = workout.lastResult {
                SwimSummaryView(session: r)
            } else {
                TabView {
                    metrics
                    controls
                }
                .tabViewStyle(.verticalPage)
            }
        }
        .navigationBarBackButtonHidden()   // End and Done lead out; leaving while it's being saved would allow a second swim
    }

    private var metrics: some View {
        TimelineView(.periodic(from: .now, by: 1)) { _ in
            VStack(alignment: .leading, spacing: 2) {
                HStack {
                    // Water lock is switched on when the swim starts (WorkoutManager.start); turn the crown to unlock.
                    if WKInterfaceDevice.current().isWaterLockEnabled { Label("Water lock", systemImage: "drop.fill").labelStyle(.titleAndIcon) }
                    Spacer()
                    if let style = workout.laps.last?.style { Text(style.capitalized) }
                }
                .font(.caption2.weight(.bold)).foregroundStyle(Deck.cyan)
                .padding(.trailing, 12)   // clear of the page dots
                Text(Fmt.duration(workout.elapsed)).font(.system(size: 40, weight: .semibold, design: .monospaced)).foregroundStyle(Deck.yellow)
                    .minimumScaleFactor(0.6).lineLimit(1)
                Text(Fmt.distance(workout.distance)).font(.system(.title3, design: .monospaced).weight(.semibold))
                Text("\(Fmt.count(workout.laps.count, "lap")) · \(Fmt.count(Int(workout.strokes), "stroke"))").font(.footnote)
                Label(workout.heartRate > 0 ? "\(Int(workout.heartRate.rounded())) bpm" : "– bpm", systemImage: "heart.fill")
                    .font(.footnote.monospacedDigit()).foregroundStyle(Deck.red)
                if workout.phase == .paused { Text("Paused").font(.caption.weight(.bold)).foregroundStyle(Deck.amber) }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private var controls: some View {
        VStack(spacing: 8) {
            TimelineView(.periodic(from: .now, by: 1)) { _ in
                Text(Fmt.duration(workout.elapsed)).font(.system(.headline, design: .monospaced)).foregroundStyle(Deck.yellow)
            }
            if workout.phase == .saving {
                ProgressView("Saving…")
            } else {
                HStack(spacing: 10) {
                    bigButton(workout.phase == .paused ? "Resume" : "Pause", workout.phase == .paused ? "play.fill" : "pause.fill",
                              workout.phase == .paused ? Deck.green : Deck.yellow) {
                        workout.phase == .paused ? workout.resume() : workout.pause()
                    }
                    bigButton("End", "xmark", Deck.red) { Task { await workout.end(); await model.refresh() } }
                }
            }
        }
    }

    private func bigButton(_ title: String, _ icon: String, _ tint: Color, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            VStack(spacing: 6) {
                Image(systemName: icon).font(.title2.weight(.bold)).foregroundStyle(tint)
                    .frame(maxWidth: .infinity, minHeight: 64)
                    .background(tint.opacity(0.25), in: RoundedRectangle(cornerRadius: 24, style: .continuous))
                Text(title).font(.footnote.weight(.bold))
            }
        }
        .buttonStyle(.plain)
    }
}

struct SwimSummaryView: View {
    let session: SwimSession
    @EnvironmentObject var model: WatchModel
    @EnvironmentObject var workout: WorkoutManager
    @Environment(\.dismiss) private var dismiss

    // Built outside `body`: inline, these were too much for Xcode 16's type checker.
    /// "24 laps · 18 strokes/lap"
    private var lapsLine: String {
        let laps = session.laps ?? 0
        guard laps > 0, let strokes = session.strokes else { return Fmt.count(laps, "lap") }
        let perLap = Int((Double(strokes) / Double(laps)).rounded())
        return "\(Fmt.count(laps, "lap")) · \(perLap) strokes/lap"
    }

    /// "Stroke: Freestyle · 31/min"
    private func strokeLine(_ m: MotionSummary) -> String {
        var parts: [String] = []
        if let style = m.style ?? session.strokeStyle { parts.append("Stroke: \(style.capitalized)") }
        if let rate = m.strokeRate { parts.append("\(Int(rate.rounded()))/min") }
        return parts.joined(separator: " · ")
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 8) {
                Text("Swim saved").font(.title3.weight(.bold)).foregroundStyle(Deck.green)
                Text(Fmt.distance(session.distanceM)).font(.system(.title2, design: .monospaced).weight(.semibold))
                Text(Fmt.duration(session.durationS)).font(.system(.headline, design: .monospaced)).foregroundStyle(Deck.grey)
                VStack(alignment: .leading, spacing: 2) {
                    if let d = session.distanceM, d > 0 { Text("Pace \(Fmt.pace(session.durationS / d * 100))") }
                    Text(lapsLine)
                    if let hr = session.avgHr { Text("Avg HR \(Int(hr.rounded())) bpm").foregroundStyle(Deck.red) }
                }
                .font(.footnote)
                // read from the wrist's accelerometer + gyroscope on the server (sensing/wrist_motion.py)
                if let m = workout.uploaded?.motion {
                    if let segs = m.segments, !segs.isEmpty { StrokeBar(segments: segs).padding(.top, 4) }
                    Text(strokeLine(m)).font(.caption2).foregroundStyle(Deck.grey)
                } else if let st = session.strokeStyle {
                    Text("Stroke: \(st.capitalized)").font(.caption2).foregroundStyle(Deck.grey)
                }
                if let e = workout.error { Text(e).font(.caption2).foregroundStyle(Deck.amber) }
                HStack {
                    Label(model.pending > 0 ? "Uploads when online" : "Synced", systemImage: model.pending > 0 ? "arrow.up.circle" : "checkmark")
                        .font(.caption2).foregroundStyle(model.pending > 0 ? Deck.amber : Deck.green)
                    Spacer()
                    Button("Done") { workout.error = nil; dismiss() }.font(.footnote.weight(.bold))
                }
                .padding(.top, 4)
            }
        }
    }
}
