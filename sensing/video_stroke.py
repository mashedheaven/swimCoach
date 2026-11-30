"""
SwimSensei - video stroke classifier (v3)
=========================================

Why
    v1 (pose ensemble) and v2 (CLIP on single frames) were trained only on our
    ~20-30 labelled videos, and judged on a video they had never seen they were
    right about half the time. Swimming strokes are defined by *motion*:
    alternating vs simultaneous arms, the timing of the kick. A single frame
    often can't tell them apart.

How
    VideoMAE-base fine-tuned on Kinetics-400 watches 16-frame clips (~2 s)
    and was trained on thousands of YouTube clips that include the classes
    "swimming breast stroke", "swimming butterfly stroke" and "swimming
    backstroke", filmed from every angle. We sample one clip per second and use
    two things from each clip:
      1. its Kinetics swim-stroke scores (3 log-probabilities)
      2. its 768-d motion embedding (only clips that look like swimming)
    Two small logistic-regression heads, trained on our labelled videos, turn
    these into breaststroke / butterfly / freestyle probabilities. (Kinetics-400
    has no front-crawl class, so the head learns that freestyle looks like
    "neither breast nor fly, a bit like backstroke".) The heads' clip
    probabilities are averaged over the video, then over the two heads.

Held-out accuracy (leave-one-video-out on 31 videos, see
models/train_stroke_video.py --cv) is stored in models/stroke_video_v3.json.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

MODEL_NAME = "MCG-NJU/videomae-base-finetuned-kinetics"
CLASSES = ["breaststroke", "butterfly", "freestyle"]
K400_SWIM = ["swimming breast stroke", "swimming butterfly stroke", "swimming backstroke"]
CLIP_LEN = 16          # frames per clip
CLIP_FPS = 15          # ~Kinetics sampling: 16 frames ≈ 2.1 s
SWIM_GATE = 0.2        # min summed Kinetics swim probability for a clip to feed the embedding head


def _softmax(x: np.ndarray) -> np.ndarray:
    x = x - x.max(-1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(-1, keepdims=True)


def sample_clips(video_path: str, max_clips: int = 40, max_seconds: Optional[float] = None):
    """One 16-frame clip starting every second (evenly spread if there are more than max_clips).
    Returns (clips, start_times)."""
    import cv2
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if max_seconds:
        n = min(n, int(fps * max_seconds))
    stride = max(1, round(fps / CLIP_FPS))
    span = CLIP_LEN * stride
    starts = list(range(0, max(1, n - span), int(round(fps)) or 1))
    if len(starts) > max_clips:
        starts = list(np.linspace(0, max(0, n - span - 1), max_clips).astype(int))
    clips, times = [], []
    for s0 in starts:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(s0))
        fr = []
        for i in range(span):
            ok, f = cap.read()
            if not ok:
                break
            if i % stride == 0:
                h, w = f.shape[:2]
                sc = 256 / min(h, w)
                fr.append(cv2.cvtColor(cv2.resize(f, (int(w * sc), int(h * sc))), cv2.COLOR_BGR2RGB))
        if fr:
            clips.append([fr[min(i, len(fr) - 1)] for i in range(CLIP_LEN)])
            times.append(round(s0 / fps, 2))
    cap.release()
    return clips, times


class VideoEncoder:
    """VideoMAE (Kinetics-400) → per-clip Kinetics logits and 768-d embeddings. CPU."""

    def __init__(self, model_name: str = MODEL_NAME):
        import torch
        from transformers import VideoMAEForVideoClassification, VideoMAEImageProcessor

        torch.set_num_threads(max(1, min(8, os.cpu_count() or 4)))
        self.torch = torch
        self.model = VideoMAEForVideoClassification.from_pretrained(model_name).eval()
        self.processor = VideoMAEImageProcessor.from_pretrained(model_name)
        lab = {v: int(k) for k, v in self.model.config.id2label.items()}
        self.swim_idx = [lab[c] for c in K400_SWIM]

    def encode(self, clips: List[List[np.ndarray]]) -> Dict[str, np.ndarray]:
        logits, hid = [], []
        with self.torch.no_grad():
            for clip in clips:
                o = self.model(**self.processor(clip, return_tensors="pt"), output_hidden_states=True)
                logits.append(o.logits[0].numpy())
                hid.append(self.model.fc_norm(o.hidden_states[-1].mean(1))[0].numpy())
        if not logits:
            return {"logits": np.zeros((0, 400), np.float32), "hid": np.zeros((0, 768), np.float32)}
        return {"logits": np.array(logits, np.float32), "hid": np.array(hid, np.float32)}


def head_features(enc: Dict[str, np.ndarray], swim_idx: List[int]):
    """→ (swim-score features for every clip, embedding features for swimming clips, swim mask)."""
    p = _softmax(enc["logits"]) if len(enc["logits"]) else np.zeros((0, 400))
    swim_p = p[:, swim_idx] if len(p) else np.zeros((0, 3))
    mask = swim_p.sum(1) > SWIM_GATE
    if mask.sum() < 2:
        mask = np.ones(len(swim_p), bool)
    return np.log(swim_p + 1e-6), enc["hid"][mask], mask


class _LinearHead:
    def __init__(self, d: Dict):
        self.coef = np.array(d["coef"], np.float32)
        self.intercept = np.array(d["intercept"], np.float32)

    def proba(self, X: np.ndarray) -> np.ndarray:
        return _softmax(X @ self.coef.T + self.intercept)


class VideoStrokeClassifier:
    """Video file in, stroke probabilities out."""

    def __init__(self, heads_path: Path, encoder: Optional[VideoEncoder] = None):
        d = json.loads(Path(heads_path).read_text())
        self.classes = d["classes"]
        self.swim_head = _LinearHead(d["heads"]["swim"])
        self.emb_head = _LinearHead(d["heads"]["embedding"])
        self.meta = {k: v for k, v in d.items() if k != "heads"}
        self.encoder = encoder or VideoEncoder()

    def predict(self, video_path: str, max_seconds: Optional[float] = None, max_clips: int = 30) -> Dict:
        clips, times = sample_clips(video_path, max_clips=max_clips, max_seconds=max_seconds)
        if not clips:
            raise ValueError("no clips could be read from the video")
        enc = self.encoder.encode(clips)
        Xs, Xe, mask = head_features(enc, self.encoder.swim_idx)
        ps = self.swim_head.proba(Xs)            # every clip
        pe = self.emb_head.proba(Xe)             # swimming clips only
        p = (ps.mean(0) + pe.mean(0)) / 2
        k = int(np.argmax(p))
        per_clip = ps.copy()
        per_clip[mask] = (ps[mask] + pe) / 2
        labels = [self.classes[int(j)] if m else None for j, m in zip(per_clip.argmax(1), mask)]
        voted = [x for x in labels if x]
        return {
            "stroke": self.classes[k],
            "confidence": round(float(p[k]), 3),
            "probabilities": {c: round(float(v), 3) for c, v in zip(self.classes, p)},
            "heads": {
                "kinetics_scores": {c: round(float(v), 3) for c, v in zip(self.classes, ps.mean(0))},
                "motion_embedding": {c: round(float(v), 3) for c, v in zip(self.classes, pe.mean(0))},
            },
            "clips_used": int(mask.sum()),
            "clips_sampled": len(clips),
            "clip_agreement": round(float(np.mean([x == self.classes[k] for x in voted])) if voted else 0.0, 3),
            "clip_timeline": [{"t": t, "stroke": l} for t, l in zip(times, labels)],
            "probe_info": self.meta,
        }
