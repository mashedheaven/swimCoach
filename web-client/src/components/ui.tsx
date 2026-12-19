/* eslint-disable react-refresh/only-export-components -- shared design tokens live beside the primitives */
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

// Chart palette (validated categorical slots 1–3) and reserved status colours.
// Slot 4 (backstroke, only the watch detects it) is magenta: a purple sat too close to slot 1 for deuteranopes.
export const SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#b5179e"];
export const STATUS = { good: "#0ca30c", warning: "#fab219", serious: "#ec835a", critical: "#d03b3b" };
// Colour follows the stroke (entity), never its rank.
export const STROKE_COLOUR: Record<string, string> = { breaststroke: SERIES[0], butterfly: SERIES[1], freestyle: SERIES[2], backstroke: SERIES[3] };

export function Card({ children, className = "", title, subtitle, action }: {
  children: ReactNode; className?: string; title?: ReactNode; subtitle?: ReactNode; action?: ReactNode;
}) {
  return (
    <section className={`bg-white/95 rounded-2xl shadow-lg border border-white/60 p-5 sm:p-6 ${className}`}>
      {(title || action) && (
        <header className="flex items-start justify-between gap-4 mb-4">
          <div>
            {title && <h2 className="text-lg font-bold text-pool-900">{title}</h2>}
            {subtitle && <p className="text-sm text-slate-500 mt-0.5">{subtitle}</p>}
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
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 mb-6">
      <div>
        <h1 className="text-3xl sm:text-4xl font-bold text-white drop-shadow-md tracking-tight">{title}</h1>
        {subtitle && <p className="text-pool-100 mt-1 font-medium drop-shadow">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-10 text-pool-700" role="status">
      <span className="w-6 h-6 border-[3px] border-pool-200 border-t-pool-600 rounded-full animate-spin" />
      {label && <span className="font-medium">{label}</span>}
    </div>
  );
}

export function ErrorBox({ message, tips }: { message: string; tips?: string[] }) {
  return (
    <div className="bg-red-50 border border-red-200 text-red-800 rounded-xl p-4" role="alert">
      <p className="font-semibold">{message}</p>
      {tips && tips.length > 0 && (
        <ul className="mt-2 text-sm list-disc list-inside space-y-1 text-red-700">{tips.map((t) => <li key={t}>{t}</li>)}</ul>
      )}
    </div>
  );
}

export function EmptyState({ title, body, cta }: { title: string; body: string; cta?: { to: string; label: string } }) {
  return (
    <div className="text-center py-12 px-6 rounded-2xl border-2 border-dashed border-pool-200 bg-pool-50/60">
      <h3 className="text-lg font-bold text-pool-900">{title}</h3>
      <p className="text-slate-600 mt-1 max-w-md mx-auto">{body}</p>
      {cta && (
        <Link to={cta.to} className="inline-block mt-5 bg-pool-600 hover:bg-pool-700 text-white font-semibold px-5 py-2.5 rounded-xl shadow">
          {cta.label}
        </Link>
      )}
    </div>
  );
}

export const scoreColour = (v: number) => (v >= 80 ? STATUS.good : v >= 60 ? STATUS.warning : STATUS.critical);

export function ScoreRing({ value, size = 132, label = "Overall" }: { value: number; size?: number; label?: string }) {
  const stroke = 11;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e2e8f0" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={scoreColour(pct)} strokeWidth={stroke}
          strokeLinecap="round" strokeDasharray={`${(pct / 100) * c} ${c}`} />
      </svg>
      <div className="absolute text-center">
        <div className="text-4xl font-bold text-pool-900 leading-none">{Math.round(pct)}</div>
        <div className="text-xs uppercase tracking-wider text-slate-500 mt-1">{label}</div>
      </div>
    </div>
  );
}

export function Meter({ label, value, hint }: { label: string; value: number | null | undefined; hint?: string }) {
  const v = value == null ? null : Math.max(0, Math.min(100, value));
  return (
    <div>
      <div className="flex justify-between items-baseline text-sm">
        <span className="font-medium text-slate-700" title={hint}>{label}</span>
        <span className="font-semibold text-pool-900 tabular-nums">{v == null ? "n/a" : Math.round(v)}</span>
      </div>
      <div className="h-2 bg-slate-100 rounded-full mt-1.5 overflow-hidden">
        {v != null && <div className="h-full rounded-full bg-pool-500" style={{ width: `${v}%` }} />}
      </div>
      {hint && <p className="text-xs text-slate-500 mt-1">{hint}</p>}
    </div>
  );
}

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="bg-white/95 rounded-2xl shadow border border-white/60 p-4">
      <div className="text-xs uppercase tracking-wider text-slate-500 font-semibold">{label}</div>
      <div className="text-2xl font-bold text-pool-900 mt-1 tabular-nums">{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-0.5">{sub}</div>}
    </div>
  );
}

const STATUS_STYLE = {
  good: { bg: "bg-green-50 text-green-800 border-green-200", icon: "✓", text: "On target", colour: STATUS.good },
  watch: { bg: "bg-amber-50 text-amber-800 border-amber-200", icon: "!", text: "Watch", colour: STATUS.warning },
  fix: { bg: "bg-red-50 text-red-800 border-red-200", icon: "✕", text: "Fix first", colour: STATUS.critical },
};

export function StatusBadge({ status }: { status: "good" | "watch" | "fix" }) {
  const s = STATUS_STYLE[status];
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full border ${s.bg}`}>
      <span aria-hidden className="w-4 h-4 rounded-full text-white text-[10px] flex items-center justify-center" style={{ background: s.colour }}>{s.icon}</span>
      {s.text}
    </span>
  );
}

export function SkillBadge({ level }: { level: string }) {
  const cls = level === "Expert" ? "bg-green-100 text-green-800" : level === "Intermediate" ? "bg-amber-100 text-amber-800" : "bg-sky-100 text-sky-800";
  return <span className={`px-3 py-1 rounded-full text-sm font-semibold ${cls}`}>{level}</span>;
}

export function StrokeChip({ stroke }: { stroke: string }) {
  return <span className="bg-pool-100 text-pool-800 text-xs px-2.5 py-1 rounded-full font-semibold capitalize">{stroke}</span>;
}

export const fmtDate = (iso?: string | null, withTime = false) =>
  iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric", ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}) }) : "";
