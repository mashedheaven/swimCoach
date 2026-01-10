import numpy as np
from pathlib import Path
import os
import time
import tensorflow as tf
import sys
import pickle
import joblib
from typing import Dict

# Point to the root folder where config.py lives
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # two levels up from services/
sys.path.insert(0, str(PROJECT_ROOT))

# ✅ Import paths from config.py
from config import (
    PROJECT_ROOT,
    STATIC_DIR,
    DATA_DIR,
    MODEL_DIR,
    PROCESSED_DIR,
    KEYPOINTS_DIR,
    DATASET_DIR,
    FEEDBACK_FRAMES_DIR
)

# Make project importable
sys.path.insert(0, str(PROJECT_ROOT))

# Import services
from services.video_processor import VideoProcessorService
from services.pose_processor import PoseProcessorService
from services.model_service import ModelInferenceService

# Legacy imports (if still required)
from preprocessing import extract_keypoints
from services.sensing.sensing_module import sensing

# -------------------------------
# ✅ Load models using config paths
# -------------------------------
GB_model = joblib.load(MODEL_DIR / "GB_model.pkl")        # Gradient Boosting model
SVM_model = pickle.load(open(MODEL_DIR / "SVM_model.pkl", 'rb'))  # Support Vector Machine model
CNN_model = tf.keras.models.load_model(str(MODEL_DIR / "CNN_model.h5"))  # Deep Learning model
scaler = pickle.load(open(MODEL_DIR / "scaler.pkl", 'rb'))
label_encoder = pickle.load(open(MODEL_DIR / "label_encoder.pkl", 'rb'))

# -------------------------------
# ✅ Ensemble Inference Function
# -------------------------------
def run_ensemble_inference(feature_vector):
    X_scaled = scaler.transform([feature_vector])

    # Individual predictions
    pred_gb_idx = GB_model.predict(X_scaled)[0]
    pred_gb_label = label_encoder.inverse_transform([pred_gb_idx])[0]

    pred_svm_idx = SVM_model.predict(X_scaled)[0]
    pred_svm_label = label_encoder.inverse_transform([pred_svm_idx])[0]

    cnn_input = np.expand_dims(np.expand_dims(feature_vector, axis=0), axis=-1)
    pred_cnn_idx = np.argmax(CNN_model.predict(cnn_input), axis=1)[0]
    pred_cnn_label = label_encoder.inverse_transform([pred_cnn_idx])[0]

    # Majority voting
    votes = [pred_gb_idx, pred_svm_idx, pred_cnn_idx]
    final_idx = max(set(votes), key=votes.count)
    final_label = label_encoder.inverse_transform([final_idx])[0]

    return {
        "GB_label": pred_gb_label,
        "SVM_label": pred_svm_label,
        "CNN_label": pred_cnn_label,
        "final_label": final_label
    }

# -------------------------------
# ✅ Main Integration Class
# -------------------------------
class SwimCoachIntegration:
    """Main service orchestrating the complete video analysis pipeline"""

    def __init__(self, default_stroke="freestyle"):
        self.sensing = sensing
        self.default_stroke = default_stroke

        self.video_processor = VideoProcessorService(data_dir=STATIC_DIR)
        self.pose_processor = PoseProcessorService(data_dir=STATIC_DIR)
        self.model_service = ModelInferenceService(data_dir=STATIC_DIR)

    def preprocess_video_only(self, video_path: str, frame_rate: int = 5) -> Dict:
        video_id = f"vid_{int(time.time() * 1000)}"
        result = self.video_processor.extract_frames(
            video_path=video_path,
            video_id=video_id,
            frame_rate=frame_rate
        )
        return {
            'status': result['status'],
            'video_id': video_id,
            'num_frames': result['num_frames'],
            'frame_info': result.get('frame_info', {}),
            'frames': result['frame_paths']
        }

    def extract_poses_only(self, video_path: str, frame_rate: int = 5) -> Dict:
        try:
            frame_result = self.video_processor.extract_frames(
                video_path=video_path,
                video_id=f"vid_{int(time.time() * 1000)}",
                frame_rate=frame_rate
            )
            if frame_result['status'] != 'success':
                raise Exception(frame_result.get('error', 'Frame extraction failed'))

            pose_result = self.pose_processor.extract_poses(
                frame_paths=frame_result['frame_paths'],
                video_id=frame_result['video_id']
            )
            if pose_result['status'] != 'success':
                raise Exception(pose_result.get('error', 'Pose extraction failed'))

            sample_keypoints = self.pose_processor.get_sample_keypoints(
                keypoints_list=pose_result['keypoints_list'],
                num_samples=3
            )

            return {
                'status': 'success',
                'video_id': frame_result['video_id'],
                'num_frames': pose_result['total_frames'],
                'poses_detected': pose_result['poses_detected'],
                'detection_rate': pose_result['detection_rate'],
                'keypoints_sample': sample_keypoints
            }
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {'status': 'error', 'error': str(e)}

    def process_video(self, video_path: str) -> Dict:
        video_id = f"vid_{int(time.time() * 1000)}"
        video_name = Path(video_path).stem
        print(f"\n🚀 [SwimCoach] Processing video: {video_name}")

        try:
            frame_result = self.video_processor.extract_frames(video_path, video_id, frame_rate=5)
            if frame_result['status'] != 'success':
                raise Exception(f"Frame extraction failed: {frame_result.get('error')}")

            pose_result = self.pose_processor.extract_poses(frame_result['frame_paths'], video_id)
            if pose_result['status'] != 'success':
                raise Exception(f"Pose extraction failed: {pose_result.get('error')}")

            feature_result = self.model_service.prepare_features(
                keypoints_list=pose_result['keypoints_list'],
                video_id=video_id,
                stroke_type="unknown"
            )

            feature_vector = np.array(feature_result['feature_vector']) if feature_result['status'] == 'success' else []
            inference_result = run_ensemble_inference(feature_vector)
            pred_label = inference_result.get("final_label", "unknown")

            detection_rate = pose_result.get('detection_rate', 0)
            poses_detected = pose_result.get('poses_detected', 0)
            num_windows = feature_result.get('num_windows', 1)
            score = round(min(1.0, detection_rate + poses_detected / (num_windows * 10)), 2)

            suggestions = []
            if score < 0.3:
                suggestions.extend([
                    "Focus on basic body alignment and balance in the water.",
                    "Work on maintaining consistent breathing and rhythm.",
                    "Try slowing down and emphasizing smooth, controlled movements."
                ])
            elif 0.3 <= score < 0.5:
                suggestions.extend([
                    "Try to keep your body more streamlined.",
                    "Ensure your kicks are steady and not too wide.",
                    "Focus on extending your arms fully during each stroke."
                ])
            elif 0.5 <= score < 0.7:
                suggestions.extend([
                    "Good effort! Work on smoother transitions between strokes.",
                    "Maintain a steady breathing pattern to improve endurance.",
                    "Focus on consistent stroke timing for better efficiency."
                ])
            else:
                suggestions.extend([
                    "Excellent form! Maintain your current rhythm and technique.",
                    "Focus on small refinements in stroke entry and exit.",
                    "Consider strength training to improve propulsion."
                ])

            frame_dir = Path(frame_result['output_dir'])
            visual_feedback = []
            if frame_dir.exists():
                frames = sorted(frame_dir.glob("*.jpg"))[:10]
                visual_feedback = [f"static/feedback_frames/{img.parent.name}/{img.name}" for img in frames]
            else:
                print(f"⚠️ No feedback frames found in {frame_dir}")

            return {
                "stroke": pred_label,
                "feedback": {"message": f"Detected stroke: {pred_label}", "score": score, "suggestions": suggestions},
                "metrics": {
                    "strokeEfficiency": round(min(100, 75 + score * 10), 2),
                    "consistency": round(min(100, 80 + detection_rate * 20), 2),
                    "speed": 1.2
                },
                "skillLevel": "Advanced" if score >= 0.8 else "Intermediate" if score >= 0.5 else "Beginner",
                "visualFeedback": visual_feedback,
            }

        except Exception as e:
            print(f"❌ [SwimCoach] Pipeline failed: {e}")
            return {
                "stroke": "unknown",
                "feedback": {"message": "Analysis failed. Please try again.", "score": 0, "suggestions": []},
                "metrics": {},
                "skillLevel": "Beginner",
                "visualFeedback": []
            }

# -------------------------------
# Singleton instance
# -------------------------------
coach = SwimCoachIntegration()
