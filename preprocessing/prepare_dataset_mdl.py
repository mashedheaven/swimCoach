"""
prepare_dataset.py
-------------------
Step 2 of the Swim Coach pipeline.

Loads keypoint JSONs from extract_keypoints.py, computes normalized coordinates,
derived features (angles & velocities), creates fixed-length sequences, and
saves train/val datasets ready for CNN+LSTM model training.
"""

import os
import json
import math
import numpy as np
from pathlib import Path
from tqdm import tqdm
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import joblib
import re

# -----------------------------------------------------
# CONFIGURATION
# -----------------------------------------------------
KEYPOINTS_DIR = Path("../data/processed/keypoints")
OUT_DIR = Path("../data/processed/dataset")

SEQUENCE_LENGTH = 30          # frames per sample
SLIDE_STEP = 10               # stride for sliding window
TEST_SIZE = 0.2               # validation split ratio
RANDOM_STATE = 42
# -----------------------------------------------------


def mkdirp(p):
    Path(p).mkdir(parents=True, exist_ok=True)


def infer_label_from_filename(filename):
    """Extract stroke label (e.g., freestyle_001 → freestyle)."""
    match = re.match(r"([a-zA-Z]+)", filename)
    return match.group(1).lower() if match else "unknown"


def compute_angle(a, b, c):
    """
    Compute joint angle ABC in degrees.
    a, b, c are 2D points (x,y).
    """
    ba = np.array(a) - np.array(b)
    bc = np.array(c) - np.array(b)
    cos_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-6)
    return np.degrees(np.arccos(np.clip(cos_angle, -1.0, 1.0)))


def compute_joint_angles(keypoints):
    """
    Compute shoulder-elbow-wrist angles for both arms (L/R).
    Mediapipe indices:
      Left shoulder: 11, Left elbow: 13, Left wrist: 15
      Right shoulder: 12, Right elbow: 14, Right wrist: 16
    Returns array shape (num_frames, 2)
    """
    angles = []
    for pts in keypoints:
        L = compute_angle(pts[11], pts[13], pts[15])
        R = compute_angle(pts[12], pts[14], pts[16])
        angles.append([L, R])
    return np.array(angles, dtype=np.float32)


def compute_velocity(keypoints):
    """
    Compute per-frame velocity magnitude for each joint.
    keypoints: (num_frames, 33, 2)
    Returns same shape with |dx, dy| magnitude.
    """
    diffs = np.diff(keypoints, axis=0, prepend=keypoints[:1])
    vels = np.linalg.norm(diffs, axis=-1)
    return vels  # (num_frames, 33)


def load_and_process(json_path):
    """Load JSON → normalize → derive features → combine features."""
    with open(json_path, "r") as f:
        data = json.load(f)

    keypoints = np.array(data["keypoints_sample"], dtype=np.float32)  # (T, 33, 2)
    width, height = data["frame_info"]["width"], data["frame_info"]["height"]
    keypoints[:, :, 0] /= width
    keypoints[:, :, 1] /= height

    # Derived features
    angles = compute_joint_angles(keypoints)
    velocities = compute_velocity(keypoints)

    # Flatten spatial dims
    flat_kp = keypoints.reshape(len(keypoints), -1)          # (T, 66)
    feat = np.concatenate([flat_kp, angles, velocities], axis=1)  # (T, 66+2+33=101)
    return feat


def build_sequences(features, label_idx, seq_len=SEQUENCE_LENGTH, step=SLIDE_STEP):
    """Create sliding-window temporal sequences."""
    X, y = [], []
    for start in range(0, len(features) - seq_len + 1, step):
        end = start + seq_len
        X.append(features[start:end])
        y.append(label_idx)
    return X, y


def main():
    mkdirp(OUT_DIR)
    json_files = sorted(KEYPOINTS_DIR.glob("*.json"))
    if not json_files:
        print(f"No keypoint JSONs found in {KEYPOINTS_DIR}")
        return

    # --- gather labels ---
    labels = sorted(list({infer_label_from_filename(f.stem) for f in json_files}))
    label_to_idx = {lbl: i for i, lbl in enumerate(labels)}
    print("Detected labels:", label_to_idx)

    X_all, y_all = [], []

    for jf in tqdm(json_files, desc="Processing keypoints"):
        label = infer_label_from_filename(jf.stem)
        label_idx = label_to_idx[label]
        features = load_and_process(jf)
        X_seq, y_seq = build_sequences(features, label_idx)
        X_all.extend(X_seq)
        y_all.extend(y_seq)

    X_all = np.array(X_all, dtype=np.float32)  # (N, seq_len, feat_dim)
    y_all = np.array(y_all, dtype=np.int64)

    # --- flatten temporal dim for scaler ---
    nsamples, seq_len, feat_dim = X_all.shape
    scaler = StandardScaler()
    X_flat = X_all.reshape(-1, feat_dim)
    X_flat_scaled = scaler.fit_transform(X_flat)
    X_scaled = X_flat_scaled.reshape(nsamples, seq_len, feat_dim)

    # --- split train/val ---
    X_train, X_val, y_train, y_val = train_test_split(
        X_scaled, y_all, test_size=TEST_SIZE, random_state=RANDOM_STATE, stratify=y_all
    )

    # --- save dataset ---
    np.save(OUT_DIR / "X_train.npy", X_train)
    np.save(OUT_DIR / "y_train.npy", y_train)
    np.save(OUT_DIR / "X_val.npy", X_val)
    np.save(OUT_DIR / "y_val.npy", y_val)

    with open(OUT_DIR / "labels.json", "w") as f:
        json.dump(label_to_idx, f, indent=2)

    joblib.dump(scaler, OUT_DIR / "scaler.pkl")

    # Manifest for training
    manifest = {
        "num_samples_train": len(X_train),
        "num_samples_val": len(X_val),
        "sequence_length": SEQUENCE_LENGTH,
        "feature_dim": feat_dim,
        "labels": label_to_idx
    }
    with open(OUT_DIR / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)

    print("\n✅ Dataset prepared and saved to:", OUT_DIR)
    print(f"📊 Train: {X_train.shape}, Val: {X_val.shape}")
    print(f"🏷️ Labels: {label_to_idx}")
    print(f"💾 Scaler saved: {OUT_DIR/'scaler.pkl'}")


if __name__ == "__main__":
    main()
