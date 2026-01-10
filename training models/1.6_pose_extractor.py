"""
SwimSensei - 1.6 Pose Extraction (Feature Extraction / ISSM Module 3)
----------------------------------------------------------------------
Extracts 33 body keypoints (x, y, z, visibility) from all images
in the specified folder (Updated with verbose debugging).

Usage:
  python 1.6_pose_extractor.py ^
      --input_root "G:\\My Drive\\MTech\\Course material\\Semester 2\\SemProject\\SwimIQ\\frames\\final_frames\\freestyle\\f1" ^
      --output_root "G:\\My Drive\\MTech\\Course material\\Semester 2\\SemProject\\SwimIQ\\results\\pose_keypoints"

Dependencies:
  pip install mediapipe opencv-python pandas tqdm
"""

import os
import cv2
import pandas as pd
from tqdm import tqdm
from pathlib import Path
import mediapipe as mp

# ---------- Configurable Paths ----------
mp_pose = mp.solutions.pose


def extract_pose_from_folder(input_folder: Path, output_csv: Path):
    """Extract 33 keypoints for all frames in given folder."""
    print(f"[DEBUG] Starting pose extraction for: {input_folder}")

    try:
        pose = mp_pose.Pose(
            static_image_mode=True,
            model_complexity=2,  # Use heavier model (more accurate)
            enable_segmentation=False,  # Disable segmentation (faster)
            min_detection_confidence=0.3,  # LOWER threshold (was 0.5 default)
            min_tracking_confidence=0.3  # LOWER threshold (was 0.5 default)
        )
        print(f"[DEBUG] MediaPipe Pose initialized successfully")
    except Exception as e:
        print(f"[❌] Failed to initialize MediaPipe Pose: {e}")
        return None

    rows = []

    # Find image files
    frames = sorted([f for f in input_folder.iterdir() if f.suffix.lower() in [".jpg", ".png", ".jpeg", ".bmp"]])
    print(f"[DEBUG] Found {len(frames)} image files")

    if not frames:
        print(f"[⚠️] No image files found in {input_folder}")
        return None

    print(f"[DEBUG] Starting to process frames...")
    processed_count = 0
    error_count = 0

    for idx, img_path in enumerate(frames):
        try:
            if idx % 10 == 0:  # Progress update every 10 frames
                print(f"[DEBUG] Processing frame {idx + 1}/{len(frames)}: {img_path.name}")

            image = cv2.imread(str(img_path))
            if image is None:
                print(f"[⚠️] Could not read: {img_path.name}")
                error_count += 1
                continue

            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            results = pose.process(image_rgb)

            if results.pose_landmarks:
                flat = [coord for lm in results.pose_landmarks.landmark
                        for coord in (lm.x, lm.y, lm.z, lm.visibility)]
                rows.append([img_path.name] + flat)
                processed_count += 1
            else:
                if idx < 5:  # Only print for first few frames to avoid spam
                    print(f"[⚠️] No pose detected in: {img_path.name}")

        except Exception as e:
            print(f"[❌] Error processing {img_path.name}: {e}")
            error_count += 1
            continue

    print(f"[DEBUG] Frame processing loop completed")
    print(f"[DEBUG] Processed: {processed_count}, Errors: {error_count}")

    try:
        pose.close()
        print(f"[DEBUG] MediaPipe Pose closed")
    except Exception as e:
        print(f"[⚠️] Error closing pose: {e}")

    if not rows:
        print(f"[⚠️] No poses detected in {input_folder}")
        return None

    print(f"[DEBUG] Successfully extracted {len(rows)} poses")

    try:
        cols = ['frame'] + [f"{j}_{a}" for j in range(33) for a in ['x', 'y', 'z', 'v']]
        df = pd.DataFrame(rows, columns=cols)
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_csv, index=False)
        print(f"[✓] Pose keypoints saved → {output_csv}")
        return output_csv
    except Exception as e:
        print(f"[❌] Error saving CSV: {e}")
        return None


def main():
    import argparse
    p = argparse.ArgumentParser(description="Pose Extraction for frame folders.")
    p.add_argument("--input_root", required=True, help="Directory containing frames to process.")
    p.add_argument("--output_root", required=True, help="Folder to save pose_keypoints CSVs.")
    args = p.parse_args()

    print(f"[DEBUG] Script started")
    print(f"[DEBUG] Input root: {args.input_root}")
    print(f"[DEBUG] Output root: {args.output_root}")

    input_root = Path(args.input_root)
    output_root = Path(args.output_root)
    output_root.mkdir(parents=True, exist_ok=True)

    print(f"[DEBUG] Checking if input_root is a directory: {input_root.is_dir()}")

    # Check if input_root itself is a folder with images
    if not input_root.is_dir():
        print(f"[❌] Error: {input_root} is not a valid directory.")
        return

    # Check if this folder contains images directly
    print(f"[DEBUG] Scanning for image files in: {input_root}")
    image_files = [f for f in input_root.iterdir()
                   if f.is_file() and f.suffix.lower() in [".jpg", ".png", ".jpeg", ".bmp"]]

    print(f"[DEBUG] Found {len(image_files)} image files in root directory")

    if image_files:
        # Process this folder directly
        print(f"[DEBUG] Processing folder directly: {input_root.name}")
        folder_name = input_root.name
        output_csv = output_root / f"pose_{folder_name}.csv"
        result = extract_pose_from_folder(input_root, output_csv)

        if result:
            print(f"\n✅ Pose extraction completed for {folder_name}.")
        else:
            print(f"\n⚠️ Pose extraction completed but no poses detected in {folder_name}.")
    else:
        # No images in root, scan subdirectories
        print(f"[DEBUG] No images in root, scanning subdirectories...")
        subfolders_processed = 0
        subfolders_with_images = []

        for folder in input_root.iterdir():
            if folder.is_dir():
                # Check if subfolder contains images
                sub_images = [f for f in folder.iterdir()
                              if f.is_file() and f.suffix.lower() in [".jpg", ".png", ".jpeg", ".bmp"]]
                if sub_images:
                    subfolders_with_images.append((folder, len(sub_images)))

        print(f"[DEBUG] Found {len(subfolders_with_images)} subdirectories with images")

        if subfolders_with_images:
            for folder, img_count in subfolders_with_images:
                print(f"[DEBUG] Processing subfolder: {folder.name} ({img_count} images)")
                rel_name = folder.relative_to(input_root).as_posix().replace("/", "_")
                output_csv = output_root / f"pose_{rel_name}.csv"
                result = extract_pose_from_folder(folder, output_csv)
                if result:
                    subfolders_processed += 1

            print(f"\n✅ Pose extraction completed for {subfolders_processed} folders.")
        else:
            print(f"\n⚠️ No image files found in {input_root} or its subdirectories.")

    print(f"[DEBUG] Script completed")


if __name__ == "__main__":
    main()