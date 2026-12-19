import { useEffect, useState } from "react";
import { api } from "../api";
import type { ModelsInfo } from "../api";
import { Card, PageHeader, SERIES } from "../components/ui";

const STEPS = [
  { n: 1, title: "Frame sampling & quality gate", tag: "OpenCV",
    body: "The video is sampled at 10 frames per second, the same rate as the training data. Each frame is checked for blur (variance of the Laplacian), brightness and contrast. Murky, low-contrast frames are enhanced with CLAHE before pose detection." },
  { n: 2, title: "Pose estimation", tag: "MediaPipe BlazePose",
    body: "MediaPipe's heavy model finds 33 body landmarks (x, y, depth, visibility) in every frame. Frames with splash or occlusion where no swimmer is found are skipped." },
  { n: 3, title: "Temporal feature engineering", tag: "1.5 s windows",
    body: "Consecutive poses are grouped into 1.5-second sliding windows with 67% overlap. For each landmark coordinate we compute mean, standard deviation, min, max and inter-quartile range: 33 × 4 × 5 = 660 features describing how the body moves in that window." },
  { n: 4, title: "Stroke classification", tag: "VideoMAE motion (v3) · CLIP (v2) · 5-model ensemble (v1)",
    body: "v3 decides the stroke. A stroke is a motion pattern (alternating vs simultaneous arms, the kick timing), so v3 watches 2-second clips, one per second. It uses VideoMAE, a video transformer pre-trained on Kinetics-400, whose 400 actions include breaststroke, butterfly and backstroke filmed from every angle. Two small heads trained on our 32 labelled videos read its stroke scores and its motion embedding; their clip predictions are averaged. v2 (CLIP on single frames) and the report's five pose models (GB, SVM, RF, CNN, TCN) still run and are shown for comparison." },
  { n: 5, title: "Biomechanics & expert reference", tag: "Rule-based sense-making",
    body: "On the body side facing the camera we measure the elbow, shoulder, hip, knee and head angles and the trunk tilt. Your angle distribution is compared with expert reference ranges learnt from the instructional training videos. The wrist trajectory's autocorrelation gives stroke rate and rhythm consistency." },
  { n: 6, title: "Unsupervised anomaly detection", tag: "Isolation Forest",
    body: "An Isolation Forest per stroke, trained only on expert joint-angle vectors, flags frames whose posture is unlike anything the experts do. These are highlighted on the timeline and in the frame gallery." },
  { n: 7, title: "Scoring, feedback & drills", tag: "Hybrid engine",
    body: "Overall score = 55% technique match + 20% rhythm consistency + 15% stroke confidence + 10% anomaly-free frames. The largest deviations become prioritised coaching cues, and each cue's tags pick corrective drills. Without a tracked body there's no technique score; you still get the stroke." },
  { n: 8, title: "You correct, it learns", tag: "Human in the loop",
    body: "If the stroke is wrong, tap 'Wrong stroke?'. The clip is re-analysed against the right expert reference, and your answer is stored as a labelled example. Running models/train_stroke_clip.py retrains the classifier with every confirmed upload, so accuracy grows with real users' footage." },
  { n: 9, title: "Your watch joins in (optional)", tag: "Wrist motion · gradient boosting",
    body: "The SwimSensei watch apps record the wrist's accelerometer and gyroscope during a pool swim. Every second, a model trained on 40 swimmers' smartwatch data names the stroke (94% of seconds right on swimmers it never saw), building a stroke timeline and the stroke rate. If you film a video during that swim, the camera's and the wrist's stroke probabilities are multiplied, and the rhythm comes from the watch, which feels every arm cycle." },
];

export default function HowItWorks() {
  const [info, setInfo] = useState<ModelsInfo | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.models().then(setInfo).catch((e) => setErr(e.message)); }, []);
  const maxImp = info ? Math.max(...info.global_joint_importance.map((j) => j.importance || 0)) : 1;

  return (
    <div className="space-y-6">
      <PageHeader title="How SwimSensei works" subtitle="From a phone video to coaching feedback in eight steps, plus a ninth if you swim with your watch" />

      <Card>
        <ol className="relative border-l-2 border-pool-200 ml-3 space-y-6">
          {STEPS.map((s) => (
            <li key={s.n} className="ml-6">
              <span className="absolute -left-[15px] w-7 h-7 rounded-full bg-pool-600 text-white text-sm font-bold flex items-center justify-center">{s.n}</span>
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-bold text-pool-900">{s.title}</h3>
                <span className="text-xs font-semibold bg-pool-50 text-pool-700 rounded-full px-2 py-0.5">{s.tag}</span>
              </div>
              <p className="text-sm text-slate-700 mt-1 max-w-3xl">{s.body}</p>
            </li>
          ))}
        </ol>
      </Card>

      <div className="grid lg:grid-cols-2 gap-6">
        <Card title="The classifiers" subtitle="v3 decides the stroke; v2 and the report's v1 pose models are shown for comparison">
          {info?.video && (
            <div className="mb-3 rounded-xl bg-pool-50 border border-pool-100 p-3 text-sm">
              <div className="font-semibold text-pool-900">v3 · VideoMAE motion classifier</div>
              <div className="text-slate-700 mt-1">
                Trained on {info.video.videos} videos ({info.video.clips} clips){info.video.user_confirmed ? `, ${info.video.user_confirmed} confirmed by users` : ""}.
                {info.video.leave_one_video_out && <> Correct on <b>{info.video.leave_one_video_out.correct}/{info.video.leave_one_video_out.total}</b> videos when each was held out of training ({Math.round(info.video.leave_one_video_out.accuracy * 100)}%).</>}
              </div>
            </div>
          )}
          {info?.clip && (
            <div className="mb-4 rounded-xl bg-pool-50 border border-pool-100 p-3 text-sm">
              <div className="font-semibold text-pool-900">v2 · CLIP frame classifier ({info.clip.mode})</div>
              <div className="text-slate-700 mt-1">
                Trained on {info.clip.videos} videos{info.clip.user_confirmed ? ` (${info.clip.user_confirmed} confirmed by users)` : ""} and {info.clip.photos} photos.
                {info.clip.leave_one_video_out && <> Correct on <b>{info.clip.leave_one_video_out.correct}/{info.clip.leave_one_video_out.total}</b> videos when each was held out of training.</>}
              </div>
            </div>
          )}
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">v1 · report models (test accuracy on a random window split)</div>
          {err && <p className="text-sm text-slate-500">Start the backend to see live model information ({err}).</p>}
          {info && (
            <table className="w-full text-sm">
              <thead><tr className="text-left text-slate-500 border-b"><th className="py-2">Model</th><th className="text-right">Test acc.</th><th className="text-right">Vote weight</th><th className="text-right">Status</th></tr></thead>
              <tbody>
                {info.models.map((m) => (
                  <tr key={m.key} className="border-b last:border-0">
                    <td className="py-2 font-medium">{m.name}</td>
                    <td className="text-right tabular-nums">{(m.test_accuracy * 100).toFixed(1)}%</td>
                    <td className="text-right tabular-nums">{m.weight.toFixed(2)}</td>
                    <td className="text-right">{m.loaded ? <span className="text-green-700 font-semibold">✓ loaded</span> : <span className="text-red-700">missing</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="text-xs text-slate-500 mt-3">
            The split put windows from the same video in both train and test, so these figures are optimistic. On the 11 held-out test clips the v1 ensemble got 2 right, mostly answering "breaststroke".
          </p>
        </Card>

        <Card title="Which body parts matter most?" subtitle="Gradient Boosting feature importance summed per landmark">
          {info && (
            <div className="space-y-2">
              {info.global_joint_importance.slice(0, 10).map((j) => (
                <div key={j.joint} className="flex items-center gap-3 text-sm">
                  <span className="w-32 shrink-0 capitalize text-slate-700">{j.joint}</span>
                  <div className="flex-1 h-3 bg-slate-100 rounded"><div className="h-full rounded-r" style={{ width: `${((j.importance || 0) / maxImp) * 100}%`, background: SERIES[0] }} /></div>
                  <span className="w-12 text-right tabular-nums text-slate-600">{((j.importance || 0) * 100).toFixed(1)}%</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card title="Limitations & responsible use">
        <ul className="text-sm text-slate-700 space-y-2 list-disc list-inside">
          <li>Trained on 32 videos of three strokes; backstroke isn't supported yet. On a never-seen video the stroke is right about 87% of the time (leave-one-video-out), so the app still asks you to confirm. Every correction becomes training data.</li>
          <li>The watch's stroke model learnt from one public dataset recorded on one Android watch; Apple Watch motion is converted to match but wasn't in training. Linking a video to a watch swim relies on the clocks agreeing to within a minute.</li>
          <li>Angles are measured in 2-D from one camera; depth and the far side of the body are estimated.</li>
          <li>Speed can't be measured without a known distance in the frame, so we report stroke rate instead.</li>
          <li>Feedback supplements, never replaces, a qualified coach. It is not medical or injury advice.</li>
          <li>You can delete any video and its results at any time.</li>
        </ul>
      </Card>
    </div>
  );
}
