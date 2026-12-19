#!/usr/bin/env python3
"""
Train the wrist-motion stroke classifier (models/stroke_wrist_v1.joblib + .json).

Data: the public smartwatch swimming dataset of Brunner et al. (ETH Zurich, ISWC 2019),
https://github.com/brunnergino/swimming-recognition-lap-counting : 40 swimmers, 206 recordings,
an Android watch's accelerometer (m/s², with gravity) and gyroscope (rad/s) resampled to 30 Hz,
with a label on every sample (0 rest, 1 freestyle, 2 breaststroke, 3 backstroke, 4 butterfly, 5 turn).
The repository states no licence, so the data stays local (data/datasets/swim_imu_brunner2019,
git-ignored) and only the trained model is kept.

    python -I models/train_stroke_wrist.py           # 5-fold cross-validation by swimmer, then fit on everyone
    python -I models/train_stroke_wrist.py --no-cv   # fit only

Every reported number comes from swimmers the model never saw (GroupKFold by swimmer).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sensing import wrist_motion as wm  # noqa: E402

DATA = ROOT / "data" / "datasets" / "swim_imu_brunner2019" / "data" / "processed_30hz_relabeled"
CACHE = ROOT / "data" / "processed" / "wrist_brunner2019.npz"
OUT = ROOT / "models" / "stroke_wrist_v1.joblib"
LABEL_MAP = np.array([0, 1, 2, 3, 4, 0])   # dataset label → wm.CLASSES index (turns count as rest)
TRAIN_PURITY = 0.6                          # a training window's label must cover ≥60 % of it
CLEAN_PURITY = 0.8                          # windows scored for window accuracy


def log(*a):
    print(*a, flush=True)


def load():
    if CACHE.exists():
        z = np.load(CACHE, allow_pickle=False)
        return {k: z[k] for k in z.files}
    import pandas as pd
    cols = ["timestamp", "ACC_0", "ACC_1", "ACC_2", "GYRO_0", "GYRO_1", "GYRO_2", "label"]
    xs, ys, offsets, swimmers, names, dts = [], [], [0], [], [], []
    files = sorted(DATA.glob("*/*.csv"), key=lambda p: (int(p.parent.name), p.name))
    if not files:
        sys.exit(f"No CSV files under {DATA}. Download the dataset first (see the docstring).")
    for f in files:
        df = pd.read_csv(f, usecols=cols)
        xs.append(df[cols[1:7]].to_numpy(np.float32))
        lab = df["label"].to_numpy().round().astype(int)
        ys.append(LABEL_MAP[np.clip(lab, 0, 5)])
        offsets.append(offsets[-1] + len(df))
        swimmers.append(int(f.parent.name))
        names.append(f"{f.parent.name}/{f.name}")
        dts.append(np.median(np.diff(df["timestamp"].to_numpy())) / 1e6)
    log(f"loaded {len(files)} recordings, median sample spacing {np.median(dts):.1f} ms")
    data = {"x": np.concatenate(xs), "y": np.concatenate(ys).astype(np.int8), "offsets": np.array(offsets),
            "swimmer": np.array(swimmers), "names": np.array(names)}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CACHE, **data)
    return data


def build_windows(data):
    wins, labels, purity, rec = [], [], [], []
    for r in range(len(data["swimmer"])):
        a, b = data["offsets"][r], data["offsets"][r + 1]
        w, starts = wm.make_windows(data["x"][a:b])
        if not len(w):
            continue
        lab = data["y"][a:b][starts[:, None] + np.arange(wm.WINDOW)[None, :]]
        counts = np.stack([(lab == k).sum(1) for k in range(len(wm.CLASSES))], 1)
        wins.append(w)
        labels.append(counts.argmax(1))
        purity.append(counts.max(1) / wm.WINDOW)
        rec.append(np.full(len(w), r))
    return np.concatenate(wins), np.concatenate(labels), np.concatenate(purity), np.concatenate(rec)


def features_all_transforms(wins):
    out = {}
    for name in wm.TRANSFORMS:
        t = time.time()
        parts = [wm.window_features(wm.apply_transform(wins[s:s + 10000], name)) for s in range(0, len(wins), 10000)]
        out[name] = np.concatenate(parts)
        log(f"  features ({name}): {out[name].shape} in {time.time() - t:.0f}s")
    return out


def make_model():
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(max_iter=400, learning_rate=0.1, max_leaf_nodes=31, min_samples_leaf=40,
                                          l2_regularization=1.0, class_weight="balanced", early_stopping=True,
                                          validation_fraction=0.1, n_iter_no_change=25, random_state=0)


def fit(feats, labels, purity, idx):
    keep = idx[purity[idx] >= TRAIN_PURITY]
    X = np.concatenate([feats[n][keep] for n in wm.TRANSFORMS])
    y = np.concatenate([labels[keep]] * len(wm.TRANSFORMS))
    m = make_model()
    m.fit(X, y)
    return m


def proba_full(model, X):
    p = np.zeros((len(X), len(wm.CLASSES)))
    p[:, model.classes_] = model.predict_proba(X)
    return p


def main_style_truth(y):
    swim = y[y > 0]
    return wm.CLASSES[int(np.bincount(swim, minlength=5).argmax())] if len(swim) else None


def cross_validate(data, wins, labels, purity, rec, feats, folds=5):
    from sklearn.model_selection import GroupKFold
    groups = data["swimmer"][rec]
    probs = {n: np.zeros((len(wins), len(wm.CLASSES))) for n in wm.TRANSFORMS}
    for k, (tr, te) in enumerate(GroupKFold(n_splits=folds).split(wins, labels, groups)):
        t = time.time()
        m = fit(feats, labels, purity, tr)
        for n in wm.TRANSFORMS:
            probs[n][te] = proba_full(m, feats[n][te])
        acc = (probs["as_worn"][te].argmax(1) == labels[te])[purity[te] >= CLEAN_PURITY].mean()
        log(f"fold {k + 1}/{folds}: {len(np.unique(groups[te]))} held-out swimmers, "
            f"window accuracy {acc:.3f}, {m.n_iter_} trees/class, {time.time() - t:.0f}s")

    clean = purity >= CLEAN_PURITY
    res = {"evaluation": f"{folds}-fold cross-validation grouped by swimmer (40 swimmers, 206 recordings)",
           "window_seconds": wm.WINDOW / wm.RATE}
    # window level, per wrist/crown configuration
    res["window_accuracy"] = {n: round(float((probs[n].argmax(1) == labels)[clean].mean()), 4) for n in wm.TRANSFORMS}
    pred = probs["as_worn"].argmax(1)
    cm = np.zeros((5, 5), int)
    for t_, p_ in zip(labels[clean], pred[clean]):
        cm[t_, p_] += 1
    res["confusion"] = {"classes": wm.CLASSES, "rows_true_cols_pred": cm.tolist()}
    res["recall"] = {c: round(float(cm[i, i] / max(1, cm[i].sum())), 4) for i, c in enumerate(wm.CLASSES)}
    swim_clean = clean & (labels > 0)
    p_sw = probs["as_worn"][swim_clean][:, 1:]
    res["style_accuracy_swimming_windows"] = round(float((p_sw.argmax(1) + 1 == labels[swim_clean]).mean()), 4)

    # smoothing (what the app does) and whole-recording main style
    smooth_hits, rec_rows, rates = [], [], {c: [] for c in wm.SWIM_STYLES}
    for r in range(len(data["swimmer"])):
        sel = np.where(rec == r)[0]
        if not len(sel):
            continue
        pr = probs["as_worn"][sel]
        sm = wm._smooth_labels(pr.argmax(1))
        smooth_hits.append((sm == labels[sel])[purity[sel] >= CLEAN_PURITY])
        a, b = data["offsets"][r], data["offsets"][r + 1]
        x = data["x"][a:b]
        times = (np.arange(len(sel)) * wm.STEP + wm.WINDOW / 2) / wm.RATE
        segs = wm.segments_from_windows(times, pr, x[:, 3:], wm.RATE)
        summ = wm.summarise(times, pr, segs)
        truth = main_style_truth(data["y"][a:b])
        rec_rows.append((truth, summ["style"]))
        for s in segs:
            if s["style"] != "rest" and s.get("stroke_rate") and wm.CLASSES.index(s["style"]) == \
                    np.bincount(data["y"][a:b][int(s["start"] * 30):int(s["end"] * 30)], minlength=5).argmax():
                rates[s["style"]].append(s["stroke_rate"])
    res["window_accuracy_smoothed"] = round(float(np.concatenate(smooth_hits).mean()), 4)
    ok = [t == p for t, p in rec_rows if t]
    res["recording_main_style_accuracy"] = round(float(np.mean(ok)), 4)
    res["recordings_scored"] = len(ok)
    res["recording_misses"] = [{"true": t, "pred": p} for t, p in rec_rows if t and t != p]
    res["stroke_rate_by_style"] = {c: {"n_segments": len(v), "median": round(float(np.median(v)), 1) if v else None,
                                       "p10": round(float(np.percentile(v, 10)), 1) if v else None,
                                       "p90": round(float(np.percentile(v, 90)), 1) if v else None}
                                   for c, v in rates.items()}
    return res


def rhythm_reference(data, min_run_s=15.0):
    """Stroke rate and regularity on the labelled swimming stretches (no model involved). The median
    regularity is what the analysis treats as a 'normal' rhythm when the watch supplies it."""
    rates, cons = {c: [] for c in wm.SWIM_STYLES}, []
    for r in range(len(data["swimmer"])):
        a, b = data["offsets"][r], data["offsets"][r + 1]
        y, gyro = data["y"][a:b], data["x"][a:b, 3:]
        edges = np.flatnonzero(np.diff(y)) + 1
        for s, e in zip(np.r_[0, edges], np.r_[edges, len(y)]):
            if y[s] > 0 and (e - s) >= min_run_s * wm.RATE:
                rr = wm._chunked_rhythm(gyro[s:e], wm.RATE)
                if rr["stroke_rate"]:
                    rates[wm.CLASSES[y[s]]].append(rr["stroke_rate"])
                    cons.append(rr["consistency"])
    q = lambda v, p: round(float(np.percentile(v, p)), 3) if v else None  # noqa: E731
    return {"consistency_median": q(cons, 50), "consistency_p10": q(cons, 10), "consistency_p90": q(cons, 90),
            "stroke_rate_by_style": {c: {"n": len(v), "median": q(v, 50), "p10": q(v, 10), "p90": q(v, 90)}
                                     for c, v in rates.items()},
            "note": "arm cycles per minute and autocorrelation regularity on labelled swimming stretches of ≥15 s"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-cv", action="store_true")
    args = ap.parse_args()
    t0 = time.time()
    data = load()
    wins, labels, purity, rec = build_windows(data)
    log(f"{len(wins)} windows ({wm.WINDOW / wm.RATE:.0f} s, step {wm.STEP / wm.RATE:.0f} s) from "
        f"{len(np.unique(data['swimmer']))} swimmers; label counts {np.bincount(labels, minlength=5).tolist()}")
    feats = features_all_transforms(wins)
    meta = {"version": "wrist-v1", "classes": wm.CLASSES, "rate_hz": wm.RATE, "window": wm.WINDOW, "step": wm.STEP,
            "features": len(wm.FEATURE_NAMES), "training_windows": int((purity >= TRAIN_PURITY).sum()),
            "augmentation": list(wm.TRANSFORMS),
            "data": "Brunner et al. 2019 smartwatch swimming dataset (40 swimmers, 206 recordings)",
            "rhythm_reference": rhythm_reference(data)}
    log("rhythm reference:", json.dumps(meta["rhythm_reference"]))
    if not args.no_cv:
        meta["cv"] = cross_validate(data, wins, labels, purity, rec, feats)
        log(json.dumps(meta["cv"], indent=1))
    import joblib
    model = fit(feats, labels, purity, np.arange(len(wins)))
    joblib.dump({"model": model, "classes": [wm.CLASSES[c] for c in model.classes_], "meta": meta}, OUT, compress=3)
    OUT.with_suffix(".json").write_text(json.dumps(meta, indent=1))
    log(f"saved {OUT.name} ({OUT.stat().st_size / 1e6:.1f} MB) and {OUT.with_suffix('.json').name} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
