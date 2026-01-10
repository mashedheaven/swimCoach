"""
ML Model Inference Service
Handles model predictions and feature aggregation
"""

import sys
from pathlib import Path
from typing import Dict, List
import numpy as np

# ✅ Import directory paths from config.py
from config import (
    PROJECT_ROOT,
    DATA_DIR,
    PROCESSED_DIR,
    DATASET_DIR,     # This is data/processed/dataset
)

# Add root to system path for model imports
sys.path.insert(0, str(PROJECT_ROOT))

from models.temporal_aggregator import TemporalAggregator


class ModelInferenceService:
    """Service for ML model inference"""
    
    def __init__(self, data_dir: Path = DATA_DIR):
        """
        Args:
            data_dir: Base data directory from config, defaults to DATA_DIR ('project_root/data')
        """
        self.data_dir = Path(data_dir)

        # ✅ Standardized path using config.py
        self.dataset_dir = DATASET_DIR
        self.dataset_dir.mkdir(parents=True, exist_ok=True)

        # Initialize Temporal Aggregator
        self.temporal_aggregator = TemporalAggregator(
            fps=5,          # Match with video_processor frame rate
            window_sec=1.5, # Time window for one feature vector
            overlap=0.67    # 67% overlap
        )

    def prepare_features(
        self,
        keypoints_list: List[np.ndarray],
        video_id: str,
        stroke_type: str = "unknown"
    ) -> Dict:
        """
        Prepare temporal features from keypoints extracted across video frames.
        
        Args:
            keypoints_list: List of pose keypoints per frame
            video_id: Unique identifier of video
            stroke_type: Swimming stroke (optional meta)
        
        Returns:
            Dict containing feature generation results + path to CSV file
        """
        try:
            print(f"🔧 Preparing temporal features for {video_id}...")

            # ✅ Extract feature vector using TemporalAggregator
            result = self.temporal_aggregator.aggregate_keypoints(
                keypoints_list=keypoints_list,
                return_windows=False
            )

            if result["status"] != "success":
                return result

            # ✅ Save for future ML training or debugging
            csv_path = self.dataset_dir / f"{video_id}_windows.csv"
            self.temporal_aggregator.save_windows_to_csv(
                keypoints_list=keypoints_list,
                output_path=str(csv_path),
                stroke_type=stroke_type,
                video_id=video_id
            )

            return {
                "status": "success",
                "num_windows": result["num_windows"],
                "feature_vector": result["feature_vector"],
                "feature_dim": len(result["feature_vector"]),
                "csv_path": str(csv_path)
            }

        except Exception as e:
            import traceback
            traceback.print_exc()
            return {"status": "error", "error": str(e)}
