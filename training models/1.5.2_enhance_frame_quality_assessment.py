"""
SwimSensei - Phase 2: Enhanced Frame Quality Assessment
--------------------------------------------------------
Adds underwater-specific metrics and performance optimizations:
  - Water turbidity detection
  - Surface reflection penalty
  - Motion blur detection
  - Structural consistency (lane lines)
  - Parallel processing
  - Temporal quality analysis
  - Video quality scoring

Author: AI/ML Engineer & Architect
Version: 2.0 (Enhanced)
"""

import os
import cv2
import numpy as np
import pandas as pd
from tqdm import tqdm
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
import json


# ==================== ENHANCED CONFIGURATION ====================
@dataclass
class EnhancedConfig:
    """Extended configuration for underwater-specific metrics"""

    # Core metrics (from Phase 1)
    blur_threshold: float = 100.0
    brightness_optimal: float = 135.0
    contrast_threshold: float = 25.0
    edge_threshold: float = 0.02

    # Underwater-specific thresholds
    blue_dominance_min: float = 0.9
    blue_dominance_max: float = 1.6
    reflection_threshold: float = 0.08  # % of bright pixels
    motion_blur_min: float = 0.4
    motion_blur_max: float = 2.5
    min_lane_lines: int = 2

    # Enhanced weights (including underwater factors)
    weights: Dict[str, float] = None

    # Temporal analysis
    temporal_window: int = 5
    temporal_std_threshold: float = 0.15

    def __post_init__(self):
        if self.weights is None:
            self.weights = {
                'blur': 0.25,
                'brightness': 0.20,
                'contrast': 0.15,
                'edge': 0.10,
                'turbidity': 0.10,
                'reflection': 0.10,
                'motion_blur': 0.05,
                'structure': 0.05
            }


# ==================== UNDERWATER-SPECIFIC METRICS ====================
def assess_water_turbidity(img: np.ndarray) -> Tuple[float, float]:
    """
    Detect water turbidity through blue channel dominance
    Clear water = strong blue channel relative to red/green

    Returns:
        (blue_dominance_ratio, turbidity_score)
    """
    b, g, r = cv2.split(img)

    # Calculate blue dominance
    blue_mean = np.mean(b)
    red_green_mean = (np.mean(r) + np.mean(g)) / 2

    if red_green_mean < 1:  # Avoid division by zero
        blue_dominance = 1.0
    else:
        blue_dominance = blue_mean / red_green_mean

    # Score: 1.0 if within ideal range, penalize deviation
    if 0.9 <= blue_dominance <= 1.6:
        score = 1.0 - 0.3 * abs(blue_dominance - 1.2) / 0.7
    else:
        # Heavily penalize murky/non-underwater footage
        score = max(0.0, 1.0 - abs(blue_dominance - 1.2) / 1.2)

    return round(blue_dominance, 3), round(score, 3)


def detect_surface_reflections(gray: np.ndarray, threshold: float = 240) -> Tuple[float, float]:
    """
    Detect bright surface reflections that obscure swimmer

    Returns:
        (reflection_percentage, reflection_score)
    """
    bright_pixels = np.sum(gray > threshold)
    reflection_pct = bright_pixels / gray.size

    # Score: penalize high reflection percentages
    if reflection_pct < 0.02:
        score = 1.0
    elif reflection_pct < 0.08:
        score = 1.0 - (reflection_pct - 0.02) / 0.06 * 0.4
    else:
        score = max(0.0, 0.6 - (reflection_pct - 0.08) * 2)

    return round(reflection_pct, 4), round(score, 3)


def assess_motion_blur(gray: np.ndarray) -> Tuple[float, float]:
    """
    Detect motion blur through directional gradient variance
    Excessive motion blur indicates fast camera movement or out-of-focus

    Returns:
        (motion_blur_ratio, motion_blur_score)
    """
    # Compute directional gradients
    grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)

    var_x = np.var(grad_x)
    var_y = np.var(grad_y)

    if var_y < 1:
        motion_blur_ratio = 1.0
    else:
        motion_blur_ratio = var_x / var_y

    # Score: prefer balanced gradients (minimal directional blur)
    if 0.4 <= motion_blur_ratio <= 2.5:
        score = 1.0 - 0.2 * abs(motion_blur_ratio - 1.0) / 1.5
    else:
        score = max(0.0, 0.8 - abs(motion_blur_ratio - 1.0) / 2.0)

    return round(motion_blur_ratio, 3), round(score, 3)


def detect_pool_structure(edges: np.ndarray, gray: np.ndarray) -> Tuple[int, float]:
    """
    Detect lane lines and pool structure using Hough transform
    Presence of lines indicates stable, well-framed footage

    Returns:
        (num_lines, structure_score)
    """
    # Probabilistic Hough Line Transform
    lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180,
        threshold=80,
        minLineLength=gray.shape[1] // 4,  # At least 1/4 of image width
        maxLineGap=20
    )

    num_lines = len(lines) if lines is not None else 0

    # Score based on number of detected lines
    if num_lines >= 3:
        score = 1.0
    elif num_lines == 2:
        score = 0.85
    elif num_lines == 1:
        score = 0.6
    else:
        score = 0.4  # No clear structure

    return num_lines, round(score, 3)


# ==================== ENHANCED ASSESSMENT FUNCTION ====================
def assess_frame_enhanced(
        image_path: str,
        config: EnhancedConfig
) -> Dict:
    """
    Enhanced assessment with underwater-specific metrics

    Returns:
        Dictionary with all metrics and scores
    """
    img = cv2.imread(image_path)
    if img is None:
        return {
            'frame_file': Path(image_path).name,
            'status': 'INVALID',
            'score': 0.0
        }

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # ===== Core Metrics =====
    blur_val = cv2.Laplacian(gray, cv2.CV_64F).var()
    bright_val = float(np.mean(gray))
    contrast_val = float(np.std(gray))

    # Adaptive Canny
    median_val = np.median(gray)
    lower = int(max(0, 0.67 * median_val))
    upper = int(min(255, 1.33 * median_val))
    edges = cv2.Canny(gray, lower, upper)
    edge_density = float(np.count_nonzero(edges) / edges.size)

    # ===== Underwater-Specific Metrics =====
    blue_dom, turbidity_score = assess_water_turbidity(img)
    reflection_pct, reflection_score = detect_surface_reflections(gray)
    motion_ratio, motion_score = assess_motion_blur(gray)
    num_lines, structure_score = detect_pool_structure(edges, gray)

    # ===== Normalize Core Scores (simplified from Phase 1) =====
    blur_score = min(1.0, blur_val / config.blur_threshold)
    bright_score = 1.0 - min(1.0, abs(bright_val - config.brightness_optimal) / config.brightness_optimal)
    contrast_score = min(1.0, contrast_val / config.contrast_threshold)
    edge_score = min(1.0, edge_density / config.edge_threshold)

    # ===== Weighted Final Score =====
    w = config.weights
    final_score = (
            w['blur'] * blur_score +
            w['brightness'] * bright_score +
            w['contrast'] * contrast_score +
            w['edge'] * edge_score +
            w['turbidity'] * turbidity_score +
            w['reflection'] * reflection_score +
            w['motion_blur'] * motion_score +
            w['structure'] * structure_score
    )
    final_score = round(final_score, 3)

    # ===== Determine Status =====
    if final_score >= 0.65:
        status = "OK"
    elif final_score >= 0.45:
        status = "MARGINAL"
    else:
        status = "REJECT"

    return {
        'frame_file': Path(image_path).name,
        'blur': round(blur_val, 2),
        'brightness': round(bright_val, 1),
        'contrast': round(contrast_val, 2),
        'edge_density': round(edge_density, 4),
        'blue_dominance': blue_dom,
        'reflection_pct': reflection_pct,
        'motion_blur_ratio': motion_ratio,
        'num_lane_lines': num_lines,
        'blur_score': round(blur_score, 3),
        'brightness_score': round(bright_score, 3),
        'contrast_score': round(contrast_score, 3),
        'edge_score': round(edge_score, 3),
        'turbidity_score': turbidity_score,
        'reflection_score': reflection_score,
        'motion_score': motion_score,
        'structure_score': structure_score,
        'score': final_score,
        'status': status
    }


# ==================== PARALLEL PROCESSING ====================
def process_frames_parallel(
        frame_paths: List[Path],
        config: EnhancedConfig,
        max_workers: Optional[int] = None
) -> List[Dict]:
    """
    Process frames in parallel for 4-8x speedup

    Args:
        frame_paths: List of paths to frames
        config: EnhancedConfig object
        max_workers: Number of parallel workers (default: CPU count)
    """
    if max_workers is None:
        max_workers = max(1, multiprocessing.cpu_count() - 1)

    results = []

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_frame = {
            executor.submit(assess_frame_enhanced, str(frame), config): frame
            for frame in frame_paths
        }

        # Collect results with progress bar
        for future in tqdm(as_completed(future_to_frame), total=len(frame_paths), desc="Processing (parallel)"):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                frame = future_to_frame[future]
                print(f"[⚠️] Error processing {frame.name}: {e}")
                results.append({
                    'frame_file': frame.name,
                    'status': 'ERROR',
                    'score': 0.0
                })

    # Sort by filename to maintain order
    results.sort(key=lambda x: x['frame_file'])
    return results


# ==================== TEMPORAL QUALITY ANALYSIS ====================
def analyze_temporal_quality(
        df: pd.DataFrame,
        window: int = 5,
        std_threshold: float = 0.15
) -> pd.DataFrame:
    """
    Detect sudden quality drops indicating splashes, occlusions, or camera issues

    Args:
        df: DataFrame with quality scores
        window: Rolling window size
        std_threshold: Threshold for flagging anomalies
    """
    # Compute rolling statistics
    df['score_rolling_mean'] = df['score'].rolling(window=window, center=True).mean()
    df['score_rolling_std'] = df['score'].rolling(window=window, center=True).std()

    # Flag anomalies
    median_std = df['score_rolling_std'].median()
    df['temporal_anomaly'] = df['score_rolling_std'] > (std_threshold + median_std)

    # Detect sudden drops
    df['score_diff'] = df['score'].diff().abs()
    df['sudden_drop'] = df['score_diff'] > 0.3

    return df


def compute_video_quality_score(df: pd.DataFrame) -> Dict:
    """
    Aggregate frame-level scores into video-level quality metrics

    Returns:
        Dictionary with video-level statistics
    """
    total_frames = len(df)
    ok_frames = (df['status'] == 'OK').sum()
    marginal_frames = (df['status'] == 'MARGINAL').sum()
    reject_frames = (df['status'] == 'REJECT').sum()

    # Overall video quality score (weighted by frame status)
    video_score = (
                          ok_frames * 1.0 +
                          marginal_frames * 0.6 +
                          reject_frames * 0.0
                  ) / total_frames

    # Temporal stability (lower std = more stable)
    temporal_stability = 1.0 - min(1.0, df['score'].std() / 0.3)

    # Final video rating
    final_video_score = 0.7 * video_score + 0.3 * temporal_stability

    if final_video_score >= 0.70:
        video_rating = "EXCELLENT"
    elif final_video_score >= 0.55:
        video_rating = "GOOD"
    elif final_video_score >= 0.40:
        video_rating = "ACCEPTABLE"
    else:
        video_rating = "POOR"

    return {
        'total_frames': total_frames,
        'ok_frames': ok_frames,
        'marginal_frames': marginal_frames,
        'reject_frames': reject_frames,
        'ok_percentage': round(ok_frames / total_frames * 100, 1),
        'mean_frame_score': round(df['score'].mean(), 3),
        'std_frame_score': round(df['score'].std(), 3),
        'video_quality_score': round(final_video_score, 3),
        'temporal_stability': round(temporal_stability, 3),
        'video_rating': video_rating,
        'avg_blur': round(df['blur'].mean(), 2),
        'avg_brightness': round(df['brightness'].mean(), 1),
        'avg_turbidity_score': round(df['turbidity_score'].mean(), 3),
        'avg_reflection_score': round(df['reflection_score'].mean(), 3)
    }


# ==================== MAIN ENHANCED ASSESSMENT ====================
def enhanced_quality_assessment(
        input_folder: str,
        output_csv: str,
        config: Optional[EnhancedConfig] = None,
        parallel: bool = True,
        max_workers: Optional[int] = None,
        temporal_analysis: bool = True,
        save_video_summary: bool = True
) -> str:
    """
    Run enhanced QC with underwater metrics and parallel processing

    Args:
        input_folder: Folder containing frames
        output_csv: Path to save results
        config: EnhancedConfig (if None, uses defaults)
        parallel: Use parallel processing
        max_workers: Number of parallel workers
        temporal_analysis: Perform temporal quality analysis
        save_video_summary: Save video-level summary JSON
    """
    if config is None:
        config = EnhancedConfig()  # <-- must be () to create an instance

    folder = Path(input_folder)
    frames = sorted([f for f in folder.iterdir() if f.suffix.lower() in [".jpg", ".png", ".jpeg"]])

    if not frames:
        raise FileNotFoundError(f"No frames found in {input_folder}")

    print(f"\n{'=' * 70}")
    print(f"PHASE 2: Enhanced Underwater Quality Assessment")
    print(f"{'=' * 70}")
    print(f"Input: {folder.name}")
    print(f"Frames: {len(frames)}")
    print(f"Parallel: {'Yes' if parallel else 'No'} ({max_workers or multiprocessing.cpu_count()} workers)")
    print(f"{'=' * 70}\n")

    # Process frames
    if parallel and len(frames) > 10:
        results = process_frames_parallel(frames, config, max_workers)
    else:
        results = [assess_frame_enhanced(str(f), config) for f in tqdm(frames, desc="Processing")]

    # Create DataFrame
    df = pd.DataFrame(results)

    # Temporal analysis
    if temporal_analysis and len(df) > 5:
        print("[Temporal Analysis] Detecting quality anomalies...")
        df = analyze_temporal_quality(df, config.temporal_window)
        anomaly_count = df['temporal_anomaly'].sum()
        sudden_drop_count = df['sudden_drop'].sum()
        print(f"  Detected {anomaly_count} temporal anomalies")
        print(f"  Detected {sudden_drop_count} sudden quality drops")

    # Save frame-level results
    df.to_csv(output_csv, index=False)
    print(f"\n[✓] Frame-level results → {output_csv}")

    # Video-level summary
    video_stats = compute_video_quality_score(df)

    print(f"\n{'=' * 70}")
    print(f"VIDEO QUALITY SUMMARY")
    print(f"{'=' * 70}")
    print(f"Total Frames:       {video_stats['total_frames']}")
    print(f"  ✓ OK:             {video_stats['ok_frames']} ({video_stats['ok_percentage']}%)")
    print(f"  ⚠ MARGINAL:       {video_stats['marginal_frames']}")
    print(f"  ✗ REJECT:         {video_stats['reject_frames']}")
    print(f"\nQuality Metrics:")
    print(f"  Avg Frame Score:  {video_stats['mean_frame_score']:.3f}")
    print(f"  Score Std Dev:    {video_stats['std_frame_score']:.3f}")
    print(f"  Temporal Stable:  {video_stats['temporal_stability']:.3f}")
    print(f"\nUnderwater Metrics:")
    print(f"  Avg Blur:         {video_stats['avg_blur']:.2f}")
    print(f"  Avg Brightness:   {video_stats['avg_brightness']:.1f}")
    print(f"  Avg Turbidity:    {video_stats['avg_turbidity_score']:.3f}")
    print(f"  Avg Reflection:   {video_stats['avg_reflection_score']:.3f}")
    print(f"\n{'=' * 70}")
    print(f"OVERALL VIDEO RATING: {video_stats['video_rating']} ({video_stats['video_quality_score']:.3f})")
    print(f"{'=' * 70}\n")

    # Save video summary
    if save_video_summary:
        summary_path = Path(output_csv).parent / f"{Path(output_csv).stem}_video_summary.json"

        # ✅ Convert ALL numpy types to native Python types
        def convert_to_native(obj):
            """Recursively convert numpy types to Python native types"""
            import numpy as np
            if isinstance(obj, (np.integer, np.int64, np.int32)):
                return int(obj)
            elif isinstance(obj, (np.floating, np.float64, np.float32)):
                return float(obj)
            elif isinstance(obj, np.ndarray):
                return obj.tolist()
            elif isinstance(obj, dict):
                return {key: convert_to_native(value) for key, value in obj.items()}
            elif isinstance(obj, (list, tuple)):
                return [convert_to_native(item) for item in obj]
            else:
                return obj

        video_stats_clean = convert_to_native(video_stats)

        with open(summary_path, 'w') as f:
            json.dump(video_stats_clean, f, indent=2)
        print(f"[✓] Video summary → {summary_path}")

    return output_csv


# ==================== CLI ENTRY POINT ====================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Phase 2: Enhanced Underwater Quality Assessment",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--input_folder", required=True, help="Folder of frames")
    parser.add_argument("--output_csv", required=True, help="Output CSV path")
    parser.add_argument("--no_parallel", action="store_true", help="Disable parallel processing")
    parser.add_argument("--workers", type=int, default=None, help="Number of parallel workers")
    parser.add_argument("--no_temporal", action="store_true", help="Disable temporal analysis")

    args = parser.parse_args()

    enhanced_quality_assessment(
        input_folder=args.input_folder,
        output_csv=args.output_csv,
        parallel=not args.no_parallel,
        max_workers=args.workers,
        temporal_analysis=not args.no_temporal
    )