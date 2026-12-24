import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, titleCase } from "../api";
import type { Analysis as AnalysisT, Finding, FrameCard, Stroke } from "../api";
import { Card, ErrorBox, Icon, Meter, ScoreRing, SERIES, STATUS, STROKE_COLOUR, SkillBadge, Spinner, StatusBadge, btn, fmtDate } from "../components/ui";

const STROKES: Stroke[] = ["freestyle", "breaststroke", "butterfly"];

function RangeBar({ f }: { f: Finding }) {
  const max = f.feature === "trunk_tilt" ? 90 : 180;
  const pct = (v: number) => `${Math.max(0, Math.min(100, (v / max) * 100))}%`;
  const band = (lo: number, hi: number) => ({ left: pct(lo), width: `calc(${pct(hi)} - ${pct(lo)})` });
  return (
    <div className="relative h-9" aria-hidden>
      <div className="absolute inset-x-0 top-[14px] h-2 rounded-full bg-[#E3EEF2]" />
      <div className="absolute top-[10px] h-4 rounded-md bg-[#C3D6DD]" style={band(f.reference.p25, f.reference.p75)} title="Expert typical range" />
      <div className="absolute top-[14px] h-2 rounded-full" style={{ ...band(f.user.p25, f.user.p75), background: SERIES[0], opacity: 0.85 }} title="Your typical range" />
      <div className="absolute top-[6px] w-0.5 h-6 bg-ink" style={{ left: pct(f.reference.median) }} />
      <div className="absolute top-[8px] w-3 h-5 -ml-1.5 rounded-sm border-2 border-white" style={{ left: pct(f.user.median), background: SERIES[0] }} />
      <div className="absolute inset-x-0 top-[26px] flex justify-between text-[10px] text-muted"><span>0°</span><span>{max / 2}°</span><span>{max}°</span></div>
    </div>
  );
}

function ProbBar({ probs }: { probs: Record<string, number> }) {
  return (
    <>
      <div className="flex h-2.5 rounded-full overflow-hidden gap-0.5">
        {Object.entries(probs).map(([s, p]) => <div key={s} style={{ width: `${p * 100}%`, background: STROKE_COLOUR[s] }} title={`${s} ${Math.round(p * 100)}%`} />)}
      </div>
      <div className="flex flex-wrap gap-x-3.5 gap-y-1 mt-2 text-[13px] text-muted">
        {Object.entries(probs).map(([s, p]) => (
          <span key={s} className="flex items-center gap-1.5"><span className="w-[9px] h-[9px] rounded-full" style={{ background: STROKE_COLOUR[s] }} />{s} {Math.round(p * 100)}%</span>
        ))}
      </div>
    </>
  );
}

function Strip({ labels, label }: { labels: (string | null)[]; label: string }) {
  return (
    <div className="flex h-4 rounded-full overflow-hidden gap-px" role="img" aria-label={label}>
      {labels.map((s, i) => <div key={i} className="flex-1" style={{ background: s ? STROKE_COLOUR[s] : "#C3CFD4" }} title={s ?? "not swimming / skipped"} />)}
    </div>
  );
}

function FrameModal({ frame, onClose }: { frame: FrameCard; onClose: () => void }) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-[100] bg-black/80 flex items-center justify-center p-4" onClick={onClose} role="dialog" aria-modal>
      <div className="bg-white rounded-2xl max-w-4xl w-full overflow-hidden" onClick={(e) => e.stopPropagation()}>
        <img src={frame.url} alt={`Frame at ${frame.time}s`} className="w-full max-h-[70vh] object-contain bg-black" />
        <div className="p-4 flex justify-between gap-4">
          <div className="text-sm space-y-1">
            <div className="font-semibold text-ink">t = {frame.time.toFixed(1)} s {frame.anomaly && <span className="ml-2 text-amber-700">⚠ unusual posture</span>}</div>
            {frame.notes.map((n) => <p key={n} className="text-[#22404C]">{n}</p>)}
            <p className="text-muted">{frame.angles.join(" · ")}</p>
          </div>
          <button onClick={onClose} className="self-start px-3 py-1.5 rounded-lg border text-sm font-semibold">Close</button>
        </div>
      </div>
    </div>
  );
}

export default function Analysis() {
  const { videoId } = useParams();
  const navigate = useNavigate();
  const [a, setA] = useState<AnalysisT | null>(null);
  const [error, setError] = useState("");
  const [frame, setFrame] = useState<FrameCard | null>(null);
  const [showTable, setShowTable] = useState(false);
  const [fixing, setFixing] = useState(false);
  const [relabel, setRelabel] = useState<{ stage: string } | null>(null);
  const [notice, setNotice] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const load = useCallback(() => api.analysis(videoId!).then(setA).catch((e) => setError(e.message)), [videoId]);
  useEffect(() => { load(); }, [load]);

  const remove = async () => {
    if (!a) return;
    await api.deleteVideo(a.video_id);
    navigate("/progress");
  };

  const chooseStroke = async (stroke: Stroke) => {
    if (!a) return;
    setNotice(""); setFixing(false);
    try {
      const res = await api.setStroke(a.video_id, stroke);
      if (res.status === "confirmed") {
        setNotice(res.warning ?? "Thanks! Your confirmation is saved and will be used to retrain the stroke classifier.");
        load();
        return;
      }
      setRelabel({ stage: "Queued" });
      for (;;) {
        await new Promise((r) => setTimeout(r, 1000));
        const j = await api.job(res.job_id!);
        if (j.status === "done") { setRelabel(null); setNotice(`Re-analysed as ${stroke}. Your correction is saved as training data.`); load(); return; }
        if (j.status === "error") { setRelabel(null); setError(j.error || "Re-analysis failed"); return; }
        setRelabel({ stage: j.stage });
      }
    } catch (e) {
      setRelabel(null);
      setError((e as Error).message);
    }
  };

  if (error) return <ErrorBox message={error} />;
  if (!a) return <Card><Spinner label="Loading analysis…" /></Card>;

  const c = a.classification;
  const v1 = c.v1;
  const clip = c.clip;
  const video = c.video ?? null;
  const anomalyY = a.timeline.map((p) => ({ ...p, flagged: p.anomaly === 1 ? 182 : null }));
  const influence = v1 ? (v1.explanation.clip_joint_influence.length ? v1.explanation.clip_joint_influence : v1.explanation.global_joint_importance) : [];
  const maxInf = Math.max(...influence.map((j) => j.influence ?? j.importance ?? 0), 0.0001);
  const hasTechnique = a.scores.overall != null;
  const baseSource = c.source.replace("+watch", "");   // "+watch": combined with a watch worn while filming
  const sourceText = (baseSource === "video" ? "the VideoMAE motion classifier" : baseSource === "clip" ? "the CLIP vision classifier" : "the 5-model pose ensemble")
    + (c.fused ? " and your watch" : "");
  const watch = a.watch?.probabilities ? a.watch : null;

  return (
    <div className="space-y-6">
      {/* ---------- Header ---------- */}
      <Card>
        <div className="flex flex-col md:flex-row gap-6 md:items-center">
          {hasTechnique ? <ScoreRing value={a.scores.overall!} size={150} /> : (
            <div className="w-[150px] h-[150px] shrink-0 rounded-full border-[13px] border-[#DCEBF0] flex items-center justify-center text-center text-xs text-muted px-3">No technique score</div>
          )}
          <div className="flex-1 min-w-0">
            <p className="text-sm text-muted truncate">{a.filename} · {fmtDate(a.upload_time, true)}</p>
            <h1 className="text-[34px] sm:text-[42px] font-extrabold text-ink mt-1.5 flex items-center gap-3.5 flex-wrap">
              {titleCase(a.stroke)}
              {a.confirmed_stroke === a.stroke && <span className="inline-flex items-center gap-1.5 font-sans text-[13px] font-bold bg-[#E2F4EC] text-[#10774F] rounded-full px-2.5 py-1 tracking-normal"><Icon name="check" size={14} strokeWidth={2.6} />confirmed by you</span>}
            </h1>
            <div className="flex flex-wrap items-center gap-2 mt-2">
              {a.skillLevel && <SkillBadge level={a.skillLevel} />}
              <span className="text-[15px] text-[#22404C]">
                {a.stroke_source === "user"
                  ? <>Stroke set by you · {sourceText} predicted <b>{a.model_stroke}</b> ({Math.round(c.confidence * 100)}%)</>
                  : <>Recognised by {sourceText} with <b>{Math.round(c.confidence * 100)}%</b> confidence</>}
              </span>
            </div>
            <div className="mt-3.5 max-w-[520px]"><ProbBar probs={c.probabilities} /></div>
          </div>
          <div className="flex flex-wrap md:flex-col gap-2.5">
            <Link to="/upload" className={btn.primary}>Analyze another</Link>
            {confirmDelete ? (
              <div className="flex gap-1">
                <button onClick={remove} className={`${btn.primary} !bg-[#BB3328] hover:!bg-[#9E2A21] !px-3.5`}>Delete forever</button>
                <button onClick={() => setConfirmDelete(false)} className={`${btn.ghost} !px-3.5`}>Cancel</button>
              </div>
            ) : (
              <button onClick={() => setConfirmDelete(true)} className={btn.danger}>Delete</button>
            )}
          </div>
        </div>

        {/* ---------- Stroke confirmation ---------- */}
        <div className="mt-[22px] rounded-2xl border border-rule px-4 py-3.5 flex flex-wrap items-center gap-3 text-[15px]">
          {relabel ? (
            <span className="flex items-center gap-2 text-pool-800 font-medium">
              <span className="w-4 h-4 border-2 border-pool-200 border-t-pool-600 rounded-full animate-spin" />Re-analysing with the corrected stroke: {relabel.stage}…
            </span>
          ) : fixing ? (
            <>
              <span className="font-semibold text-ink">Which stroke is it?</span>
              {STROKES.map((s) => (
                <button key={s} onClick={() => chooseStroke(s)}
                  className={`${s === a.stroke ? btn.primary : btn.ghost} !min-h-10 capitalize`}>{s}</button>
              ))}
              <button onClick={() => setFixing(false)} className="text-muted hover:underline">Cancel</button>
            </>
          ) : (
            <>
              <span>Is <b>{a.stroke}</b> right?</span>
              {a.confirmed_stroke !== a.stroke && (
                <button onClick={() => chooseStroke(a.stroke)} className={`${btn.ghost} !min-h-10 !text-[#10774F]`}>Yes, correct</button>
              )}
              <button onClick={() => setFixing(true)} className={`${btn.ghost} !min-h-10`}>Wrong stroke?</button>
              <span className="text-[13px] text-muted">Your answer improves the classifier on its next retrain.</span>
            </>
          )}
        </div>
        {notice && <p className="mt-3 text-sm text-green-800 bg-green-50 border border-green-200 rounded-xl p-3">{notice}</p>}

        {a.warnings.length > 0 && (
          <div className="mt-4 bg-amber-50 border border-amber-200 rounded-xl p-3 text-sm text-amber-900 space-y-1">
            {a.warnings.map((w) => <p key={w}>⚠ {w}</p>)}
          </div>
        )}
      </Card>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* ---------- Coaching ---------- */}
        <Card title="Your coaching plan" subtitle={hasTechnique ? "Biggest deviations from the experts first" : undefined} className="lg:col-span-2">
          {a.feedback.cues.length === 0 ? (
            <ul className="space-y-2">{a.feedback.suggestions.map((s) => (
              <li key={s} className={`px-4 py-3.5 rounded-2xl text-[15px] ${hasTechnique ? "bg-[#E2F4EC] text-[#0B4D33]" : "bg-pool-50 text-ink"}`}>{s}</li>
            ))}</ul>
          ) : (
            <ol className="flex flex-col gap-3">
              {a.feedback.cues.map((cue, i) => (
                <li key={cue.feature} className="flex gap-3.5 p-4 rounded-2xl border border-rule">
                  <span className="num w-8 h-8 shrink-0 rounded-full bg-pool-600 text-white flex items-center justify-center text-sm">{i + 1}</span>
                  <div>
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <b className="text-base text-ink">{cue.label}</b>
                      <StatusBadge status={cue.severity} />
                    </div>
                    <p className="text-[15px] leading-normal text-[#22404C] mt-1.5">{cue.message}</p>
                  </div>
                </li>
              ))}
              {a.feedback.suggestions.slice(a.feedback.cues.length).map((s) => (
                <li key={s} className="flex gap-3 items-center px-4 py-3.5 rounded-2xl bg-[#EEF7FA] text-[15px] text-ink"><Icon name="clock" size={18} className="text-pool-600" />{s}</li>
              ))}
            </ol>
          )}
        </Card>

        {/* ---------- Score breakdown ---------- */}
        <Card title="Score breakdown">
          <div className="flex flex-col gap-[18px]">
            <Meter label="Technique" value={a.scores.technique} hint={a.scores.technique == null ? "Needs a tracked body (side-on view)" : "How closely your joint angles match the expert swimmers"} />
            <Meter label="Rhythm consistency" value={a.scores.consistency} hint={a.scores.consistency == null ? "Not measurable for this clip" : "Regularity of your arm cycle"} />
            <Meter label="Streamline and reach" value={a.scores.efficiency} hint="Body line, hip position and arm extension" />
            <Meter label="Stroke confidence" value={a.scores.confidence} hint="Classifier probability for this stroke" />
            <Meter label="Posture anomaly-free" value={a.scores.anomaly_free} hint="Share of frames the anomaly model considers expert-like" />
          </div>
          <div className="grid grid-cols-2 gap-3 mt-5 pt-[18px] border-t border-rule">
            <div><div className="text-muted text-[13px]">Stroke rate{a.metrics.strokeRateSource === "watch" && " · by your watch"}</div>
              <div className="num font-semibold text-ink text-[22px]">{a.metrics.strokeRate ? `${Math.round(a.metrics.strokeRate)}/min` : "n/a"}</div>
              {a.metrics.referenceStrokeRate && <div className="text-[12.5px] text-muted">experts ≈ {Math.round(a.metrics.referenceStrokeRate)}/min</div>}</div>
            <div><div className="text-muted text-[13px]">Swimmer tracked</div><div className="num font-semibold text-ink text-[22px]">{Math.round(a.pose.detection_rate * 100)}%</div>
              <div className="text-[12.5px] text-muted">{a.pose.detected}/{a.pose.frames} frames</div></div>
          </div>
        </Card>
      </div>

      {/* ---------- Watch worn while filming ---------- */}
      {watch && (
        <Card glass title="Your watch during this clip"
          subtitle={`${watch.source === "wear_os" ? "Wear OS" : "Apple Watch"} accelerometer and gyroscope, classified every second by the wrist-motion model`}>
          <div className="grid md:grid-cols-2 gap-7">
            <div>
              <p className="text-[15px] mb-3">
                Wrist motion says <b className="capitalize">{watch.style}</b>
                {watch.swimming_fraction < 0.95 && <> (swimming {Math.round(watch.swimming_fraction * 100)}% of the clip)</>}
              </p>
              <ProbBar probs={watch.probabilities!} />
              {!watch.aligned && <p className="text-xs text-muted mt-2">This video's time didn't line up with the swim, so this is the whole swim's average.</p>}
            </div>
            <div className="text-[15px] leading-relaxed flex flex-col gap-2.5">
              {watch.fused && (
                <p>Video and watch combined: <b className="capitalize">{watch.fused.stroke}</b> {Math.round(watch.fused.confidence * 100)}%.
                  <span className="text-muted"> The camera and the wrist sense the swimmer independently, so their probabilities are multiplied.</span></p>
              )}
              {watch.fused?.note && <p className="text-muted">{watch.fused.note}</p>}
              {watch.stroke_rate && <p>Stroke rate <b>{Math.round(watch.stroke_rate)}/min</b>, measured at the wrist.</p>}
              {watch.suggests && a.confirmed_stroke == null && !relabel && (
                <button onClick={() => chooseStroke(watch.suggests!)} className={`${btn.primary} self-start capitalize`}>
                  Re-analyse as {watch.suggests}
                </button>
              )}
            </div>
          </div>
        </Card>
      )}

      {/* ---------- Biomechanics ---------- */}
      {a.biomechanics.length > 0 && (
        <Card title="Joint angles vs expert swimmers" subtitle={`Measured on the camera-facing side across ${a.pose.detected} frames, compared with the ${a.stroke} reference built from the training videos`}
          action={<button onClick={() => setShowTable(!showTable)} className={`${btn.ghost} !min-h-10 whitespace-nowrap`}>{showTable ? "Show chart" : "Show table"}</button>}>
          <div className="flex flex-wrap gap-4 text-xs text-muted mb-3">
            <span className="flex items-center gap-1.5"><span className="w-5 h-3 rounded bg-[#C3D6DD]" />Expert typical range (25–75%)</span>
            <span className="flex items-center gap-1.5"><span className="w-5 h-2 rounded" style={{ background: SERIES[0] }} />Your typical range</span>
            <span className="flex items-center gap-1.5"><span className="w-0.5 h-3 bg-ink" />Expert median</span>
            <span className="flex items-center gap-1.5"><span className="w-2 h-3 rounded-sm" style={{ background: SERIES[0] }} />Your median</span>
          </div>
          {showTable ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead><tr className="text-left text-muted border-b"><th className="py-2">Measure</th><th>Your median</th><th>Your range</th><th>Expert median</th><th>Expert range</th><th>Status</th></tr></thead>
                <tbody>{a.biomechanics.map((f) => (
                  <tr key={f.feature} className="border-b last:border-0"><td className="py-2 font-medium">{f.label}</td><td>{f.user.median}°</td><td>{f.user.p25}–{f.user.p75}°</td>
                    <td>{f.reference.median}°</td><td>{f.reference.p25}–{f.reference.p75}°</td><td><StatusBadge status={f.status} /></td></tr>
                ))}</tbody>
              </table>
            </div>
          ) : (
            <div className="grid md:grid-cols-2 gap-x-10 gap-y-[18px]">
              {a.biomechanics.map((f) => (
                <div key={f.feature}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-ink text-[15px]">{f.label}</span>
                    <StatusBadge status={f.status} />
                  </div>
                  <RangeBar f={f} />
                  <p className="text-[13px] text-muted">You: median {f.user.median}° (range {f.user.p25}–{f.user.p75}°) · Experts: {f.reference.median}° ({f.reference.p25}–{f.reference.p75}°)</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* ---------- Timeline ---------- */}
      {a.pose_ok !== false && a.timeline.some((p) => p.pose) && (
        <Card title="Frame-by-frame joint angles" subtitle="Elbow and knee angle over the clip. Orange markers show frames the anomaly model found unusual.">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={anomalyY} margin={{ top: 8, right: 16, bottom: 4, left: -8 }}>
                <CartesianGrid stroke="#E1EDF1" vertical={false} />
                <XAxis dataKey="t" type="number" domain={["dataMin", "dataMax"]} tickFormatter={(v) => `${Math.round(v)}s`} stroke="#5B7580" fontSize={12} />
                <YAxis domain={[0, 190]} ticks={[0, 45, 90, 135, 180]} tickFormatter={(v) => `${v}°`} stroke="#5B7580" fontSize={12} />
                <Tooltip labelFormatter={(v) => `t = ${Number(v).toFixed(1)} s`}
                  formatter={(v, n) => (n === "Unusual frame" ? ["flagged", n] : [`${v}°`, n])} />
                <Legend verticalAlign="top" height={28} iconType="plainline" itemSorter={(it) => ["elbow", "knee", "flagged"].indexOf(String(it.dataKey))} />
                <Line type="monotone" dataKey="elbow" name="Elbow angle" stroke={SERIES[0]} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="knee" name="Knee angle" stroke={SERIES[1]} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
                <Line dataKey="flagged" name="Unusual frame" stroke={STATUS.serious} strokeWidth={0} legendType="circle" isAnimationActive={false}
                  dot={{ r: 4, fill: STATUS.serious, stroke: "#fff", strokeWidth: 2 }} activeDot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-muted mt-1">Gaps mean the swimmer wasn't detected in those frames (splash, occlusion or out of frame).</p>
        </Card>
      )}

      {/* ---------- Frames ---------- */}
      {a.frames.length > 0 && (
        <Card title="Visual feedback" subtitle="Skeleton overlay: green = on target, amber = watch, red = fix first. Click a frame to enlarge.">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {a.frames.map((f) => (
              <button key={f.url} onClick={() => setFrame(f)} className="text-left group rounded-xl overflow-hidden border border-rule hover:shadow-lg transition bg-white">
                <div className="relative aspect-video bg-black">
                  <img src={f.url} alt={`Annotated frame at ${f.time}s`} loading="lazy" className="w-full h-full object-cover group-hover:scale-105 transition" />
                  {f.anomaly && <span className="absolute top-1.5 right-1.5 text-[10px] font-bold bg-amber-400 text-amber-950 px-1.5 py-0.5 rounded">⚠ unusual</span>}
                </div>
                <div className="p-2 text-xs">
                  <div className="font-semibold text-ink">{f.time.toFixed(1)} s</div>
                  <div className="text-muted line-clamp-2">{f.notes[0]}</div>
                </div>
              </button>
            ))}
          </div>
        </Card>
      )}

      {/* ---------- How the stroke was recognised ---------- */}
      <div className="grid lg:grid-cols-2 gap-6">
        {video && (
          <div className="lg:col-span-2">
            <Card title="Stroke classifier (v3 · VideoMAE motion)" subtitle="Decides the stroke. Watches 2-second clips, so it sees how the arms and legs move, from any camera angle.">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <div><div className="text-xs text-muted">Prediction</div><div className="font-bold capitalize text-ink">{video.stroke}</div></div>
                <div><div className="text-xs text-muted">Confidence</div><div className="font-bold text-ink">{Math.round(video.confidence * 100)}%</div></div>
                <div><div className="text-xs text-muted">Swimming clips</div><div className="font-bold text-ink">{video.clips_used}/{video.clips_sampled}</div></div>
                <div><div className="text-xs text-muted">Clips agreeing</div><div className="font-bold text-ink">{Math.round(video.clip_agreement * 100)}%</div></div>
              </div>
              <div className="mt-4"><ProbBar probs={video.probabilities} /></div>
              <div className="mt-4">
                <div className="text-xs font-semibold text-muted mb-1">Per-clip call (time →) · grey = not swimming</div>
                <Strip labels={video.clip_timeline.map((x) => x.stroke)} label="Per-clip VideoMAE stroke prediction" />
              </div>
              <p className="text-xs text-muted mt-4">
                VideoMAE was pre-trained on Kinetics-400, which includes thousands of breaststroke, butterfly and backstroke clips. Two small heads trained on
                {" "}{video.probe_info.videos ?? "our"} labelled videos{video.probe_info.user_confirmed ? ` (including ${video.probe_info.user_confirmed} user-confirmed uploads)` : ""} read its stroke scores and motion embedding.
                {video.probe_info.leave_one_video_out && <> On videos it has never seen, it gets {video.probe_info.leave_one_video_out.correct}/{video.probe_info.leave_one_video_out.total} right ({Math.round(video.probe_info.leave_one_video_out.accuracy * 100)}%).</>}
              </p>
            </Card>
          </div>
        )}
        {clip && (
          <Card title="Frame classifier (v2 · CLIP vision)" subtitle={baseSource === "clip" ? "Decides the stroke. Works from any camera angle." : "Single frames, no motion. Shown for comparison; v3 decides the stroke."}>
            <div className="grid grid-cols-3 gap-3 text-sm">
              <div><div className="text-xs text-muted">Prediction</div><div className="font-bold capitalize text-ink">{clip.stroke}</div></div>
              <div><div className="text-xs text-muted">Confidence</div><div className="font-bold text-ink">{Math.round(clip.confidence * 100)}%</div></div>
              <div><div className="text-xs text-muted">Swimming frames</div><div className="font-bold text-ink">{clip.frames_used}/{clip.frames_sampled}</div></div>
            </div>
            <div className="mt-4"><ProbBar probs={clip.probabilities} /></div>
            <div className="mt-4">
              <div className="text-xs font-semibold text-muted mb-1">Per-frame call (time →) · {Math.round(clip.frame_agreement * 100)}% of swimming frames agree · grey = skipped (not swimming)</div>
              <Strip labels={clip.frame_timeline} label="Per-frame CLIP stroke prediction" />
            </div>
            <p className="text-xs text-muted mt-4">
              Each sampled frame becomes a CLIP image embedding. A classifier trained on {clip.probe_info.videos ?? "the"} labelled videos and {clip.probe_info.photos ?? "the"} photos
              {clip.probe_info.user_confirmed ? ` (including ${clip.probe_info.user_confirmed} user-confirmed uploads)` : ""} scores each frame, and the clip-level answer is the average.
              {clip.probe_info.leave_one_video_out && <> On videos it has never seen, it is right about {Math.round(clip.probe_info.leave_one_video_out.accuracy * 100)}% of the time.</>}
            </p>
          </Card>
        )}

        {v1 ? (
          <Card title="Report models (v1 · pose features)" subtitle={`${v1.num_windows} windows of 1.5 s. Weighted soft vote; weight = test accuracy above chance${baseSource !== "pose_ensemble" ? `. Shown for comparison; ${baseSource === "video" ? "v3" : "v2"} decides the stroke.` : ""}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead><tr className="text-left text-muted border-b"><th className="py-2">Model</th><th>Prediction</th><th className="text-right">Conf.</th><th className="text-right">Weight</th></tr></thead>
                <tbody>
                  {v1.models.map((m) => (
                    <tr key={m.key} className="border-b last:border-0">
                      <td className="py-2 font-medium text-ink">{m.name}</td>
                      <td>{m.available ? (
                        <span className="inline-flex items-center gap-1.5 capitalize"><span className="w-2.5 h-2.5 rounded-sm" style={{ background: STROKE_COLOUR[m.prediction!] }} />{m.prediction}</span>
                      ) : <span className="text-muted">unavailable</span>}</td>
                      <td className="text-right num">{m.confidence != null ? `${Math.round(m.confidence * 100)}%` : "–"}</td>
                      <td className="text-right num">{m.weight != null ? `${Math.round(m.weight * 100)}%` : "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 text-sm">
              <span className="text-muted">Ensemble result: </span><b className="capitalize">{v1.stroke}</b> ({Math.round(v1.confidence * 100)}%)
            </div>
            <div className="mt-2">
              <div className="text-xs font-semibold text-muted mb-1">Ensemble decision per window (time →)</div>
              <Strip labels={v1.window_timeline} label="Per-window pose-ensemble prediction" />
            </div>
          </Card>
        ) : (
          <Card title="Report models (v1 · pose features)">
            <p className="text-sm text-muted">Not run: the pose model tracked the swimmer in too few frames ({a.pose.detected}/{a.pose.frames}). These models need a side-on view of the body.</p>
          </Card>
        )}
      </div>

      {influence.length > 0 && (
        <Card title="What drove the pose models" subtitle="Body landmarks weighted by Gradient Boosting importance × how strongly this clip's features deviate">
          <div className="grid md:grid-cols-2 gap-x-8 gap-y-2">
            {influence.slice(0, 8).map((j) => {
              const v = j.influence ?? j.importance ?? 0;
              return (
                <div key={j.joint} className="flex items-center gap-3 text-sm" title={`${(v * 100).toFixed(1)}%`}>
                  <span className="w-32 shrink-0 capitalize text-[#22404C]">{j.joint}</span>
                  <div className="flex-1 h-3 bg-[#E3EEF2] rounded"><div className="h-full rounded-r" style={{ width: `${(v / maxInf) * 100}%`, background: SERIES[0] }} /></div>
                  <span className="w-12 text-right num text-muted">{(v * 100).toFixed(0)}%</span>
                </div>
              );
            })}
          </div>
          <p className="text-xs text-muted mt-4">An approximate explanation, not SHAP. Heavy weight on face and foot landmarks means the v1 models partly learnt camera framing, one reason the video model (v3) now decides the stroke.</p>
        </Card>
      )}

      {/* ---------- Drills ---------- */}
      <Card title="Recommended drills" subtitle={a.feedback.cues.length ? "Picked to target the issues above" : `Drills for your ${a.stroke}`} action={<Link to="/drills" className="text-sm font-semibold text-pool-600">All drills →</Link>}>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {a.drills.map((d, i) => (
            <div key={d.id} className="rounded-xl border border-rule p-4 flex flex-col">
              <span className="text-xs font-bold text-pool-600">PRIORITY {i + 1}</span>
              <h3 className="font-bold text-ink mt-1">{d.name}</h3>
              <p className="text-xs text-muted mt-0.5">{d.reason}</p>
              <p className="text-sm text-[#22404C] mt-2 flex-1">{d.focus}</p>
              <span className="text-xs font-semibold text-pool-800 bg-pool-50 rounded-lg px-2 py-1 mt-3 self-start">{d.reps}</span>
            </div>
          ))}
        </div>
      </Card>

      {/* ---------- Data quality ---------- */}
      <details className="bg-white/95 rounded-2xl shadow-lg p-5 text-sm">
        <summary className="font-bold text-ink cursor-pointer">Video quality & processing details</summary>
        <div className="grid sm:grid-cols-2 md:grid-cols-4 gap-4 mt-4 text-[#22404C]">
          <div><div className="text-xs text-muted">Resolution</div>{a.video.width}×{a.video.height} @ {a.video.source_fps} fps</div>
          <div><div className="text-xs text-muted">Analysed</div>{a.video.analysed_s}s of {a.video.duration_s}s ({a.video.sampled_frames} frames @ 10 fps)</div>
          <div><div className="text-xs text-muted">Sharp, well-lit frames</div>{Math.round(a.quality.good_frame_ratio * 100)}%</div>
          <div><div className="text-xs text-muted">CLAHE-enhanced frames</div>{a.quality.enhanced_frames}</div>
          <div><div className="text-xs text-muted">Median sharpness (Laplacian var.)</div>{a.quality.median_blur}</div>
          <div><div className="text-xs text-muted">Median brightness / contrast</div>{a.quality.median_brightness} / {a.quality.median_contrast}</div>
          <div><div className="text-xs text-muted">Mean landmark visibility</div>{Math.round(a.pose.mean_visibility * 100)}%</div>
          <div><div className="text-xs text-muted">Processing time</div>{a.processing_time_s}s</div>
        </div>
      </details>

      {frame && <FrameModal frame={frame} onClose={() => setFrame(null)} />}
    </div>
  );
}
