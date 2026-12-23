import { useEffect, useMemo, useRef, useState } from "react";
import type { DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { Card, ErrorBox, Icon, PageHeader, btn } from "../components/ui";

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

  // The analysis finishes on the server without this page, so once you leave, its result mustn't pull you back here.
  const left = useRef(false);
  useEffect(() => { left.current = false; return () => { left.current = true; }; }, []);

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
      setJob({ stage: "Queued", progress: 0 });
      // poll the job
      for (;;) {
        await new Promise((r) => setTimeout(r, 1000));
        if (left.current) return;
        const j = await api.job(job_id);
        if (left.current) return;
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
                className={`border-2 border-dashed rounded-[20px] p-6 sm:p-7 flex items-center gap-5 cursor-pointer transition-colors ${dragging ? "border-pool-600 bg-pool-100" : "border-pool-300 bg-pool-50 hover:bg-pool-100/60"}`}
              >
                <input ref={inputRef} type="file" accept="video/*" className="hidden" onChange={(e) => pick(e.target.files?.[0])} />
                <span className="w-[60px] h-[60px] bg-pool-100 text-pool-600 rounded-full flex items-center justify-center shrink-0">
                  <Icon name="upload" size={28} />
                </span>
                <span className="flex flex-col gap-1">
                  <span className="font-bold text-[17px] text-deep">{file ? "Choose a different video" : "Choose a video"}</span>
                  <span className="text-sm text-muted">Click to browse or drag a video here · MP4 or MOV up to {MAX_MB} MB · the first 60 s are analysed</span>
                </span>
              </div>

              {file && preview && (
                <div className="mt-[22px] grid sm:grid-cols-2 gap-5 items-start">
                  <video src={preview} controls muted className="w-full rounded-2xl bg-deep max-h-64" />
                  <div className="space-y-4">
                    <div className="text-sm">
                      <div className="font-bold text-base text-ink truncate">{file.name}</div>
                      <div className="text-muted">{(file.size / 1024 / 1024).toFixed(1)} MB</div>
                    </div>
                    <label className="block">
                      <span className="text-sm font-bold text-deep">Which stroke is this?</span>
                      <select value={stroke} onChange={(e) => setStroke(e.target.value)}
                        className="mt-1.5 w-full h-12 border border-pool-200 rounded-[14px] px-3.5 bg-white text-base focus:ring-2 focus:ring-pool-400 focus:outline-none">
                        {STROKES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                      </select>
                      <span className="block mt-1.5 text-[13px] text-muted">Optional. If you choose a stroke, coaching uses it even when the model disagrees.</span>
                    </label>
                  </div>
                </div>
              )}

              <label className="flex items-start gap-3 mt-[22px] text-[15px] leading-snug text-ink">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 w-5 h-5 shrink-0 accent-pool-600" />
                <span>I consent to SwimSensei processing this video to analyse my technique. I can delete the video and its results at any time from my history.</span>
              </label>

              {error && <div className="mt-4"><ErrorBox message={error.message} tips={error.tips} /></div>}

              <button onClick={start} disabled={!file || !consent}
                className={`${btn.primary} mt-[22px] w-full min-h-14 !text-lg`}>
                Start analysis
              </button>
            </>
          ) : (
            <div className="py-2 sm:py-3" aria-live="polite">
              <h2 className="text-[30px] font-extrabold text-ink">Analysing your swim…</h2>
              <p className="text-muted mt-1.5">This usually takes 10–60 seconds. {job.stage === "Uploading"
                ? "Keep this page open until the video is uploaded."
                : "You can leave this page; the report is saved to your history."}</p>
              <div className="flex justify-between mt-[18px] text-sm"><b>{stageIdx >= 0 ? STAGES[stageIdx] : job.stage}</b><span className="num">{Math.round(overall)}%</span></div>
              <div className="h-3 bg-[#E3EEF2] rounded-full mt-2 overflow-hidden">
                <div className="h-full bg-pool-600 rounded-full transition-all duration-700 motion-reduce:transition-none" style={{ width: `${Math.max(overall, 3)}%` }} />
              </div>
              <ol className="mt-[30px] flex flex-col gap-3.5">
                {STAGES.map((s, i) => {
                  const state = i < stageIdx ? "done" : i === stageIdx ? "active" : "todo";
                  return (
                    <li key={s} className={`flex items-center gap-3.5 text-base ${state === "todo" ? "" : "font-bold"}`}>
                      <span className={`num w-[30px] h-[30px] rounded-full flex items-center justify-center text-[13px] shrink-0 ${state === "done" ? "bg-[#10774F] text-white" : state === "active" ? "bg-pool-600 text-white" : "bg-[#E3EEF2] text-muted"}`}>
                        {state === "done" ? <Icon name="check" size={16} strokeWidth={2.6} /> : i + 1}
                      </span>
                      <span className={state === "todo" ? "text-[#5B7580]" : "text-ink"}>{s}</span>
                      {state === "active" && <span className="w-4 h-4 border-2 border-pool-200 border-t-pool-600 rounded-full animate-spin motion-reduce:animate-none" />}
                    </li>
                  );
                })}
              </ol>
              {stageIdx < 0 && <p className="text-center text-sm text-muted mt-4">{job.stage}…</p>}
            </div>
          )}
        </Card>

        <Card glass title="Tips for an accurate analysis">
          <ul className="flex flex-col gap-3.5 text-[15px] leading-snug">
            {[
              ["Film from the side", "A side-on view (pool deck or underwater) lets the AI see elbows, hips and knees."],
              ["Whole body in frame", "Keep head to feet visible; follow the swimmer if needed."],
              ["Steady and well lit", "Avoid shaky footage, glare and very murky water."],
              ["Several stroke cycles", "10–60 seconds of continuous swimming works best."],
              ["One swimmer", "The pose model tracks a single person."],
            ].map(([t, b]) => (
              <li key={t} className="flex gap-3">
                <span className="w-6 h-6 shrink-0 rounded-full bg-pool-100 text-pool-600 flex items-center justify-center"><Icon name="check" size={14} strokeWidth={2.6} /></span>
                <span><b>{t}.</b> {b}</span>
              </li>
            ))}
          </ul>
          <p className="text-[13px] text-muted mt-5 border-t border-pool-200 pt-4">
            Supported strokes: freestyle, breaststroke and butterfly. Backstroke isn't in the video training data yet; your watch can still detect it.
          </p>
        </Card>
      </div>
    </div>
  );
}
