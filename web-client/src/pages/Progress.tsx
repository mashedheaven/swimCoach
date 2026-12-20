import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api";
import type { HistoryRow } from "../api";
import { Card, EmptyState, ErrorBox, PageHeader, SERIES, SkillBadge, Spinner, Stat, StrokeChip, fmtDate, scoreColour } from "../components/ui";

export default function Progress() {
  const [videos, setVideos] = useState<HistoryRow[] | null>(null);
  const [error, setError] = useState("");
  const [stroke, setStroke] = useState("all");
  const [range, setRange] = useState("all");

  useEffect(() => { api.videos().then(setVideos).catch((e) => setError(e.message)); }, []);

  const filtered = useMemo(() => {
    const cutoff = range === "all" ? 0 : Date.now() - Number(range) * 86400000;
    return (videos || []).filter((v) => v.score != null && (stroke === "all" || v.stroke === stroke) && new Date(v.upload_time).getTime() >= cutoff);
  }, [videos, stroke, range]);

  if (error) return <ErrorBox message={error} />;
  if (!videos) return <Card><Spinner label="Loading progress…" /></Card>;

  const strokes = Array.from(new Set(videos.map((v) => v.stroke)));
  const avg = (k: (v: HistoryRow) => number | null) => {
    const xs = filtered.map(k).filter((x): x is number => x != null);
    return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null;
  };
  const best = filtered.reduce<HistoryRow | null>((b, v) => (!b || (v.score || 0) > (b.score || 0) ? v : b), null);
  const first = filtered[0], last = filtered[filtered.length - 1];
  const chart = filtered.map((v, i) => ({
    i: i + 1, date: fmtDate(v.upload_time), score: v.score, technique: v.metrics.technique,
    consistency: v.metrics.consistency, rate: v.metrics.strokeRate,
  }));
  const fmt = (x: number | null) => (x == null ? "–" : Math.round(x));
  const select = "h-11 bg-white border border-pool-200 rounded-xl px-3 font-bold focus:ring-2 focus:ring-pool-400 focus:outline-none";

  return (
    <div className="space-y-6">
      <PageHeader title="Track your progress" subtitle="Monitor your scores and technique over time"
        action={
          <div className="flex gap-2.5">
            <label className="flex flex-col gap-1"><span className="lbl">Stroke</span>
            <select className={select} value={stroke} onChange={(e) => setStroke(e.target.value)} aria-label="Filter by stroke">
              <option value="all">All strokes</option>
              {strokes.map((s) => <option key={s} value={s} className="capitalize">{s}</option>)}
            </select></label>
            <label className="flex flex-col gap-1"><span className="lbl">Range</span>
            <select className={select} value={range} onChange={(e) => setRange(e.target.value)} aria-label="Time range">
              <option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="all">All time</option>
            </select></label>
          </div>
        } />

      {filtered.length === 0 ? (
        <Card><EmptyState title="No analyses match" body="Upload a swim or widen the filters to see your progress." cta={{ to: "/upload", label: "Analyze a swim" }} /></Card>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Stat label="Average score" value={fmt(avg((v) => v.score))} sub={`${filtered.length} session${filtered.length > 1 ? "s" : ""}`} />
            <Stat label="Best score" value={fmt(best?.score ?? null)} sub={best ? `${best.stroke} · ${fmtDate(best.upload_time)}` : ""} />
            <Stat label="Avg technique" value={fmt(avg((v) => v.metrics.technique))} sub="match with experts" />
            <Stat label="Change since first" value={first && last && filtered.length > 1 ? `${(last.score || 0) >= (first.score || 0) ? "+" : ""}${Math.round((last.score || 0) - (first.score || 0))}` : "–"} sub="overall score points" />
          </div>

          <div className="grid lg:grid-cols-3 gap-6">
            <Card title="Scores over time" subtitle="Each point is one analysed session (0–100)" className="lg:col-span-2">
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chart} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke="#E1EDF1" vertical={false} />
                    <XAxis dataKey="date" stroke="#5B7580" fontSize={12} />
                    <YAxis domain={[0, 100]} stroke="#5B7580" fontSize={12} />
                    <Tooltip formatter={(v) => (v == null ? "n/a" : Math.round(Number(v)))} />
                    <Legend verticalAlign="top" height={28} iconType="plainline" itemSorter={(it) => ["score", "technique", "consistency"].indexOf(String(it.dataKey))} />
                    <Line dataKey="score" name="Overall" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: "#fff" }} isAnimationActive={false} />
                    <Line dataKey="technique" name="Technique" stroke={SERIES[1]} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: "#fff" }} isAnimationActive={false} />
                    <Line dataKey="consistency" name="Consistency" stroke={SERIES[2]} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: "#fff" }} connectNulls isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card title="Stroke rate" subtitle="Arm cycles per minute">
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chart} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                    <CartesianGrid stroke="#E1EDF1" vertical={false} />
                    <XAxis dataKey="date" stroke="#5B7580" fontSize={12} />
                    <YAxis stroke="#5B7580" fontSize={12} />
                    <Tooltip formatter={(v) => (v == null ? "n/a" : `${Number(v).toFixed(0)}/min`)} />
                    <Line dataKey="rate" name="Stroke rate" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: "#fff" }} connectNulls isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <Card title="Session history">
            <div className="overflow-x-auto">
              <table className="w-full text-[14.5px] min-w-[860px]">
                <thead>
                  <tr className="text-left text-muted [&>th]:font-bold">
                    <th className="py-2">Date</th><th>Video</th><th>Stroke</th><th className="text-right">Score</th>
                    <th className="text-right">Technique</th><th className="text-right">Consistency</th><th className="text-right">Rate</th><th className="pl-4">Level</th><th />
                  </tr>
                </thead>
                <tbody>
                  {[...filtered].reverse().map((v) => (
                    <tr key={v.video_id} className="border-t border-[#E1EDF1] hover:bg-pool-50">
                      <td className="py-3 whitespace-nowrap">{fmtDate(v.upload_time, true)}</td>
                      <td className="max-w-[180px] truncate">{v.filename}</td>
                      <td><StrokeChip stroke={v.confirmed_stroke || v.stroke} small /></td>
                      <td className="text-right font-semibold num">
                        <span className="inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{ background: scoreColour(v.score || 0) }} />{fmt(v.score)}</span>
                      </td>
                      <td className="text-right num">{fmt(v.metrics.technique)}</td>
                      <td className="text-right num">{fmt(v.metrics.consistency)}</td>
                      <td className="text-right num">{v.metrics.strokeRate ? `${Math.round(v.metrics.strokeRate)}/min` : "–"}</td>
                      <td className="pl-4">{v.skill_level && <SkillBadge level={v.skill_level} />}</td>
                      <td className="text-right"><Link to={`/analysis/${v.video_id}`} className="text-pool-600 font-bold hover:underline">Open</Link></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
