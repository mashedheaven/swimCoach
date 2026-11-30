import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { Drill } from "../api";
import { Card, EmptyState, ErrorBox, PageHeader, Spinner, fmtDate } from "../components/ui";

function DrillCard({ d, rank, onToggle }: { d: Drill; rank?: number; onToggle: (d: Drill) => void }) {
  const [playing, setPlaying] = useState(false);
  return (
    <div className={`bg-white rounded-2xl shadow-lg overflow-hidden flex flex-col border ${rank && rank <= 2 && !d.completed ? "border-accent-yellow ring-4 ring-accent-yellow/20" : "border-white/60"}`}>
      {d.videoUrl ? (
        <div className="relative aspect-video bg-pool-900">
          {playing ? (
            <video src={d.videoUrl} controls autoPlay className="w-full h-full object-cover" />
          ) : (
            <button onClick={() => setPlaying(true)} className="absolute inset-0 group" aria-label={`Play ${d.name} demo`}>
              <video src={`${d.videoUrl}#t=1`} preload="metadata" muted className="w-full h-full object-cover opacity-80" />
              <span className="absolute inset-0 flex items-center justify-center">
                <span className="w-14 h-14 rounded-full bg-white/90 flex items-center justify-center shadow-lg group-hover:scale-110 transition">
                  <svg className="w-6 h-6 text-pool-700 ml-1" fill="currentColor" viewBox="0 0 20 20"><path d="M6 4l10 6-10 6V4z" /></svg>
                </span>
              </span>
            </button>
          )}
        </div>
      ) : (
        <div className="aspect-video bg-gradient-to-br from-pool-100 to-pool-200 flex items-center justify-center text-pool-500 text-sm font-medium">No demo video yet</div>
      )}
      <div className="p-5 flex flex-col flex-1">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-lg font-bold text-pool-900">{d.name}</h3>
          {rank && <span className="text-xs font-bold bg-accent-yellow text-pool-900 rounded-full px-2 py-0.5 whitespace-nowrap">#{rank}</span>}
        </div>
        {d.reason && <p className="text-xs font-semibold text-pool-600 mt-1">{d.reason}</p>}
        <p className="text-sm text-slate-700 mt-2 flex-1">{d.description}</p>
        <div className="flex flex-wrap gap-2 mt-3 text-xs">
          <span className="bg-pool-50 text-pool-800 font-semibold rounded-lg px-2 py-1">{d.reps}</span>
          <span className="bg-slate-100 text-slate-700 rounded-lg px-2 py-1 capitalize">{d.strokes === "all" ? "All strokes" : d.strokes.replace(/,/g, ", ")}</span>
        </div>
        <p className="text-xs text-slate-500 mt-2"><b>Focus:</b> {d.focus}</p>
        <button onClick={() => onToggle(d)}
          className={`mt-4 w-full py-2.5 rounded-xl font-semibold text-sm ${d.completed ? "bg-green-100 text-green-800 hover:bg-green-200" : "bg-pool-600 text-white hover:bg-pool-700"}`}>
          {d.completed ? "✓ Completed (undo)" : "Mark as completed"}
        </button>
      </div>
    </div>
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
            <h2 className="text-xl font-bold text-white drop-shadow">Recommended for you</h2>
            {data.source && (
              <p className="text-pool-100 text-sm">
                From your <Link className="underline" to={`/analysis/${data.source.video_id}`}>{data.source.stroke} analysis</Link> on {fmtDate(data.source.upload_time)} · {done}/{data.recommended.length} completed
              </p>
            )}
          </div>
        </div>
        {data.recommended.length === 0 ? (
          <Card><EmptyState title="No recommendations yet" body="Analyze a swim and we'll prioritise drills for the issues we find." cta={{ to: "/upload", label: "Analyze a swim" }} /></Card>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {data.recommended.map((d, i) => <DrillCard key={d.id} d={d} rank={i + 1} onToggle={toggle} />)}
          </div>
        )}
      </section>

      <section>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-xl font-bold text-white drop-shadow">Drill library</h2>
          <div className="flex gap-1 bg-white/90 rounded-xl p-1">
            {["all", "freestyle", "breaststroke", "butterfly"].map((s) => (
              <button key={s} onClick={() => setFilter(s)}
                className={`px-3 py-1.5 rounded-lg text-sm font-semibold capitalize ${filter === s ? "bg-pool-600 text-white" : "text-pool-800 hover:bg-pool-50"}`}>{s}</button>
            ))}
          </div>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {library.map((d) => <DrillCard key={d.id} d={d} onToggle={toggle} />)}
        </div>
      </section>
    </div>
  );
}
