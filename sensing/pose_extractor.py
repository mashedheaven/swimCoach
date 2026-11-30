"""
SwimSensei - Pose Extraction Module
Integrated from teammate's 1.6_pose_extractor.py
Uses MediaPipe to extract 33 body keypoints
"""

import os
import cv2
import pandas as pd
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional
import mediapipe as mp


class PoseExtractor:
    """Extract pose keypoints from images using MediaPipe"""
    
    def __init__(
        self,
        model_complexity: int = 2,
        min_detection_confidence: float = 0.3,
        min_tracking_confidence: float = 0.3
    ):
        """
        Initialize MediaPipe Pose
        
        Args:
            model_complexity: 0, 1, or 2 (higher = more accurate but slower)
            min_detection_confidence: Minimum confidence for detection
            min_tracking_confidence: Minimum confidence for tracking
        """
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=True,
            model_complexity=model_complexity,
            enable_segmentation=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence
        )
        print("✅ MediaPipe Pose initialized")
    
    def extract_from_image(self, image_path: str) -> Optional[np.ndarray]:
        """
        Extract pose keypoints from a single image
        
        Args:
            image_path: Path to image file
            
        Returns:
            NumPy array of shape (33, 4) with [x, y, z, visibility] for each keypoint
            Returns None if no pose detected
        """
        try:
            image = cv2.imread(image_path)
            if image is None:
                print(f"⚠️ Could not read image: {image_path}")
                return None
            
            # Convert BGR to RGB
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Process image
            results = self.pose.process(image_rgb)
            
            if results.pose_landmarks:
                # Extract keypoints as numpy array
                keypoints = np.array([
                    [lm.x, lm.y, lm.z, lm.visibility]
                    for lm in results.pose_landmarks.landmark
                ])
                return keypoints
            else:
                return None
                
        except Exception as e:
            print(f"❌ Error processing {image_path}: {e}")
            return None
    
    def extract_from_array(self, image_bgr: np.ndarray) -> Optional[np.ndarray]:
        """Extract keypoints from an in-memory BGR frame (no disk round-trip)."""
        if image_bgr is None:
            return None
        try:
            results = self.pose.process(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB))
        except Exception as e:
            print(f"❌ Pose error: {e}")
            return None
        if not results.pose_landmarks:
            return None
        return np.array([[lm.x, lm.y, lm.z, lm.visibility] for lm in results.pose_landmarks.landmark])

    def extract_from_frames(
        self, 
        frame_paths: List[str],
        show_progress: bool = False
    ) -> List[Optional[np.ndarray]]:
        """
        Extract pose keypoints from multiple frames
        
        Args:
            frame_paths: List of paths to frame files
            show_progress: Whether to print progress
            
        Returns:
            List of keypoint arrays (each 33x4), None for frames with no pose
        """
        all_keypoints = []
        
        for idx, frame_path in enumerate(frame_paths):
            if show_progress and idx % 10 == 0:
                print(f"Processing frame {idx + 1}/{len(frame_paths)}")
            
            keypoints = self.extract_from_image(frame_path)
            all_keypoints.append(keypoints)
        
        detected_count = sum(1 for kp in all_keypoints if kp is not None)
        print(f"✅ Detected poses in {detected_count}/{len(frame_paths)} frames")
        
        return all_keypoints
    
    def save_to_csv(
        self, 
        keypoints_list: List[Optional[np.ndarray]],
        frame_names: List[str],
        output_path: str
    ):
        """
        Save extracted keypoints to CSV
        
        Args:
            keypoints_list: List of keypoint arrays
            frame_names: List of frame filenames
            output_path: Path to save CSV file
        """
        rows = []
        
        for frame_name, keypoints in zip(frame_names, keypoints_list):
            if keypoints is not None:
                # Flatten keypoints: [x0, y0, z0, v0, x1, y1, z1, v1, ...]
                flat = keypoints.flatten().tolist()
                rows.append([frame_name] + flat)
        
        if not rows:
            print("⚠️ No keypoints to save")
            return
        
        # Create column names
        cols = ['frame'] + [
            f"{j}_{a}" 
            for j in range(33) 
            for a in ['x', 'y', 'z', 'v']
        ]
        
        df = pd.DataFrame(rows, columns=cols)
        
        # Ensure output directory exists
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        df.to_csv(output_path, index=False)
        print(f"✅ Saved {len(rows)} poses to {output_path}")
    
    def close(self):
        """Close MediaPipe Pose"""
        try:
            self.pose.close()
            print("✅ MediaPipe Pose closed")
        except Exception as e:
            print(f"⚠️ Error closing pose: {e}")
    
    def __del__(self):
        """Destructor to ensure pose is closed"""
        self.close()
