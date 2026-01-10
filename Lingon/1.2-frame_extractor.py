"""
SwimSensei - 1.2 Frame Extractor (Parameterized)
------------------------------------------------
Purpose  : Convert a single video file into sampled image frames.
Tech Used: OpenCV (cv2)
Academic : PRMLS Day2b (Signal → Feature Transformation)
           ISSM Module 2 (Signal Sampling & Pre-processing)
"""

import os
import cv2
import argparse


def extract_frames(video_path: str, output_dir: str, frame_rate: int = 5, show_progress: bool = True) -> int:
    """
    Extract frames from a video at a specified sampling rate.

    Args:
        video_path (str): Full path to the video file (.mp4, .mkv, etc.)
        output_dir (str): Directory to save extracted frames.
        frame_rate (int): Number of frames to extract per second of video.
        show_progress (bool): Whether to print progress logs.

    Returns:
        int: Number of frames successfully extracted.
    """
    # ---- 1️⃣ Ensure output directory exists --------------------------------
    os.makedirs(output_dir, exist_ok=True)

    # ---- 2️⃣ Open video ----------------------------------------------------
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise FileNotFoundError(f"❌ Cannot open video file: {video_path}")

    fps = int(cap.get(cv2.CAP_PROP_FPS)) or 30
    interval = max(int(fps / frame_rate), 1)

    count, saved = 0, 0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # ---- 3️⃣ Frame sampling loop ------------------------------------------
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        if count % interval == 0:
            filename = os.path.join(output_dir, f"frame_{saved:05d}.jpg")
            cv2.imwrite(filename, frame)
            saved += 1

            if show_progress:
                print(f"\r[Frame {count}/{total_frames}] Saved: {filename}", end="")

        count += 1

    cap.release()
    print(f"\n[✓] {saved} frames extracted from '{os.path.basename(video_path)}' → {output_dir}")
    return saved


# ---------- Command-line Entry Point (no hardcoding!) -----------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract frames from a given video file.")
    parser.add_argument("--video_path", required=True, help="Full path to the input video file (.mp4, .mkv, etc.)")
    parser.add_argument("--output_dir", required=True, help="Folder where extracted frames will be saved.")
    parser.add_argument("--frame_rate", type=int, default=5, help="Frames per second to extract (default: 5)")
    parser.add_argument("--no_progress", action="store_true", help="Suppress progress output")

    args = parser.parse_args()

    try:
        frame_count = extract_frames(
            video_path=args.video_path,
            output_dir=args.output_dir,
            frame_rate=args.frame_rate,
            show_progress=not args.no_progress,
        )
        print(f"[INFO] Extraction completed. {frame_count} frames saved.")
    except Exception as e:
        print(f"[ERROR] {e}")
