"""
SwimSensei - stroke style and rhythm from wrist motion (watch accelerometer + gyroscope)
=======================================================================================

Why
    The video shows *how* someone swims; a watch on the wrist feels every
    stroke. Apple Watch labels each lap's style itself but Wear OS doesn't, and
    neither shares the stroke-by-stroke rhythm. So both watch apps record the raw
    accelerometer and gyroscope during a pool swim. The server then:
      * classifies the style every second (rest / freestyle / breaststroke /
        backstroke / butterfly) and turns that into a timeline of segments,
      * measures the stroke rate and how regular it is,
      * and, when a video was filmed during that swim, gives the video
        analysis the watch's opinion for the same seconds (see fuse_with_video).

How
    6-second windows (180 samples at 30 Hz, one per second) → 112 hand-made
    features per window: statistics of each axis, how fast and how regularly
    the wrist rotates, the dominant stroke frequency, and how the wrist is tilted
    relative to gravity → gradient-boosted trees (scikit-learn).
    Trained on the public smartwatch swimming dataset of Brunner et al.
    (ETH Zurich, ISWC 2019): 40 swimmers, 206 recordings, Android watch at 30 Hz.
    Every training window is also mirrored and rotated, so the model works on
    either wrist and with the crown either way round. Held-out-swimmer accuracy
    is in models/stroke_wrist_v1.json (models/train_stroke_wrist.py --cv).

What the watches upload (see decode_payload)
    accelerometer in m/s² *including* gravity, Android axes (x right, y up, z out
    of the screen). Apple Watch converts CoreMotion's g units and sign:
    a = -9.80665 × (gravity + userAcceleration). Gyroscope in rad/s.
"""

from __future__ import annotations

import base64
import json
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

RATE = 30.0                 # Hz, the training data's rate; uploads are resampled to it
WINDOW = 180                # samples (6 s)
STEP = 30                   # samples (1 s)
CLASSES = ["rest", "freestyle", "breaststroke", "backstroke", "butterfly"]
SWIM_STYLES = CLASSES[1:]
G = 9.80665

MAX_SAMPLES = 4 * 3600 * 60          # 4 hours at 60 Hz
MAX_DECODED_BYTES = MAX_SAMPLES * 12  # int16 × 6 channels

# Wrist / crown configurations. The two vectors are the sign flips applied to
# (ax, ay, az) and (gx, gy, gz). A mirror image (other wrist) flips one
# accelerometer axis; the gyroscope measures an axial vector, so under a
# reflection its other two axes flip instead.
TRANSFORMS: Dict[str, Tuple[np.ndarray, np.ndarray]] = {
    "as_worn": (np.array([1, 1, 1.0]), np.array([1, 1, 1.0])),
    "crown_flipped": (np.array([-1, -1, 1.0]), np.array([-1, -1, 1.0])),
    "other_wrist": (np.array([-1, 1, 1.0]), np.array([1, -1, -1.0])),
    "other_wrist_crown_flipped": (np.array([1, -1, 1.0]), np.array([-1, 1, -1.0])),
}


# ---------------------------------------------------------------------------
# Upload format
# ---------------------------------------------------------------------------
def _parse_time(value) -> Optional[float]:
    """ISO-8601 string or epoch milliseconds → epoch seconds (UTC)."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) / 1000.0
    s = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _unpack(b64: str, encoding: str) -> bytes:
    raw = base64.b64decode(b64 or "", validate=False)
    if encoding == "deflate-raw":
        d = zlib.decompressobj(-15)
        out = d.decompress(raw, MAX_DECODED_BYTES + 1)
        if len(out) > MAX_DECODED_BYTES or d.unconsumed_tail:
            raise ValueError("motion data is too long")
        return out
    if encoding not in ("none", "", None):
        raise ValueError(f"unknown motion encoding {encoding!r}")
    if len(raw) > MAX_DECODED_BYTES:
        raise ValueError("motion data is too long")
    return raw


def decode_payload(m: Dict) -> Tuple[float, np.ndarray, np.ndarray, np.ndarray, Dict]:
    """Decode a watch's motion upload.

    {
      "t0": "2026-12-15T09:00:00.000Z",   # wall-clock time of sample 0 (or "t0_ms": epoch ms)
      "encoding": "deflate-raw",          # raw DEFLATE (Apple's .zlib / Java Deflater(nowrap)), or "none"
      "t": <base64 int32 little-endian>,  # ms since t0, one per sample
      "v": <base64 int16 little-endian>,  # n × [ax, ay, az, gx, gy, gz]
      "acc_scale": 0.01, "gyro_scale": 0.001,   # units per count: m/s², rad/s
      "wrist": "left" | "right", "crown": "left" | "right"   # optional, Apple Watch only
    }
    Returns (t0 epoch seconds, t seconds since t0, acc (n,3) m/s², gyro (n,3) rad/s, meta).
    """
    if not isinstance(m, dict):
        raise ValueError("motion must be an object")
    t0 = _parse_time(m.get("t0")) if m.get("t0") is not None else _parse_time(m.get("t0_ms"))
    if t0 is None:
        raise ValueError("motion.t0 is missing or not a date")
    enc = m.get("encoding", "none")
    t = np.frombuffer(_unpack(m.get("t", ""), enc), dtype="<i4").astype(np.float64) / 1000.0
    v = np.frombuffer(_unpack(m.get("v", ""), enc), dtype="<i2")
    if len(v) != 6 * len(t):
        raise ValueError(f"motion has {len(t)} timestamps but {len(v) / 6:g} samples")
    if len(t) > MAX_SAMPLES:
        raise ValueError("motion data is too long")
    v = v.reshape(-1, 6).astype(np.float64)
    acc = v[:, :3] * float(m.get("acc_scale", 0.01))
    gyro = v[:, 3:] * float(m.get("gyro_scale", 0.001))
    meta = {k: m.get(k) for k in ("wrist", "crown") if m.get(k) in ("left", "right")}
    return t0, t, acc, gyro, meta


def encode_payload(t0_epoch: float, t: np.ndarray, acc: np.ndarray, gyro: np.ndarray,
                   encoding: str = "deflate-raw") -> Dict:
    """The inverse of decode_payload (used by tests and the replay script)."""
    tt = np.round(np.asarray(t) * 1000).astype("<i4").tobytes()
    vv = np.concatenate([np.round(acc / 0.01), np.round(gyro / 0.001)], 1)
    vv = np.clip(vv, -32768, 32767).astype("<i2").tobytes()
    if encoding == "deflate-raw":
        def pack(b):
            c = zlib.compressobj(6, zlib.DEFLATED, -15)
            return base64.b64encode(c.compress(b) + c.flush()).decode()
    else:
        def pack(b):
            return base64.b64encode(b).decode()
    iso = datetime.fromtimestamp(t0_epoch, tz=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return {"t0": iso, "encoding": encoding, "t": pack(tt), "v": pack(vv), "acc_scale": 0.01, "gyro_scale": 0.001}


def resample(t: np.ndarray, acc: np.ndarray, gyro: np.ndarray, rate: float = RATE) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Irregular sensor events → a uniform grid starting at the first sample."""
    t = np.asarray(t, float)
    order = np.argsort(t, kind="stable")
    t, acc, gyro = t[order], acc[order], gyro[order]
    keep = np.concatenate([[True], np.diff(t) > 0])
    t, acc, gyro = t[keep], acc[keep], gyro[keep]
    if len(t) < 2:
        return t, acc, gyro
    n = int(np.floor((t[-1] - t[0]) * rate)) + 1
    grid = t[0] + np.arange(n) / rate
    a = np.stack([np.interp(grid, t, acc[:, i]) for i in range(3)], 1)
    g = np.stack([np.interp(grid, t, gyro[:, i]) for i in range(3)], 1)
    return grid, a, g


# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------
def make_windows(x: np.ndarray, window: int = WINDOW, step: int = STEP) -> Tuple[np.ndarray, np.ndarray]:
    """(n, c) → windows (m, window, c) and their start indices."""
    n = len(x)
    if n < window:
        return np.zeros((0, window, x.shape[1]), x.dtype), np.zeros(0, int)
    starts = np.arange(0, n - window + 1, step)
    idx = starts[:, None] + np.arange(window)[None, :]
    return x[idx], starts


def apply_transform(win: np.ndarray, name: str) -> np.ndarray:
    a, g = TRANSFORMS[name]
    return win * np.concatenate([a, g])[None, None, :]


def _first_pc(v: np.ndarray) -> np.ndarray:
    """Project each window's 3-axis signal onto its main axis of variation: (m, w, 3) → (m, w)."""
    c = v - v.mean(1, keepdims=True)
    cov = np.einsum("mwi,mwj->mij", c, c) / max(1, c.shape[1])
    _, vecs = np.linalg.eigh(cov)
    return np.einsum("mwi,mi->mw", c, vecs[:, :, -1])


def _autocorr_peak(s: np.ndarray, rate: float, lo_s: float = 0.6, hi_s: float = 3.5) -> Tuple[np.ndarray, np.ndarray]:
    """Highest autocorrelation in a lag range, and that lag in seconds: (m, w) → (m,), (m,)."""
    m, w = s.shape
    x = s - s.mean(1, keepdims=True)
    f = np.fft.rfft(x, n=2 * w, axis=1)
    ac = np.fft.irfft(np.abs(f) ** 2, axis=1)[:, :w]
    ac = ac / (ac[:, :1] + 1e-12)
    lo, hi = max(1, int(lo_s * rate)), min(w - 1, int(hi_s * rate))
    seg = ac[:, lo:hi]
    i = seg.argmax(1)
    return seg[np.arange(m), i], (lo + i) / rate


_SIG_NAMES = ["ax", "ay", "az", "|a|", "gx", "gy", "gz", "|g|"]
_STAT_NAMES = ["mean", "std", "p05", "p25", "p50", "p75", "p95", "min", "max", "mad1"]
_SPEC_NAMES = ["gx", "gy", "gz", "|g|", "|a|"]
_PAIRS = [(0, 1), (0, 2), (1, 2), (3, 4), (3, 5), (4, 5), (0, 3), (1, 4), (2, 5)]
_CH = ["ax", "ay", "az", "gx", "gy", "gz"]

FEATURE_NAMES: List[str] = (
    [f"{st}({s})" for st in _STAT_NAMES for s in _SIG_NAMES]
    + [f"{k}({s})" for k in ("dom_freq", "dom_power", "spec_entropy") for s in _SPEC_NAMES]
    + ["ac_peak(gyro_pc)", "ac_lag(gyro_pc)", "ac_peak(|g|)", "ac_lag(|g|)"]
    + [f"corr({_CH[i]},{_CH[j]})" for i, j in _PAIRS]
    + ["gravity_x", "gravity_y", "gravity_z", "|mean a|"]
)


def window_features(win: np.ndarray, rate: float = RATE) -> np.ndarray:
    """win: (m, w, 6) = accelerometer m/s² (with gravity) + gyroscope rad/s → (m, 112) features."""
    win = np.asarray(win, dtype=np.float32)
    m, w, _ = win.shape
    acc, gyr = win[..., :3], win[..., 3:]
    am = np.linalg.norm(acc, axis=2)
    gm = np.linalg.norm(gyr, axis=2)
    sig = np.concatenate([acc, am[..., None], gyr, gm[..., None]], axis=2)            # (m, w, 8)
    q = np.percentile(sig, [5, 25, 50, 75, 95], axis=1)                                # (5, m, 8)
    stats = [sig.mean(1), sig.std(1), q[0], q[1], q[2], q[3], q[4], sig.min(1), sig.max(1),
             np.abs(np.diff(sig, axis=1)).mean(1)]
    feats = [np.concatenate(stats, 1)]                                                 # (m, 80), stat-major

    spec = np.concatenate([gyr, gm[..., None], am[..., None]], 2)                      # (m, w, 5)
    x = (spec - spec.mean(1, keepdims=True)) * np.hanning(w)[None, :, None]
    p = np.abs(np.fft.rfft(x, axis=1)) ** 2
    f = np.fft.rfftfreq(w, 1 / rate)
    band = (f >= 0.2) & (f <= 3.0)
    pb = p[:, band, :]
    tot = pb.sum(1) + 1e-12
    k = pb.argmax(1)
    dom_f = f[band][k]
    dom_p = np.take_along_axis(pb, k[:, None, :], 1)[:, 0, :] / tot
    pn = pb / tot[:, None, :]
    ent = -(pn * np.log(pn + 1e-12)).sum(1) / np.log(pb.shape[1])
    feats += [dom_f, dom_p, ent]                                                       # (m, 15)

    for s in (_first_pc(gyr), gm):
        h, lag = _autocorr_peak(s, rate)
        feats += [h[:, None], lag[:, None]]                                            # (m, 4)

    z = win - win.mean(1, keepdims=True)
    z = z / (z.std(1, keepdims=True) + 1e-6)
    feats.append(np.stack([(z[..., i] * z[..., j]).mean(1) for i, j in _PAIRS], 1))    # (m, 9)

    g_mean = acc.mean(1)
    g_norm = np.linalg.norm(g_mean, axis=1, keepdims=True)
    feats += [g_mean / (g_norm + 1e-6), g_norm]                                        # (m, 4)
    out = np.concatenate(feats, 1).astype(np.float32)
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)


# ---------------------------------------------------------------------------
# Rhythm
# ---------------------------------------------------------------------------
def stroke_rhythm(gyro: np.ndarray, rate: float = RATE) -> Dict[str, float]:
    """Stroke rate (arm cycles per minute) and regularity from the gyroscope.

    The watch arm goes round once per stroke cycle in every stroke (freestyle and
    backstroke: once per left+right cycle; breaststroke and butterfly: both arms
    together), so this is directly comparable with the video's stroke rate.
    """
    from sensing.biomechanics import rhythm_analysis
    out = {"stroke_rate": None, "consistency": None, "period_s": None}
    if len(gyro) < int(4 * rate):
        return out
    pc = _first_pc(np.asarray(gyro, float)[None])[0]
    r = rhythm_analysis(pc, rate, min_period_s=0.7, max_period_s=3.0)
    if np.isfinite(r["stroke_rate"]):
        out.update(stroke_rate=round(float(r["stroke_rate"]), 1), consistency=round(float(r["consistency"]), 3),
                   period_s=round(float(r["period_s"]), 2))
    return out


def _chunked_rhythm(gyro: np.ndarray, rate: float, chunk_s: float = 15.0) -> Dict[str, Optional[float]]:
    """Median rate/regularity over ~15 s chunks (one long autocorrelation smears tempo changes)."""
    n = int(chunk_s * rate)
    rates, cons = [], []
    for s in range(0, max(1, len(gyro) - n // 2), n):
        r = stroke_rhythm(gyro[s:s + n], rate)
        if r["stroke_rate"] is not None:
            rates.append(r["stroke_rate"])
            cons.append(r["consistency"])
    if not rates:
        return {"stroke_rate": None, "consistency": None}
    return {"stroke_rate": round(float(np.median(rates)), 1), "consistency": round(float(np.median(cons)), 3)}


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
class WristStrokeModel:
    """Loads models/stroke_wrist_v1.joblib (written by models/train_stroke_wrist.py)."""

    def __init__(self, path: Path):
        import joblib
        bundle = joblib.load(path)
        self.model = bundle["model"]
        self.classes: List[str] = list(bundle["classes"])
        self.meta: Dict = bundle.get("meta", {})
        meta_path = Path(path).with_suffix(".json")
        if meta_path.exists():
            self.meta = {**self.meta, **json.loads(meta_path.read_text())}

    def predict_windows(self, acc: np.ndarray, gyro: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Uniform 30 Hz signals → (window centre times in seconds, probabilities (m, 5) in CLASSES order)."""
        x = np.concatenate([acc, gyro], 1).astype(np.float32)
        wins, starts = make_windows(x)
        if not len(wins):
            return np.zeros(0), np.zeros((0, len(CLASSES)))
        p = np.zeros((len(wins), len(CLASSES)))
        for s in range(0, len(wins), 4000):
            pr = self.model.predict_proba(window_features(wins[s:s + 4000]))
            for j, c in enumerate(self.classes):
                p[s:s + 4000, CLASSES.index(c)] = pr[:, j]
        centres = (starts + WINDOW / 2) / RATE
        return centres, p


def _smooth_labels(labels: np.ndarray, k: int = 5) -> np.ndarray:
    """Majority vote over k neighbouring windows: one-second flickers aren't real stroke changes."""
    if len(labels) < 3:
        return labels
    half = k // 2
    out = labels.copy()
    for i in range(len(labels)):
        lo, hi = max(0, i - half), min(len(labels), i + half + 1)
        out[i] = np.bincount(labels[lo:hi], minlength=len(CLASSES)).argmax()
    return out


def segments_from_windows(times: np.ndarray, probs: np.ndarray, gyro: np.ndarray, rate: float = RATE,
                          min_len_s: float = 4.0) -> List[Dict]:
    """Per-second probabilities → [{start, end, style, confidence, stroke_rate}] (seconds from t0)."""
    if not len(times):
        return []
    labels = _smooth_labels(probs.argmax(1))
    segs: List[Dict] = []
    start = 0
    for i in range(1, len(labels) + 1):
        if i == len(labels) or labels[i] != labels[start]:
            segs.append({"i0": start, "i1": i, "label": int(labels[start])})
            start = i
    # absorb very short segments into the previous one
    merged: List[Dict] = []
    for s in segs:
        if merged and (s["i1"] - s["i0"]) < min_len_s:
            merged[-1]["i1"] = s["i1"]
        elif merged and merged[-1]["label"] == s["label"]:
            merged[-1]["i1"] = s["i1"]
        else:
            merged.append(dict(s))
    out = []
    for s in merged:
        lab = s["label"]
        t_start = float(times[s["i0"]] - STEP / RATE / 2)
        t_end = float(times[s["i1"] - 1] + STEP / RATE / 2)
        seg = {"start": round(max(0.0, t_start), 1), "end": round(t_end, 1), "style": CLASSES[lab],
               "confidence": round(float(probs[s["i0"]:s["i1"], lab].mean()), 3)}
        if lab != 0:
            a, b = int(max(0, t_start) * rate), int(t_end * rate)
            seg.update(_chunked_rhythm(gyro[a:b], rate))
        out.append(seg)
    return out


def summarise(times: np.ndarray, probs: np.ndarray, segments: List[Dict]) -> Dict:
    """Whole-swim summary: time per style, the main style and its probability, overall stroke rate."""
    time_by = {c: 0.0 for c in CLASSES}
    for s in segments:
        time_by[s["style"]] += s["end"] - s["start"]
    swim_mask = probs.argmax(1) != 0 if len(probs) else np.zeros(0, bool)
    style_probs = {c: 0.0 for c in SWIM_STYLES}
    if swim_mask.any():
        p = probs[swim_mask][:, 1:]
        p = p / p.sum(1, keepdims=True)
        style_probs = {c: round(float(v), 3) for c, v in zip(SWIM_STYLES, p.mean(0))}
    swim_time = sum(time_by[c] for c in SWIM_STYLES)
    main = max(SWIM_STYLES, key=lambda c: time_by[c]) if swim_time > 0 else None
    rated = [s for s in segments if s.get("stroke_rate") and s["style"] != "rest"]
    rate = None
    if rated:   # time-weighted median-ish: weight each segment's rate by its duration
        w = np.array([s["end"] - s["start"] for s in rated])
        r = np.array([s["stroke_rate"] for s in rated])
        rate = round(float(np.average(r, weights=w)), 1)
    return {"style": main, "probabilities": style_probs,
            "time_s": {c: round(v, 1) for c, v in time_by.items()},
            "swim_time_s": round(swim_time, 1), "stroke_rate": rate}


def analyse(acc: np.ndarray, gyro: np.ndarray, model: WristStrokeModel, rate: float = RATE) -> Tuple[Dict, np.ndarray, np.ndarray]:
    """Full swim → (summary with segments, window times, window probabilities)."""
    times, probs = model.predict_windows(acc, gyro)
    segs = segments_from_windows(times, probs, gyro, rate)
    summary = summarise(times, probs, segs)
    summary["segments"] = segs
    summary["model"] = model.meta.get("version", "wrist-v1")
    return summary, times, probs


def evidence_for_span(times: np.ndarray, probs: np.ndarray, gyro: np.ndarray, t_from: float, t_to: float,
                      rate: float = RATE) -> Optional[Dict]:
    """What the watch felt between t_from and t_to (seconds since the swim's first sample).

    Returns per-style probabilities over the swimming seconds in that span, how
    much of it was swimming, and the stroke rate / regularity, or None if the
    span has no swimming.
    """
    sel = (times >= t_from) & (times <= t_to)
    if sel.sum() < 2:   # very short clip: take the nearest windows
        mid = (t_from + t_to) / 2
        sel = np.zeros(len(times), bool)
        sel[np.argsort(np.abs(times - mid))[:3]] = True
    if not sel.any():
        return None
    p = probs[sel]
    swim = p.argmax(1) != 0
    if not swim.any():
        return {"swimming_fraction": 0.0, "windows": int(sel.sum()), "probabilities": None,
                "style": "rest", "stroke_rate": None, "consistency": None}
    ps = p[swim][:, 1:]
    ps = ps / ps.sum(1, keepdims=True)
    mean = ps.mean(0)
    style_probs = {c: round(float(v), 3) for c, v in zip(SWIM_STYLES, mean)}
    a, b = int(max(0, t_from) * rate), int(max(t_from + 1, t_to) * rate)
    rhythm = stroke_rhythm(gyro[a:b], rate) if b - a >= 4 * rate else {"stroke_rate": None, "consistency": None}
    return {"swimming_fraction": round(float(swim.mean()), 3), "windows": int(sel.sum()),
            "probabilities": style_probs, "style": SWIM_STYLES[int(mean.argmax())],
            "confidence": round(float(mean.max()), 3),
            "stroke_rate": rhythm["stroke_rate"], "consistency": rhythm["consistency"]}


# ---------------------------------------------------------------------------
# Combining with the video classifier
# ---------------------------------------------------------------------------
def fuse_with_video(video_probs: Dict[str, float], watch: Dict) -> Optional[Dict]:
    """Combine the video classifier's stroke probabilities with the watch's for the same seconds.

    The two sensors see the swimmer independently (a camera vs. an accelerometer
    on the wrist), so their probabilities are multiplied (naive Bayes with equal
    priors). The watch's vote is weighted by how much of the clip it saw swimming,
    so a clip filmed while the swimmer rested at the wall doesn't sway the result.
    The video model only knows breaststroke, butterfly and freestyle; if the watch
    is sure it was backstroke, that's reported rather than forced into those three.
    """
    wp = (watch or {}).get("probabilities")
    if not wp or not video_probs:
        return None
    classes = [c for c in video_probs if c in wp]
    if not classes:
        return None
    weight = float(np.clip((watch.get("swimming_fraction") or 0) / 0.5, 0, 1))
    w = np.array([max(wp[c], 1e-3) for c in classes])
    w = w / w.sum()
    v = np.array([max(float(video_probs[c]), 1e-3) for c in classes])
    v = v / v.sum()
    fused = v * w ** weight
    fused = fused / fused.sum()
    out = {"probabilities": {c: round(float(x), 3) for c, x in zip(classes, fused)},
           "stroke": classes[int(fused.argmax())], "confidence": round(float(fused.max()), 3),
           "watch_weight": round(weight, 2)}
    if wp.get("backstroke", 0) >= 0.5:
        out["note"] = (f"The watch felt backstroke ({wp['backstroke']:.0%}), which the video coach doesn't cover yet; "
                       "the result above only chooses between the three strokes it knows.")
    return out


def save_npz(path: Path, t0: float, acc: np.ndarray, gyro: np.ndarray, times: np.ndarray, probs: np.ndarray,
             meta: Optional[Dict] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, t0=np.array(t0), rate=np.array(RATE), acc=acc.astype(np.float32),
                        gyro=gyro.astype(np.float32), times=times.astype(np.float32), probs=probs.astype(np.float32),
                        meta=np.array(json.dumps(meta or {})))


def load_npz(path: Path) -> Dict:
    with np.load(path, allow_pickle=False) as z:
        return {k: (z[k].item() if z[k].ndim == 0 else z[k]) for k in z.files}
