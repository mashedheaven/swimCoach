/* eslint-disable react-refresh/only-export-components -- shared design tokens live beside the primitives */
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

// Chart palette (validated categorical slots 1–3) and reserved status colours.
// Slot 4 (backstroke, only the watch detects it) is magenta: a purple sat too close to slot 1 for deuteranopes.
export const SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#b5179e"];
export const STATUS = { good: "#0ca30c", warning: "#fab219", serious: "#ec835a", critical: "#d03b3b" };
// Colour follows the stroke (entity), never its rank.
export const STROKE_COLOUR: Record<string, string> = { breaststroke: SERIES[0], butterfly: SERIES[1], freestyle: SERIES[2], backstroke: SERIES[3] };

// Line icons drawn on a 24px grid, stroke-only so they take the text colour.
const ICON_PATHS: Record<string, string> = {
  swim: "M16.5 6.5m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M4 12l5-3.5 3 2.5 2.5-2M2.5 16.5c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0M2.5 20c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0",
  upload: "M12 16V4M7 9l5-5 5 5M4 16v2.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V16",
  chart: "M4 19h16M5 15l4.5-4.5 3.5 3.5L19.5 7M15 7h4.5v4.5",
  bolt: "M13 3 5 13.5h6L10 21l8-10.5h-6z",
  watch: "M10 6h4a4 4 0 0 1 4 4v4a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4v-4a4 4 0 0 1 4-4zM9 6 9.6 2.5h4.8L15 6M9 18l.6 3.5h4.8L15 18M12 9.5V12l1.6 1",
  target: "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17M12 7.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 1 0 0-9",
  check: "m5 12.5 4.5 4.5L19 7.5",
  info: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 11v5.5M12 7.6v.2",
  trash: "M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13",
  chev: "m9 5.5 6.5 6.5L9 18.5",
  clock: "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17M12 7.5V12l3 2",
  play: "M8 5.5v13l10.5-6.5z",
  sparkle: "M12 3.5v4M12 16.5v4M3.5 12h4M16.5 12h4M6.3 6.3l2.4 2.4M15.3 15.3l2.4 2.4M6.3 17.7l2.4-2.4M15.3 8.7l2.4-2.4",
};
export type IconName = keyof typeof ICON_PATHS;

export function Icon({ name, size = 20, className = "", strokeWidth = 1.9, label }: { name: IconName; size?: number; className?: string; strokeWidth?: number; label?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth}
      strokeLinecap="round" strokeLinejoin="round" className={`shrink-0 ${className}`}
      {...(label ? { role: "img", "aria-label": label } : { "aria-hidden": true })}>
      <path d={ICON_PATHS[name]} />
    </svg>
  );
}

/** Lane rope: red / white / blue / white floats, used as a section divider. */
export function LaneRope({ floats = 24, height = 6, className = "" }: { floats?: number; height?: number; className?: string }) {
  const cols = ["bg-[#BB3328]", "bg-white border border-pool-200", "bg-pool-600", "bg-white border border-pool-200"];
  return (
    <div aria-hidden className={`flex gap-1 ${className}`} style={{ height }}>
      {Array.from({ length: floats }, (_, i) => <i key={i} className={`flex-1 rounded-full ${cols[i % 4]}`} />)}
    </div>
  );
}

/** Stand-in while a thumbnail or frame loads, or when there is none (no stock photos). */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden className={`skeleton ${className}`} />;
}

export const btn = {
  primary: "inline-flex items-center justify-center gap-2 min-h-11 px-[18px] rounded-[14px] font-bold text-[15px] bg-pool-600 text-white hover:bg-pool-700 disabled:bg-slate-200 disabled:text-slate-400",
  lane: "inline-flex items-center justify-center gap-2 min-h-11 px-[18px] rounded-[14px] font-bold text-[15px] bg-lane text-ink hover:bg-accent-yellow-hover",
  ghost: "inline-flex items-center justify-center gap-2 min-h-11 px-[18px] rounded-[14px] font-bold text-[15px] bg-white/70 text-ink border border-pool-200 hover:bg-white",
  danger: "inline-flex items-center justify-center gap-2 min-h-11 px-[18px] rounded-[14px] font-bold text-[15px] bg-white text-[#BB3328] border border-[#F0C9C4] hover:bg-red-50",
};

export function Card({ children, className = "", title, subtitle, action, glass = false }: {
  children: ReactNode; className?: string; title?: ReactNode; subtitle?: ReactNode; action?: ReactNode; glass?: boolean;
}) {
  return (
    <section className={`${glass ? "glass-panel" : "bg-white border border-rule"} rounded-[20px] p-5 sm:p-6 ${className}`}>
      {(title || action) && (
        <header className="flex items-start justify-between gap-4 mb-[18px]">
          <div>
            {title && <h2 className="text-[22px] font-bold text-ink">{title}</h2>}
            {subtitle && <p className="text-sm text-muted mt-1">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
      <div>
        <h1 className="text-[34px] sm:text-[44px] font-extrabold text-ink leading-tight">{title}</h1>
        {subtitle && <p className="text-muted mt-2 text-[17px]">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-10 text-pool-700" role="status">
      <span className="w-6 h-6 border-[3px] border-pool-100 border-t-pool-600 rounded-full animate-spin motion-reduce:animate-none" />
      {label && <span className="font-bold">{label}</span>}
    </div>
  );
}

export function ErrorBox({ message, tips }: { message: string; tips?: string[] }) {
  return (
    <div className="bg-[#FBE9E7] border border-[#F0C9C4] text-[#8E2219] rounded-2xl p-4" role="alert">
      <p className="font-bold">{message}</p>
      {tips && tips.length > 0 && (
        <ul className="mt-2 text-sm list-disc list-inside space-y-1">{tips.map((t) => <li key={t}>{t}</li>)}</ul>
      )}
    </div>
  );
}

export function EmptyState({ title, body, cta }: { title: string; body: string; cta?: { to: string; label: string } }) {
  return (
    <div className="text-center py-12 px-6 rounded-[20px] border-2 border-dashed border-pool-300 bg-pool-50">
      <h3 className="text-lg font-bold text-ink">{title}</h3>
      <p className="text-muted mt-1 max-w-md mx-auto">{body}</p>
      {cta && <Link to={cta.to} className={`${btn.primary} mt-5`}>{cta.label}</Link>}
    </div>
  );
}

// Score bands keep the code's thresholds; the ring and dots use the design's pool-deck tones.
export const scoreColour = (v: number) => (v >= 80 ? "#10774F" : v >= 60 ? "#0B6BA3" : "#E3622B");

export function ScoreRing({ value, size = 132, label = "out of 100" }: { value: number; size?: number; label?: string }) {
  const stroke = Math.round(size * 0.088);
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div className="relative inline-flex items-center justify-center shrink-0" style={{ width: size, height: size }} role="img" aria-label={`Score ${Math.round(pct)} out of 100`}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#DCEBF0" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={scoreColour(pct)} strokeWidth={stroke}
          strokeLinecap="round" strokeDasharray={`${(pct / 100) * c} ${c}`} />
      </svg>
      <div className="absolute text-center">
        <div className="num font-semibold text-ink leading-none" style={{ fontSize: size * 0.3 }}>{Math.round(pct)}</div>
        <div className="text-muted mt-1" style={{ fontSize: Math.max(10, size * 0.085) }}>{label}</div>
      </div>
    </div>
  );
}

export function Meter({ label, value, hint }: { label: string; value: number | null | undefined; hint?: string }) {
  const v = value == null ? null : Math.max(0, Math.min(100, value));
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex justify-between items-baseline gap-2 text-sm">
        <span className="font-bold text-ink" title={hint}>{label}</span>
        <span className="num font-semibold text-ink">{v == null ? "n/a" : Math.round(v)}</span>
      </div>
      <div className="h-2.5 bg-[#E3EEF2] rounded-full overflow-hidden">
        {v != null && <div className="h-full rounded-full bg-pool-600" style={{ width: `${v}%` }} />}
      </div>
      {hint && <p className="text-[12.5px] text-muted">{hint}</p>}
    </div>
  );
}

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="bg-white border border-rule rounded-[20px] p-5">
      <div className="lbl">{label}</div>
      <div className="num text-[30px] sm:text-[38px] font-semibold text-ink mt-2 leading-none">{value}</div>
      {sub && <div className="text-[13px] text-muted mt-2">{sub}</div>}
    </div>
  );
}

const STATUS_STYLE = {
  good: { cls: "bg-[#E2F4EC] text-[#10774F]", text: "On target" },
  watch: { cls: "bg-[#FFF3DC] text-[#9A5800]", text: "Watch" },
  fix: { cls: "bg-[#FBE9E7] text-[#BB3328]", text: "Fix first" },
};

export function StatusBadge({ status }: { status: "good" | "watch" | "fix" }) {
  const s = STATUS_STYLE[status];
  return <span className={`inline-flex items-center text-[13px] font-bold px-2.5 py-1 rounded-full whitespace-nowrap ${s.cls}`}>{s.text}</span>;
}

const LEVEL_STYLE: Record<string, string> = {
  Beginner: "bg-[#FDEDE5] text-[#C24E1C]",
  Intermediate: "bg-[#E2F0F8] text-pool-600",
  Expert: "bg-[#E2F4EC] text-[#10774F]",
};

export function SkillBadge({ level }: { level: string }) {
  return <span className={`inline-flex px-2.5 py-1 rounded-full text-[13px] font-bold ${LEVEL_STYLE[level] || LEVEL_STYLE.Intermediate}`}>{level}</span>;
}

/** Stroke name with its dot: the colour follows the stroke everywhere (chart, chip, timeline). */
export function StrokeChip({ stroke, small = false }: { stroke: string; small?: boolean }) {
  const c = STROKE_COLOUR[stroke] || "#C3CFD4";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-bold capitalize whitespace-nowrap text-ink ${small ? "text-xs" : "text-[13px]"}`}
      style={{ background: `${c}1A` }}>
      <span className="w-[9px] h-[9px] rounded-full" style={{ background: c }} />{stroke}
    </span>
  );
}

export const REST_COLOUR = "#C3CFD4";

/** Segmented bar, one segment per run of the same stroke; grey = resting / not swimming. */
export function StrokeTimeline({ segments, height = 16, label = "Stroke timeline" }: { segments: { stroke: string | null; weight: number }[]; height?: number; label?: string }) {
  if (!segments.length) return null;
  return (
    <div className="flex gap-0.5 rounded-full overflow-hidden" style={{ height }} role="img" aria-label={label}>
      {segments.map((s, i) => <i key={i} style={{ flex: s.weight, background: (s.stroke && STROKE_COLOUR[s.stroke]) || REST_COLOUR }} />)}
    </div>
  );
}

/** Collapse a per-sample list of strokes into runs for StrokeTimeline. */
export function runs(seq: (string | null | undefined)[]) {
  const out: { stroke: string | null; weight: number }[] = [];
  for (const s of seq) {
    const k = s || null;
    const last = out[out.length - 1];
    if (last && last.stroke === k) last.weight += 1;
    else out.push({ stroke: k, weight: 1 });
  }
  return out;
}

export function StrokeLegend({ strokes, rest = false }: { strokes: string[]; rest?: boolean }) {
  return (
    <div className="flex flex-wrap gap-x-3.5 gap-y-1.5 text-xs text-muted">
      {strokes.map((s) => (
        <span key={s} className="flex items-center gap-1.5 capitalize"><span className="w-[9px] h-[9px] rounded-full" style={{ background: STROKE_COLOUR[s] }} />{s}</span>
      ))}
      {rest && <span className="flex items-center gap-1.5"><span className="w-[9px] h-[9px] rounded-full" style={{ background: REST_COLOUR }} />Rest</span>}
    </div>
  );
}

export const fmtDate = (iso?: string | null, withTime = false) =>
  iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric", ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}) }) : "";
