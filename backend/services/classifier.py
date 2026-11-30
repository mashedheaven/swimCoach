"""
Stroke classification service - hybrid ensemble of all five trained models.

Models (trained by `training models/2.0_train_all_models.py`, stored in models/):
    GB  - Gradient Boosting        (report test accuracy 98.0 %)
    SVM - RBF Support Vector Mach. (97.7 %)
    CNN - 1-D ResNet-style CNN     (87.8 %)
    RF  - Random Forest            (85.1 %)
    TCN - Temporal Conv. Network   (42.9 %, unstable)

Input : 660 temporal features per window (33 landmarks x [x,y,z,vis] x
        [mean,std,min,max,iqr]) produced by models/temporal_aggregator.py and
        standardised with the training scaler.  All five models were trained
        on the *scaled* features, including the Keras networks.

Fusion: weighted soft voting.  Each model's probability vector is weighted by
        its skill above chance (test accuracy - 1/3) so a model that is barely
        better than guessing (the TCN) has almost no say.  Window predictions
        are then averaged over the whole clip (temporal majority voting), which
        the report proposes for strokes that look alike in single phases.
"""

from __future__ import annotations

import os
import pickle
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from config import MODEL_DIR  # noqa: E402

# Test accuracies reported in the final report (Table 4)
MODEL_ACCURACY = {"GB": 0.980, "SVM": 0.977, "CNN": 0.878, "RF": 0.851, "TCN": 0.429}
MODEL_NAMES = {
    "GB": "Gradient Boosting",
    "SVM": "Support Vector Machine",
    "CNN": "1D CNN (ResNet)",
    "RF": "Random Forest",
    "TCN": "Temporal ConvNet",
}

JOINT_NAMES = {
    0: "nose", 1: "left eye (inner)", 2: "left eye", 3: "left eye (outer)", 4: "right eye (inner)",
    5: "right eye", 6: "right eye (outer)", 7: "left ear", 8: "right ear", 9: "mouth (left)",
    10: "mouth (right)", 11: "left shoulder", 12: "right shoulder", 13: "left elbow", 14: "right elbow",
    15: "left wrist", 16: "right wrist", 17: "left pinky", 18: "right pinky", 19: "left index",
    20: "right index", 21: "left thumb", 22: "right thumb", 23: "left hip", 24: "right hip",
    25: "left knee", 26: "right knee", 27: "left ankle", 28: "right ankle", 29: "left heel",
    30: "right heel", 31: "left foot", 32: "right foot",
}
BODY_REGION = {
    **{i: "head" for i in range(0, 11)},
    11: "shoulders", 12: "shoulders", 13: "arms", 14: "arms", 15: "hands", 16: "hands",
    **{i: "hands" for i in range(17, 23)},
    23: "hips", 24: "hips", 25: "legs", 26: "legs", 27: "feet", 28: "feet",
    **{i: "feet" for i in range(29, 33)},
}


class StrokeClassifier:
    def __init__(self, model_dir: Path = MODEL_DIR):
        self.model_dir = Path(model_dir)
        self.models: Dict[str, object] = {}
        self.errors: Dict[str, str] = {}
        self._load()

    # ------------------------------------------------------------------
    def _load(self):
        d = self.model_dir
        with open(d / "scaler.pkl", "rb") as f:
            self.scaler = pickle.load(f)
        with open(d / "label_encoder.pkl", "rb") as f:
            self.label_encoder = pickle.load(f)
        self.classes: List[str] = [str(c) for c in self.label_encoder.classes_]
        self.feature_names: List[str] = list(getattr(self.scaler, "feature_names_in_", []))

        for key in ("GB", "SVM", "RF"):
            try:
                with open(d / f"{key}_model.pkl", "rb") as f:
                    self.models[key] = pickle.load(f)
            except Exception as e:  # keep running with the remaining models
                self.errors[key] = str(e)

        try:
            import tensorflow as tf
            tf.get_logger().setLevel("ERROR")
            for key in ("CNN", "TCN"):
                try:
                    self.models[key] = tf.keras.models.load_model(str(d / f"{key}_model.h5"), compile=False)
                except Exception as e:
                    self.errors[key] = str(e)
        except Exception as e:
            self.errors["tensorflow"] = str(e)

        if not self.models:
            raise RuntimeError(f"No stroke models could be loaded from {d}: {self.errors}")
        print(f"✅ StrokeClassifier loaded {sorted(self.models)} from {d} (classes={self.classes})")
        if self.errors:
            print(f"⚠️  Model load issues: {self.errors}")

        self.weights = {k: max(MODEL_ACCURACY[k] - 1.0 / len(self.classes), 0.01) for k in self.models}
        self.joint_importance = self._joint_importance()

    def _joint_importance(self) -> List[Dict]:
        """Global explanation: Gradient Boosting feature importance summed per landmark."""
        gb = self.models.get("GB")
        if gb is None or not hasattr(gb, "feature_importances_") or not self.feature_names:
            return []
        imp: Dict[int, float] = {}
        for name, v in zip(self.feature_names, gb.feature_importances_):
            j = int(name.split("_")[0])
            imp[j] = imp.get(j, 0.0) + float(v)
        total = sum(imp.values()) or 1.0
        rows = [{"joint": JOINT_NAMES.get(j, str(j)), "region": BODY_REGION.get(j, "other"),
                 "importance": v / total} for j, v in imp.items()]
        rows.sort(key=lambda r: r["importance"], reverse=True)
        return rows

    # ------------------------------------------------------------------
    def info(self) -> Dict:
        return {
            "classes": self.classes,
            "models": [
                {"key": k, "name": MODEL_NAMES[k], "test_accuracy": MODEL_ACCURACY[k],
                 "weight": round(self.weights.get(k, 0.0), 3), "loaded": k in self.models}
                for k in MODEL_ACCURACY
            ],
            "errors": self.errors,
            "num_features": len(self.feature_names),
        }

    def _scale(self, windows: List[Dict]) -> np.ndarray:
        df = pd.DataFrame(windows)
        if self.feature_names:
            df = df.reindex(columns=self.feature_names)
        X = df.astype(float).values
        # impute missing values with the training mean (=> 0 after scaling)
        mask = ~np.isfinite(X)
        if mask.any():
            X[mask] = np.take(self.scaler.mean_, np.where(mask)[1])
        if self.feature_names:
            return self.scaler.transform(pd.DataFrame(X, columns=self.feature_names))
        return self.scaler.transform(X)

    def predict_windows(self, windows: List[Dict]) -> Dict:
        """Classify every temporal window with every model and fuse the votes."""
        if not windows:
            raise ValueError("No temporal windows to classify")
        Xs = self._scale(windows)
        n, k = len(Xs), len(self.classes)

        per_model: Dict[str, np.ndarray] = {}
        for key, model in self.models.items():
            try:
                if key in ("CNN", "TCN"):
                    probs = model.predict(Xs[..., np.newaxis], verbose=0)
                elif hasattr(model, "predict_proba"):
                    probs = model.predict_proba(Xs)
                else:
                    idx = model.predict(Xs)
                    probs = np.eye(k)[idx]
                per_model[key] = np.asarray(probs, dtype=float).reshape(n, k)
            except Exception as e:
                self.errors[key] = f"inference: {e}"

        total_w = sum(self.weights[m] for m in per_model)
        fused = sum(self.weights[m] * p for m, p in per_model.items()) / total_w  # (n, k)

        clip_probs = fused.mean(axis=0)
        final_idx = int(np.argmax(clip_probs))
        window_labels = fused.argmax(axis=1)
        agreement = float((window_labels == final_idx).mean())

        models_out = []
        for key in MODEL_ACCURACY:
            if key not in per_model:
                models_out.append({"key": key, "name": MODEL_NAMES[key], "available": False})
                continue
            p = per_model[key].mean(axis=0)
            wl = per_model[key].argmax(axis=1)
            models_out.append({
                "key": key,
                "name": MODEL_NAMES[key],
                "available": True,
                "prediction": self.classes[int(np.argmax(p))],
                "confidence": round(float(p.max()), 3),
                "probabilities": {c: round(float(v), 3) for c, v in zip(self.classes, p)},
                "window_votes": {c: int((wl == i).sum()) for i, c in enumerate(self.classes)},
                "weight": round(self.weights[key] / total_w, 3),
                "test_accuracy": MODEL_ACCURACY[key],
            })

        # Local explanation: which landmarks deviate most, weighted by GB importance
        influence = []
        if self.joint_importance and self.feature_names:
            z = np.abs(Xs).mean(axis=0)
            gb = self.models.get("GB")
            per_joint: Dict[int, float] = {}
            for name, zi, imp in zip(self.feature_names, z, gb.feature_importances_):
                j = int(name.split("_")[0])
                per_joint[j] = per_joint.get(j, 0.0) + float(zi * imp)
            tot = sum(per_joint.values()) or 1.0
            influence = sorted(
                ({"joint": JOINT_NAMES.get(j, str(j)), "region": BODY_REGION.get(j, "other"), "influence": v / tot}
                 for j, v in per_joint.items()),
                key=lambda r: r["influence"], reverse=True)[:8]

        return {
            "stroke": self.classes[final_idx],
            "confidence": round(float(clip_probs[final_idx]), 3),
            "probabilities": {c: round(float(v), 3) for c, v in zip(self.classes, clip_probs)},
            "num_windows": n,
            "window_agreement": round(agreement, 3),
            "window_timeline": [self.classes[i] for i in window_labels.tolist()],
            "models": models_out,
            "explanation": {
                "global_joint_importance": self.joint_importance[:8],
                "clip_joint_influence": influence,
            },
        }
