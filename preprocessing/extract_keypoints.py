import os
import json
import cv2
import mediapipe as mp
from pathlib import Path
from tqdm import tqdm
import time

# -----------------------------------------------------
# CONFIGURATION (edit as needed)
# -----------------------------------------------------
# VIDEO_DIR = Path("../data/raw/videos")                 # input videos
VIDEO_DIR = Path("../data/raw/videos/test_videos")                 # input videos
OUT_FRAMES_BASE = Path("../data/raw/videos/test_frames")     # where to save extracted frames
OUT_KEYPOINTS_BASE = Path("../data/raw/videos/test_keypoints")  # where to save JSONs
FPS_SAMPLE = 5                                      # frames per second to sample
# -----------------------------------------------------

mp_pose = mp.solutions.pose

def mkdirp(p):
    Path(p).mkdir(parents=True, exist_ok=True)

def extract_frames_and_keypoints(video_path, out_frames_dir, out_keypoint_json, fps=FPS_SAMPLE):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    vid_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frame_interval = max(1, int(round(vid_fps / fps)))

    mkdirp(out_frames_dir)

    keypoints_list = []
    saved_frames = []
    frame_idx = 0
    saved_idx = 0

    pose = mp_pose.Pose(
        static_image_mode=False,
        model_complexity=1,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5
    )

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    pbar = tqdm(total=total_frames, desc=f"Processing {Path(video_path).name}")

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        pbar.update(1)

        if frame_idx % frame_interval == 0:
            ts = int(time.time() * 1000)
            filename = f"frame_{ts}_{saved_idx}.jpg"
            out_path = out_frames_dir / filename

            cv2.imwrite(str(out_path), frame)
            saved_frames.append(str(out_path).replace("\\", "/"))

            # Pose estimation
            image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = pose.process(image_rgb)

            if results.pose_landmarks:
                pts = []
                for lm in results.pose_landmarks.landmark:
                    x_px = int(lm.x * width)
                    y_px = int(lm.y * height)
                    pts.append([x_px, y_px])
            else:
                pts = [[0, 0] for _ in range(33)]

            keypoints_list.append(pts)
            saved_idx += 1

        frame_idx += 1

    pbar.close()
    cap.release()
    pose.close()

    json_out = {
        "filename": Path(video_path).name,
        "frame_info": {"height": height, "width": width},
        "num_frames": len(keypoints_list),
        "keypoints_sample": keypoints_list,
        "frames": saved_frames
    }

    with open(out_keypoint_json, "w") as f:
        json.dump(json_out, f, indent=2)

    print(f"\n✅ Saved: {out_keypoint_json}")
    print(f"🖼️  Frames saved to: {out_frames_dir}")
    print(f"📊 Total frames extracted: {len(saved_frames)}")

def main():
    mkdirp(OUT_FRAMES_BASE)
    mkdirp(OUT_KEYPOINTS_BASE)

    video_files = list(VIDEO_DIR.glob("*.mp4"))
    if not video_files:
        print(f"No videos found in {VIDEO_DIR}")
        return

    for video_path in video_files:
        video_name = video_path.stem
        out_frames_dir = OUT_FRAMES_BASE / video_name
        out_json = OUT_KEYPOINTS_BASE / f"{video_name}.json"

        extract_frames_and_keypoints(video_path, out_frames_dir, out_json, fps=FPS_SAMPLE)

if __name__ == "__main__":
    main()
