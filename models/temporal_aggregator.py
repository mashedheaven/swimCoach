"""
SwimSensei - Temporal Aggregator Module
Integrated from teammate's 1.7a_temporal_aggregation.py
Aggregates pose sequences into temporal windows with statistical features
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Optional
from pathlib import Path


class TemporalAggregator:
    """Aggregate pose keypoints into temporal windows with statistical features"""
    
    def __init__(
        self,
        fps: int = 10,
        window_sec: float = 1.5,
        overlap: float = 0.67
    ):
        """
        Initialize temporal aggregator
        
        Args:
            fps: Frames per second
            window_sec: Window size in seconds
            overlap: Window overlap ratio (0-1)
        """
        self.fps = fps
        self.window_sec = window_sec
        self.overlap = overlap
        self.frames_per_window = int(window_sec * fps)
        self.hop = int(self.frames_per_window * (1 - overlap))
        
        print(f"✅ Temporal Aggregator initialized")
        print(f"   Window size: {window_sec}s ({self.frames_per_window} frames)")
        print(f"   Overlap: {int(overlap * 100)}%")
        print(f"   Hop size: {self.hop} frames")
    
    @staticmethod
    def compute_iqr(x):
        """Compute Interquartile Range (Q3 - Q1)"""
        return np.subtract(*np.percentile(x, [75, 25]))
    
    def aggregate_keypoints(
        self,
        keypoints_list: List[np.ndarray],
        return_windows: bool = False
    ) -> Dict:
        """
        Aggregate keypoint sequence into temporal features
        
        Args:
            keypoints_list: List of keypoint arrays (each 33x4: x,y,z,visibility)
            return_windows: If True, return individual window features
            
        Returns:
            Dict with aggregated features
        """
        # Filter out None values
        valid_keypoints = [kp for kp in keypoints_list if kp is not None]
        
        if not valid_keypoints:
            return {
                'status': 'error',
                'error': 'No valid keypoints'
            }
        
        if len(valid_keypoints) < self.frames_per_window:
            return {
                'status': 'error',
                'error': f'Insufficient frames ({len(valid_keypoints)} < {self.frames_per_window})'
            }
        
        # Convert to DataFrame for easier processing
        # Flatten each keypoint array to 1D (33*4 = 132 features per frame)
        frames_data = []
        for kp in valid_keypoints:
            flat = kp.flatten()  # Shape (132,)
            frames_data.append(flat)
        
        df = pd.DataFrame(frames_data)
        
        # Create column names
        df.columns = [
            f"{j}_{a}" 
            for j in range(33) 
            for a in ['x', 'y', 'z', 'v']
        ]
        
        # Aggregate into windows
        windows = self._create_windows(df)
        
        if not windows:
            return {
                'status': 'error',
                'error': 'No windows created'
            }
        
        # Compute global aggregation (mean across all windows)
        window_features = pd.DataFrame(windows)
        global_features = window_features.mean().to_dict()
        
        result = {
            'status': 'success',
            'num_frames': len(valid_keypoints),
            'num_windows': len(windows),
            'global_features': global_features,
            'feature_vector': list(global_features.values())  # For ML models
        }
        
        if return_windows:
            result['windows'] = windows
        
        return result
    
    def _create_windows(self, df: pd.DataFrame) -> List[Dict]:
        """
        Create sliding windows with statistical aggregation
        
        Args:
            df: DataFrame with keypoint features (frames x features)
            
        Returns:
            List of window feature dictionaries
        """
        windows = []
        
        # Slide window across frames
        for start in range(0, len(df) - self.frames_per_window + 1, self.hop):
            segment = df.iloc[start:start + self.frames_per_window]
            
            window_features = {}
            
            # Compute statistics for each feature column
            for col in df.columns:
                data = segment[col].astype(float)
                window_features[f"{col}_mean"] = data.mean()
                window_features[f"{col}_std"] = data.std()
                window_features[f"{col}_min"] = data.min()
                window_features[f"{col}_max"] = data.max()
                window_features[f"{col}_iqr"] = self.compute_iqr(data)
            
            windows.append(window_features)
        
        return windows
    
    def save_windows_to_csv(
        self,
        keypoints_list: List[np.ndarray],
        output_path: str,
        stroke_type: str = "unknown",
        video_id: str = "unknown"
    ):
        """
        Save temporal windows to CSV file
        
        Args:
            keypoints_list: List of keypoint arrays
            output_path: Path to save CSV
            stroke_type: Stroke type label
            video_id: Video identifier
        """
        result = self.aggregate_keypoints(keypoints_list, return_windows=True)
        
        if result['status'] != 'success':
            print(f"⚠️ Could not create windows: {result.get('error')}")
            return
        
        # Add metadata to windows
        windows_df = pd.DataFrame(result['windows'])
        windows_df.insert(0, 'stroke_type', stroke_type)
        windows_df.insert(1, 'video_id', video_id)
        windows_df.insert(2, 'window_index', range(len(windows_df)))
        
        # Save to CSV
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        windows_df.to_csv(output_path, index=False)
        
        print(f"✅ Saved {len(windows_df)} windows to {output_path}")
