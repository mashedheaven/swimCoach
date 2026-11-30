import { useEffect, useMemo, useRef, useState } from "react";
import type { DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { Card, ErrorBox, PageHeader } from "../components/ui";

const MAX_MB = 300;
const STAGES = [
  "Extracting frames",
  "Detecting body landmarks",
  "Building temporal features",
  "Running stroke classifiers",
  "Measuring biomechanics",
  "Rendering visual feedback",
];
const STROKES = [
  { value: "", label: "Auto-detect" },
  { value: "freestyle", label: "Freestyle" },
  { value: "breaststroke", label: "Breaststroke" },
  { value: "butterfly", label: "Butterfly" },
];

export default function Upload() {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [stroke, setStroke] = useState("");
  const [consent, setConsent] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [job, setJob] = useState<{ stage: string; progress: number } | null>(null);
  const [error, setError] = useState<{ message: string; tips?: string[] } | null>(null);

  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const pick = (f?: File | null) => {
    setError(null);
    if (!f) return;
    if (!f.type.startsWith("video/") && !/\.(mp4|mov|m4v|avi|mkv|webm)$/i.test(f.name)) {
      setError({ message: "Please choose a video file (MP4 or MOV)." });
      return;
    }
    if (f.size > MAX_MB * 1024 * 1024) {
      setError({ message: `File too large. The maximum is ${MAX_MB} MB.` });
      return;
    }
    setFile(f);
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    pick(e.dataTransfer.files?.[0]);
  };

  const start = async () => {
    if (!file) return;
    setError(null);
    setJob({ stage: "Uploading", progress: 0 });
    try {
      const { job_id } = await api.startAnalysis(file, stroke);
      // poll the job
      for (;;) {
        await new Promise((r) => setTimeout(r, 1000));
        const j = await api.job(job_id);
        if (j.status === "done" && j.result) {
          navigate(`/analysis/${j.result.video_id}`, { state: { fresh: true } });
          return;
        }
        if (j.status === "error") {
          setError({ message: j.error || "Analysis failed", tips: j.tips });
          setJob(null);
          return;
        }
        setJob({ stage: j.stage, progress: j.stage_progress });
      }
    } catch (e) {
      const err = e as ApiError;
      setError({ message: err.message, tips: err.tips });
      setJob(null);
    }
  };

  const stageIdx = job ? STAGES.indexOf(job.stage) : -1;
  const overall = job ? Math.round(((Math.max(stageIdx, 0) + (stageIdx >= 0 ? job.progress : 0)) / STAGES.length) * 100) : 0;

  return (
    <div>
      <PageHeader title="Analyze your stroke" subtitle="Upload a swimming clip to get AI-powered feedback." />
      <div className="grid lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          {!job ? (
            <>
              <div
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
                onClick={() => inputRef.current?.click()}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && inputRef.current?.click()}
                role="button"
                tabIndex={0}
                className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-colors ${dragging ? "border-pool-500 bg-pool-50" : "border-pool-300 hover:bg-pool-50/60"}`}
              >
                <input ref={inputRef} type="file" accept="video/*" className="hidden" onChange={(e) => pick(e.target.files?.[0])} />
                <div className="w-14 h-14 bg-pool-100 text-pool-600 rounded-full flex items-center justify-center mx-auto mb-3">
                  <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" /></svg>
                </div>
                <p className="font-semibold text-pool-800">{file ? "Choose a different video" : "Click to browse or drag a video here"}</p>
                <p className="text-sm text-slate-500 mt-1">MP4 or MOV up to {MAX_MB} MB · the first 60 s are analysed</p>
              </div>

              {file && preview && (
                <div className="mt-5 grid sm:grid-cols-2 gap-4 items-start">
                  <video src={preview} controls muted className="w-full rounded-xl bg-black max-h-64" />
                  <div className="space-y-4">
                    <div className="text-sm">
                      <div className="font-semibold text-pool-900 truncate">{file.name}</div>
                      <div className="text-slate-500">{(file.size / 1024 / 1024).toFixed(1)} MB</div>
                    </div>
                    <label className="block">
                      <span className="text-sm font-semibold text-slate-700">Which stroke is this?</span>
                      <select value={stroke} onChange={(e) => setStroke(e.target.value)}
                        className="mt-1 w-full border border-pool-200 rounded-xl px-3 py-2.5 bg-white focus:ring-2 focus:ring-pool-400 focus:outline-none">
                        {STROKES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                      </select>
                      <span className="text-xs text-slate-500">Optional. If you choose a stroke, coaching uses it even when the model disagrees.</span>
                    </label>
                  </div>
                </div>
              )}

              <label className="flex items-start gap-3 mt-6 text-sm text-slate-700">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 w-4 h-4 accent-pool-600" />
                <span>I consent to SwimSensei processing this video to analyse my technique. I can delete the video and its results at any time from my history.</span>
              </label>

              {error && <div className="mt-4"><ErrorBox message={error.message} tips={error.tips} /></div>}

              <button onClick={start} disabled={!file || !consent}
                className="mt-5 w-full py-3.5 rounded-xl font-bold text-lg bg-pool-600 text-white shadow-md hover:bg-pool-700 disabled:bg-slate-200 disabled:text-slate-400 disabled:shadow-none">
                Start analysis
              </button>
            </>
          ) : (
            <div className="py-6" aria-live="polite">
              <h2 className="text-xl font-bold text-pool-900 text-center">Analysing your swim…</h2>
              <p className="text-center text-slate-500 text-sm mt-1">This usually takes 10–60 seconds.</p>
              <div className="h-3 bg-slate-100 rounded-full mt-6 overflow-hidden">
                <div className="h-full bg-pool-500 rounded-full transition-all duration-700" style={{ width: `${Math.max(overall, 3)}%` }} />
              </div>
              <ol className="mt-6 space-y-2.5">
                {STAGES.map((s, i) => {
                  const state = i < stageIdx ? "done" : i === stageIdx ? "active" : "todo";
                  return (
                    <li key={s} className="flex items-center gap-3 text-sm">
                      <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${state === "done" ? "bg-green-600 text-white" : state === "active" ? "bg-pool-600 text-white" : "bg-slate-200 text-slate-500"}`}>
                        {state === "done" ? "✓" : i + 1}
                      </span>
                      <span className={state === "todo" ? "text-slate-400" : "text-pool-900 font-medium"}>{s}</span>
                      {state === "active" && <span className="w-4 h-4 border-2 border-pool-200 border-t-pool-600 rounded-full animate-spin" />}
                    </li>
                  );
                })}
              </ol>
              {stageIdx < 0 && <p className="text-center text-sm text-slate-500 mt-4">{job.stage}…</p>}
            </div>
          )}
        </Card>

        <Card title="Tips for an accurate analysis">
          <ul className="space-y-3 text-sm text-slate-700">
            {[
              ["Film from the side", "A side-on view (pool deck or underwater) lets the AI see elbows, hips and knees."],
              ["Whole body in frame", "Keep head to feet visible; follow the swimmer if needed."],
              ["Steady & well lit", "Avoid shaky footage, glare and very murky water."],
              ["Several stroke cycles", "10–60 seconds of continuous swimming works best."],
              ["One swimmer", "The pose model tracks a single person."],
            ].map(([t, b]) => (
              <li key={t} className="flex gap-3">
                <span className="mt-0.5 w-5 h-5 shrink-0 rounded-full bg-pool-100 text-pool-700 text-xs font-bold flex items-center justify-center">✓</span>
                <span><span className="font-semibold text-pool-900">{t}.</span> {b}</span>
              </li>
            ))}
          </ul>
          <p className="text-xs text-slate-500 mt-5 border-t pt-4">
            Supported strokes: freestyle, breaststroke and butterfly. Backstroke isn't in the training data yet.
          </p>
        </Card>
      </div>
    </div>
  );
}
