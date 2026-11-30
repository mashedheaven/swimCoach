"""
SwimSensei - Stroke-mechanics features (v2 classifier input)
===========================================================

Why a new feature set?
    The v1 models were trained on raw MediaPipe coordinates (x, y in the image).
    Those encode *where the swimmer is in the frame* and *which way they swim*,
    so with ~20 training videos the models memorised camera framing (their most
    important landmarks were eyes and heels) and failed on new videos.

What this module does
    1. Body-centred coordinates - every landmark is expressed relative to the
       mid-hip, along the spine axis (hip → shoulder) and its perpendicular,
       divided by torso length.  Invariant to position, zoom, camera roll and
       swimming direction.
    2. Swimming-mechanics descriptors per window (3 s, the length of 1-3 stroke
       cycles), chosen from how coaches tell the strokes apart:
         * arm phase   - left/right wrist correlation: alternating (freestyle)
                         vs simultaneous (butterfly, breaststroke)
         * pull length - do the hands travel past the hips? (yes: freestyle,
                         butterfly; no: breaststroke keeps hands in front)
         * kick        - knee flexion (frog kick bends the knee far more), and
                         left/right ankle phase (flutter = alternating,
                         dolphin / whip = together)
         * undulation  - hip-angle range (butterfly body wave)
         * rhythm      - dominant arm and kick frequencies and their ratio
                         (6-beat flutter vs 2 dolphin kicks vs 1 whip kick)
    3. A per-frame channel sequence for the temporal deep models (CNN / TCN).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

FPS = 10
WINDOW = 30          # 3 s at 10 fps
HOP = 10             # 1 s hop
MIN_COVERAGE = 0.5   # at least half the frames in a window must have a pose
MAX_TILT_DEG = 50.0  # windows where the body is upright (standing, talking) are skipped

L_SH, R_SH, L_EL, R_EL, L_WR, R_WR = 11, 12, 13, 14, 15, 16
L_HIP, R_HIP, L_KN, R_KN, L_AN, R_AN = 23, 24, 25, 26, 27, 28
NOSE = 0

# landmarks expressed in body coordinates for the sequence channels
SEQ_JOINTS = [NOSE, L_EL, R_EL, L_WR, R_WR, L_KN, R_KN, L_AN, R_AN]


def _angle(a, b, c):
    ba, bc = a - b, c - b
    n = np.linalg.norm(ba, axis=-1) * np.linalg.norm(bc, axis=-1)
    cos = np.einsum("...i,...i->...", ba, bc) / np.maximum(n, 1e-9)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))


def frame_channels(kps: Sequence[Optional[np.ndarray]], aspect: float) -> Tuple[np.ndarray, List[str]]:
    """Per-frame body-centred channels. Rows with no pose are NaN.

    Returns (T, C) array and channel names.
    """
    names = []
    for j in SEQ_JOINTS:
        names += [f"j{j}_a", f"j{j}_b"]          # a: along spine (+ towards head), b: perpendicular (+ up)
    names += ["knee_l", "knee_r", "elbow_l", "elbow_r", "hip_ang", "tilt", "vis"]
    out = np.full((len(kps), len(names)), np.nan)
    for t, kp in enumerate(kps):
        if kp is None or np.isnan(kp[:, 0]).all():
            continue
        P = kp[:, :2].astype(float).copy()
        P[:, 0] *= aspect
        hip = (P[L_HIP] + P[R_HIP]) / 2
        sh = (P[L_SH] + P[R_SH]) / 2
        u = sh - hip
        L = np.linalg.norm(u)
        if not np.isfinite(L) or L < 1e-4:
            continue
        u /= L
        n = np.array([u[1], -u[0]])
        if n[1] > 0:            # make the perpendicular point up in the image
            n = -n
        rel = (P - hip) / L
        row = []
        for j in SEQ_JOINTS:
            row += [rel[j] @ u, rel[j] @ n]
        row += [
            _angle(P[L_HIP], P[L_KN], P[L_AN]), _angle(P[R_HIP], P[R_KN], P[R_AN]),
            _angle(P[L_SH], P[L_EL], P[L_WR]), _angle(P[R_SH], P[R_EL], P[R_WR]),
            _angle(sh, hip, (P[L_KN] + P[R_KN]) / 2),
            min(abs(np.degrees(np.arctan2(u[1], u[0]))), 180 - abs(np.degrees(np.arctan2(u[1], u[0])))),
            float(np.nanmean(kp[[L_SH, R_SH, L_WR, R_WR, L_HIP, R_HIP, L_KN, R_KN], 3])),
        ]
        out[t] = row
    return out, names


def _interp(x: np.ndarray) -> np.ndarray:
    x = x.copy()
    for c in range(x.shape[1]):
        col = x[:, c]
        good = np.isfinite(col)
        if good.sum() >= 2:
            x[:, c] = np.interp(np.arange(len(col)), np.where(good)[0], col[good])
        elif good.sum() == 1:
            x[:, c] = col[good][0]
    return x


def _corr(a, b):
    if np.std(a) < 1e-6 or np.std(b) < 1e-6:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def _dom_freq(x: np.ndarray, fps: float = FPS) -> Tuple[float, float]:
    """Dominant frequency (Hz) between 0.25 and 4 Hz and its share of spectral power."""
    x = x - x.mean()
    if np.allclose(x, 0):
        return 0.0, 0.0
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / fps)
    band = (freqs >= 0.25) & (freqs <= 4.0)
    if not band.any() or spec[band].sum() <= 0:
        return 0.0, 0.0
    k = np.argmax(spec[band])
    return float(freqs[band][k]), float(spec[band][k] / spec[band].sum())


def window_features(seg: np.ndarray, names: List[str]) -> Dict[str, float]:
    """Swimming-mechanics descriptors for one interpolated window (T, C)."""
    c = {n: seg[:, i] for i, n in enumerate(names)}
    f: Dict[str, float] = {}
    # generic statistics of every channel
    for n, v in c.items():
        f[f"{n}_mean"] = float(np.mean(v))
        f[f"{n}_std"] = float(np.std(v))
        f[f"{n}_p10"] = float(np.percentile(v, 10))
        f[f"{n}_p90"] = float(np.percentile(v, 90))
    lwa, rwa = c[f"j{L_WR}_a"], c[f"j{R_WR}_a"]
    lwb, rwb = c[f"j{L_WR}_b"], c[f"j{R_WR}_b"]
    laa, raa = c[f"j{L_AN}_a"], c[f"j{R_AN}_a"]
    lab, rab = c[f"j{L_AN}_b"], c[f"j{R_AN}_b"]
    # arm phase: alternating (−) vs simultaneous (+)
    f["arm_sync_a"] = _corr(lwa, rwa)
    f["arm_sync_b"] = _corr(lwb, rwb)
    f["wrist_gap"] = float(np.mean(np.hypot(lwa - rwa, lwb - rwb)))
    # pull length: hands behind the hips?
    wmin = np.minimum(lwa, rwa)
    f["hands_past_hip"] = float(np.mean(wmin < 0.0))
    f["hands_past_hip_deep"] = float(np.mean(wmin < -0.5))
    f["hand_reach"] = float(np.percentile(np.maximum(lwa, rwa), 90))
    f["hand_travel"] = float(np.percentile(np.maximum(lwa, rwa), 90) - np.percentile(wmin, 10))
    # kick
    knee = np.minimum(c["knee_l"], c["knee_r"])
    f["knee_min"] = float(np.percentile(knee, 5))
    f["knee_bent_frac"] = float(np.mean(knee < 120))
    f["kick_sync_b"] = _corr(lab, rab)
    f["kick_sync_a"] = _corr(laa, raa)
    f["heel_to_hip"] = float(np.percentile(np.maximum(laa, raa), 95))   # heels drawn up towards the hips (frog kick)
    # undulation
    f["hip_rom"] = float(np.percentile(c["hip_ang"], 90) - np.percentile(c["hip_ang"], 10))
    f["head_bob"] = float(np.std(c[f"j{NOSE}_b"]))
    # rhythm
    arm_f, arm_p = _dom_freq((lwa + rwa) / 2)
    alt_f, alt_p = _dom_freq(lwa - rwa)
    kick_f, kick_p = _dom_freq((lab - rab))
    kick2_f, kick2_p = _dom_freq((lab + rab) / 2)
    f.update(arm_freq=arm_f, arm_power=arm_p, alt_freq=alt_f, alt_power=alt_p,
             kick_alt_freq=kick_f, kick_alt_power=kick_p, kick_sync_freq=kick2_f, kick_sync_power=kick2_p)
    f["alt_vs_sync_arm"] = float(np.std(lwa - rwa) / (np.std(lwa + rwa) + 1e-6))
    f["alt_vs_sync_kick"] = float(np.std(lab - rab) / (np.std(lab + rab) + 1e-6))
    return f


def video_windows(kps: Sequence[Optional[np.ndarray]], aspect: float,
                  window: int = WINDOW, hop: int = HOP) -> Tuple[List[Dict[str, float]], List[np.ndarray], List[int], List[str]]:
    """Slide over the clip in real time (gaps included) and keep usable swimming windows.

    Returns (feature dicts, interpolated channel sequences, window start frames, channel names).
    """
    ch, names = frame_channels(kps, aspect)
    feats, seqs, starts = [], [], []
    T = len(ch)
    if T < window:  # short clip: use it whole if it is long enough to say anything
        window = T
    if window < 12:
        return feats, seqs, starts, names
    for s in range(0, T - window + 1, hop):
        seg = ch[s:s + window]
        cov = np.isfinite(seg[:, 0]).mean()
        if cov < MIN_COVERAGE:
            continue
        seg = _interp(seg)
        if np.median(seg[:, names.index("tilt")]) > MAX_TILT_DEG:
            continue
        feats.append(window_features(seg, names))
        seqs.append(seg)
        starts.append(s)
    return feats, seqs, starts, names
