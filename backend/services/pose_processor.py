"""
Pose Processing Service
Handles pose extraction using MediaPipe
"""

import sys
from pathlib import Path
from typing import Dict, List
import numpy as np

# ✅ Use config for all paths
from config import (
    PROJECT_ROOT,
    PROCESSED_DIR,
    KEYPOINTS_DIR
)

# Add sensing modules to path
sys.path.insert(0, str(PROJECT_ROOT))

from sensing.pose_extractor import PoseExtractor


class PoseProcessorService:
    """Service to handle pose extraction and processing"""
    
    def __init__(self, data_dir: Path = PROCESSED_DIR):
        """
        Args:
            data_dir: Base directory for processed data from config
        """
        self.data_dir = Path(data_dir)

        # ✅ Save keypoints to the correct path from config: data/processed/keypoints
        self.keypoints_dir = KEYPOINTS_DIR
        self.keypoints_dir.mkdir(parents=True, exist_ok=True)

        # Initialize pose extractor
        self.pose_extractor = PoseExtractor(
            model_complexity=2,
            min_detection_confidence=0.3,
            min_tracking_confidence=0.3
        )

    def extract_poses(self, frame_paths: List[str], video_id: str) -> Dict:
        """
        Extract pose keypoints from frames and save to CSV + NPY
        """
        try:
            print(f"🔄 Extracting poses for video {video_id}...")

            # Extract pose keypoints
            keypoints_list = self.pose_extractor.extract_from_frames(
                frame_paths=frame_paths,
                show_progress=True
            )

            # Save frame names
            frame_names = [Path(fp).name for fp in frame_paths]

            # ✅ Save as CSV in correct directory
            csv_path = self.keypoints_dir / f"{video_id}_poses.csv"
            self.pose_extractor.save_to_csv(
                keypoints_list=keypoints_list,
                frame_names=frame_names,
                output_path=str(csv_path)
            )

            # ✅ Save NPY for faster access
            valid_keypoints = [kp for kp in keypoints_list if kp is not None]
            npy_path = None
            if valid_keypoints:
                npy_path = self.keypoints_dir / f"{video_id}_poses.npy"
                np.save(str(npy_path), np.array(valid_keypoints))

            # Detection statistics
            detected_count = sum(1 for kp in keypoints_list if kp is not None)
            detection_rate = detected_count / len(keypoints_list) if keypoints_list else 0

            return {
                'status': 'success',
                'video_id': video_id,
                'total_frames': len(frame_paths),
                'poses_detected': detected_count,
                'detection_rate': round(detection_rate, 2),
                'keypoints_list': keypoints_list,
                'csv_path': str(csv_path),
                'npy_path': str(npy_path) if npy_path else None
            }

        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                'status': 'error',
                'error': str(e),
                'video_id': video_id
            }

    def get_sample_keypoints(self, keypoints_list: List, num_samples: int = 3) -> List:
        """
        Return simplified keypoints for preview (first 5 joints, only X-Y coords)
        """
        samples = []
        valid_keypoints = [kp for kp in keypoints_list if kp is not None]

        if not valid_keypoints:
            return []

        # Select evenly spaced samples
        step = max(1, len(valid_keypoints) // num_samples)
        for kp in valid_keypoints[::step][:num_samples]:
            sample = kp[:5, :2].tolist()
            samples.append(sample)

        return samples
