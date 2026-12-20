import { useEffect, useState } from "react";
import { api } from "../api";
import type { ModelsInfo } from "../api";
import { Card, Icon, PageHeader, SERIES } from "../components/ui";

const STEPS = [
  { n: 1, title: "Frame sampling and quality gate", tag: "OpenCV",
    body: "The video is sampled at 10 frames per second, the same rate as the training data. Each frame is checked for blur (variance of the Laplacian), brightness and contrast. Murky, low-contrast frames are enhanced with CLAHE before pose detection." },
  { n: 2, title: "Pose estimation", tag: "MediaPipe BlazePose",
    body: "MediaPipe's heavy model finds 33 body landmarks (x, y, depth, visibility) in every frame. Frames with splash or occlusion where no swimmer is found are skipped." },
  { n: 3, title: "Temporal feature engineering", tag: "1.5 s windows",
    body: "Consecutive poses are grouped into 1.5-second sliding windows with 67% overlap. For each landmark coordinate we compute mean, standard deviation, min, max and inter-quartile range: 33 × 4 × 5 = 660 features describing how the body moves in that window." },
  { n: 4, title: "Stroke classification", tag: "VideoMAE motion (v3) · CLIP (v2) · 5-model ensemble (v1)",
    body: "v3 decides the stroke. A stroke is a motion pattern (alternating vs simultaneous arms, the kick timing), so v3 watches 2-second clips, one per second. It uses VideoMAE, a video transformer pre-trained on Kinetics-400, whose 400 actions include breaststroke, butterfly and backstroke filmed from every angle. Two small heads trained on our 32 labelled videos read its stroke scores and its motion embedding; their clip predictions are averaged. v2 (CLIP on single frames) and the report's five pose models (GB, SVM, RF, CNN, TCN) still run and are shown for comparison." },
  { n: 5, title: "Biomechanics and expert reference", tag: "Rule-based sense-making",
    body: "On the body side facing the camera we measure the elbow, shoulder, hip, knee and head angles and the trunk tilt. Your angle distribution is compared with expert reference ranges learnt from the instructional training videos. The wrist trajectory's autocorrelation gives stroke rate and rhythm consistency." },
  { n: 6, title: "Unsupervised anomaly detection", tag: "Isolation Forest",
    body: "An Isolation Forest per stroke, trained only on expert joint-angle vectors, flags frames whose posture is unlike anything the experts do. These are highlighted on the timeline and in the frame gallery." },
  { n: 7, title: "Scoring, feedback and drills", tag: "Hybrid engine",
    body: "Overall score = 55% technique match + 20% rhythm consistency + 15% stroke confidence + 10% anomaly-free frames. The largest deviations become prioritised coaching cues, and each cue's tags pick corrective drills. Without a tracked body there's no technique score; you still get the stroke." },
  { n: 8, title: "You correct, it learns", tag: "Human in the loop",
    body: "If the stroke is wrong, tap 'Wrong stroke?'. The clip is re-analysed against the right expert reference, and your answer is stored as a labelled example. Running models/train_stroke_clip.py retrains the classifier with every confirmed upload, so accuracy grows with real users' footage." },
  { n: 9, title: "Your watch joins in (optional)", tag: "Wrist motion · gradient boosting",
    body: "The SwimSensei watch apps record the wrist's accelerometer and gyroscope during a pool swim. Every second, a model trained on 40 swimmers' smartwatch data names the stroke (94% of seconds right on swimmers it never saw), building a stroke timeline and the stroke rate. If you film a video during that swim, the camera's and the wrist's stroke probabilities are multiplied, and the rhythm comes from the watch, which feels every arm cycle." },
];

const LIMITS = [
  `Trained on 32 videos of three strokes; backstroke isn't supported yet. On a never-seen video the stroke is right about 87% of the time (leave-one-video-out), so the app still asks you to confirm. Every correction becomes training data.`,
  `The watch's stroke model learnt from one public dataset recorded on one Android watch; Apple Watch motion is converted to match but wasn't in training. Linking a video to a watch swim relies on the clocks agreeing to within a minute.`,
  `Angles are measured in 2-D from one camera; depth and the far side of the body are estimated.`,
  `Speed can't be measured without a known distance in the frame, so we report stroke rate instead.`,
  `Feedback supplements, never replaces, a qualified coach. It is not medical or injury advice.`,
  `You can delete any video and its results at any time.`,
];

export default function HowItWorks() {
  const [info, setInfo] = useState<ModelsInfo | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.models().then(setInfo).catch((e) => setErr(e.message)); }, []);
  const maxImp = info ? Math.max(...info.global_joint_importance.map((j) => j.importance || 0)) : 1;

  return (
    <div className="space-y-6">
      <PageHeader title="How SwimSensei works" subtitle="From a phone video to coaching feedback in eight steps, plus a ninth if you swim with your watch" />

      {/* One tile per pipeline stage; the optional watch step sits on glass with a lane-yellow number. */}
      <ol className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {STEPS.map((s) => {
          const watch = s.n === STEPS.length;
          return (
            <li key={s.n} className={`${watch ? "glass-panel" : "bg-white border border-rule"} rounded-[20px] p-5 flex gap-3.5`}>
              <span className={`num w-10 h-10 shrink-0 rounded-xl flex items-center justify-center font-semibold text-ink ${watch ? "bg-lane" : "bg-pool-100"}`}>{s.n}</span>
              <div className="min-w-0">
                <h3 className="text-lg font-bold text-ink leading-snug">{s.title}</h3>
                <span className="inline-block mt-1.5 text-xs font-bold bg-[#E2F0F8] text-deep rounded-full px-2.5 py-0.5">{s.tag}</span>
                <p className="text-[14.5px] leading-snug text-[#22404C] mt-2">{s.body}</p>
              </div>
            </li>
          );
        })}
      </ol>

      <div className="grid lg:grid-cols-2 gap-6">
        <Card title="The classifiers" subtitle="v3 decides the stroke; v2 and the report's v1 pose models are shown for comparison">
          {info?.video && (
            <div className="mb-3 rounded-2xl border border-rule p-4 text-sm">
              <div className="font-bold text-ink">v3 · VideoMAE motion classifier</div>
              <div className="text-[#22404C] mt-1">
                Trained on {info.video.videos} videos ({info.video.clips} clips){info.video.user_confirmed ? `, ${info.video.user_confirmed} confirmed by users` : ""}.
                {info.video.leave_one_video_out && <> Correct on <b>{info.video.leave_one_video_out.correct}/{info.video.leave_one_video_out.total}</b> videos when each was held out of training ({Math.round(info.video.leave_one_video_out.accuracy * 100)}%).</>}
              </div>
            </div>
          )}
          {info?.clip && (
            <div className="mb-4 rounded-2xl border border-rule p-4 text-sm">
              <div className="font-bold text-ink">v2 · CLIP frame classifier ({info.clip.mode})</div>
              <div className="text-[#22404C] mt-1">
                Trained on {info.clip.videos} videos{info.clip.user_confirmed ? ` (${info.clip.user_confirmed} confirmed by users)` : ""} and {info.clip.photos} photos.
                {info.clip.leave_one_video_out && <> Correct on <b>{info.clip.leave_one_video_out.correct}/{info.clip.leave_one_video_out.total}</b> videos when each was held out of training.</>}
              </div>
            </div>
          )}
          <div className="lbl mb-1">v1 · report models (test accuracy on a random window split)</div>
          {err && <p className="text-sm text-muted">Start the backend to see live model information ({err}).</p>}
          {info && (
            <table className="w-full text-sm">
              <thead><tr className="text-left text-muted border-b"><th className="py-2">Model</th><th className="text-right">Test acc.</th><th className="text-right">Vote weight</th><th className="text-right">Status</th></tr></thead>
              <tbody>
                {info.models.map((m) => (
                  <tr key={m.key} className="border-b last:border-0">
                    <td className="py-2 font-medium">{m.name}</td>
                    <td className="text-right num">{(m.test_accuracy * 100).toFixed(1)}%</td>
                    <td className="text-right num">{m.weight.toFixed(2)}</td>
                    <td className="text-right">{m.loaded ? <span className="text-green-700 font-semibold">✓ loaded</span> : <span className="text-red-700">missing</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="text-xs text-muted mt-3">
            The split put windows from the same video in both train and test, so these figures are optimistic. On the 11 held-out test clips the v1 ensemble got 2 right, mostly answering "breaststroke".
          </p>
        </Card>

        <Card title="Which body parts matter most?" subtitle="Gradient Boosting feature importance summed per landmark">
          {info && (
            <div className="space-y-2">
              {info.global_joint_importance.slice(0, 10).map((j) => (
                <div key={j.joint} className="flex items-center gap-3 text-sm">
                  <span className="w-32 shrink-0 capitalize text-[#22404C]">{j.joint}</span>
                  <div className="flex-1 h-3 bg-[#E3EEF2] rounded-full overflow-hidden"><div className="h-full rounded-full" style={{ width: `${((j.importance || 0) / maxImp) * 100}%`, background: SERIES[0] }} /></div>
                  <span className="w-12 text-right num text-muted">{((j.importance || 0) * 100).toFixed(1)}%</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card glass title="Limitations and responsible use">
        <ul className="text-[15px] leading-snug flex flex-col gap-2.5">
          {LIMITS.map((t) => <li key={t} className="flex gap-2.5"><Icon name="info" size={18} className="text-pool-600 mt-0.5" />{t}</li>)}
        </ul>
      </Card>
    </div>
  );
}
