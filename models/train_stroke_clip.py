"""
SwimSensei - train the v2 CLIP stroke classifier
================================================

Labelled sources (label taken from the file name unless stated):
    data/datasets/videos/*.mp4             instructional training videos
    supporting-files/test-videos/*.mp4     test clips (front, overhead, underwater views)
    supporting-files/drills/{catch_up,single_arm}.mp4   freestyle drills
    data/datasets/images/*, data/datasets/frames/*/*    labelled stroke photos
    backend/uploads/*                      user uploads whose stroke was confirmed
                                           or corrected in the app (videos.confirmed_stroke)

Output: models/stroke_clip_v2.json  (logistic-regression head, ~30 KB, committable)

Usage:
    backend/venv/bin/python models/train_stroke_clip.py          # train on everything
    backend/venv/bin/python models/train_stroke_clip.py --cv     # + leave-one-video-out estimate

Note on evaluation: the final model is trained on every labelled clip, so it
classifies those clips correctly by construction. The --cv figure (each video
held out in turn, never seen in training) is the honest estimate for a new video.
"""

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import warnings
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sensing.clip_stroke import CLASSES, MODEL_NAME, ClipEncoder, probe_features, swim_mask  # noqa: E402

warnings.filterwarnings("ignore")
CACHE = ROOT / "data" / "processed" / "clip_cache"
OUT = ROOT / "models" / "stroke_clip_v2.json"
DB = ROOT / "backend" / "db" / "swimsensei.db"
UPLOADS = ROOT / "backend" / "uploads"
EXPLICIT = {"catch_up": "freestyle", "single_arm": "freestyle"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}


def label_from_name(name: str):
    n = name.lower().replace("breasstroke", "breaststroke").replace("breastroke", "breaststroke")
    if Path(n).stem in EXPLICIT:
        return EXPLICIT[Path(n).stem]
    for key, lab in (("butter", "butterfly"), ("breast", "breaststroke"), ("free", "freestyle")):
        if key in n:
            return lab
    return None


def collect_sources():
    videos = []
    for p in sorted((ROOT / "data" / "datasets" / "videos").glob("*.mp4")) + \
            sorted((ROOT / "supporting-files" / "test-videos").glob("*.mp4")) + \
            sorted((ROOT / "data" / "datasets" / "youtube").glob("*.mp4")) + \
            [ROOT / "supporting-files" / "drills" / f"{k}.mp4" for k in EXPLICIT]:
        lab = label_from_name(p.name)
        if p.exists() and lab:
            videos.append((p, lab, p.stem))
    if DB.exists():
        con = sqlite3.connect(DB)
        cols = {r[1] for r in con.execute("PRAGMA table_info(videos)")}
        if "confirmed_stroke" in cols:
            for stored, lab, vid in con.execute(
                    "SELECT stored_filename, confirmed_stroke, id FROM videos WHERE confirmed_stroke IS NOT NULL"):
                p = UPLOADS / (stored or "")
                if stored and p.exists() and lab in CLASSES:
                    videos.append((p, lab, f"upload_{vid}"))
        con.close()
    images = []
    for p in sorted((ROOT / "data" / "datasets" / "images").glob("*")) + sorted((ROOT / "data" / "datasets" / "frames").glob("*/*")):
        if p.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        lab = label_from_name(p.name) or label_from_name(p.parent.name)
        m = re.match(r"([a-z]+_(correct|wrong)_\d+)", p.name.lower())
        if lab:
            images.append((p, lab, "img:" + (m.group(1) if m else p.stem)))
    return videos, images


def cache_key(p: Path) -> str:
    st = p.stat()
    return hashlib.sha1(f"{p.resolve()}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:16]


def embed_video(enc: ClipEncoder, p: Path, step_s=0.5, max_frames=400) -> np.ndarray:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{cache_key(p)}.npy"
    if f.exists():
        return np.load(f)
    cap = cv2.VideoCapture(str(p))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    dur = (cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) / fps
    times = np.arange(0, max(dur, step_s), step_s)
    if len(times) > max_frames:
        times = np.linspace(0, dur - step_s, max_frames)
    frames = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, fr = cap.read()
        if not ok:
            continue
        h, w = fr.shape[:2]
        s = 448 / min(h, w)
        if s < 1:
            fr = cv2.resize(fr, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        frames.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
    cap.release()
    e = enc.images(frames)
    np.save(f, e)
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv", action="store_true", help="also run leave-one-video-out evaluation")
    ap.add_argument("--C", type=float, default=1.0)
    ap.add_argument("--alpha", type=float, default=0.5, help="per-video weighting exponent (0 = per frame, 1 = per video)")
    args = ap.parse_args()

    enc = ClipEncoder()
    text_cls, text_gate = enc.prompt_bank()
    videos, images = collect_sources()
    print(f"{len(videos)} labelled videos, {len(images)} labelled photos")

    groups = {}  # name -> (features, label)
    for p, lab, name in videos:
        e = embed_video(enc, p)
        if len(e) == 0:
            continue
        e = e[swim_mask(e, text_gate)]
        groups[name] = (probe_features(e, text_cls), lab)
        print(f"  {name[:48]:48s} {lab:12s} {len(e):4d} swimming frames")
    if images:
        ie = enc.images([np.array(Image.open(p).convert("RGB")) for p, _, _ in images])
        img_X = probe_features(ie, text_cls)
        img_y = [lab for _, lab, _ in images]
    else:
        img_X, img_y = np.zeros((0, 512 + len(CLASSES))), []

    def fit(exclude=None):
        # Each frame is weighted by n_frames(video) ** -alpha: alpha=0 → every frame equal (long tutorials
        # dominate), alpha=1 → every video equal. 0.5 balances both; all photos form one more group.
        # Class balance is applied on top.
        keep = [(n, g) for n, g in groups.items() if n != exclude]
        X = [g[0] for _, g in keep] + [img_X]
        y = sum(([g[1]] * len(g[0]) for _, g in keep), []) + img_y
        w = sum(([len(g[0]) ** -args.alpha] * len(g[0]) for _, g in keep), []) + [max(len(img_y), 1) ** -args.alpha] * len(img_y)
        y_arr, w = np.array(y), np.array(w)
        for c in set(y):  # class balance at the video level
            m = y_arr == c
            w[m] *= 1.0 / w[m].sum()
        w *= len(w) / w.sum()
        return LogisticRegression(C=args.C, max_iter=5000).fit(np.vstack(X), y_arr, sample_weight=w)

    def video_pred(clf, X):
        p = clf.predict_proba(X).mean(0)
        return clf.classes_[int(np.argmax(p))], float(p.max())

    cv_result = None
    if args.cv:
        print("\nLeave-one-video-out (each video held out, never seen in training):")
        hits = 0
        for n, (X, lab) in groups.items():
            pred, conf = video_pred(fit(exclude=n), X)
            hits += pred == lab
            print(f"  {n[:48]:48s} {lab:12s} -> {pred:12s} {conf:.2f} {'✓' if pred == lab else '✗'}")
        cv_result = {"correct": int(hits), "total": len(groups), "accuracy": round(hits / len(groups), 3)}
        print(f"  held-out video accuracy: {hits}/{len(groups)} = {hits / len(groups):.0%}")

    clf = fit()
    print("\nFinal model on its training videos (in-sample):")
    ins = 0
    for n, (X, lab) in groups.items():
        pred, conf = video_pred(clf, X)
        ins += pred == lab
        if pred != lab:
            print(f"  ✗ {n}: {lab} predicted as {pred} ({conf:.2f})")
    print(f"  {ins}/{len(groups)} correct")

    order = [list(clf.classes_).index(c) for c in CLASSES]
    OUT.write_text(json.dumps({
        "model": MODEL_NAME,
        "classes": CLASSES,
        "coef": clf.coef_[order].round(6).tolist(),
        "intercept": clf.intercept_[order].round(6).tolist(),
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "videos": len(groups),
        "photos": len(images),
        "frames": int(sum(len(g[0]) for g in groups.values()) + len(img_y)),
        "user_confirmed": sum(1 for n in groups if n.startswith("upload_")),
        "in_sample": {"correct": ins, "total": len(groups)},
        "leave_one_video_out": cv_result,
        "alpha": args.alpha,
        "C": args.C,
    }))
    print(f"\nSaved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    import os
    main()
    sys.stdout.flush()
    os._exit(0)  # avoid occasional hangs in torch/tf thread teardown
