"""
SwimSensei - Biomechanics (Intelligent Sensing / Sense-Making)
==============================================================

Turns raw MediaPipe landmarks into coach-readable kinematics:

* Side selection   - pick the body side facing the camera (the one with the
                     higher landmark visibility), exactly like the dataset
                     preparation step described in the report (7 keypoints:
                     ear, shoulder, elbow, wrist, hip, knee, ankle).
* Joint angles     - elbow, shoulder, hip, knee, head alignment and trunk tilt.
* Rhythm analysis  - stroke rate (cycles / minute) and rhythm consistency from
                     the autocorrelation of the wrist trajectory.
* Reference check  - compare a swimmer's angle distribution with the expert
                     reference ranges learnt from the training dataset
                     (see models/build_reference_profiles.py).

The module is shared by the offline profile builder and the backend, so the
same maths is used when building the expert reference and when scoring users.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np

# MediaPipe landmark indices for each side (ear, shoulder, elbow, wrist, hip, knee, ankle)
SIDE_LANDMARKS = {
    "left": {"ear": 7, "shoulder": 11, "elbow": 13, "wrist": 15, "hip": 23, "knee": 25, "ankle": 27},
    "right": {"ear": 8, "shoulder": 12, "elbow": 14, "wrist": 16, "hip": 24, "knee": 26, "ankle": 28},
}

# Skeleton edges (by joint name) used for drawing overlays
SKELETON_EDGES = [
    ("ear", "shoulder"),
    ("shoulder", "elbow"),
    ("elbow", "wrist"),
    ("shoulder", "hip"),
    ("hip", "knee"),
    ("knee", "ankle"),
]

# Per-frame kinematic features. Every entry describes how to compute it and how
# to talk about it with the swimmer.
FEATURES: Dict[str, Dict] = {
    "elbow_angle": {
        "label": "Elbow angle",
        "joints": ("shoulder", "elbow", "wrist"),
        "unit": "°",
        "body_part": "elbow",
    },
    "shoulder_angle": {
        "label": "Arm reach (shoulder angle)",
        "joints": ("hip", "shoulder", "elbow"),
        "unit": "°",
        "body_part": "shoulder",
    },
    "hip_angle": {
        "label": "Hip line (trunk–thigh angle)",
        "joints": ("shoulder", "hip", "knee"),
        "unit": "°",
        "body_part": "hip",
    },
    "knee_angle": {
        "label": "Knee bend",
        "joints": ("hip", "knee", "ankle"),
        "unit": "°",
        "body_part": "knee",
    },
    "head_angle": {
        "label": "Head alignment",
        "joints": ("ear", "shoulder", "hip"),
        "unit": "°",
        "body_part": "head",
    },
    "trunk_tilt": {
        "label": "Body tilt from horizontal",
        "joints": ("shoulder", "hip"),
        "unit": "°",
        "body_part": "trunk",
    },
}

FEATURE_NAMES = list(FEATURES.keys())

# Default aspect ratio (width / height) assumed for the expert YouTube footage.
DEFAULT_ASPECT = 16 / 9


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def _angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """Angle ABC in degrees (vertex at b)."""
    ba, bc = a - b, c - b
    n1, n2 = np.linalg.norm(ba), np.linalg.norm(bc)
    if n1 < 1e-9 or n2 < 1e-9:
        return float("nan")
    cos = np.clip(np.dot(ba, bc) / (n1 * n2), -1.0, 1.0)
    return float(np.degrees(np.arccos(cos)))


def _tilt(a: np.ndarray, b: np.ndarray) -> float:
    """Absolute angle of segment ab from the horizontal, folded to 0-90°."""
    d = b - a
    if np.linalg.norm(d) < 1e-9:
        return float("nan")
    ang = abs(np.degrees(np.arctan2(d[1], d[0])))
    return float(min(ang, 180 - ang))


def choose_side(kp: np.ndarray) -> Optional[str]:
    """Return 'left' or 'right' – the side whose 7 landmarks are most visible."""
    if kp is None or np.isnan(kp).all():
        return None
    vis = {}
    for side, lm in SIDE_LANDMARKS.items():
        v = kp[list(lm.values()), 3]
        vis[side] = float(np.nansum(v))
    return max(vis, key=vis.get)


def side_points(kp: np.ndarray, side: str, aspect: float) -> Dict[str, np.ndarray]:
    """2-D points for the chosen side, x rescaled so angles are isotropic."""
    pts = {}
    for name, idx in SIDE_LANDMARKS[side].items():
        x, y = kp[idx, 0], kp[idx, 1]
        pts[name] = np.array([x * aspect, y], dtype=float)
    return pts


def frame_features(kp: Optional[np.ndarray], aspect: float = DEFAULT_ASPECT,
                   min_visibility: float = 0.3) -> Dict[str, float]:
    """Compute all kinematic features for one frame (NaN when unreliable)."""
    out = {k: float("nan") for k in FEATURE_NAMES}
    out["side"] = None
    out["visibility"] = float("nan")
    if kp is None:
        return out
    kp = np.asarray(kp, dtype=float)
    if kp.shape[0] < 29 or np.isnan(kp[:, :2]).all():
        return out

    side = choose_side(kp)
    if side is None:
        return out
    lm = SIDE_LANDMARKS[side]
    vis = {name: (kp[idx, 3] if kp.shape[1] > 3 else 1.0) for name, idx in lm.items()}
    pts = side_points(kp, side, aspect)
    out["side"] = side
    out["visibility"] = float(np.nanmean(list(vis.values())))

    for name, spec in FEATURES.items():
        joints = spec["joints"]
        if any((not np.isfinite(vis[j])) or vis[j] < min_visibility for j in joints):
            continue
        if len(joints) == 3:
            out[name] = _angle(pts[joints[0]], pts[joints[1]], pts[joints[2]])
        else:
            out[name] = _tilt(pts[joints[0]], pts[joints[1]])
    return out


def sequence_features(keypoints: Sequence[Optional[np.ndarray]], aspect: float = DEFAULT_ASPECT) -> List[Dict]:
    return [frame_features(kp, aspect) for kp in keypoints]


# ---------------------------------------------------------------------------
# Rhythm: stroke rate & consistency
# ---------------------------------------------------------------------------
def wrist_signal(keypoints: Sequence[Optional[np.ndarray]], aspect: float = DEFAULT_ASPECT) -> np.ndarray:
    """Wrist position relative to the shoulder, per frame (NaN if missing).

    Using the relative vertical + horizontal displacement makes the signal
    invariant to the swimmer moving across the frame.
    """
    rel = []
    for kp in keypoints:
        if kp is None or np.isnan(kp[:, 0]).all():
            rel.append((np.nan, np.nan))
            continue
        side = choose_side(kp)
        lm = SIDE_LANDMARKS[side]
        w, s = kp[lm["wrist"]], kp[lm["shoulder"]]
        if w[3] < 0.2:
            rel.append((np.nan, np.nan))
            continue
        rel.append(((w[0] - s[0]) * aspect, w[1] - s[1]))
    rel = np.array(rel, dtype=float).reshape(-1, 2)
    good = np.isfinite(rel).all(axis=1)
    if good.sum() < 3:
        return np.full(len(rel), np.nan)
    # Project onto the principal direction of wrist motion (the stroke path)
    centred = rel[good] - rel[good].mean(axis=0)
    _, _, vt = np.linalg.svd(centred, full_matrices=False)
    sig = np.full(len(rel), np.nan)
    sig[good] = centred @ vt[0]
    return sig


def _fill_nans(x: np.ndarray) -> np.ndarray:
    x = x.copy()
    idx = np.arange(len(x))
    good = np.isfinite(x)
    if good.sum() < 2:
        return np.zeros_like(x)
    x[~good] = np.interp(idx[~good], idx[good], x[good])
    return x


def _longest_tracked_run(x: np.ndarray, max_gap: int) -> np.ndarray:
    """Longest stretch of the signal whose missing-value gaps are all <= max_gap frames."""
    good = np.where(np.isfinite(x))[0]
    if len(good) == 0:
        return x[:0]
    best, start = (good[0], good[0]), good[0]
    for prev, cur in zip(good[:-1], good[1:]):
        if cur - prev - 1 > max_gap:
            if prev - start > best[1] - best[0]:
                best = (start, prev)
            start = cur
    if good[-1] - start > best[1] - best[0]:
        best = (start, good[-1])
    return x[best[0]:best[1] + 1]


def rhythm_analysis(signal: np.ndarray, fps: float, min_period_s: float = 0.6,
                    max_period_s: float = 4.0) -> Dict[str, float]:
    """Stroke rate and rhythm consistency from the autocorrelation of a periodic signal.

    Returns
    -------
    stroke_rate : cycles per minute (NaN if no rhythm found)
    consistency : autocorrelation peak height in [0, 1] (1 = perfectly regular)
    period_s    : dominant cycle duration in seconds
    """
    res = {"stroke_rate": float("nan"), "consistency": 0.0, "period_s": float("nan")}
    signal = _longest_tracked_run(np.asarray(signal, dtype=float), max_gap=max(1, int(0.4 * fps)))
    # need at least ~2 full cycles of continuous tracking to talk about rhythm
    if np.isfinite(signal).sum() < max(12, int(2 * min_period_s * fps) + 2):
        return res
    x = _fill_nans(signal)
    # light smoothing
    k = max(1, int(round(fps * 0.2)))
    if k > 1:
        x = np.convolve(x, np.ones(k) / k, mode="same")
    x = x - x.mean()
    if np.allclose(x, 0):
        return res
    ac = np.correlate(x, x, mode="full")[len(x) - 1:]
    ac = ac / (ac[0] + 1e-12)
    lo = max(1, int(min_period_s * fps))
    hi = min(len(ac) - 1, int(max_period_s * fps))
    if hi <= lo + 1:
        return res
    seg = ac[lo:hi]
    # first prominent local maximum
    peaks = [i for i in range(1, len(seg) - 1) if seg[i] >= seg[i - 1] and seg[i] >= seg[i + 1]]
    if not peaks:
        return res
    best = max(peaks, key=lambda i: seg[i])
    lag = lo + best
    period = lag / fps
    res["period_s"] = float(period)
    res["stroke_rate"] = float(60.0 / period)
    res["consistency"] = float(np.clip(seg[best], 0.0, 1.0))
    return res


# ---------------------------------------------------------------------------
# Reference comparison (expert ranges) & rule-based feedback
# ---------------------------------------------------------------------------
def summarise(values: np.ndarray) -> Dict[str, float]:
    v = values[np.isfinite(values)]
    if len(v) == 0:
        return {}
    p = np.percentile(v, [10, 25, 50, 75, 90])
    return {
        "p10": float(p[0]), "p25": float(p[1]), "median": float(p[2]),
        "p75": float(p[3]), "p90": float(p[4]),
        "rom": float(p[4] - p[0]), "n": int(len(v)),
    }


def compare_to_reference(user_frames: List[Dict], reference: Dict[str, Dict]) -> List[Dict]:
    """Compare user feature distributions with the expert reference.

    A joint angle sweeps through a whole range during a stroke cycle, so we
    compare *distributions*, not single values: the mean absolute difference
    between the user's and the experts' quantiles (p10, p25, median, p75, p90),
    expressed in units of half the expert IQR (min 12°).  The signed mean
    difference gives the direction (angle typically too low / too high) and the
    range-of-motion ratio (p90-p10) reveals movements that are too small/large.
    """
    findings = []
    qs = ("p10", "p25", "median", "p75", "p90")
    for name, spec in FEATURES.items():
        ref = reference.get(name)
        vals = np.array([f.get(name, np.nan) for f in user_frames], dtype=float)
        usr = summarise(vals)
        if not ref or not usr or usr["n"] < 3:
            continue
        scale = max(0.5 * (ref["p75"] - ref["p25"]), 12.0)
        diffs = np.array([usr[q] - ref[q] for q in qs if q in ref])
        dev_med = float(np.mean(np.abs(diffs)) / scale)
        signed = float(np.mean(diffs) / scale)
        direction = "high" if signed > 0.35 else ("low" if signed < -0.35 else "ok")
        if direction == "ok":
            dev_med = min(dev_med, 0.34)  # shape differs but no consistent bias → minor

        ref_rom = ref.get("rom", 0.0)
        rom_ratio = usr["rom"] / ref_rom if ref_rom > 1e-6 else 1.0
        dev_rom = 0.0
        rom_dir = "ok"
        if rom_ratio < 0.6:
            dev_rom, rom_dir = (0.6 - rom_ratio) / 0.3, "narrow"
        elif rom_ratio > 1.6:
            dev_rom, rom_dir = (rom_ratio - 1.6) / 0.6, "wide"

        deviation = float(max(dev_med, dev_rom))
        # closeness score per feature (100 inside band, decays with deviation)
        score = float(100.0 * np.exp(-0.6 * deviation))
        findings.append({
            "feature": name,
            "label": spec["label"],
            "body_part": spec["body_part"],
            "unit": spec["unit"],
            "user": {k: round(v, 1) for k, v in usr.items() if k != "n"},
            "reference": {k: round(ref[k], 1) for k in ("p25", "median", "p75", "rom") if k in ref},
            "direction": direction,
            "rom_direction": rom_dir,
            "rom_ratio": round(float(rom_ratio), 2),
            "deviation": round(deviation, 2),
            "score": round(score, 1),
            "status": "good" if deviation < 0.35 else ("watch" if deviation < 1.0 else "fix"),
        })
    findings.sort(key=lambda f: f["deviation"], reverse=True)
    return findings


# Coaching knowledge base: (feature, direction) -> stroke-aware cue + drill tags.
# Direction keys: low/high for the typical value, narrow/wide for range of motion.
COACHING_RULES: Dict[str, Dict[str, Dict]] = {
    "elbow_angle": {
        "high": {"cue": "Your arm stays too straight through the pull. Bend the elbow (aim for roughly 90–110°) so the forearm catches the water like a paddle.",
                 "tags": ["catch", "elbow"]},
        "low": {"cue": "Your elbow collapses too much. Keep a firmer, longer lever with the elbow above the hand during the catch.",
                "tags": ["catch", "elbow"]},
        "narrow": {"cue": "Your elbow barely changes angle through the stroke. Let the arm bend in the pull and extend fully at the finish.",
                   "tags": ["catch", "extension"]},
        "wide": {"cue": "Your elbow angle swings a lot. Aim for a smoother, more repeatable arm path.",
                 "tags": ["catch", "rhythm"]},
    },
    "shoulder_angle": {
        "low": {"cue": "Your reach is short. Extend fully in front before you start the pull to lengthen each stroke.",
                "tags": ["extension", "rotation"]},
        "high": {"cue": "Your arm over-reaches or crosses too high. Enter the water in line with the shoulder.",
                 "tags": ["extension", "alignment"]},
        "narrow": {"cue": "Your arm moves through a small range. Finish each pull past the hip and reach fully on recovery.",
                   "tags": ["extension"]},
        "wide": {"cue": "Your arm range varies a lot between strokes. Keep each stroke the same length.",
                 "tags": ["rhythm"]},
    },
    "hip_angle": {
        "low": {"cue": "Your hips bend (pike) too much. Engage your core and keep shoulders, hips and knees in one line.",
                "tags": ["streamline", "body_position", "core"]},
        "high": {"cue": "Your trunk over-arches. Keep a neutral spine and press your chest down gently.",
                 "tags": ["streamline", "body_position"]},
        "narrow": {"cue": "Your hip line is very rigid. Butterfly and breaststroke need a controlled body wave from the hips.",
                   "tags": ["undulation", "core"]},
        "wide": {"cue": "Your hips move up and down a lot. Stabilise your core so energy goes forward.",
                 "tags": ["core", "body_position"]},
    },
    "knee_angle": {
        "low": {"cue": "Your knees bend too much on the kick. Kick from the hip with long legs and loose ankles.",
                "tags": ["kick"]},
        "high": {"cue": "Your legs are very stiff. Allow a small, relaxed knee bend so the kick can drive.",
                 "tags": ["kick"]},
        "narrow": {"cue": "Your kick is very small. Build a steady, continuous kick to support body position.",
                   "tags": ["kick", "body_position"]},
        "wide": {"cue": "Your kick is oversized. Keep it compact, inside your body's 'shadow'.",
                 "tags": ["kick"]},
    },
    "head_angle": {
        "low": {"cue": "Your head is lifted, which drops the hips. Look down and slightly forward, neck relaxed.",
                "tags": ["head_position", "body_position"]},
        "high": {"cue": "Your head is tucked too deep. Keep it neutral, in line with the spine.",
                 "tags": ["head_position"]},
        "narrow": {"cue": "Your head is well controlled. Keep that steady head position.", "tags": []},
        "wide": {"cue": "Your head moves a lot. Breathe by rotating with the body rather than lifting.",
                 "tags": ["head_position", "breathing"]},
    },
    "trunk_tilt": {
        "high": {"cue": "Your body slopes in the water (hips sinking). Press your chest down and kick from the hips to float flatter.",
                 "tags": ["body_position", "streamline"]},
        "low": {"cue": "Your body is flatter than the experts' for this stroke. For breaststroke and butterfly, allow a natural rise and fall.",
                "tags": ["undulation"]},
        "narrow": {"cue": "Your body position is steady. Well done.", "tags": []},
        "wide": {"cue": "Your body angle changes a lot. Aim for a stable, horizontal line.",
                 "tags": ["body_position", "core"]},
    },
}


def build_feedback(findings: List[Dict], max_items: int = 5) -> List[Dict]:
    """Translate the largest deviations into prioritised coaching cues."""
    items = []
    for f in findings:
        if f["status"] == "good":
            continue
        rules = COACHING_RULES.get(f["feature"], {})
        keys = []
        if f["direction"] != "ok":
            keys.append(f["direction"])
        if f["rom_direction"] != "ok":
            keys.append(f["rom_direction"])
        for key in keys:
            rule = rules.get(key)
            if not rule or not rule["tags"]:
                continue
            items.append({
                "feature": f["feature"],
                "label": f["label"],
                "body_part": f["body_part"],
                "severity": f["status"],
                "deviation": f["deviation"],
                "message": rule["cue"],
                "tags": rule["tags"],
            })
            break
        if len(items) >= max_items:
            break
    return items
