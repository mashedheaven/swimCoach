"""
Video Processing Service
Handles frame extraction and basic metadata
"""

from pathlib import Path
from typing import Dict, List
import cv2

# Import centralized paths from config.py
from config import FEEDBACK_FRAMES_DIR

from preprocessing.frame_extractor import FrameExtractor


class VideoProcessorService:
    """
    Service for handling video preprocessing such as:
    - Extracting frames at a given rate
    - Providing frame metadata (size, count, file paths)
    """

    def __init__(self, data_dir: Path = None):
        from config import STATIC_DIR  # import config inside class if needed
        self.data_dir = Path(data_dir) if data_dir else STATIC_DIR
        self.frames_dir = self.data_dir / 'feedback_frames'
        self.frames_dir.mkdir(parents=True, exist_ok=True)
        self.frame_extractor = FrameExtractor()

    def extract_frames(
        self,
        video_path: str,
        video_id: str,
        frame_rate: int = 5
    ) -> Dict:
        """
        Extract frames from a video and store them in a directory.

        Args:
            video_path (str): Path to the input video file
            video_id (str): Unique identifier to store frames under this folder
            frame_rate (int): Number of frames per second to extract

        Returns:
            Dict: Contains extraction status, frame paths, and frame metadata
        """
        video_path = Path(video_path)
        if not video_path.exists():
            return {
                'status': 'error',
                'error': f"Video file not found: {video_path}",
                'num_frames': 0,
                'frame_paths': []
            }

        # Output folder for extracted frames
        output_dir = self.frames_dir / video_id
        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Call teammates' extractor
            frame_paths = self.frame_extractor.extract_frames(
                video_path=str(video_path),
                output_dir=str(output_dir),
                frame_rate=frame_rate,
                show_progress=True
            )

            # Prepare frame metadata
            frame_info = {}
            if frame_paths:
                sample_frame = cv2.imread(frame_paths[0])
                if sample_frame is not None:
                    frame_info = {
                        'width': sample_frame.shape[1],
                        'height': sample_frame.shape[0]
                    }

            return {
                'status': 'success',
                'video_id': video_id,
                'num_frames': len(frame_paths),
                'frame_paths': frame_paths,
                'frame_names': [Path(fp).name for fp in frame_paths],
                'output_dir': str(output_dir),
                'frame_info': frame_info
            }

        except Exception as e:
            return {
                'status': 'error',
                'error': str(e),
                'video_id': video_id,
                'num_frames': 0,
                'frame_paths': []
            }
