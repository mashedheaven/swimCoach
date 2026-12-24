import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { Drill } from "../api";
import { Card, EmptyState, ErrorBox, Icon, LaneRope, PageHeader, Spinner, btn, fmtDate } from "../components/ui";

/** Lane drawing in place of a demo video: a stroke-tinted lane, the wall and a play button (no stock photos). */
function LaneArt({ seed }: { seed: number }) {
  const tint = ["#0B6BA3", "#14A06E", "#E3622B", "#2978D6"][seed % 4];
  return (
    <svg aria-hidden viewBox="0 0 300 150" preserveAspectRatio="none" className="absolute inset-0 w-full h-full">
      <rect width="300" height="150" fill="#0A3A52" />
      <rect y="66" width="300" height="18" fill={tint} opacity=".35" />
      <rect x="250" y="56" width="8" height="38" fill="#06283A" />
      <path d="M0 30q25-6 50 0t50 0t50 0t50 0t50 0t50 0M0 118q25-6 50 0t50 0t50 0t50 0t50 0t50 0" stroke="#7FC4E0" strokeOpacity=".3" fill="none" />
    </svg>
  );
}

function DrillCard({ d, rank, onToggle }: { d: Drill; rank?: number; onToggle: (d: Drill) => void }) {
  const highlight = rank && rank <= 2 && !d.completed;
  const [playing, setPlaying] = useState(false);
  return (
    <article className={`bg-white rounded-[20px] overflow-hidden flex flex-col ${highlight ? "border-2 border-lane" : "border border-rule"}`}>
      {d.videoUrl ? (
        <div className="relative aspect-[2/1] bg-deep">
          {playing ? (
            <video src={d.videoUrl} controls autoPlay className="w-full h-full object-cover" />
          ) : (
            <button onClick={() => setPlaying(true)} className="absolute inset-0 group" aria-label={`Play ${d.name} demo`}>
              <video src={`${d.videoUrl}#t=1`} preload="metadata" muted className="w-full h-full object-cover opacity-80" />
              <span className="absolute inset-0 flex items-center justify-center">
                <span className="glass-panel w-[52px] h-[52px] rounded-full flex items-center justify-center text-ink group-hover:scale-110 transition-transform motion-reduce:transition-none">
                  <Icon name="play" size={22} strokeWidth={2} />
                </span>
              </span>
            </button>
          )}
        </div>
      ) : (
        <div className="relative aspect-[2/1] overflow-hidden">
          <LaneArt seed={d.id} />
          <span className="absolute bottom-2.5 left-2.5 glass-panel-dark text-white text-xs font-bold rounded-full px-2.5 py-1">No demo video yet</span>
        </div>
      )}
      <div className="p-[18px] flex flex-col gap-2 flex-1">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-[19px] font-bold text-ink">{d.name}</h3>
          {rank && <span className="num text-xs font-semibold bg-lane text-ink rounded-full px-2.5 py-1 whitespace-nowrap">#{rank}</span>}
        </div>
        {d.reason && <p className="text-[13px] font-bold text-pool-600">{d.reason}</p>}
        <p className="text-sm leading-snug text-[#22404C] flex-1">{d.description}</p>
        <div className="flex flex-wrap gap-2 text-xs font-bold">
          <span className="num bg-[#E2F0F8] text-deep rounded-full px-2.5 py-1">{d.reps}</span>
          <span className="bg-[#EEF3F5] text-[#22404C] rounded-full px-2.5 py-1 capitalize">{d.strokes === "all" ? "All strokes" : d.strokes.replace(/,/g, ", ")}</span>
        </div>
        <p className="text-xs text-muted"><b>Focus:</b> {d.focus}</p>
        <button onClick={() => onToggle(d)}
          className={`${d.completed ? `${btn.ghost} !text-[#10774F]` : btn.primary} w-full mt-1.5`}>
          {d.completed && <Icon name="check" size={16} strokeWidth={2.4} />}{d.completed ? "Completed (undo)" : "Mark as completed"}
        </button>
      </div>
    </article>
  );
}

export default function Drills() {
  const [data, setData] = useState<Awaited<ReturnType<typeof api.drills>> | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => { api.drills().then(setData).catch((e) => setError(e.message)); }, []);

  const toggle = async (d: Drill) => {
    const completed = !d.completed;
    await api.completeDrill(d.id, completed, data?.source?.video_id);
    setData((prev) => prev && {
      ...prev,
      recommended: prev.recommended.map((x) => (x.id === d.id ? { ...x, completed } : x)),
      drills: prev.drills.map((x) => (x.id === d.id ? { ...x, completed } : x)),
    });
  };

  if (error) return <ErrorBox message={error} />;
  if (!data) return <Card><Spinner label="Loading drills…" /></Card>;

  const recIds = new Set(data.recommended.map((d) => d.id));
  const library = data.drills.filter((d) => !recIds.has(d.id) && (filter === "all" || d.strokes === "all" || d.strokes.includes(filter)));
  const done = data.recommended.filter((d) => d.completed).length;

  return (
    <div className="space-y-8">
      <PageHeader title="Corrective drills" subtitle="Personalised exercises based on your AI feedback" />

      <section>
        <div className="flex flex-wrap items-end justify-between gap-2 mb-4">
          <div>
            <h2 className="text-[26px] font-extrabold text-ink">Recommended for you</h2>
            {data.source && (
              <p className="text-muted text-[15px] mt-1">
                From your <Link className="text-pool-600 font-bold underline-offset-2 hover:underline" to={`/analysis/${data.source.video_id}`}>{data.source.stroke} analysis</Link> on {fmtDate(data.source.upload_time)} · {done}/{data.recommended.length} completed
              </p>
            )}
          </div>
          <LaneRope floats={14} className="w-[220px] hidden sm:flex" />
        </div>
        {data.recommended.length === 0 ? (
          <Card><EmptyState title="No recommendations yet" body="Analyze a swim and we'll prioritise drills for the issues we find." cta={{ to: "/upload", label: "Analyze a swim" }} /></Card>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-[18px]">
            {data.recommended.map((d, i) => <DrillCard key={d.id} d={d} rank={i + 1} onToggle={toggle} />)}
          </div>
        )}
      </section>

      <section>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-[26px] font-extrabold text-ink">Drill library</h2>
          <div className="glass-panel flex gap-1 p-1 rounded-[14px]" role="group" aria-label="Filter by stroke">
            {["all", "freestyle", "breaststroke", "butterfly"].map((s) => (
              <button key={s} onClick={() => setFilter(s)} aria-pressed={filter === s}
                className={`min-h-10 px-3.5 rounded-[10px] text-sm font-bold capitalize ${filter === s ? "bg-pool-600 text-white" : "text-deep hover:bg-white/60"}`}>{s}</button>
            ))}
          </div>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-[18px]">
          {library.map((d) => <DrillCard key={d.id} d={d} onToggle={toggle} />)}
        </div>
      </section>
    </div>
  );
}
