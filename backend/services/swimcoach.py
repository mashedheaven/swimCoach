"""
SwimCoach orchestrator - the end-to-end analysis pipeline
=========================================================

    video ──► 1. frame sampling @10 fps + quality gate (blur / brightness / contrast, CLAHE)
          ──► 2. MediaPipe Pose: 33 landmarks per frame                     (intelligent sensing)
          ──► 3. temporal aggregation: 1.5 s windows, 67 % overlap,
                 mean/std/min/max/IQR → 660 features per window            (feature engineering)
          ──► 4. stroke classification: GB + SVM + RF + CNN + TCN,
                 weighted soft vote over all windows                        (supervised + ensemble)
          ──► 5. biomechanics: joint angles on the camera-facing side,
                 stroke rate & rhythm consistency, comparison with
                 expert reference ranges                                    (sense-making / rules)
          ──► 6. unsupervised anomaly detection: IsolationForest trained
                 on expert joint-angle vectors flags unusual frames          (unsupervised)
          ──► 7. scoring, prioritised coaching cues, drill recommendations,
                 annotated frame-by-frame visual feedback                    (feedback engine)
"""

from __future__ import annotations

import json
import pickle
import sys
import threading
import time
import uuid
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Callable, Dict, List, Optional

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from config import (  # noqa: E402
    ANALYSIS_FPS, ANOMALY_MODELS, FEEDBACK_FRAMES_DIR, MAX_ANALYSIS_SECONDS, REFERENCE_PROFILES,
    STROKE_CLIP_PROBE, STROKE_VIDEO_HEADS, USE_CLIP, USE_VIDEO, WINDOW_OVERLAP, WINDOW_SEC,
)
from models.temporal_aggregator import TemporalAggregator  # noqa: E402
from sensing import biomechanics as bio  # noqa: E402
from sensing import wrist_motion as wrist  # noqa: E402
from sensing.pose_extractor import PoseExtractor  # noqa: E402
from services.classifier import StrokeClassifier  # noqa: E402
from services.sensing.clahe import apply_clahe  # noqa: E402

ProgressFn = Callable[[str, float], None]

SUPPORTED_STROKES = ["freestyle", "breaststroke", "butterfly"]
LOW_CONFIDENCE = 0.55
LOW_CONFIDENCE_VIDEO = 0.45   # v3 averages many clips, so its probabilities are flatter (held-out misses scored ≤0.50)

# Quality-gate thresholds (frame level)
BLUR_MIN = 25.0          # variance of Laplacian
BRIGHT_MIN, BRIGHT_MAX = 35.0, 225.0
CONTRAST_MIN = 28.0      # grey-level std; below this CLAHE is applied


class AnalysisError(Exception):
    """Raised for user-facing failures (bad video, no swimmer found...)."""

    def __init__(self, message: str, tips: Optional[List[str]] = None, details: Optional[Dict] = None):
        super().__init__(message)
        self.tips = tips or []
        self.details = details or {}


def _noop(stage: str, pct: float):
    pass


class SwimCoachIntegration:
    def __init__(self):
        self.classifier = StrokeClassifier()
        if not Path(REFERENCE_PROFILES).exists() or not Path(ANOMALY_MODELS).exists():
            # *.pkl files are git-ignored: rebuild the expert profiles from the dataset on first run
            print("ℹ️  Building expert reference profiles from data/datasets/keypoints …")
            from models.build_reference_profiles import main as build_profiles
            build_profiles()
        with redirect_stdout(StringIO()):
            self.aggregator = TemporalAggregator(fps=ANALYSIS_FPS, window_sec=WINDOW_SEC, overlap=WINDOW_OVERLAP)
        self.reference = json.loads(Path(REFERENCE_PROFILES).read_text()) if Path(REFERENCE_PROFILES).exists() else {}
        self.anomaly = None
        if Path(ANOMALY_MODELS).exists():
            with open(ANOMALY_MODELS, "rb") as f:
                self.anomaly = pickle.load(f)
        self.pose = PoseExtractor(model_complexity=2, min_detection_confidence=0.3, min_tracking_confidence=0.3)
        self.clip = None
        if USE_CLIP:
            try:
                from sensing.clip_stroke import ClipStrokeClassifier
                self.clip = ClipStrokeClassifier(STROKE_CLIP_PROBE)
                print(f"✅ CLIP stroke classifier loaded ({'trained probe' if self.clip.probe.trained else 'zero-shot'})")
            except Exception as e:
                print(f"⚠️  CLIP stroke classifier unavailable ({e}); using the pose ensemble only")
        self.video = None
        if USE_VIDEO and Path(STROKE_VIDEO_HEADS).exists():
            try:
                from sensing.video_stroke import VideoStrokeClassifier
                self.video = VideoStrokeClassifier(STROKE_VIDEO_HEADS)
                print("✅ VideoMAE stroke classifier loaded (v3)")
            except Exception as e:
                print(f"⚠️  VideoMAE stroke classifier unavailable ({e}); falling back to CLIP / pose")
        if not self.reference:
            print("⚠️  reference_profiles.json missing - run models/build_reference_profiles.py")

    # ------------------------------------------------------------------
    # 1. Frame sampling + quality gate
    # ------------------------------------------------------------------
    @staticmethod
    def _frame_quality(frame: np.ndarray) -> Dict[str, float]:
        grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(grey, (320, int(320 * grey.shape[0] / max(grey.shape[1], 1))))
        return {
            "blur": float(cv2.Laplacian(small, cv2.CV_64F).var()),
            "brightness": float(small.mean()),
            "contrast": float(small.std()),
        }

    def sample_frames(self, video_path: str, progress: ProgressFn = _noop):
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise AnalysisError("We couldn't open this video file.",
                                ["Upload an MP4 or MOV file recorded on a phone or camera."])
        src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        duration = total / src_fps if src_fps else 0.0
        step = max(src_fps / ANALYSIS_FPS, 1.0)
        max_frames = int(MAX_ANALYSIS_SECONDS * ANALYSIS_FPS)

        frames, times, quality = [], [], []
        next_pick, idx = 0.0, 0
        while len(frames) < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if idx + 1e-6 >= next_pick:
                q = self._frame_quality(frame)
                frames.append(frame)
                times.append(idx / src_fps)
                quality.append(q)
                next_pick += step
                if total:
                    progress("Extracting frames", min(idx / min(total, src_fps * MAX_ANALYSIS_SECONDS), 1.0))
            idx += 1
        cap.release()
        if not frames:
            raise AnalysisError("The video has no readable frames.", ["Try exporting the clip again as MP4 (H.264)."])

        meta = {
            "source_fps": round(float(src_fps), 2), "width": width, "height": height,
            "duration_s": round(duration, 1), "analysed_s": round(times[-1] + 1 / ANALYSIS_FPS, 1),
            "sampled_frames": len(frames), "truncated": duration > MAX_ANALYSIS_SECONDS + 1,
        }
        return frames, times, quality, meta

    @staticmethod
    def summarise_quality(quality: List[Dict]) -> Dict:
        blur = np.array([q["blur"] for q in quality])
        bright = np.array([q["brightness"] for q in quality])
        contrast = np.array([q["contrast"] for q in quality])
        sharp = blur >= BLUR_MIN
        lit = (bright >= BRIGHT_MIN) & (bright <= BRIGHT_MAX)
        good = sharp & lit
        issues = []
        if sharp.mean() < 0.6:
            issues.append("Many frames are blurry. Hold the camera steady or use a higher shutter speed.")
        if (bright < BRIGHT_MIN).mean() > 0.4:
            issues.append("The video is dark. Record in better light.")
        if (bright > BRIGHT_MAX).mean() > 0.4:
            issues.append("The video is over-exposed or has strong glare.")
        if (contrast < CONTRAST_MIN).mean() > 0.4:
            issues.append("Contrast is low (murky water or haze). We enhanced the frames with CLAHE.")
        return {
            "good_frame_ratio": round(float(good.mean()), 3),
            "sharp_ratio": round(float(sharp.mean()), 3),
            "median_blur": round(float(np.median(blur)), 1),
            "median_brightness": round(float(np.median(bright)), 1),
            "median_contrast": round(float(np.median(contrast)), 1),
            "enhanced_frames": int((contrast < CONTRAST_MIN).sum()),
            "issues": issues,
        }

    # ------------------------------------------------------------------
    # 2. Pose extraction
    # ------------------------------------------------------------------
    def extract_poses(self, frames, quality, progress: ProgressFn = _noop):
        keypoints = []
        for i, (frame, q) in enumerate(zip(frames, quality)):
            img = apply_clahe(frame) if q["contrast"] < CONTRAST_MIN else frame
            keypoints.append(self.pose.extract_from_array(img))
            if i % 5 == 0:
                progress("Detecting body landmarks", i / len(frames))
        return keypoints

    # ------------------------------------------------------------------
    # 6. Anomaly detection
    # ------------------------------------------------------------------
    def anomaly_scores(self, stroke: str, feats: List[Dict]) -> np.ndarray:
        """Return per-frame anomaly flags (1 = unusual vs experts, NaN = no pose)."""
        out = np.full(len(feats), np.nan)
        if not self.anomaly or stroke not in self.anomaly:
            return out
        entry = self.anomaly[stroke]
        rows, idx = [], []
        for i, f in enumerate(feats):
            if f.get("side") is None:
                continue
            vals = [f.get(n, np.nan) for n in entry["features"]]
            if np.isfinite(vals).sum() < 3:  # too little information to judge
                continue
            vals = [v if np.isfinite(v) else entry["fill"][n] for v, n in zip(vals, entry["features"])]
            rows.append(vals)
            idx.append(i)
        if rows:
            pred = entry["model"].predict(np.array(rows))  # -1 anomaly, 1 normal
            out[idx] = (pred == -1).astype(float)
        return out

    # ------------------------------------------------------------------
    # 7. Visual feedback
    # ------------------------------------------------------------------
    @staticmethod
    def _pick_frames(detected: List[int], anomalies: np.ndarray, n: int = 8) -> List[int]:
        if not detected:
            return []
        flagged = [i for i in detected if anomalies[i] == 1]
        picks = flagged[:: max(1, len(flagged) // (n // 2))][: n // 2] if flagged else []
        rest = [i for i in detected if i not in picks]
        k = n - len(picks)
        if rest and k > 0:
            sel = np.linspace(0, len(rest) - 1, num=min(k, len(rest))).round().astype(int)
            picks += [rest[s] for s in sel]
        return sorted(set(picks))

    def render_frames(self, analysis_id: str, frames, times, keypoints, feats, anomalies, findings, aspect,
                      stroke: str) -> List[Dict]:
        status_by_part = {f["body_part"]: f["status"] for f in findings}
        colour = {"good": (90, 200, 90), "watch": (40, 170, 255), "fix": (60, 60, 235), None: (230, 230, 230)}
        part_of_joint = {"ear": "head", "shoulder": "shoulder", "elbow": "elbow", "wrist": "elbow",
                         "hip": "hip", "knee": "knee", "ankle": "knee"}
        out_dir = FEEDBACK_FRAMES_DIR / analysis_id
        out_dir.mkdir(parents=True, exist_ok=True)
        detected = [i for i, f in enumerate(feats) if f.get("side")]
        results = []
        for i in self._pick_frames(detected, anomalies):
            img = frames[i].copy()
            h, w = img.shape[:2]
            scale = 960 / max(w, 1) if w > 960 else 1.0
            if scale != 1.0:
                img = cv2.resize(img, (int(w * scale), int(h * scale)))
                h, w = img.shape[:2]
            kp, f = keypoints[i], feats[i]
            lm = bio.SIDE_LANDMARKS[f["side"]]
            pts = {name: (int(kp[j, 0] * w), int(kp[j, 1] * h)) for name, j in lm.items()}
            for a, b in bio.SKELETON_EDGES:
                cv2.line(img, pts[a], pts[b], (255, 255, 255), 4, cv2.LINE_AA)
                cv2.line(img, pts[a], pts[b], colour[status_by_part.get(part_of_joint[b])], 2, cv2.LINE_AA)
            for name, p in pts.items():
                c = colour[status_by_part.get(part_of_joint[name])]
                cv2.circle(img, p, 7, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.circle(img, p, 5, c, -1, cv2.LINE_AA)
            labels = []
            for feat, joint in (("elbow_angle", "elbow"), ("knee_angle", "knee"), ("hip_angle", "hip")):
                v = f.get(feat)
                if v is not None and np.isfinite(v):
                    x, y = pts[joint]
                    txt = f"{v:.0f}"
                    cv2.putText(img, txt, (x + 9, y - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4, cv2.LINE_AA)
                    cv2.putText(img, txt, (x + 9, y - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
                    labels.append(f"{bio.FEATURES[feat]['label']}: {v:.0f}°")
            is_anom = anomalies[i] == 1
            if is_anom:
                cv2.rectangle(img, (2, 2), (w - 3, h - 3), (40, 170, 255), 4)
            cv2.rectangle(img, (0, 0), (150, 30), (0, 0, 0), -1)
            cv2.putText(img, f"t = {times[i]:.1f}s", (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
            name = f"frame_{i:04d}.jpg"
            cv2.imwrite(str(out_dir / name), img, [cv2.IMWRITE_JPEG_QUALITY, 85])

            notes = []
            if is_anom:
                notes.append("Posture here is unlike the expert reference (flagged by the anomaly model).")
            ref = self.reference.get(stroke, {})
            for feat in ("elbow_angle", "hip_angle", "knee_angle", "trunk_tilt"):
                v, r = f.get(feat), ref.get(feat)
                if v is None or not np.isfinite(v) or not r:
                    continue
                iqr = max(r["p75"] - r["p25"], 5)
                if v < r["p25"] - iqr:
                    notes.append(f"{bio.FEATURES[feat]['label']} {v:.0f}° is well below the expert range ({r['p25']:.0f}–{r['p75']:.0f}°).")
                elif v > r["p75"] + iqr:
                    notes.append(f"{bio.FEATURES[feat]['label']} {v:.0f}° is well above the expert range ({r['p25']:.0f}–{r['p75']:.0f}°).")
            results.append({
                "url": f"/api/media/feedback_frames/{analysis_id}/{name}",
                "time": round(times[i], 2),
                "anomaly": bool(is_anom),
                "angles": labels,
                "notes": notes or ["Posture within the expert range for the measured joints."],
            })
        return results

    # ------------------------------------------------------------------
    # Drill recommendations
    # ------------------------------------------------------------------
    @staticmethod
    def recommend_drills(drills: List[Dict], cues: List[Dict], stroke: str, limit: int = 4) -> List[Dict]:
        scored = []
        for d in drills:
            strokes = [s.strip() for s in (d.get("strokes") or "all").split(",")]
            if "all" not in strokes and stroke not in strokes:
                continue
            tags = set(t.strip() for t in (d.get("tags") or "").split(",") if t.strip())
            score, reasons = 0.0, []
            for rank, cue in enumerate(cues):
                overlap = tags & set(cue["tags"])
                if overlap:
                    score += (1.0 + cue["deviation"]) * len(overlap) / (1 + 0.3 * rank)
                    reasons.append(cue["label"])
            if score > 0:
                scored.append({**d, "match": round(score, 2), "reason": "Targets: " + ", ".join(dict.fromkeys(reasons))})
        scored.sort(key=lambda d: d["match"], reverse=True)
        if not scored:  # nothing to fix → maintenance drills for the stroke
            generic = [d for d in drills if stroke in (d.get("strokes") or "") or d.get("strokes") == "all"]
            scored = [{**d, "match": 0, "reason": "Maintenance drill for your stroke"} for d in generic]
        for i, d in enumerate(scored):
            d["priority"] = i + 1
        return scored[:limit]

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------
    def analyze(self, video_path: str, stroke_hint: Optional[str] = None, drills: Optional[List[Dict]] = None,
                progress: ProgressFn = _noop, watch: Optional[Dict] = None) -> Dict:
        """watch: what a SwimSensei watch felt while this video was filmed (services/watch_motion.evidence),
        or None. It is combined with the video's stroke classifier and supplies the stroke rate and rhythm."""
        t0 = time.time()
        analysis_id = uuid.uuid4().hex[:12]
        stroke_hint = (stroke_hint or "").lower().strip() or None
        if stroke_hint not in SUPPORTED_STROKES:
            stroke_hint = None

        # 1 ── frames + quality
        progress("Extracting frames", 0.0)
        frames, times, quality, meta = self.sample_frames(video_path, progress)
        aspect = (meta["width"] / meta["height"]) if meta["height"] else bio.DEFAULT_ASPECT
        q_summary = self.summarise_quality(quality)

        # 2 ── pose
        keypoints = self.extract_poses(frames, quality, progress)
        detected = [k for k in keypoints if k is not None]
        detection_rate = len(detected) / len(keypoints)
        mean_vis = float(np.mean([np.mean(k[:, 3]) for k in detected])) if detected else 0.0
        pose_summary = {"frames": len(keypoints), "detected": len(detected),
                        "detection_rate": round(detection_rate, 3), "mean_visibility": round(mean_vis, 3)}
        pose_ok = len(detected) >= self.aggregator.frames_per_window

        # 3+4 ── stroke classification
        #   v3: VideoMAE (Kinetics-400) on 2-second clips: sees motion, any camera angle (decides)
        #   v2: CLIP image embeddings + trained probe (single frames)
        #   v1: the report's 5-model ensemble on 660 temporal pose features (needs a tracked body)
        progress("Running stroke classifiers", 0.0)
        video_res = None
        if self.video is not None:
            try:
                video_res = self.video.predict(video_path, max_seconds=MAX_ANALYSIS_SECONDS)
            except Exception as e:
                print(f"⚠️  VideoMAE classifier failed: {e}")
        progress("Running stroke classifiers", 0.5)
        clip_res = None
        if self.clip is not None:
            try:
                clip_res = self.clip.predict(frames)
            except Exception as e:  # keep the pose models working if CLIP fails
                print(f"⚠️  CLIP classifier failed: {e}")
        v1 = None
        if pose_ok:
            agg = self.aggregator.aggregate_keypoints(keypoints, return_windows=True)
            if agg["status"] == "success":
                v1 = self.classifier.predict_windows(agg["windows"])
        if video_res is None and clip_res is None and v1 is None:
            raise AnalysisError(
                "We couldn't find the swimmer clearly enough to analyse this video.",
                ["Film from the side of the pool, keeping the whole body in frame.",
                 "Above-water side views or clear underwater footage work best.",
                 "Make sure there is good light and the camera is steady.",
                 "Clips of 10–60 seconds with several stroke cycles work best."] + q_summary["issues"],
                {"quality": q_summary, "pose": pose_summary},
            )
        primary = video_res or clip_res or v1
        source = "video" if video_res else "clip" if clip_res else "pose_ensemble"
        clf = {
            "stroke": primary["stroke"],
            "confidence": primary["confidence"],
            "probabilities": primary["probabilities"],
            "source": source,
            "video": video_res,
            "clip": clip_res,
            "v1": v1,
        }
        # 4b ── a watch worn while filming felt every stroke: combine its opinion with the camera's
        if watch and watch.get("probabilities"):
            fused = wrist.fuse_with_video(clf["probabilities"], watch)
            if fused:
                source = f"{source}+watch"
                clf.update(stroke=fused["stroke"], confidence=fused["confidence"],
                           probabilities=fused["probabilities"], source=source, fused=fused)
        clf["watch"] = watch
        model_stroke = clf["stroke"]
        low_conf = clf["confidence"] < (LOW_CONFIDENCE_VIDEO if source.startswith("video") else LOW_CONFIDENCE)
        if stroke_hint and stroke_hint != model_stroke:
            stroke, stroke_source = stroke_hint, "user"
        else:
            stroke, stroke_source = model_stroke, "model"

        # 5 ── biomechanics vs expert reference
        progress("Measuring biomechanics", 0.0)
        feats = bio.sequence_features(keypoints, aspect)
        ref = self.reference.get(stroke, {})
        findings = bio.compare_to_reference(feats, ref) if pose_ok else []
        cues = bio.build_feedback(findings)
        rhythm = bio.rhythm_analysis(bio.wrist_signal(keypoints, aspect), ANALYSIS_FPS)
        rhythm_source = "video" if np.isfinite(rhythm["stroke_rate"]) else None
        if watch and watch.get("stroke_rate") and watch.get("aligned"):
            # The watch feels every arm cycle; the camera loses the wrist in splashes and under water.
            rhythm = {"stroke_rate": float(watch["stroke_rate"]), "consistency": float(watch.get("consistency") or 0.0),
                      "period_s": 60.0 / float(watch["stroke_rate"])}
            rhythm_source = "watch"

        # 6 ── anomalies
        anomalies = self.anomaly_scores(stroke, feats)
        valid_anom = anomalies[np.isfinite(anomalies)]
        anomaly_rate = float(valid_anom.mean()) if len(valid_anom) else 0.0

        # 7 ── scores
        technique = float(np.mean([f["score"] for f in findings])) if findings else None
        eff_feats = [f["score"] for f in findings if f["feature"] in ("shoulder_angle", "trunk_tilt", "hip_angle")]
        efficiency = float(np.mean(eff_feats)) if eff_feats else technique
        if rhythm_source == "watch":   # gyroscope rhythm has its own scale, calibrated on the wrist dataset
            ref_cons = float(watch.get("consistency_reference") or 0.6)
        else:
            ref_cons = max(ref.get("_rhythm", {}).get("consistency_median", 0.3), 0.25)
        rhythm_ok = rhythm_source is not None
        consistency = float(np.clip(rhythm["consistency"] / ref_cons, 0, 1) * 100) if rhythm_ok else None
        model_conf = clf["probabilities"].get(stroke, clf["confidence"])
        # weighted combination of biomechanical precision, rhythm, model confidence and anomaly-free ratio;
        # components that could not be measured are dropped and the weights renormalised
        # A technique score needs measured joint angles; without them we report the stroke only.
        if technique is not None:
            parts = [(0.55, technique), (0.15, model_conf * 100)]
            if len(valid_anom):
                parts.append((0.10, (1 - anomaly_rate) * 100))
            if consistency is not None:
                parts.append((0.20, consistency))
            overall = float(np.clip(sum(w * v for w, v in parts) / sum(w for w, _ in parts), 0, 100))
            skill = "Expert" if overall >= 80 else ("Intermediate" if overall >= 60 else "Beginner")
        else:
            overall, skill = None, None

        ref_rate = ref.get("_rhythm", {}).get("stroke_rate_median")
        rate = rhythm["stroke_rate"]
        rhythm_notes = []
        if np.isfinite(rate) and ref_rate:
            if rate < 0.7 * ref_rate:
                rhythm_notes.append(f"Your stroke rate ({rate:.0f}/min) is slower than the expert clips (~{ref_rate:.0f}/min). Fine for drills, but add tempo work for racing.")
            elif rate > 1.4 * ref_rate:
                rhythm_notes.append(f"Your stroke rate ({rate:.0f}/min) is high compared with the experts (~{ref_rate:.0f}/min). Lengthen each stroke rather than spinning the arms.")
        if consistency is None:
            rhythm_notes.append("We couldn't measure your stroke rhythm: the arm wasn't tracked continuously for long enough. A steadier side-on clip will unlock rate and consistency metrics.")
        elif consistency < 50:
            rhythm_notes.append("Your rhythm is irregular. Aim to make every stroke cycle take the same time.")

        suggestions = [c["message"] for c in cues] + rhythm_notes
        if not pose_ok:
            suggestions = [f"We recognised your stroke as {stroke}, but the body wasn't tracked in enough frames to measure joint angles. "
                           "For a technique score, film side-on with the whole body in frame."]
        if not suggestions:
            suggestions = ["Great job! Your measured joint angles sit inside the expert ranges. Keep refining timing and endurance."]

        # visuals
        progress("Rendering visual feedback", 0.0)
        frame_cards = self.render_frames(analysis_id, frames, times, keypoints, feats, anomalies, findings, aspect, stroke)
        step = max(1, len(feats) // 300)
        timeline = []
        for i in range(0, len(feats), step):
            f = feats[i]

            def r(v):
                return None if v is None or not np.isfinite(v) else round(float(v), 1)
            timeline.append({
                "t": round(times[i], 2),
                "elbow": r(f.get("elbow_angle")), "knee": r(f.get("knee_angle")),
                "hip": r(f.get("hip_angle")), "tilt": r(f.get("trunk_tilt")),
                "anomaly": None if not np.isfinite(anomalies[i]) else int(anomalies[i]),
                "pose": f.get("side") is not None,
            })

        drill_recs = self.recommend_drills(drills or [], cues, stroke)

        warnings = list(q_summary["issues"])
        if low_conf and stroke_source == "model":
            warnings.append(f"The stroke classifier is unsure ({clf['confidence']:.0%}). If the stroke is wrong, use 'Wrong stroke?' below to correct it.")
        if stroke_source == "user":
            warnings.append(f"Coaching uses the stroke you selected ({stroke}); the models predicted {model_stroke} ({clf['confidence']:.0%}).")
        if detection_rate < 0.4:
            warnings.append(f"The swimmer was visible in only {detection_rate:.0%} of frames, so treat the results as approximate.")
        if meta["truncated"]:
            warnings.append(f"Only the first {MAX_ANALYSIS_SECONDS} seconds were analysed.")

        return {
            "analysis_id": analysis_id,
            "stroke": stroke,
            "stroke_source": stroke_source,
            "model_stroke": model_stroke,
            "stroke_hint": stroke_hint,
            "feedback": {
                "message": f"Detected stroke: {model_stroke} ({clf['confidence']:.0%} confidence"
                           + (", video and watch combined)" if clf.get("fused") else ")"),
                "score": None if overall is None else round(overall / 100, 3),
                "suggestions": suggestions,
                "cues": cues,
            },
            "scores": {
                "overall": None if overall is None else round(overall, 1),
                "technique": None if technique is None else round(technique, 1),
                "consistency": None if consistency is None else round(consistency, 1),
                "efficiency": None if efficiency is None else round(efficiency, 1),
                "confidence": round(model_conf * 100, 1),
                "anomaly_free": round((1 - anomaly_rate) * 100, 1) if len(valid_anom) else None,
            },
            "metrics": {
                "strokeEfficiency": None if efficiency is None else round(efficiency, 1),
                "consistency": None if consistency is None else round(consistency, 1),
                "strokeRate": None if not np.isfinite(rate) else round(rate, 1),
                "referenceStrokeRate": None if not ref_rate else round(ref_rate, 1),
                "cyclePeriod": None if not np.isfinite(rhythm["period_s"]) else round(rhythm["period_s"], 2),
                "strokeRateSource": rhythm_source,   # "watch" | "video" | None
                "anomalyRate": round(anomaly_rate, 3),
            },
            "watch": None if not watch else {**watch, "fused": clf.get("fused")},
            "skillLevel": skill,
            "classification": clf,
            "biomechanics": findings,
            "pose_ok": pose_ok,
            "timeline": timeline,
            "visualFeedback": [c["url"] for c in frame_cards],
            "frames": frame_cards,
            "drills": drill_recs,
            "quality": q_summary,
            "pose": pose_summary,
            "video": meta,
            "warnings": warnings,
            "processing_time_s": round(time.time() - t0, 1),
        }


_coach: Optional[SwimCoachIntegration] = None
_coach_lock = threading.Lock()


def get_coach() -> SwimCoachIntegration:
    """Lazy, thread-safe singleton so the API starts instantly and models load once."""
    global _coach
    with _coach_lock:
        if _coach is None:
            _coach = SwimCoachIntegration()
    return _coach
