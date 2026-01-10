"""
SwimSensei - Automated Dataset Builder
Processes all raw videos through the complete pipeline to create training dataset
"""

import os
import sys
from pathlib import Path
import pandas as pd
from tqdm import tqdm

# Adjust these imports based on your project structure
PROJECT_ROOT = Path(__file__).resolve().parent.parent  # Change as needed
sys.path.insert(0, str(PROJECT_ROOT / "preprocessing"))
sys.path.insert(0, str(PROJECT_ROOT / "sensing"))
sys.path.insert(0, str(PROJECT_ROOT / "models"))

from frame_extractor import FrameExtractor
from pose_extractor import PoseExtractor
from temporal_aggregator import TemporalAggregator


def build_complete_dataset(
    raw_videos_dir: str = None,
    output_dir: str = None
):
    raw_videos_dir = raw_videos_dir or str(PROJECT_ROOT / "data" / "raw" / "videos")
    output_dir = output_dir or str(PROJECT_ROOT / "data" / "processed" / "dataset")

    print("=" * 70)
    print("🏊 SwimSensei - Automated Dataset Builder")
    print("=" * 70)

    raw_dir = Path(raw_videos_dir)
    frames_base = PROJECT_ROOT / "data" / "processed" / "frames"
    keypoints_base = PROJECT_ROOT / "data" / "processed" / "keypoints"
    dataset_dir = Path(output_dir)

    frames_base.mkdir(parents=True, exist_ok=True)
    keypoints_base.mkdir(parents=True, exist_ok=True)
    dataset_dir.mkdir(parents=True, exist_ok=True)

    # Find all video files (support mp4 and avi)
    video_files = list(raw_dir.glob("*.mp4")) + list(raw_dir.glob("*.avi"))

    if not video_files:
        print(f"❌ No video files found in {raw_dir}")
        return

    print(f"\n📹 Found {len(video_files)} videos to process")

    # Initialize modules
    frame_extractor = FrameExtractor()
    pose_extractor = PoseExtractor()
    temporal_aggregator = TemporalAggregator(fps=5, window_sec=1.5, overlap=0.67)

    all_keypoints = []

    for video_path in tqdm(video_files, desc="Processing videos"):
        video_name = video_path.stem
        print(f"\n📹 Processing: {video_name}")

        try:
            # Step 1: Extract Video Frames
            print(f"  1️⃣ Extracting frames...")
            frame_output_dir = frames_base / video_name
            frame_output_dir.mkdir(parents=True, exist_ok=True)

            frame_paths = frame_extractor.extract_frames(
                video_path=str(video_path),
                output_dir=str(frame_output_dir),
                frame_rate=5,
                show_progress=False
            )
            print(f"     ✅ Extracted {len(frame_paths)} frames")

            # Step 2: Extract Pose Keypoints
            print(f"  2️⃣ Extracting poses...")
            keypoints_list = pose_extractor.extract_from_frames(
                frame_paths=frame_paths,
                show_progress=False
            )
            frame_names = [Path(fp).name for fp in frame_paths]
            csv_path = keypoints_base / f"{video_name}_poses.csv"
            pose_extractor.save_to_csv(
                keypoints_list=keypoints_list,
                frame_names=frame_names,
                output_path=str(csv_path)
            )
            detected = sum(1 for kp in keypoints_list if kp is not None)
            print(f"     ✅ Detected poses in {detected}/{len(keypoints_list)} frames")

            # Step 3: Aggregate Temporal Features
            print(f"  3️⃣ Aggregating temporal features...")
            stroke_type = "freestyle"  # You can change this or derive it from video_name

            result = temporal_aggregator.aggregate_keypoints(
                keypoints_list=keypoints_list,
                return_windows=True
            )

            if result['status'] == 'success':
                windows_df = pd.DataFrame(result['windows'])
                windows_df.insert(0, 'stroke_type', stroke_type)
                windows_df.insert(1, 'video_id', video_name)
                windows_df.insert(2, 'window_index', range(len(windows_df)))

                all_keypoints.append(windows_df)
                print(f"     ✅ Created {len(windows_df)} temporal windows")
            else:
                print(f"     ⚠️ Failed: {result.get('error')}")

        except Exception as e:
            print(f"     ❌ Error processing {video_name}: {e}")
            continue

    # Combine windows into final dataset CSV
    if not all_keypoints:
        print("\n❌ No temporal features created. Check your videos!")
        return

    print(f"\n📊 Combining data from {len(all_keypoints)} videos...")
    final_dataset = pd.concat(all_keypoints, ignore_index=True)
    output_csv = dataset_dir / "pose_temporal_features.csv"

    final_dataset.to_csv(output_csv, index=False)

    print("\n" + "=" * 70)
    print("✅ Dataset Building Complete!")
    print("=" * 70)
    print(f"💾 Dataset saved to: {output_csv}")
    print(f"📊 Total windows: {len(final_dataset)}")
    print(f"📊 Features per window: {len(final_dataset.columns)}")
    print("=" * 70)

    return output_csv


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build SwimSensei training dataset")
    parser.add_argument(
        "--videos",
        type=str,
        default=None,
        help="Directory containing raw video files"
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Directory to save final dataset"
    )

    args = parser.parse_args()

    dataset_path = build_complete_dataset(
        raw_videos_dir=args.videos,
        output_dir=args.output
    )

    if dataset_path:
        print(f"\n🚀 Now you can train models using:")
        print(f"   python models/train_models.py --dataset {dataset_path}")
 