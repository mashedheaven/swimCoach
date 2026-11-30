import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { HistoryRow } from "../api";
import { useAuth } from "../auth";
import { Card, EmptyState, ErrorBox, PageHeader, Spinner, Stat, StrokeChip, fmtDate, scoreColour } from "../components/ui";

const ACTIONS = [
  { to: "/upload", title: "Analyze a swim", body: "Upload a clip for stroke recognition, posture feedback and a score.", cls: "from-pool-500 to-pool-700 text-white",
    icon: "M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" },
  { to: "/progress", title: "Track progress", body: "See how your score, technique and rhythm change over time.", cls: "from-pool-400 to-pool-600 text-white",
    icon: "M3 17l6-6 4 4 8-8M14 7h7v7" },
  { to: "/drills", title: "Corrective drills", body: "Drills prioritised by what your last analysis found.", cls: "from-accent-yellow to-yellow-500 text-pool-900",
    icon: "M13 10V3L4 14h7v7l9-11h-7z" },
];

export default function Dashboard() {
  const { user } = useAuth();
  const [videos, setVideos] = useState<HistoryRow[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => { api.videos().then(setVideos).catch((e) => setError(e.message)); }, []);

  const scored = (videos || []).filter((v) => v.score != null);
  const avg = scored.length ? scored.reduce((s, v) => s + (v.score || 0), 0) / scored.length : null;
  const best = scored.length ? Math.max(...scored.map((v) => v.score || 0)) : null;
  const last = scored[scored.length - 1];
  const prev = scored[scored.length - 2];
  const recent = [...(videos || [])].reverse().slice(0, 6);

  return (
    <div className="space-y-6">
      <PageHeader title={`Welcome back, ${user?.name.split(" ")[0]}!`} subtitle="Ready to dive into your training data?" />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {ACTIONS.map((a) => (
          <Link key={a.to} to={a.to} className={`group rounded-2xl p-5 bg-gradient-to-br shadow-lg hover:shadow-xl hover:-translate-y-0.5 transition-all ${a.cls}`}>
            <div className="w-11 h-11 rounded-full bg-white/25 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={a.icon} /></svg>
            </div>
            <h3 className="text-xl font-bold">{a.title}</h3>
            <p className="text-sm opacity-90 mt-1">{a.body}</p>
          </Link>
        ))}
      </div>

      {error && <ErrorBox message={error} />}
      {!videos && !error && <Card><Spinner label="Loading your sessions…" /></Card>}

      {videos && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Stat label="Sessions analysed" value={scored.length} />
            <Stat label="Average score" value={avg == null ? "–" : Math.round(avg)} sub="out of 100" />
            <Stat label="Best score" value={best == null ? "–" : Math.round(best)} />
            <Stat label="Latest" value={last ? Math.round(last.score || 0) : "–"}
              sub={last && prev ? `${(last.score || 0) >= (prev.score || 0) ? "▲" : "▼"} ${Math.abs(Math.round((last.score || 0) - (prev.score || 0)))} vs previous` : last ? last.stroke : undefined} />
          </div>

          <Card title="Recent analyses" action={videos.length > 0 && <Link to="/progress" className="text-sm font-semibold text-pool-600 hover:text-pool-800">View all →</Link>}>
            {recent.length === 0 ? (
              <EmptyState title="No swims analysed yet" body="Upload a 10–60 second side-view clip of yourself swimming to get your first feedback report."
                cta={{ to: "/upload", label: "Analyze your first swim" }} />
            ) : (
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {recent.map((v) => (
                  <Link key={v.video_id} to={`/analysis/${v.video_id}`}
                    className="group rounded-xl border border-slate-200 overflow-hidden hover:shadow-lg hover:border-pool-300 transition-all bg-white">
                    <div className="aspect-video bg-pool-900 relative overflow-hidden">
                      {v.thumbnail && <img src={v.thumbnail} alt="" className="w-full h-full object-cover opacity-90 group-hover:opacity-100 group-hover:scale-105 transition" />}
                      {v.score != null && (
                        <span className="absolute top-2 right-2 bg-white/95 rounded-full px-2.5 py-1 text-sm font-bold tabular-nums flex items-center gap-1.5">
                          <span className="w-2.5 h-2.5 rounded-full" style={{ background: scoreColour(v.score) }} />{Math.round(v.score)}
                        </span>
                      )}
                    </div>
                    <div className="p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-pool-900 truncate">{v.filename}</span>
                        <StrokeChip stroke={v.stroke} />
                      </div>
                      <div className="text-xs text-slate-500 mt-1">{fmtDate(v.upload_time, true)} · {v.skill_level}</div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
