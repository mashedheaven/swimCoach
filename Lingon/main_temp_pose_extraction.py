"""
SwimSensei - main_temp_pose_extraction (Updated for final_frames structure)
---------------------------------------------------------------------------
Scans all subfolders under final_frames/{freestyle,butterfly,breaststroke}/
runs 1.6_pose_extractor.py for each subfolder containing images,
and merges all resulting pose CSVs into a single all_pose_keypoints.csv file.
"""

import os
import pandas as pd
from pathlib import Path
from subprocess import run, CalledProcessError

# ---------- Base Paths ----------
BASE_FRAMES = Path(r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames\final_frames")
RESULTS_DIR = Path(r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\results\pose_keypoints")
SCRIPT_PATH = Path(__file__).parent / "1.6_pose_extractor.py"

# Supported stroke types
STROKE_TYPES = ["freestyle", "butterfly", "breaststroke"]

# Supported image extensions
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


# ---------- Helper: Find Valid Subfolders ----------
def find_frame_folders():
    """
    Scan final_frames structure and find all subfolders containing images.
    Returns list of tuples: (folder_path, stroke_type)
    """
    valid_folders = []

    for stroke in STROKE_TYPES:
        stroke_path = BASE_FRAMES / stroke
        if not stroke_path.exists():
            print(f"[⚠️] Warning: {stroke} folder not found, skipping...")
            continue

        # Find all subdirectories under this stroke type
        for subfolder in stroke_path.iterdir():
            if subfolder.is_dir():
                # Check if subfolder contains images
                has_images = any(
                    f.suffix.lower() in IMAGE_EXTENSIONS
                    for f in subfolder.iterdir()
                    if f.is_file()
                )

                if has_images:
                    valid_folders.append((subfolder, stroke))
                    print(f"[✓] Found: {stroke}/{subfolder.name}")

    return valid_folders


# ---------- Step 1: Run Pose Extraction ----------
def run_pose_extraction(folder_path: Path, stroke_type: str):
    """Run MediaPipe Pose extraction for a single frame folder."""
    # Create unique identifier: stroke_subfoldername
    subfolder_name = folder_path.name
    output_identifier = f"{stroke_type}_{subfolder_name}"
    output_csv = RESULTS_DIR / f"pose_{output_identifier}.csv"

    print(f"\n🏊 Extracting pose for: {stroke_type}/{subfolder_name}")

    try:
        cmd = [
            "python", str(SCRIPT_PATH),
            "--input_root", str(folder_path),
            "--output_root", str(RESULTS_DIR)
        ]
        run(cmd, check=True)

        # The script creates a CSV with a different naming pattern, find and rename it
        expected_output = RESULTS_DIR / f"pose_{subfolder_name}.csv"
        if expected_output.exists() and expected_output != output_csv:
            expected_output.rename(output_csv)

        if output_csv.exists():
            print(f"[✓] Pose CSV created → {output_csv}")
        else:
            print(f"[⚠️] Pose extraction did not produce CSV for {folder_path}")

    except CalledProcessError as e:
        print(f"[❌] Pose extraction failed for {folder_path}: {e}")
    except Exception as ex:
        print(f"[❌] Unexpected error in {folder_path}: {ex}")


# ---------- Step 2: Merge All Pose CSVs ----------
def merge_pose_csvs():
    """Combine all pose_xxx.csv files into all_pose_keypoints.csv"""
    print("\n📦 Merging all pose CSVs into a single dataset...")
    pose_files = sorted(RESULTS_DIR.glob("pose_*.csv"))

    # Exclude the merged file if it already exists
    pose_files = [f for f in pose_files if f.name != "all_pose_keypoints.csv"]

    if not pose_files:
        print("❌ No pose CSVs found to merge.")
        return

    all_dfs = []
    for csv_file in pose_files:
        try:
            df = pd.read_csv(csv_file)

            # Extract stroke type from filename: pose_stroketype_subfolder.csv
            filename_parts = csv_file.stem.replace("pose_", "").split("_", 1)
            if len(filename_parts) >= 1:
                stroke_type = filename_parts[0]  # Extract stroke type
                subfolder = filename_parts[1] if len(filename_parts) > 1 else "unknown"
            else:
                stroke_type = "unknown"
                subfolder = csv_file.stem

            # Add metadata columns
            df.insert(0, "stroke_type", stroke_type)
            df.insert(1, "subfolder", subfolder)

            all_dfs.append(df)
            print(f"[✓] Added {len(df)} frames from {stroke_type}/{subfolder}")

        except Exception as e:
            print(f"[⚠️] Skipped {csv_file.name}: {e}")

    if not all_dfs:
        print("❌ No valid data to merge.")
        return

    merged_df = pd.concat(all_dfs, ignore_index=True)
    output_csv = RESULTS_DIR / "all_pose_keypoints.csv"
    merged_df.to_csv(output_csv, index=False)

    print(f"\n[✓] All pose CSVs merged → {output_csv}")
    print(f"[ℹ️] Total samples: {len(merged_df)} | Columns: {len(merged_df.columns)}")

    # Print summary by stroke type
    print("\n📊 Summary by stroke type:")
    print(merged_df.groupby('stroke_type').size())


# ---------- Main Driver ----------
def main():
    print("🚀 Starting Pose Extraction for all frame folders...")
    print(f"📂 Base directory: {BASE_FRAMES}\n")

    # Verify base directory exists
    if not BASE_FRAMES.exists():
        print(f"❌ Error: Base directory not found: {BASE_FRAMES}")
        return

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Find all valid frame folders
    frame_folders = find_frame_folders()

    if not frame_folders:
        print("\n❌ No frame folders found. Please check your directory structure.")
        print(f"Expected structure: {BASE_FRAMES}/{{freestyle,butterfly,breaststroke}}/subfolder/")
        return

    print(f"\n📋 Found {len(frame_folders)} folders to process\n")
    print("=" * 60)

    # Process each folder
    for folder_path, stroke_type in frame_folders:
        run_pose_extraction(folder_path, stroke_type)

    print("\n" + "=" * 60)

    # Merge all results
    merge_pose_csvs()

    print("\n✅ Pose extraction and merging completed successfully!")


if __name__ == "__main__":
    main()