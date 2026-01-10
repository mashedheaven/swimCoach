"""
SwimSensei - 1.7a Temporal Aggregation (Feature Consolidation)
--------------------------------------------------------------
Aggregates per-frame pose keypoints into temporal windows
with 50% overlap. Computes mean, std, min, max, and IQR features.
UPDATED: Processes each video (subfolder) separately.

Input : all_pose_keypoints.csv  (from 1.6)
Output: pose_temporal_features.csv (window-level dataset)
"""

import pandas as pd
import numpy as np
from pathlib import Path

# Adjustable parameters
FPS = 10  # approximate frame rate after extraction
WINDOW_SEC = 1.5  # 1.5-second windows (was 2.0 - smaller = more windows)
OVERLAP = 0.67  # 67% overlap (was 0.5 - higher = more windows)
STATS = ["mean", "std", "min", "max", "iqr"]


def compute_iqr(x):
    """Compute Interquartile Range (Q3 - Q1)"""
    return np.subtract(*np.percentile(x, [75, 25]))


def aggregate_temporal_features(df, stroke_type, subfolder, fps=FPS):
    """
    Aggregate frames into temporal windows for a single video.

    Args:
        df: DataFrame with frames from one video
        stroke_type: Stroke label for this video
        subfolder: Subfolder name
        fps: Frames per second

    Returns:
        DataFrame with aggregated temporal features
    """
    frames_per_window = int(WINDOW_SEC * fps)
    hop = int(frames_per_window * (1 - OVERLAP))

    # Get only the keypoint columns (exclude metadata)
    feature_cols = [c for c in df.columns
                    if c not in ["stroke_type", "subfolder", "frame"]]

    agg_rows = []

    # Slide window across frames
    for start in range(0, len(df) - frames_per_window + 1, hop):
        segment = df.iloc[start:start + frames_per_window]

        # Initialize window features with metadata
        window_features = {
            "stroke_type": stroke_type,
            "subfolder": subfolder,
            "window_start": start,
            "window_end": start + frames_per_window,
            "window_size": len(segment)
        }

        # Compute statistics for each keypoint feature
        for col in feature_cols:
            data = segment[col].astype(float)
            window_features[f"{col}_mean"] = data.mean()
            window_features[f"{col}_std"] = data.std()
            window_features[f"{col}_min"] = data.min()
            window_features[f"{col}_max"] = data.max()
            window_features[f"{col}_iqr"] = compute_iqr(data)

        agg_rows.append(window_features)

    return pd.DataFrame(agg_rows)


def main():
    # Paths
    input_csv = Path(
        r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\results\pose_keypoints\all_pose_keypoints.csv")
    output_csv = input_csv.parent / "pose_temporal_features.csv"

    print("=" * 70)
    print("🏊 SwimSensei - Temporal Feature Aggregation")
    print("=" * 70)
    print(f"📂 Input: {input_csv.name}")
    print(f"📂 Output: {output_csv.name}")
    print(f"⏱️  Window size: {WINDOW_SEC}s")
    print(f"📊 Overlap: {int(OVERLAP * 100)}%")
    print(f"🎬 FPS: {FPS}")
    print("=" * 70)

    # Load data
    print(f"\n📦 Loading pose keypoints...")
    df = pd.read_csv(input_csv)
    print(f"[✓] Loaded {len(df)} frames")
    print(f"[ℹ️] Columns: {len(df.columns)}")
    print(f"[ℹ️] Unique videos: {df['subfolder'].nunique()}")

    # Show distribution
    print("\n📊 Frame distribution:")
    print(df.groupby('stroke_type')['subfolder'].value_counts().sort_index())

    # Process each video separately
    print(f"\n🔧 Aggregating temporal windows per video...")
    all_windows = []

    # Group by stroke_type and subfolder
    for (stroke_type, subfolder), group_df in df.groupby(['stroke_type', 'subfolder']):
        print(f"\n  Processing: {stroke_type}/{subfolder}")
        print(f"    Frames: {len(group_df)}")

        if len(group_df) < int(WINDOW_SEC * FPS):
            print(f"    [⚠️] Skipping - insufficient frames for window size")
            continue

        # Aggregate this video's frames into windows
        video_windows = aggregate_temporal_features(
            group_df,
            stroke_type,
            subfolder,
            fps=FPS
        )

        print(f"    Windows created: {len(video_windows)}")
        all_windows.append(video_windows)

    # Combine all windows
    if not all_windows:
        print("\n❌ No windows created. Check your data!")
        return

    df_agg = pd.concat(all_windows, ignore_index=True)

    # Save results
    df_agg.to_csv(output_csv, index=False)

    print("\n" + "=" * 70)
    print("[✓] Temporal aggregation completed!")
    print(f"[✓] Saved → {output_csv}")
    print(f"[ℹ️] Total windows: {len(df_agg)}")
    print(f"[ℹ️] Features per window: {len(df_agg.columns)}")

    # Summary by stroke type
    print("\n📊 Windows by stroke type:")
    summary = df_agg.groupby('stroke_type').size()
    for stroke, count in summary.items():
        print(f"  • {stroke}: {count} windows")

    print("=" * 70)


if __name__ == "__main__":
    main()