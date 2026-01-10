import sys
from pathlib import Path
import numpy as np
import pandas as pd

# Adjust paths according to your project
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "preprocessing"))
sys.path.insert(0, str(PROJECT_ROOT / "sensing"))
sys.path.insert(0, str(PROJECT_ROOT / "models"))

from frame_extractor import FrameExtractor
from pose_extractor import PoseExtractor
from temporal_aggregator import TemporalAggregator


def extract_feature_vector(video_path):
    print(f"Processing video: {video_path}")

    frame_extractor = FrameExtractor()
    pose_extractor = PoseExtractor()
    temporal_aggregator = TemporalAggregator(fps=5, window_sec=1.5, overlap=0.67)

    # Extract frames
    output_dir = PROJECT_ROOT / "data" / "processed" / "frames" / "test_video"
    output_dir.mkdir(parents=True, exist_ok=True)

    frame_paths = frame_extractor.extract_frames(
        video_path=str(video_path),
        output_dir=str(output_dir),
        frame_rate=5,
        show_progress=True
    )
    print(f"Extracted {len(frame_paths)} frames")

    # Extract poses
    keypoints_list = pose_extractor.extract_from_frames(
        frame_paths=frame_paths,
        show_progress=True
    )
    print(f"Extracted poses for {len(keypoints_list)} frames")

    # Aggregate temporal features
    aggregate_res = temporal_aggregator.aggregate_keypoints(
        keypoints_list=keypoints_list,
        return_windows=True
    )
    
    if aggregate_res['status'] != 'success':
        print(f"Temporal aggregation failed: {aggregate_res.get('error')}")
        return None
    
    windows_df = pd.DataFrame(aggregate_res['windows'])
    print(f"Created {len(windows_df)} temporal windows")

    # Save first window feature vector to CSV
    feature_vector = windows_df.iloc[0].values
    csv_path = PROJECT_ROOT / "data" / "processed" / "dataset" / "test_feature_vector.csv"
    feature_vector_df = pd.DataFrame([feature_vector], columns=windows_df.columns)
    feature_vector_df.to_csv(csv_path, index=False)

    print(f"Saved feature vector to {csv_path}")
    print(f"Feature vector (first window):")
    print(feature_vector)

    return feature_vector


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Extract feature vector from a video")
    parser.add_argument(
        "--video_path",
        type=str,
        required=True,
        help="Path to input video file"
    )

    args = parser.parse_args()

    extract_feature_vector(args.video_path)
