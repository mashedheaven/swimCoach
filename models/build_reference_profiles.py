"""
SwimSensei - Build expert reference profiles + unsupervised anomaly models
==========================================================================

Input : data/datasets/keypoints/all_pose_keypoints.csv
        (per-frame MediaPipe keypoints of expert / instructional swim videos,
         7 landmarks of the camera-facing side, labelled by stroke & video)

Output: models/reference_profiles.json
            per stroke -> percentile ranges of every kinematic feature
            (elbow / shoulder / hip / knee / head angles, trunk tilt)
            + typical stroke rate and rhythm consistency.
        models/anomaly_models.pkl
            per stroke -> IsolationForest trained on expert joint-angle vectors.
            At inference time a user's frame that the forest isolates quickly is
            "unlike anything the experts do" and gets highlighted.

Run   : backend/venv/bin/python models/build_reference_profiles.py
"""

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sensing.biomechanics import (  # noqa: E402
    DEFAULT_ASPECT, FEATURE_NAMES, frame_features, rhythm_analysis, summarise, wrist_signal,
)

DATA = ROOT / "data" / "datasets" / "keypoints" / "all_pose_keypoints.csv"
OUT_JSON = ROOT / "models" / "reference_profiles.json"
OUT_PKL = ROOT / "models" / "anomaly_models.pkl"
FPS = 10  # frames were extracted at ~10 fps


def row_to_kp(row: pd.Series) -> np.ndarray:
    """Rebuild a (33, 4) MediaPipe array from the 14-landmark CSV row."""
    kp = np.full((33, 4), np.nan)
    for j in (7, 8, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28):
        cols = [f"{j}_{a}" for a in "xyzv"]
        if all(c in row.index for c in cols):
            kp[j] = row[cols].astype(float).values
    # visibility NaN -> 0 so side selection ignores the hidden side
    kp[:, 3] = np.nan_to_num(kp[:, 3], nan=0.0)
    return kp


def main():
    df = pd.read_csv(DATA)
    print(f"Loaded {len(df)} frames from {DATA.name}")
    profiles, anomaly_models = {}, {}

    for stroke, sdf in df.groupby("stroke_type"):
        frames, rhythms = [], []
        for _, vdf in sdf.groupby("subfolder"):
            vdf = vdf.sort_values("frame")
            kps = [row_to_kp(r) for _, r in vdf.iterrows()]
            feats = [frame_features(k, DEFAULT_ASPECT) for k in kps]
            frames.extend(feats)
            if len(kps) >= 30:  # long continuous clips only for rhythm
                r = rhythm_analysis(wrist_signal(kps, DEFAULT_ASPECT), FPS)
                if np.isfinite(r["stroke_rate"]):
                    rhythms.append(r)

        fdf = pd.DataFrame(frames)
        prof = {name: summarise(fdf[name].values.astype(float)) for name in FEATURE_NAMES}
        prof = {k: v for k, v in prof.items() if v}
        if rhythms:
            prof["_rhythm"] = {
                "stroke_rate_median": float(np.median([r["stroke_rate"] for r in rhythms])),
                "consistency_median": float(np.median([r["consistency"] for r in rhythms])),
                "videos": len(rhythms),
            }
        prof["_frames"] = int(len(fdf))
        profiles[stroke] = prof

        # Unsupervised anomaly detector on complete angle vectors
        X = fdf[FEATURE_NAMES].astype(float)
        X = X.fillna(X.median())
        iso = IsolationForest(n_estimators=200, contamination=0.05, random_state=42)
        iso.fit(X.values)
        anomaly_models[stroke] = {"model": iso, "fill": X.median().to_dict(), "features": FEATURE_NAMES}
        print(f"  {stroke:13s} frames={len(fdf):5d}  rhythm-videos={len(rhythms)}  "
              f"elbow median={prof.get('elbow_angle', {}).get('median', float('nan')):.0f}°")

    OUT_JSON.write_text(json.dumps(profiles, indent=2))
    with open(OUT_PKL, "wb") as f:
        pickle.dump(anomaly_models, f)
    print(f"Saved {OUT_JSON.relative_to(ROOT)} and {OUT_PKL.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
