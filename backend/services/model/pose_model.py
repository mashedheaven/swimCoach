# services/model/pose_model.py
import joblib
from pathlib import Path
import numpy as np

# Path to your trained Random Forest model
MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "stroke_classifier.pkl"

class PoseModel:
    def __init__(self):
        self.model = None
        if MODEL_PATH.exists():
            self.model = joblib.load(MODEL_PATH)
            print(f"✅ Loaded Random Forest model from {MODEL_PATH}")
        else:
            print(f"⚠️ Model not found at {MODEL_PATH}, using mock")

    def flatten_keypoints(self, keypoints):
        """
        Flatten all keypoints into a 1D array for model input.
        Each keypoint has x, y, z, visibility → 4 features per point.
        """
        flat = []
        for kp in keypoints:
            flat.extend([kp["x"], kp["y"], kp["z"], kp["visibility"]])
        return flat

    def predict(self, keypoints):
        if self.model is None:
            # Fallback mock
            return {
                "stroke": "freestyle",
                "feedback": "Good arm posture",
                "score": 0.85,
                "suggestions": ["Keep elbows higher", "Maintain steady kick"]
            }

        X = np.array(self.flatten_keypoints(keypoints)).reshape(1, -1)
        pred = self.model.predict(X)[0]  # returns stroke label
        return {
            "stroke": pred,
            "feedback": "Model predicted stroke",
            "score": 0.9,  # Optional: you can compute confidence
            "suggestions": []
        }

    def load_model(self, stroke=None):
        # RF model can handle all strokes; no need to select by stroke
        return self

# Singleton instance
pose_model = PoseModel()
