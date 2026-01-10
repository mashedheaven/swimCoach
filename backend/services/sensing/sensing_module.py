# services/sensing/sensing_module.py
import cv2
import os
from datetime import datetime
from .clahe import apply_clahe
from config import FEEDBACK_FRAMES_DIR
# Directory to save frames (Flask will serve this)
FRAMES_DIR = FEEDBACK_FRAMES_DIR
os.makedirs(FRAMES_DIR, exist_ok=True)

class SensingBackend:
    def preprocess_video(self, video_path, step=20, clip_limit=2.0, tile_grid_size=(8, 8)):
        cap = cv2.VideoCapture(video_path)
        saved_frames = []
        frame_count = 0

        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video_path}")

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_count % step == 0:
                timestamp = int(datetime.now().timestamp() * 1000)
                filename = f"frame_{timestamp}_{frame_count}.jpg"
                output_path = os.path.join(FRAMES_DIR, filename)

                # ✅ Pass actual image frame to CLAHE (not path)
                enhanced = apply_clahe(frame, clip_limit, tile_grid_size)

                cv2.imwrite(output_path, enhanced)
                saved_frames.append(output_path.replace("\\", "/"))

            frame_count += 1

        cap.release()
        return saved_frames


    def extract_keypoints(self, frames):
        """
        For now, mock keypoints:
        Returns list of lists of (x,y) tuples per frame
        """
        return [[(10, 20), (15, 25)] for _ in frames]

# Singleton instance
sensing = SensingBackend()
