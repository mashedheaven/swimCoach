import SwiftUI

// MARK: - Pool deck surfaces

/// Light pool tiles: a 28 pt grout grid over the tile colour. Drawn, not a photo.
struct PoolTiles: View {
    var deep = false
    var body: some View {
        Canvas { ctx, size in
            let line = deep ? Color(hex: 0x8CD2F0, opacity: 0.07) : Color(hex: 0x0B6BA3, opacity: 0.075)
            var grid = Path()
            stride(from: 0, through: size.width, by: 28).forEach { x in grid.addRect(CGRect(x: x, y: 0, width: 1, height: size.height)) }
            stride(from: 0, through: size.height, by: 28).forEach { y in grid.addRect(CGRect(x: 0, y: y, width: size.width, height: 1)) }
            ctx.fill(grid, with: .color(line))
        }
        .background(deep ? Color(hex: 0x06283A) : Theme.tile)
        .accessibilityHidden(true)
    }
}

/// Frosted glass: material, a bright hairline and a soft drop shadow.
struct Glass: ViewModifier {
    var cornerRadius: CGFloat = 22
    var dark = false
    func body(content: Content) -> some View {
        content
            .background(dark ? AnyShapeStyle(Color(hex: 0x08202B, opacity: 0.62)) : AnyShapeStyle(Material.ultraThinMaterial),
                        in: RoundedRectangle(cornerRadius: cornerRadius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
                .strokeBorder(Color.white.opacity(dark ? 0.14 : 0.85), lineWidth: 1))
            .shadow(color: Theme.ink.opacity(0.14), radius: 16, y: 10)
    }
}

extension View {
    func glass(cornerRadius: CGFloat = 22, dark: Bool = false) -> some View { modifier(Glass(cornerRadius: cornerRadius, dark: dark)) }

    /// Lists and forms sit on the tiles, each group on frosted glass, and scroll clear of the tab bar.
    /// Don't set a text colour here: it reaches the buttons too (dark text on blue, "Log out" no longer red).
    func poolDeck(deep: Bool = false) -> some View {
        self
            .safeAreaPadding(.bottom, DeckTabs.barHeight)
            .scrollContentBackground(.hidden)
            .background { PoolTiles(deep: deep).ignoresSafeArea() }
    }
}

/// Row background for list sections on the deck.
struct GlassRow: View {
    var body: some View { Rectangle().fill(.ultraThinMaterial).overlay(Color.white.opacity(0.35)) }
}

/// Red / white / blue / white floats, a divider between sections.
struct LaneRope: View {
    var floats = 24
    var height: CGFloat = 6
    var body: some View {
        HStack(spacing: 4) {
            ForEach(0..<floats, id: \.self) { i in
                let c: Color = [Theme.fix, .white, Theme.pool, .white][i % 4]
                Capsule().fill(c).overlay(Capsule().strokeBorder(Color(hex: 0xC9DFE6), lineWidth: c == .white ? 1 : 0))
            }
        }
        .frame(height: height)
        .accessibilityHidden(true)
    }
}

/// Shimmer block shown where a thumbnail or frame would load (no stock photos).
struct SkeletonBlock: View {
    var cornerRadius: CGFloat = 14
    @State private var phase: CGFloat = -1
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    var body: some View {
        RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
            .fill(LinearGradient(colors: [Color(hex: 0xE3EEF2), Color(hex: 0xF1F7F9), Color(hex: 0xE3EEF2)],
                                 startPoint: UnitPoint(x: phase, y: 0.5), endPoint: UnitPoint(x: phase + 1, y: 0.5)))
            .onAppear {
                guard !reduceMotion else { return }
                withAnimation(.easeInOut(duration: 1.4).repeatForever(autoreverses: false)) { phase = 1 }
            }
            .accessibilityHidden(true)
    }
}

/// Large display title with an optional trailing control, used at the top of each tab.
struct DeckTitle<Trailing: View>: View {
    let title: String
    @ViewBuilder var trailing: () -> Trailing
    var body: some View {
        HStack {
            Text(title).font(.system(size: 34, weight: .heavy, design: .rounded)).foregroundStyle(Theme.ink)
            Spacer()
            trailing()
        }
    }
}

// MARK: - Data pieces

struct ScoreRing: View {
    let value: Double?
    var size: CGFloat = 120

    var body: some View {
        ZStack {
            Circle().stroke(Theme.poolLight, lineWidth: size * 0.088)
            if let value {
                Circle()
                    .trim(from: 0, to: min(max(value / 100, 0), 1))
                    .stroke(Theme.score(value), style: StrokeStyle(lineWidth: size * 0.088, lineCap: .round))
                    .rotationEffect(.degrees(-90))
                VStack(spacing: 2) {
                    Text("\(Int(value.rounded()))").font(.system(size: size * 0.3, weight: .semibold, design: .monospaced)).foregroundStyle(Theme.ink)
                    Text("out of 100").font(.system(size: max(10, size * 0.085))).foregroundStyle(Theme.muted)
                }
            } else {
                Text("No score").font(.caption).foregroundStyle(Theme.muted)
            }
        }
        .frame(width: size, height: size)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(value.map { "Score \(pct($0)) out of 100" } ?? "No technique score")
    }
}

struct StatTile: View {
    let title: String
    let value: String
    var hint: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.caption.weight(.bold)).foregroundStyle(Theme.muted)
            Text(value).font(.system(.title3, design: .monospaced).weight(.semibold)).foregroundStyle(Theme.ink)
                .lineLimit(1).minimumScaleFactor(0.7)
            if let hint { Text(hint).font(.caption2).foregroundStyle(Theme.muted) }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)   // as tall as its neighbours
        .padding(12)
        .glass(cornerRadius: 18)
    }
}

/// Stroke name with its dot. The colour follows the stroke everywhere.
struct StrokeBadge: View {
    let stroke: String?
    var body: some View {
        HStack(spacing: 6) {
            Circle().fill(Theme.stroke(stroke)).frame(width: 8, height: 8)
            Text((stroke ?? "unknown").capitalized)
        }
        .font(.caption.weight(.bold))
        .foregroundStyle(Theme.ink)
        .padding(.horizontal, 10).padding(.vertical, 4)
        .background(Theme.stroke(stroke).opacity(0.12), in: Capsule())
    }
}

struct LevelBadge: View {
    let level: String
    var body: some View {
        Text(level).font(.caption.weight(.bold))
            .foregroundStyle(Theme.level(level))
            .padding(.horizontal, 10).padding(.vertical, 4)
            .background(Theme.level(level).opacity(0.12), in: Capsule())
    }
}

struct SeverityChip: View {
    let severity: String?
    var body: some View {
        let text = severity == "fix" ? "Fix first" : severity == "watch" ? "Watch" : "On target"
        Text(text).font(.caption.weight(.bold))
            .foregroundStyle(Theme.severity(severity))
            .padding(.horizontal, 10).padding(.vertical, 4)
            .background(Theme.severity(severity).opacity(0.12), in: Capsule())
    }
}

struct ErrorBanner: View {
    let message: String
    var body: some View {
        Label(message, systemImage: "exclamationmark.triangle")
            .font(.callout.weight(.semibold))
            .foregroundStyle(Theme.fix)
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Color(hex: 0xFBE9E7), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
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
            .frame(height: 14)
            .clipShape(Capsule())
            Text(legend).font(.caption).foregroundStyle(Theme.muted)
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
                            Capsule().fill(Color(hex: 0xE3EEF2))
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
