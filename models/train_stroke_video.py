"""
SwimSensei - train the v3 video stroke classifier (VideoMAE / Kinetics-400)
==========================================================================

Labelled videos (label from the file name):
    data/datasets/videos/*.mp4            instructional training videos
    data/datasets/youtube/*.mp4           extra instructional videos from data/datasets/urls.txt
    supporting-files/test-videos/*.mp4    test clips (front, overhead, underwater views)
    supporting-files/drills/{catch_up,single_arm}.mp4
    backend/uploads/*                     uploads whose stroke a user confirmed in the app

Output: models/stroke_video_v3.json (two logistic-regression heads, ~40 KB, committable)

Usage:
    backend/venv/bin/python models/train_stroke_video.py          # train on everything
    backend/venv/bin/python models/train_stroke_video.py --cv     # + leave-one-video-out estimate

The --cv number is the honest one: every video is predicted by a model that
never saw it. User uploads are left out of the cross-validation (an upload can
be a copy of a test clip, which would leak) but included in the final model.
"""

import argparse
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "models"))
from sensing.video_stroke import CLASSES, MODEL_NAME, VideoEncoder, head_features, sample_clips  # noqa: E402
from train_stroke_clip import cache_key, collect_sources  # noqa: E402

warnings.filterwarnings("ignore")
CACHE = ROOT / "data" / "processed" / "video_cache"
OUT = ROOT / "models" / "stroke_video_v3.json"
ALPHA = 0.5                       # per-video weight = n_clips ** -ALPHA, then class-balanced
C_SWIM, C_EMB = 1.0, 0.1


def embed(enc: VideoEncoder, p: Path):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{cache_key(p)}.npz"
    if f.exists():
        z = np.load(f)
        return {"logits": z["logits"], "hid": z["hid"]}
    clips, _ = sample_clips(p, max_clips=40)
    e = enc.encode(clips)
    np.savez(f, **e)
    return e


def fit(groups, C):
    X, y, w = [], [], []
    for F, lab in groups:
        X.append(F)
        y += [lab] * len(F)
        w += [len(F) ** -ALPHA] * len(F)
    y, w = np.array(y), np.array(w)
    for c in set(y):
        w[y == c] /= w[y == c].sum()
    w *= len(w) / w.sum()
    return LogisticRegression(C=C, max_iter=5000).fit(np.vstack(X), y, sample_weight=w)


def predict(m_swim, m_emb, Xs, Xe):
    order_s = [list(m_swim.classes_).index(c) for c in CLASSES]
    order_e = [list(m_emb.classes_).index(c) for c in CLASSES]
    p = (m_swim.predict_proba(Xs).mean(0)[order_s] + m_emb.predict_proba(Xe).mean(0)[order_e]) / 2
    return CLASSES[int(np.argmax(p))], float(p.max())


def head_json(m):
    order = [list(m.classes_).index(c) for c in CLASSES]
    return {"coef": m.coef_[order].round(6).tolist(), "intercept": m.intercept_[order].round(6).tolist()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv", action="store_true", help="also run leave-one-video-out evaluation")
    args = ap.parse_args()

    enc = VideoEncoder()
    videos, _ = collect_sources()
    data = {}
    for p, lab, name in videos:
        e = embed(enc, p)
        if len(e["logits"]) == 0:
            continue
        Xs, Xe, mask = head_features(e, enc.swim_idx)
        data[name] = (Xs, Xe, lab)
        print(f"  {name[:48]:48s} {lab:12s} {len(Xs):3d} clips ({int(mask.sum())} swimming)", flush=True)

    cv = None
    if args.cv:
        eval_names = [n for n in data if not n.startswith("upload_")]
        print(f"\nLeave-one-video-out on {len(eval_names)} videos (each predicted by a model that never saw it):")
        hits, per_class = 0, {c: [0, 0] for c in CLASSES}
        for n in eval_names:
            train = [data[m] for m in eval_names if m != n]
            ms = fit([(g[0], g[2]) for g in train], C_SWIM)
            me = fit([(g[1], g[2]) for g in train], C_EMB)
            pred, conf = predict(ms, me, data[n][0], data[n][1])
            lab = data[n][2]
            hits += pred == lab
            per_class[lab][0] += pred == lab
            per_class[lab][1] += 1
            print(f"  {n[:48]:48s} {lab:12s} -> {pred:12s} {conf:.2f} {'✓' if pred == lab else '✗'}", flush=True)
        cv = {"correct": int(hits), "total": len(eval_names), "accuracy": round(hits / len(eval_names), 3),
              "per_class": {c: {"correct": int(a), "total": int(b)} for c, (a, b) in per_class.items()}}
        print(f"  held-out video accuracy: {hits}/{len(eval_names)} = {hits / len(eval_names):.0%}")

    ms = fit([(g[0], g[2]) for g in data.values()], C_SWIM)
    me = fit([(g[1], g[2]) for g in data.values()], C_EMB)
    ins = sum(predict(ms, me, g[0], g[1])[0] == g[2] for g in data.values())
    print(f"\nFinal model on its own training videos (in-sample): {ins}/{len(data)}")

    OUT.write_text(json.dumps({
        "model": MODEL_NAME,
        "classes": CLASSES,
        "heads": {"swim": head_json(ms), "embedding": head_json(me)},
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "videos": len(data),
        "clips": int(sum(len(g[0]) for g in data.values())),
        "user_confirmed": sum(1 for n in data if n.startswith("upload_")),
        "in_sample": {"correct": int(ins), "total": len(data)},
        "leave_one_video_out": cv,
    }))
    print(f"Saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    import os
    main()
    sys.stdout.flush()
    os._exit(0)
