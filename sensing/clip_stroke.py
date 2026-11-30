"""
SwimSensei - CLIP stroke classifier (v2)
========================================

Why
    The v1 models classify raw pose coordinates. They only work for side-on
    footage framed like the ~20 training videos, and on new videos they mostly
    answered "breaststroke" (2/11 test clips correct). Users film from the front,
    from above and underwater, where joint angles can't be measured reliably.

How
    1. CLIP (ViT-B/16, the model the team already used for zero-shot
       auto-labelling in `training models/1.4_auto_labeller_stroketype.py`) turns
       each sampled frame into a 512-d image embedding that captures what is
       visible: arm positions, splash pattern, body shape, from any viewpoint.
    2. A "swimming gate" (zero-shot prompts) drops frames that show an empty
       pool, a person standing, a title card or someone talking.
    3. Features = image embedding + its similarity to stroke text prompts
       (zero-shot prior).  A logistic-regression probe trained on frames from
       every labelled video and photo turns them into stroke probabilities.
    4. Frame probabilities are averaged over the clip (temporal voting).

The trained probe is tiny (a 3 × 515 weight matrix), stored as JSON in
models/stroke_clip_v2.json so it can be committed; models/train_stroke_clip.py
rebuilds it, including any uploads whose stroke a user confirmed or corrected.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

MODEL_NAME = "openai/clip-vit-base-patch16"
CLASSES = ["breaststroke", "butterfly", "freestyle"]

STROKE_PROMPTS = {
    "freestyle": [
        "a photo of a swimmer doing front crawl freestyle, one arm reaching forward while the other recovers",
        "freestyle front crawl swimming with alternating arms and flutter kick",
        "a swimmer breathing to the side during freestyle front crawl",
    ],
    "breaststroke": [
        "a photo of a swimmer doing breaststroke, both hands pushing forward together under the chin",
        "breaststroke swimming with frog kick and both arms sweeping out together",
        "a breaststroke swimmer lifting the head to breathe with arms together in front",
    ],
    "butterfly": [
        "a photo of a swimmer doing butterfly stroke, both arms swinging over the water at the same time",
        "butterfly swimming with both arms recovering together and dolphin kick",
        "a butterfly swimmer lunging forward with both arms out of the water",
    ],
}
GATE_PROMPTS = [
    "a photo of a person swimming in a pool",   # index 0 = keep
    "a photo of an empty swimming pool",
    "a photo of a person standing in a pool",
    "a title card with text",
    "a person talking to the camera",
]


class ClipEncoder:
    """Lazy wrapper around the Hugging Face CLIP model (CPU)."""

    def __init__(self, model_name: str = MODEL_NAME):
        import torch
        from transformers import CLIPModel, CLIPProcessor, CLIPTokenizer

        torch.set_num_threads(max(1, min(8, os.cpu_count() or 4)))
        self.torch = torch
        self.model = CLIPModel.from_pretrained(model_name).eval()
        self.processor = CLIPProcessor.from_pretrained(model_name)
        self.tokenizer = CLIPTokenizer.from_pretrained(model_name)

    def text(self, texts: List[str]) -> np.ndarray:
        with self.torch.no_grad():
            e = self.model.get_text_features(**self.tokenizer(texts, padding=True, return_tensors="pt"))
        return self.torch.nn.functional.normalize(e, dim=-1).numpy()

    def images(self, rgb_frames: Sequence[np.ndarray], batch: int = 32) -> np.ndarray:
        out = []
        with self.torch.no_grad():
            for i in range(0, len(rgb_frames), batch):
                e = self.model.get_image_features(**self.processor(images=list(rgb_frames[i:i + batch]), return_tensors="pt"))
                out.append(self.torch.nn.functional.normalize(e, dim=-1).numpy())
        return np.concatenate(out) if out else np.zeros((0, 512), dtype=np.float32)

    def prompt_bank(self):
        cls = np.stack([self.text(STROKE_PROMPTS[c]).mean(0) for c in CLASSES])
        cls /= np.linalg.norm(cls, axis=1, keepdims=True)
        return cls, self.text(GATE_PROMPTS)


def swim_mask(emb: np.ndarray, gate: np.ndarray, min_keep: int = 3) -> np.ndarray:
    g = np.exp(100 * emb @ gate.T)
    g /= g.sum(1, keepdims=True)
    keep = g[:, 0] > 0.5
    if keep.sum() < min_keep:      # nothing looks like swimming: fall back to the frames that look most like it
        order = np.argsort(-g[:, 0])[:max(min_keep, len(emb) // 4)]
        keep = np.zeros(len(emb), bool)
        keep[order] = True
    return keep


def probe_features(emb: np.ndarray, text_cls: np.ndarray) -> np.ndarray:
    return np.hstack([emb, 10.0 * (emb @ text_cls.T)])


class StrokeProbe:
    """The trained logistic-regression head (or zero-shot fallback)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.meta: Dict = {}
        self.coef = self.intercept = None
        if self.path.exists():
            d = json.loads(self.path.read_text())
            self.meta = {k: v for k, v in d.items() if k not in ("coef", "intercept")}
            self.coef = np.array(d["coef"], dtype=np.float32)
            self.intercept = np.array(d["intercept"], dtype=np.float32)
            self.classes = d["classes"]
        else:
            self.classes = CLASSES

    @property
    def trained(self) -> bool:
        return self.coef is not None

    def predict_proba(self, emb: np.ndarray, text_cls: np.ndarray) -> np.ndarray:
        if self.trained:
            z = probe_features(emb, text_cls) @ self.coef.T + self.intercept
        else:  # zero-shot
            z = 100 * emb @ text_cls.T
        z = z - z.max(1, keepdims=True)
        p = np.exp(z)
        return p / p.sum(1, keepdims=True)


class ClipStrokeClassifier:
    """Frames in, stroke probabilities out."""

    def __init__(self, probe_path: Path, encoder: Optional[ClipEncoder] = None):
        self.encoder = encoder or ClipEncoder()
        self.text_cls, self.text_gate = self.encoder.prompt_bank()
        self.probe = StrokeProbe(probe_path)

    def predict(self, bgr_frames: Sequence[np.ndarray], step: int = 5, max_frames: int = 120) -> Dict:
        """bgr_frames are sampled at 10 fps; step=5 → one CLIP frame every 0.5 s (as in training)."""
        import cv2
        idx = np.arange(0, len(bgr_frames), step)
        if len(idx) > max_frames:
            idx = np.linspace(0, len(bgr_frames) - 1, num=max_frames).round().astype(int)
        rgb = []
        for i in idx:
            f = bgr_frames[i]
            h, w = f.shape[:2]
            s = 448 / min(h, w)
            if s < 1:
                f = cv2.resize(f, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
            rgb.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
        emb = self.encoder.images(rgb)
        keep = swim_mask(emb, self.text_gate)
        probs = self.probe.predict_proba(emb, self.text_cls)
        clip_p = probs[keep].mean(0)
        k = int(np.argmax(clip_p))
        cls = self.probe.classes
        frame_labels = [cls[int(j)] if keep[n] else None for n, j in enumerate(probs.argmax(1))]
        voted = [x for x in frame_labels if x]
        return {
            "stroke": cls[k],
            "confidence": round(float(clip_p[k]), 3),
            "probabilities": {c: round(float(v), 3) for c, v in zip(cls, clip_p)},
            "frames_used": int(keep.sum()),
            "frames_sampled": int(len(emb)),
            "frame_agreement": round(float(np.mean([x == cls[k] for x in voted])) if voted else 0.0, 3),
            "frame_timeline": frame_labels,
            "mode": "trained probe" if self.probe.trained else "zero-shot",
            "probe_info": self.probe.meta,
        }
