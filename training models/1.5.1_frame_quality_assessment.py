"""
SwimSensei - Phase 1: Core Frame Quality Assessment (FIXED)
------------------------------------------------------------
Fixed implementation with:
  - Continuous brightness scoring (no discontinuity)
  - Adaptive threshold calibration
  - Configuration management
  - Improved blur detection

Author: AI/ML Engineer & Architect
Version: 2.0 (Production)
"""

import os
import cv2
import numpy as np
import pandas as pd
from tqdm import tqdm
from pathlib import Path
import shutil
import yaml
from dataclasses import dataclass, asdict
from typing import Dict, Optional, Tuple
import json


# ==================== CONFIGURATION ====================
@dataclass
class QualityConfig:
    """Configuration for quality assessment with validated thresholds"""

    # Blur thresholds (Laplacian variance)
    blur_excellent: float = 500.0
    blur_good: float = 100.0
    blur_acceptable: float = 50.0
    blur_poor: float = 10.0

    # Brightness thresholds
    bright_optimal: float = 135.0
    bright_acceptable_low: float = 60.0
    bright_acceptable_high: float = 200.0
    bright_reject_low: float = 20.0
    bright_reject_high: float = 250.0

    # Contrast thresholds (std deviation)
    contrast_excellent: float = 50.0
    contrast_good: float = 25.0
    contrast_poor: float = 10.0

    # Edge density thresholds
    edge_excellent: float = 0.05
    edge_good: float = 0.02
    edge_poor: float = 0.005

    # Scoring weights
    weights: Dict[str, float] = None

    # Quality thresholds
    score_ok: float = 0.60
    score_marginal: float = 0.40

    # Adaptive Canny parameters
    canny_sigma: float = 0.33

    def __post_init__(self):
        if self.weights is None:
            self.weights = {
                'blur': 0.40,
                'brightness': 0.30,
                'contrast': 0.20,
                'edge': 0.10
            }

    @classmethod
    def from_yaml(cls, path: str):
        """
        Load configuration from YAML file safely, converting any numpy
        objects (scalar, array, dtype) to native Python types.
        """
        import yaml
        import numpy as np
        from dataclasses import fields

        # fallback loader: read as safe; if it fails, try UnsafeLoader (then sanitize)
        with open(path, "r") as f:
            try:
                data = yaml.safe_load(f)
            except Exception:
                f.seek(0)
                data = yaml.load(f, Loader=yaml.UnsafeLoader)

        # sanitize any np.* values to plain Python types
        def clean(v):
            if isinstance(v, np.generic):
                return v.item()
            if isinstance(v, np.ndarray):
                return [clean(x) for x in v.tolist()]
            if isinstance(v, (list, tuple)):
                return [clean(x) for x in v]
            if isinstance(v, dict):
                return {k: clean(val) for k, val in v.items()}
            return v

        data = clean(data)

        # ✅ FIX: Filter out extra fields not in the dataclass
        valid_fields = {f.name for f in fields(cls)}
        filtered_data = {k: v for k, v in data.items() if k in valid_fields}

        return cls(**filtered_data)

    def to_yaml(self, path: str):
        """Save configuration to YAML using ONLY native Python types."""
        import yaml
        import numpy as np
        from dataclasses import asdict

        def de_numpy(x):
            if isinstance(x, np.generic):
                return x.item()
            if isinstance(x, np.ndarray):
                return [de_numpy(t) for t in x.tolist()]
            if isinstance(x, (list, tuple)):
                return [de_numpy(t) for t in x]
            if isinstance(x, dict):
                return {k: de_numpy(v) for k, v in x.items()}
            return x

        payload = de_numpy(asdict(self))
        payload["config_version"] = "1.0"  # optional: schema stamp
        with open(path, "w") as f:
            yaml.safe_dump(payload, f, sort_keys=True)

    @classmethod
    def from_calibration(cls, sample_frames: list, percentile_good: float = 50):
        """
        Auto-calibrate thresholds from sample frames.
        """
        print(f"[Calibration] Analyzing {len(sample_frames)} sample frames...")

        blur_vals, bright_vals, contrast_vals, edge_vals = [], [], [], []

        for frame_path in tqdm(sample_frames, desc="Calibrating"):
            img = cv2.imread(str(frame_path))
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            blur_vals.append(cv2.Laplacian(gray, cv2.CV_64F).var())
            bright_vals.append(float(np.mean(gray)))
            contrast_vals.append(float(np.std(gray)))
            edges = cv2.Canny(gray, 50, 150)
            edge_vals.append(float(np.count_nonzero(edges) / edges.size))

        # thresholds → cast to float so we don't leak np.* into YAML
        config = cls()
        config.blur_excellent = float(np.percentile(blur_vals, 90))
        config.blur_good = float(np.percentile(blur_vals, percentile_good))
        config.blur_acceptable = float(np.percentile(blur_vals, 25))
        config.blur_poor = float(np.percentile(blur_vals, 10))

        config.bright_optimal = float(np.percentile(bright_vals, 50))
        config.bright_acceptable_low = float(np.percentile(bright_vals, 10))
        config.bright_acceptable_high = float(np.percentile(bright_vals, 90))

        config.contrast_excellent = float(np.percentile(contrast_vals, 90))
        config.contrast_good = float(np.percentile(contrast_vals, percentile_good))
        config.contrast_poor = float(np.percentile(contrast_vals, 10))

        config.edge_excellent = float(np.percentile(edge_vals, 90))
        config.edge_good = float(np.percentile(edge_vals, percentile_good))
        config.edge_poor = float(np.percentile(edge_vals, 10))

        print("[Calibration] Complete!")
        print(f"  Blur: excellent={config.blur_excellent:.1f}, good={config.blur_good:.1f}")
        print(f"  Brightness: optimal={config.bright_optimal:.1f}")
        print(f"  Contrast: excellent={config.contrast_excellent:.1f}, good={config.contrast_good:.1f}")
        print(f"  Edge: excellent={config.edge_excellent:.4f}, good={config.edge_good:.4f}")

        return config


# ==================== IMPROVED SCORING FUNCTIONS ====================
def blur_score_smooth(value: float, config: QualityConfig) -> float:
    """
    Smooth blur scoring with gradual falloff
    Higher Laplacian variance = sharper image = higher score
    """
    if value >= config.blur_excellent:
        return 1.0
    elif value >= config.blur_good:
        # Linear interpolation between good and excellent
        return 0.8 + 0.2 * (value - config.blur_good) / (config.blur_excellent - config.blur_good)
    elif value >= config.blur_acceptable:
        return 0.5 + 0.3 * (value - config.blur_acceptable) / (config.blur_good - config.blur_acceptable)
    elif value >= config.blur_poor:
        return 0.2 + 0.3 * (value - config.blur_poor) / (config.blur_acceptable - config.blur_poor)
    else:
        return max(0.0, 0.2 * value / config.blur_poor)


def brightness_score_smooth(value: float, config: QualityConfig) -> float:
    """
    FIXED: Continuous brightness scoring (no discontinuity at boundaries)
    Gaussian-like curve centered at optimal brightness
    """
    optimal = config.bright_optimal
    acceptable_low = config.bright_acceptable_low
    acceptable_high = config.bright_acceptable_high
    reject_low = config.bright_reject_low
    reject_high = config.bright_reject_high

    if acceptable_low <= value <= acceptable_high:
        # Within acceptable range: score based on distance from optimal
        distance_from_optimal = abs(value - optimal)
        max_distance = max(optimal - acceptable_low, acceptable_high - optimal)
        return 1.0 - 0.3 * (distance_from_optimal / max_distance)

    elif reject_low <= value < acceptable_low:
        # Too dark but not rejected: linear falloff
        return 0.4 + 0.3 * (value - reject_low) / (acceptable_low - reject_low)

    elif acceptable_high < value <= reject_high:
        # Too bright but not rejected: linear falloff
        return 0.4 + 0.3 * (reject_high - value) / (reject_high - acceptable_high)

    else:
        # Outside rejection bounds: very poor
        if value < reject_low:
            return max(0.0, 0.4 * value / reject_low)
        else:
            return max(0.0, 0.4 * (255 - value) / (255 - reject_high))


def contrast_score_smooth(value: float, config: QualityConfig) -> float:
    """Smooth contrast scoring"""
    if value >= config.contrast_excellent:
        return 1.0
    elif value >= config.contrast_good:
        return 0.8 + 0.2 * (value - config.contrast_good) / (config.contrast_excellent - config.contrast_good)
    elif value >= config.contrast_poor:
        return 0.4 + 0.4 * (value - config.contrast_poor) / (config.contrast_good - config.contrast_poor)
    else:
        return max(0.0, 0.4 * value / config.contrast_poor)


def edge_score_smooth(value: float, config: QualityConfig) -> float:
    """Smooth edge density scoring"""
    if value >= config.edge_excellent:
        return 1.0
    elif value >= config.edge_good:
        return 0.8 + 0.2 * (value - config.edge_good) / (config.edge_excellent - config.edge_good)
    elif value >= config.edge_poor:
        return 0.4 + 0.4 * (value - config.edge_poor) / (config.edge_good - config.edge_poor)
    else:
        return max(0.0, 0.4 * value / config.edge_poor)


# ==================== ADAPTIVE EDGE DETECTION ====================
def adaptive_canny(gray: np.ndarray, sigma: float = 0.33) -> np.ndarray:
    """
    Adaptive Canny edge detection based on image median
    Works better than fixed thresholds for variable lighting
    """
    median_val = np.median(gray)
    lower = int(max(0, (1.0 - sigma) * median_val))
    upper = int(min(255, (1.0 + sigma) * median_val))
    return cv2.Canny(gray, lower, upper)


# ==================== CORE ASSESSMENT FUNCTION ====================
def assess_frame_quality(
        image_path: str,
        config: QualityConfig
) -> Tuple[float, float, float, float, float, str, Dict]:
    """
    Compute adaptive QC metrics with smooth scoring

    Returns:
        (blur, brightness, contrast, edge_density, final_score, status, detailed_scores)
    """
    img = cv2.imread(image_path)
    if img is None:
        return None, None, None, None, 0.0, "INVALID", {}

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # ===== Compute Raw Metrics =====
    blur_val = cv2.Laplacian(gray, cv2.CV_64F).var()
    bright_val = float(np.mean(gray))
    contrast_val = float(np.std(gray))

    edges = adaptive_canny(gray, config.canny_sigma)
    edge_density = float(np.count_nonzero(edges) / edges.size)

    # ===== Compute Normalized Scores =====
    blur_sc = blur_score_smooth(blur_val, config)
    bright_sc = brightness_score_smooth(bright_val, config)
    contrast_sc = contrast_score_smooth(contrast_val, config)
    edge_sc = edge_score_smooth(edge_density, config)

    # ===== Weighted Final Score =====
    weights = config.weights
    final_score = (
            weights['blur'] * blur_sc +
            weights['brightness'] * bright_sc +
            weights['contrast'] * contrast_sc +
            weights['edge'] * edge_sc
    )
    final_score = round(final_score, 3)

    # ===== Determine Status =====
    if final_score >= config.score_ok:
        status = "OK"
    elif final_score >= config.score_marginal:
        status = "MARGINAL"
    else:
        status = "REJECT"

    detailed_scores = {
        'blur_score': round(blur_sc, 3),
        'brightness_score': round(bright_sc, 3),
        'contrast_score': round(contrast_sc, 3),
        'edge_score': round(edge_sc, 3)
    }

    return blur_val, bright_val, contrast_val, edge_density, final_score, status, detailed_scores


# ==================== MAIN ASSESSMENT FUNCTION ====================
def frame_quality_assessment(
        input_folder: str,
        output_csv: str,
        config: Optional[QualityConfig] = None,
        clean_output: Optional[str] = None,
        move_clean: bool = False,
        save_config: bool = True
) -> str:
    """
    Run QC assessment on all frames with enhanced configuration

    Args:
        input_folder: Folder containing frames
        output_csv: Path to save results
        config: QualityConfig object (if None, uses defaults)
        clean_output: Optional folder to save OK frames
        move_clean: Move instead of copy clean frames
        save_config: Save the configuration used alongside results
    """
    if config is None:
        config = QualityConfig()

    folder = Path(input_folder)
    frames = sorted([f for f in folder.iterdir() if f.suffix.lower() in [".jpg", ".png", ".jpeg"]])

    if not frames:
        raise FileNotFoundError(f"No image frames found in {input_folder}")

    print(f"[Phase 1] Found {len(frames)} frames in {folder.name}")

    results = []
    if clean_output:
        Path(clean_output).mkdir(parents=True, exist_ok=True)

    # Process frames
    for f in tqdm(frames, desc=f"Assessing Quality"):
        blur, bright, contrast, edge, score, status, detailed = assess_frame_quality(str(f), config)

        result = {
            "frame_file": f.name,
            "blur": round(blur or 0, 3),
            "brightness": round(bright or 0, 3),
            "contrast": round(contrast or 0, 3),
            "edge_density": round(edge or 0, 4),
            "score": score,
            "status": status
        }
        result.update(detailed)
        results.append(result)

        # Save good frames
        if clean_output and status == "OK":
            dest = Path(clean_output) / f.name
            try:
                if move_clean:
                    shutil.move(str(f), str(dest))
                else:
                    shutil.copy2(str(f), str(dest))
            except Exception as e:
                print(f"[⚠️] Could not move/copy {f.name}: {e}")

    # Save results
    df = pd.DataFrame(results)
    df.to_csv(output_csv, index=False)
    print(f"[✓] QC report saved → {output_csv}")

    # Save configuration used
    if save_config:
        config_path = Path(output_csv).parent / f"{Path(output_csv).stem}_config.yaml"
        config.to_yaml(str(config_path))
        print(f"[✓] Configuration saved → {config_path}")

    # ===== Summary Statistics =====
    total = len(df)
    ok_count = (df["status"] == "OK").sum()
    marginal_count = (df["status"] == "MARGINAL").sum()
    reject_count = (df["status"] == "REJECT").sum()

    print(f"\n{'=' * 60}")
    print(f"SUMMARY - {folder.name}")
    print(f"{'=' * 60}")
    print(f"Total Frames:    {total}")
    print(f"  ✓ OK:          {ok_count} ({ok_count / total * 100:.1f}%)")
    print(f"  ⚠ MARGINAL:    {marginal_count} ({marginal_count / total * 100:.1f}%)")
    print(f"  ✗ REJECT:      {reject_count} ({reject_count / total * 100:.1f}%)")
    print(f"\nAverage Metrics:")
    print(f"  Blur:          {df['blur'].mean():.2f} (higher = sharper)")
    print(f"  Brightness:    {df['brightness'].mean():.1f}")
    print(f"  Contrast:      {df['contrast'].mean():.1f}")
    print(f"  Edge Density:  {df['edge_density'].mean():.4f}")
    print(f"  Quality Score: {df['score'].mean():.3f}")
    print(f"{'=' * 60}\n")

    if clean_output:
        print(f"[✓] Clean frames ({ok_count}) stored → {clean_output}")

    return output_csv


# ==================== CLI ENTRY POINT ====================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Phase 1: Core Frame Quality Assessment with Fixed Scoring",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage with default config
  python phase1_core.py --input_folder frames/ --output_csv results.csv

  # Auto-calibrate from sample frames
  python phase1_core.py --input_folder frames/ --output_csv results.csv --calibrate

  # Use custom config
  python phase1_core.py --input_folder frames/ --output_csv results.csv --config custom_config.yaml

  # Save clean frames
  python phase1_core.py --input_folder frames/ --output_csv results.csv --clean_output clean_frames/
        """
    )

    parser.add_argument("--input_folder", required=True, help="Folder of extracted frames")
    parser.add_argument("--output_csv", required=True, help="Path to save QC results")
    parser.add_argument("--config", default=None, help="Path to YAML config file")
    parser.add_argument("--calibrate", action="store_true", help="Auto-calibrate thresholds from input frames")
    parser.add_argument("--calibrate_samples", type=int, default=100, help="Number of samples for calibration")
    parser.add_argument("--clean_output", default=None, help="Optional folder to save clean frames (status=OK)")
    parser.add_argument("--move_clean", action="store_true", help="Move instead of copy clean frames")

    args = parser.parse_args()

    # Load or create configuration
    if args.config:
        config = QualityConfig.from_yaml(args.config)
        print(f"[✓] Loaded config from {args.config}")
    elif args.calibrate:
        folder = Path(args.input_folder)
        all_frames = sorted([f for f in folder.iterdir() if f.suffix.lower() in [".jpg", ".png", ".jpeg"]])
        sample_frames = all_frames[:min(args.calibrate_samples, len(all_frames))]
        config = QualityConfig.from_calibration(sample_frames)

        # Save calibrated config
        config_path = Path(args.output_csv).parent / "calibrated_config.yaml"
        config.to_yaml(str(config_path))
        print(f"[✓] Calibrated config saved → {config_path}")
    else:
        config = QualityConfig()
        print("[✓] Using default configuration")

    # Run assessment
    frame_quality_assessment(
        input_folder=args.input_folder,
        output_csv=args.output_csv,
        config=config,
        clean_output=args.clean_output,
        move_clean=args.move_clean
    )