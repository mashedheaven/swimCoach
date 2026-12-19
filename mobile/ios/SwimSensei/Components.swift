import SwiftUI

struct ScoreRing: View {
    let value: Double?
    var size: CGFloat = 120

    var body: some View {
        ZStack {
            Circle().stroke(Theme.poolLight, lineWidth: size * 0.09)
            if let value {
                Circle()
                    .trim(from: 0, to: min(max(value / 100, 0), 1))
                    .stroke(Theme.pool, style: StrokeStyle(lineWidth: size * 0.09, lineCap: .round))
                    .rotationEffect(.degrees(-90))
                VStack(spacing: 0) {
                    Text("\(Int(value.rounded()))").font(.system(size: size * 0.3, weight: .bold, design: .rounded))
                    Text("/ 100").font(.caption).foregroundStyle(.secondary)
                }
            } else {
                Text("No score").font(.caption).foregroundStyle(.secondary)
            }
        }
        .frame(width: size, height: size)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(value.map { "Score \(Int($0)) out of 100" } ?? "No technique score")
    }
}

struct StatTile: View {
    let title: String
    let value: String
    var hint: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            Text(value).font(.title3.weight(.semibold)).monospacedDigit()
            if let hint { Text(hint).font(.caption2).foregroundStyle(.secondary) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(Color(.secondarySystemBackground), in: RoundedRectangle(cornerRadius: 12))
    }
}

struct StrokeBadge: View {
    let stroke: String?
    var body: some View {
        Text((stroke ?? "unknown").capitalized)
            .font(.caption.weight(.semibold))
            .padding(.horizontal, 8).padding(.vertical, 3)
            .background(Theme.stroke(stroke).opacity(0.15), in: Capsule())
            .foregroundStyle(Theme.stroke(stroke))
    }
}

struct ErrorBanner: View {
    let message: String
    var body: some View {
        Label(message, systemImage: "exclamationmark.triangle")
            .font(.callout)
            .foregroundStyle(Theme.fix)
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.fix.opacity(0.08), in: RoundedRectangle(cornerRadius: 12))
    }
}

func pct(_ v: Double?) -> String { v.map { "\(Int($0.rounded()))" } ?? "–" }

/// Which stroke was swum when, read from the watch's motion: one bar split into stretches, plus a legend
/// that names each stroke and its time (so the chart never depends on colour alone).
struct StrokeTimeline: View {
    let segments: [MotionSegment]
    let timeByStyle: [String: Double]?

    private var total: Double { max(1, (segments.last?.end ?? 0) - (segments.first?.start ?? 0)) }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            GeometryReader { geo in
                let gaps = CGFloat(max(0, segments.count - 1)) * 2
                HStack(spacing: 2) {
                    ForEach(Array(segments.enumerated()), id: \.offset) { _, s in
                        RoundedRectangle(cornerRadius: 2)
                            .fill(Theme.stroke(s.style))
                            .frame(width: max(1, (geo.size.width - gaps) * CGFloat((s.end - s.start) / total)))
                    }
                }
            }
            .frame(height: 10)
            .clipShape(RoundedRectangle(cornerRadius: 4))
            Text(legend).font(.caption).foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Strokes from wrist motion: \(legend)")
    }

    private var legend: AttributedString {
        var out = AttributedString()
        for style in Theme.strokeOrder + ["rest"] {
            guard let t = timeByStyle?[style], t >= 1 else { continue }
            if !out.characters.isEmpty { out += AttributedString("   ") }
            var dot = AttributedString("● ")
            dot.foregroundColor = Theme.stroke(style)
            out += dot + AttributedString("\(style.capitalized) \(Fmt.duration(t))")
        }
        return out
    }
}

/// Horizontal bars for per-stroke probabilities, in the fixed stroke order.
struct ProbabilityBars: View {
    let probabilities: [String: Double]

    var body: some View {
        VStack(spacing: 6) {
            ForEach(Theme.strokeOrder.filter { probabilities[$0] != nil }, id: \.self) { s in
                let p = probabilities[s] ?? 0
                HStack(spacing: 8) {
                    Text(s.capitalized).font(.caption).frame(width: 92, alignment: .leading)
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            Capsule().fill(Color(.systemGray5))
                            Capsule().fill(Theme.stroke(s)).frame(width: max(2, geo.size.width * p))
                        }
                    }
                    .frame(height: 8)
                    Text("\(Int((p * 100).rounded()))%").font(.caption.monospacedDigit()).frame(width: 38, alignment: .trailing)
                }
                .accessibilityElement(children: .combine)
            }
        }
    }
}
