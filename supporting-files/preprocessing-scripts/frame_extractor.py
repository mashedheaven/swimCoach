"""
SwimSensei - Frame Extractor Module
Integrated from teammate's 1.2-frame_extractor.py
"""

import os
import cv2
from pathlib import Path
from typing import List, Optional


class FrameExtractor:
    """Extract frames from video files with configurable sampling"""
    
    def __init__(self):
        pass
    
    def extract_frames(
        self, 
        video_path: str, 
        output_dir: str, 
        frame_rate: int = 5, 
        show_progress: bool = False
    ) -> List[str]:
        """
        Extract frames from a video at a specified sampling rate.

        Args:
            video_path: Full path to the video file
            output_dir: Directory to save extracted frames
            frame_rate: Number of frames to extract per second
            show_progress: Whether to print progress logs

        Returns:
            List of paths to extracted frame files
        """
        # Ensure output directory exists
        os.makedirs(output_dir, exist_ok=True)

        # Open video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise FileNotFoundError(f"Cannot open video file: {video_path}")

        fps = int(cap.get(cv2.CAP_PROP_FPS)) or 30
        interval = max(int(fps / frame_rate), 1)

        count, saved = 0, 0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        frame_paths = []

        # Frame sampling loop
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            if count % interval == 0:
                filename = os.path.join(output_dir, f"frame_{saved:05d}.jpg")
                cv2.imwrite(filename, frame)
                frame_paths.append(filename)
                saved += 1

                if show_progress:
                    print(f"\r[Frame {count}/{total_frames}] Saved: {filename}", end="")

            count += 1

        cap.release()
        
        if show_progress:
            print(f"\n✅ {saved} frames extracted from '{os.path.basename(video_path)}' → {output_dir}")
        
        return frame_paths
