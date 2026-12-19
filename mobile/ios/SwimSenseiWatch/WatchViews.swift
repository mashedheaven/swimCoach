import SwiftUI

struct HomeView: View {
    @EnvironmentObject var model: WatchModel
    @EnvironmentObject var workout: WorkoutManager
    @State private var poolLength = 25.0

    var body: some View {
        List {
            Section {
                NavigationLink {
                    PoolSetupView(poolLength: $poolLength)
                } label: {
                    Label("Pool swim", systemImage: "figure.pool.swim").font(.headline)
                }
                .listItemTint(.cyan)
            }

            if let a = model.summary?.latestAnalysis {
                Section("Last video analysis") {
                    HStack {
                        Text(a.score.map { "\(Int($0))" } ?? "–").font(.system(.title, design: .rounded).bold()).foregroundStyle(.cyan)
                        VStack(alignment: .leading) {
                            Text((a.stroke ?? "").capitalized).font(.footnote.weight(.semibold))
                            Text(a.skillLevel ?? "").font(.caption2).foregroundStyle(.secondary)
                        }
                    }
                    if let cue = a.topCue { Text(cue).font(.caption) }
                    if let d = a.drill {
                        VStack(alignment: .leading) {
                            Text("Drill: \(d.name)").font(.caption.weight(.semibold))
                            if let r = d.reps { Text(r).font(.caption2).foregroundStyle(.secondary) }
                        }
                    }
                }
            }

            if let w = model.summary?.week {
                Section("This week") {
                    LabeledContent("Swims", value: "\(w.sessions)")
                    LabeledContent("Distance", value: Fmt.distance(w.distanceM))
                    LabeledContent("Time", value: Fmt.duration(w.durationS))
                }
            }

            if model.pending > 0 {
                Text("\(Fmt.count(model.pending, "swim")) waiting to upload").font(.caption2).foregroundStyle(.orange)
            }
            if let e = model.error { Text(e).font(.caption2).foregroundStyle(.red) }

            Section {
                Button("Unlink this watch", role: .destructive) { Task { await model.unlink() } }.font(.caption)
            }
        }
        .navigationTitle("SwimSensei")
        .task { await model.refresh() }
        .refreshable { await model.refresh() }
    }
}

struct PoolSetupView: View {
    @Binding var poolLength: Double
    @EnvironmentObject var workout: WorkoutManager
    @Environment(\.dismiss) private var dismiss
    @State private var started = false

    var body: some View {
        VStack(spacing: 10) {
            Text("Pool length").font(.footnote).foregroundStyle(.secondary)
            Picker("Pool length", selection: $poolLength) {
                Text("25 m").tag(25.0)
                Text("50 m").tag(50.0)
                Text("25 yd").tag(22.86)
                Text("33⅓ m").tag(33.33)
            }
            .labelsHidden()
            .frame(height: 70)
            Button {
                Task { await workout.start(poolLength: poolLength); started = workout.phase == .running }
            } label: {
                Label("Start", systemImage: "play.fill").frame(maxWidth: .infinity)
            }
            .tint(.green)
            if let e = workout.error { Text(e).font(.caption2).foregroundStyle(.red) }
        }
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
        .navigationBarBackButtonHidden(workout.phase == .running || workout.phase == .paused)
    }

    private var metrics: some View {
        TimelineView(.periodic(from: .now, by: 1)) { _ in
            VStack(alignment: .leading, spacing: 2) {
                Text(Fmt.duration(workout.elapsed)).font(.system(.title, design: .rounded).monospacedDigit()).foregroundStyle(.yellow)
                Text(Fmt.distance(workout.distance)).font(.title3.monospacedDigit())
                Text("\(Fmt.count(workout.laps.count, "lap")) · \(Fmt.count(Int(workout.strokes), "stroke"))").font(.footnote)
                Text(workout.heartRate > 0 ? "\(Int(workout.heartRate.rounded())) bpm" : "– bpm").font(.footnote).foregroundStyle(.red)
                if let style = workout.laps.last?.style { Text(style.capitalized).font(.caption2).foregroundStyle(.cyan) }
                if workout.phase == .paused { Text("Paused").font(.caption).foregroundStyle(.orange) }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private var controls: some View {
        VStack(spacing: 10) {
            if workout.phase == .saving {
                ProgressView("Saving…")
            } else {
                Button { workout.phase == .paused ? workout.resume() : workout.pause() } label: {
                    Label(workout.phase == .paused ? "Resume" : "Pause", systemImage: workout.phase == .paused ? "play.fill" : "pause.fill")
                }
                .tint(.yellow)
                Button { Task { await workout.end(); await model.refresh() } } label: {
                    Label("End", systemImage: "xmark")
                }
                .tint(.red)
            }
        }
    }
}

struct SwimSummaryView: View {
    let session: SwimSession
    @EnvironmentObject var model: WatchModel
    @EnvironmentObject var workout: WorkoutManager
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        List {
            LabeledContent("Distance", value: Fmt.distance(session.distanceM))
            LabeledContent("Time", value: Fmt.duration(session.durationS))
            if let d = session.distanceM, d > 0 { LabeledContent("Pace", value: Fmt.pace(session.durationS / d * 100)) }
            LabeledContent("Laps", value: "\(session.laps ?? 0)")
            if let s = session.strokes, let l = session.laps, l > 0 { LabeledContent("Strokes/lap", value: "\(Int((Double(s) / Double(l)).rounded()))") }
            if let hr = session.avgHr { LabeledContent("Avg HR", value: "\(Int(hr.rounded()))") }
            if let st = session.strokeStyle { LabeledContent("Stroke", value: st.capitalized) }
            // read from the wrist's accelerometer + gyroscope on the server (sensing/wrist_motion.py)
            if let m = workout.uploaded?.motion, let style = m.style {
                LabeledContent("Wrist motion", value: style.capitalized)
                if let r = m.strokeRate { LabeledContent("Stroke rate", value: "\(Int(r.rounded()))/min") }
            }
            Text(model.pending > 0 ? "Will upload when online" : "Synced to SwimSensei").font(.caption2).foregroundStyle(.secondary)
            Button("Done") { dismiss() }
        }
        .navigationTitle("Swim")
    }
}
