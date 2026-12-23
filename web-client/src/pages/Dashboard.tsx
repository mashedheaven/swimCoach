import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmt, strokeOf } from "../api";
import type { HistoryRow, WatchSummary } from "../api";
import { useAuth } from "../auth";
import { Card, EmptyState, ErrorBox, Icon, PageHeader, Skeleton, Spinner, Stat, StrokeChip, btn, fmtDate, scoreColour } from "../components/ui";
import type { IconName } from "../components/ui";

const ACTIONS: { to: string; title: string; body: string; cls: string; icon: IconName }[] = [
  { to: "/upload", title: "Analyze a swim", body: "Upload a clip for stroke recognition, posture feedback and a score.", cls: "bg-pool-600 text-white", icon: "upload" },
  { to: "/progress", title: "Track progress", body: "See how your score, technique and rhythm change over time.", cls: "bg-deep text-white", icon: "chart" },
  { to: "/drills", title: "Corrective drills", body: "Drills prioritised by what your last analysis found.", cls: "bg-lane text-ink", icon: "bolt" },
];

/** What to work on next (latest analysis's top cue and first drill) and this week's watch swims. */
function FocusPanel({ summary, failed }: { summary: WatchSummary | null; failed: boolean }) {
  const latest = summary?.latest_analysis;
  const week = summary?.week;
  return (
    <section className="glass-panel rounded-[20px] p-6 flex flex-col gap-4">
      <div className="lbl">Focus for your next swim</div>
      {failed && <p className="text-[15px] text-muted">We couldn't load this right now. Reload the page to try again.</p>}
      {!summary && !failed && <><Skeleton className="h-10 rounded-xl" /><Skeleton className="h-10 rounded-xl" /></>}
      {summary && !latest?.top_cue && !latest?.drill && (
        <p className="text-[15px] text-muted">Analyse a swim and its biggest fix shows up here.</p>
      )}
      {latest?.top_cue && (
        <div className="flex gap-3">
          <span className="w-10 h-10 rounded-xl bg-[#FBE9E7] text-[#BB3328] flex items-center justify-center shrink-0"><Icon name="target" /></span>
          <p className="text-[15px] leading-normal">{latest.top_cue}</p>
        </div>
      )}
      {latest?.drill && (
        <div className="flex gap-3">
          <span className="w-10 h-10 rounded-xl bg-[#FFF6D6] text-[#9A5800] flex items-center justify-center shrink-0"><Icon name="bolt" /></span>
          <div>
            <div className="font-bold">{latest.drill.name}</div>
            <div className="text-sm text-muted">{[latest.drill.reps, latest.drill.focus].filter(Boolean).join(" · ")}</div>
          </div>
        </div>
      )}
      {week && (
        <div className="border-t border-pool-200 pt-4">
          <div className="lbl mb-2.5">Watch swims this week</div>
          <div className="flex gap-[18px]">
            <div><div className="num text-2xl font-semibold">{week.sessions}</div><div className="text-[13px] text-muted">{week.sessions === 1 ? "swim" : "swims"}</div></div>
            <div><div className="num text-2xl font-semibold">{fmt.distance(week.distance_m)}</div><div className="text-[13px] text-muted">distance</div></div>
            <div><div className="num text-2xl font-semibold">{fmt.hours(week.duration_s)}</div><div className="text-[13px] text-muted">hours</div></div>
          </div>
        </div>
      )}
      <Link to="/watch" className={btn.ghost}>Open watch swims <Icon name="chev" size={16} /></Link>
    </section>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const [videos, setVideos] = useState<HistoryRow[] | null>(null);
  const [error, setError] = useState("");
  const [summary, setSummary] = useState<WatchSummary | null>(null);
  const [summaryFailed, setSummaryFailed] = useState(false);

  useEffect(() => {
    api.videos().then(setVideos).catch((e) => setError(e.message));
    // The side panel is a bonus: if it fails the dashboard still works.
    api.watchSummary().then(setSummary).catch(() => setSummaryFailed(true));
  }, []);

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
          <Link key={a.to} to={a.to} className={`group rounded-[22px] p-6 flex flex-col gap-2.5 hover:-translate-y-0.5 transition-transform motion-reduce:transition-none ${a.cls}`}>
            <span className="w-[46px] h-[46px] rounded-full bg-white/22 flex items-center justify-center"><Icon name={a.icon} size={22} /></span>
            <h3 className="text-[22px] font-bold">{a.title}</h3>
            <p className="text-[15px] opacity-90 leading-snug">{a.body}</p>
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
              sub={last && prev ? `${(last.score || 0) >= (prev.score || 0) ? "▲" : "▼"} ${Math.abs(Math.round((last.score || 0) - (prev.score || 0)))} vs previous` : last ? strokeOf(last) : undefined} />
          </div>

          <div className="grid lg:grid-cols-3 gap-4 items-start">
          <Card className="lg:col-span-2" title="Recent analyses" action={videos.length > 0 && <Link to="/progress" className="text-sm font-bold text-pool-600 hover:text-pool-800">View all</Link>}>
            {recent.length === 0 ? (
              <EmptyState title="No swims analysed yet" body="Upload a 10–60 second side-view clip of yourself swimming to get your first feedback report."
                cta={{ to: "/upload", label: "Analyze your first swim" }} />
            ) : (
              <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3.5">
                {recent.map((v) => (
                  <Link key={v.video_id} to={`/analysis/${v.video_id}`}
                    className="group rounded-[18px] border border-rule overflow-hidden hover:border-pool-300 transition-colors bg-white flex flex-col">
                    <div className="aspect-[2/1] relative overflow-hidden">
                      {v.thumbnail
                        ? <img src={v.thumbnail} alt="" className="w-full h-full object-cover bg-deep" />
                        : <Skeleton className="w-full h-full" />}
                      {v.score != null && (
                        <span className="absolute top-2.5 right-2.5 bg-white rounded-full px-2.5 py-1 text-sm font-bold flex items-center gap-1.5">
                          <span className="w-[9px] h-[9px] rounded-full" style={{ background: scoreColour(v.score) }} /><span className="num">{Math.round(v.score)}</span>
                        </span>
                      )}
                    </div>
                    <div className="px-4 py-3.5 flex flex-col gap-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-ink truncate min-w-0">{v.filename}</span>
                        <StrokeChip stroke={strokeOf(v)} />
                      </div>
                      <div className="text-[13px] text-muted">{[fmtDate(v.upload_time, true), v.skill_level].filter(Boolean).join(" · ")}</div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </Card>
          <FocusPanel summary={summary} failed={summaryFailed} />
          </div>
        </>
      )}
    </div>
  );
}
