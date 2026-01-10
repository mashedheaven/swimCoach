"""
SwimSensei - Phase 4: Production Deployment & ML Inference
-----------------------------------------------------------
Production-ready tools for deploying ML quality assessment:
  - Batch inference pipeline
  - Real-time quality prediction
  - Model ensemble (rule-based + ML)
  - Performance monitoring
  - Validation dashboard
  - Video batch processing

Compatible with Phase 3 sklearn Pipeline models

Author: AI/ML Engineer & Architect
Version: 2.1 (Phase 3 Compatible)
"""

import os
import cv2
import numpy as np
import pandas as pd
from pathlib import Path
from tqdm import tqdm
import pickle
import json
from typing import Dict, List, Tuple, Optional, Union
from dataclasses import dataclass
import time
import warnings

warnings.filterwarnings('ignore')


# ==================== FEATURE EXTRACTION (Phase 3 Compatible) ====================
def _calc_basic_features(img_bgr: np.ndarray) -> Dict[str, float]:
    """Calculate basic image quality features"""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    edges = cv2.Canny(gray, 100, 200)
    edge_density = float(np.count_nonzero(edges) / edges.size)
    return {
        "blur": blur,
        "brightness": brightness,
        "contrast": contrast,
        "edge_density": edge_density,
    }


def _calc_swim_specific(img_bgr: np.ndarray) -> Dict[str, float]:
    """Calculate swimming-specific quality features"""
    b, g, r = cv2.split(img_bgr)
    denom = np.maximum(r.astype(np.float32) + g.astype(np.float32) + b.astype(np.float32), 1.0)
    blue_dominance = float(np.mean(b.astype(np.float32) / denom))

    # Reflection: % pixels near saturation
    sat_mask = (b > 245) | (g > 245) | (r > 245)
    reflection_pct = float(np.mean(sat_mask))

    # Motion blur proxy
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    sobx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    soby = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    gx = float(np.mean(np.abs(sobx)) + 1e-6)
    gy = float(np.mean(np.abs(soby)) + 1e-6)
    motion_blur_ratio = float(min(gx, gy) / max(gx, gy))

    # Lane lines
    edges = cv2.Canny(gray, 100, 200)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=80, minLineLength=60, maxLineGap=10)
    num_lane_lines = float(0 if lines is None else len(lines))

    return {
        "blue_dominance": blue_dominance,
        "reflection_pct": reflection_pct,
        "motion_blur_ratio": motion_blur_ratio,
        "num_lane_lines": num_lane_lines,
    }


def extract_features(image_path: str, feature_set: str = "comprehensive") -> Dict[str, float]:
    """
    Extract features from image (Phase 3 compatible)

    Args:
        image_path: Path to image file
        feature_set: "basic", "comprehensive", or "advanced"

    Returns:
        Dictionary of features
    """
    img = cv2.imread(str(image_path))
    if img is None:
        return None

    feats = _calc_basic_features(img)
    if feature_set in ("comprehensive", "advanced"):
        feats.update(_calc_swim_specific(img))

    return feats


# ==================== ML MODEL LOADER (Phase 3 Compatible) ====================
class SwimQualityMLModel:
    """ML Model loader for sklearn Pipeline objects saved by Phase 3"""

    def __init__(self):
        self.model = None  # This will be a sklearn Pipeline
        self.model_type = "unknown"
        self.feature_names = None

    def predict(self, X: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """Predict classes and probabilities"""
        # Get feature columns (exclude metadata columns)
        feature_cols = [c for c in X.columns if c not in ['path', 'filename', 'label', 'group']]

        # If we know the expected features, use only those
        if self.feature_names is not None:
            # Use only features the model was trained on
            missing_features = set(self.feature_names) - set(X.columns)
            if missing_features:
                print(f"[⚠️] Warning: Missing features {missing_features}. Using available features only.")
                available_features = [f for f in self.feature_names if f in X.columns]
                X_features = X[available_features].values
            else:
                X_features = X[self.feature_names].values
        else:
            # Fallback: use all numeric columns
            X_features = X[feature_cols].values

        predictions = self.model.predict(X_features)
        probabilities = self.model.predict_proba(X_features)

        return predictions, probabilities

    @classmethod
    def load(cls, filepath: str):
        """Load sklearn Pipeline saved by Phase 3"""
        with open(filepath, 'rb') as f:
            pipeline = pickle.load(f)

        instance = cls()
        instance.model = pipeline

        # Try to infer model type from pipeline
        if hasattr(pipeline, 'named_steps') and 'clf' in pipeline.named_steps:
            clf = pipeline.named_steps['clf']
            clf_name = clf.__class__.__name__.lower()
            if 'random' in clf_name:
                instance.model_type = 'random_forest'
            elif 'gradient' in clf_name:
                instance.model_type = 'gradient_boosting'
            elif 'svc' in clf_name or 'svm' in clf_name:
                instance.model_type = 'svm'
            elif 'xgb' in clf_name:
                instance.model_type = 'xgboost'
            else:
                instance.model_type = clf_name

        # Standard feature names for comprehensive feature set
        # (must match Phase 3 training)
        instance.feature_names = [
            'blur', 'brightness', 'contrast', 'edge_density',
            'blue_dominance', 'reflection_pct', 'motion_blur_ratio', 'num_lane_lines'
        ]

        print(f"[✓] Model loaded: {instance.model_type}")
        return instance


# ==================== PRODUCTION CONFIGURATION ====================
@dataclass
class ProductionConfig:
    """Configuration for production deployment"""

    # Model settings
    ml_model_path: str = None
    use_ml: bool = True
    use_ensemble: bool = True  # Combine rule-based + ML
    ensemble_weight_ml: float = 0.7  # Weight for ML (0-1)

    # Performance
    batch_size: int = 32
    parallel_workers: int = 4

    # Quality thresholds
    confidence_threshold: float = 0.70  # Min confidence for ML predictions
    score_ok: float = 0.55
    score_marginal: float = 0.45

    # Monitoring
    enable_logging: bool = True
    log_dir: str = "./logs"

    # Feature extraction
    feature_set: str = "comprehensive"


# ==================== ENSEMBLE PREDICTOR ====================
class EnsembleQualityPredictor:
    """
    Combines rule-based (Phase 1/2) and ML-based (Phase 3) predictions
    for robust quality assessment
    """

    def __init__(
            self,
            ml_model_path: Optional[str] = None,
            config: Optional[ProductionConfig] = None
    ):
        self.config = config or ProductionConfig()
        self.ml_model = None

        if ml_model_path and Path(ml_model_path).exists():
            try:
                self.ml_model = SwimQualityMLModel.load(ml_model_path)
            except Exception as e:
                print(f"[⚠️] Failed to load ML model: {e}")
                self.ml_model = None
        else:
            print("[ℹ️] No ML model provided. Using rule-based only.")

    def _rule_based_score(self, features: Dict) -> float:
        """
        Compute rule-based quality score (from Phase 1/2)
        """
        # Normalize features to 0-1 scores
        blur_score = min(1.0, features.get('blur', 0) / 100.0)
        bright_score = 1.0 - abs(features.get('brightness', 135) - 135) / 135
        contrast_score = min(1.0, features.get('contrast', 0) / 25.0)
        edge_score = min(1.0, features.get('edge_density', 0) / 0.02)

        # Underwater metrics (if available)
        turbidity_score = 1.0
        if 'blue_dominance' in features:
            blue_dom = features['blue_dominance']
            turbidity_score = 1.0 if 0.9 <= blue_dom <= 1.6 else max(0.0, 1.0 - abs(blue_dom - 1.2) / 1.2)

        reflection_score = 1.0
        if 'reflection_pct' in features:
            ref = features['reflection_pct']
            reflection_score = 1.0 if ref < 0.02 else max(0.0, 1.0 - ref / 0.1)

        # Weighted combination
        weights = {
            'blur': 0.25,
            'brightness': 0.20,
            'contrast': 0.15,
            'edge': 0.10,
            'turbidity': 0.15,
            'reflection': 0.15
        }

        score = (
                weights['blur'] * blur_score +
                weights['brightness'] * bright_score +
                weights['contrast'] * contrast_score +
                weights['edge'] * edge_score +
                weights['turbidity'] * turbidity_score +
                weights['reflection'] * reflection_score
        )

        return round(score, 3)

    def predict(
            self,
            image_path: str,
            return_confidence: bool = True
    ) -> Dict:
        """
        Predict frame quality using ensemble approach

        Returns:
            Dictionary with prediction, score, confidence, and method used
        """
        # Extract features
        features = extract_features(image_path, self.config.feature_set)
        if features is None:
            return {
                'prediction': 'ERROR',
                'score': 0.0,
                'confidence': 0.0,
                'method': 'none',
                'filename': Path(image_path).name
            }

        # Rule-based score
        rule_score = self._rule_based_score(features)

        result = {
            'filename': Path(image_path).name,
            'rule_based_score': rule_score
        }

        # ML prediction
        if self.ml_model is not None and self.config.use_ml:
            try:
                # Create DataFrame for prediction
                feature_df = pd.DataFrame([features])
                ml_pred, ml_prob = self.ml_model.predict(feature_df)

                # Get confidence (probability of predicted class)
                ml_confidence = float(np.max(ml_prob[0]))
                ml_score = ml_pred[0]  # 0 or 1 (wrong or correct)

                result['ml_prediction'] = int(ml_score)
                result['ml_confidence'] = round(ml_confidence, 3)
                result['ml_probability'] = [round(float(p), 3) for p in ml_prob[0]]

                # Ensemble: combine rule-based and ML
                if self.config.use_ensemble:
                    # Convert ML binary prediction to score (0-1)
                    ml_continuous = float(ml_prob[0][1]) if len(ml_prob[0]) > 1 else float(ml_score)

                    # Weighted average
                    w_ml = self.config.ensemble_weight_ml
                    w_rule = 1 - w_ml
                    ensemble_score = w_ml * ml_continuous + w_rule * rule_score

                    result['ensemble_score'] = round(ensemble_score, 3)
                    result['method'] = 'ensemble'
                    final_score = ensemble_score
                else:
                    # ML only
                    result['method'] = 'ml_only'
                    final_score = ml_continuous

            except Exception as e:
                print(f"[⚠️] ML prediction failed: {e}. Falling back to rule-based.")
                result['method'] = 'rule_based'
                final_score = rule_score
        else:
            # Rule-based only
            result['method'] = 'rule_based'
            final_score = rule_score

        # Final prediction
        result['score'] = round(final_score, 3)

        if final_score >= self.config.score_ok:
            result['prediction'] = 'OK'
        elif final_score >= self.config.score_marginal:
            result['prediction'] = 'MARGINAL'
        else:
            result['prediction'] = 'REJECT'

        # Confidence (for ensemble, use ML confidence if available)
        if 'ml_confidence' in result:
            result['confidence'] = result['ml_confidence']
        else:
            # For rule-based, confidence is score proximity to thresholds
            result['confidence'] = min(1.0, abs(final_score - 0.5) * 2)

        return result


# ==================== BATCH INFERENCE ====================
def batch_inference(
        input_folder: str,
        output_csv: str,
        ml_model_path: Optional[str] = None,
        config: Optional[ProductionConfig] = None,
        clean_output: Optional[str] = None
) -> pd.DataFrame:
    """
    Run batch inference on folder of frames using trained ML model

    Args:
        input_folder: Folder containing frames
        output_csv: Path to save predictions
        ml_model_path: Path to trained ML model (.pkl)
        config: ProductionConfig
        clean_output: Optional folder to save OK frames
    """
    if config is None:
        config = ProductionConfig()
        config.ml_model_path = ml_model_path

    # Initialize predictor
    predictor = EnsembleQualityPredictor(ml_model_path, config)

    # Get frames
    folder = Path(input_folder)
    frames = sorted([f for f in folder.iterdir() if f.suffix.lower() in ['.jpg', '.png', '.jpeg']])

    if not frames:
        raise FileNotFoundError(f"No frames found in {input_folder}")

    print(f"\n{'=' * 70}")
    print(f"BATCH INFERENCE - PRODUCTION DEPLOYMENT")
    print(f"{'=' * 70}")
    print(f"Input:        {folder.name}")
    print(f"Total Frames: {len(frames)}")
    print(f"Model:        {predictor.ml_model.model_type if predictor.ml_model else 'Rule-based only'}")
    print(f"Method:       {'Ensemble' if config.use_ensemble else 'ML only' if config.use_ml else 'Rule-based'}")
    print(f"{'=' * 70}\n")

    # Process frames
    results = []
    start_time = time.time()

    for frame_path in tqdm(frames, desc="Predicting"):
        result = predictor.predict(str(frame_path))
        results.append(result)

        # Save clean frames
        if clean_output and result['prediction'] == 'OK':
            dest = Path(clean_output) / frame_path.name
            Path(clean_output).mkdir(parents=True, exist_ok=True)
            try:
                import shutil
                shutil.copy2(str(frame_path), str(dest))
            except Exception as e:
                print(f"[⚠️] Failed to copy {frame_path.name}: {e}")

    elapsed_time = time.time() - start_time
    fps = len(frames) / elapsed_time if elapsed_time > 0 else 0

    # Create DataFrame
    df = pd.DataFrame(results)
    df.to_csv(output_csv, index=False)

    # Summary
    ok_count = int((df['prediction'] == 'OK').sum())
    marginal_count = int((df['prediction'] == 'MARGINAL').sum())
    reject_count = int((df['prediction'] == 'REJECT').sum())

    print(f"\n{'=' * 70}")
    print(f"PREDICTION SUMMARY")
    print(f"{'=' * 70}")
    print(f"Total Frames:     {len(df)}")
    print(f"  ✓ OK:           {ok_count} ({ok_count / len(df) * 100:.1f}%)")
    print(f"  ⚠ MARGINAL:     {marginal_count} ({marginal_count / len(df) * 100:.1f}%)")
    print(f"  ✗ REJECT:       {reject_count} ({reject_count / len(df) * 100:.1f}%)")
    print(f"\nPerformance:")
    print(f"  Time:           {elapsed_time:.2f}s")
    print(f"  Speed:          {fps:.1f} frames/sec")
    print(f"  Avg Score:      {df['score'].mean():.3f}")
    if 'confidence' in df.columns:
        print(f"  Avg Confidence: {df['confidence'].mean():.3f}")
    print(f"{'=' * 70}\n")

    print(f"[✓] Results saved → {output_csv}")
    if clean_output:
        print(f"[✓] Clean frames → {clean_output}")

    return df


# ==================== PERFORMANCE MONITORING ====================
class PerformanceMonitor:
    """Track and log quality assessment performance metrics"""

    def __init__(self, log_dir: str = "./logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.metrics = []

    def log_prediction(
            self,
            filename: str,
            prediction: str,
            score: float,
            processing_time: float,
            method: str
    ):
        """Log individual prediction"""
        entry = {
            'timestamp': time.time(),
            'filename': filename,
            'prediction': prediction,
            'score': score,
            'processing_time': processing_time,
            'method': method
        }
        self.metrics.append(entry)

    def save_log(self, filename: str = "performance_log.json"):
        """Save metrics to JSON"""
        log_path = self.log_dir / filename
        with open(log_path, 'w') as f:
            json.dump(self.metrics, f, indent=2)
        print(f"[✓] Performance log saved → {log_path}")

    def generate_report(self) -> Dict:
        """Generate performance summary report"""
        if not self.metrics:
            return {}

        df = pd.DataFrame(self.metrics)

        report = {
            'total_predictions': int(len(df)),
            'avg_processing_time': round(float(df['processing_time'].mean()), 4),
            'avg_score': round(float(df['score'].mean()), 3),
            'predictions_per_second': round(1 / float(df['processing_time'].mean()), 2),
            'prediction_distribution': {k: int(v) for k, v in df['prediction'].value_counts().to_dict().items()},
            'method_distribution': {k: int(v) for k, v in df['method'].value_counts().to_dict().items()}
        }

        return report


# ==================== VALIDATION DASHBOARD ====================
def generate_validation_dashboard(
        predictions_csv: str,
        output_html: str = "validation_dashboard.html"
):
    """
    Generate interactive HTML validation dashboard

    Args:
        predictions_csv: CSV with predictions
        output_html: Output HTML file path
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import base64
    from io import BytesIO

    df = pd.read_csv(predictions_csv)

    # Create visualizations
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    # 1. Prediction Distribution
    pred_counts = df['prediction'].value_counts()
    colors = []
    for pred in pred_counts.index:
        if pred == 'OK':
            colors.append('green')
        elif pred == 'MARGINAL':
            colors.append('orange')
        else:
            colors.append('red')
    axes[0, 0].bar(pred_counts.index, pred_counts.values, color=colors)
    axes[0, 0].set_title('Prediction Distribution')
    axes[0, 0].set_ylabel('Count')

    # 2. Score Distribution
    axes[0, 1].hist(df['score'], bins=30, edgecolor='black', alpha=0.7)
    axes[0, 1].axvline(0.65, color='green', linestyle='--', label='OK threshold')
    axes[0, 1].axvline(0.45, color='orange', linestyle='--', label='Marginal threshold')
    axes[0, 1].set_title('Score Distribution')
    axes[0, 1].set_xlabel('Quality Score')
    axes[0, 1].set_ylabel('Frequency')
    axes[0, 1].legend()

    # 3. Confidence vs Score (if available)
    if 'confidence' in df.columns:
        color_map = {'OK': 'green', 'MARGINAL': 'orange', 'REJECT': 'red'}
        colors = df['prediction'].map(color_map)
        axes[1, 0].scatter(df['score'], df['confidence'], c=colors, alpha=0.6)
        axes[1, 0].set_title('Confidence vs Score')
        axes[1, 0].set_xlabel('Quality Score')
        axes[1, 0].set_ylabel('Confidence')
    else:
        axes[1, 0].text(0.5, 0.5, 'No confidence data', ha='center', va='center')
        axes[1, 0].set_title('Confidence vs Score')

    # 4. Method Distribution (if available)
    if 'method' in df.columns:
        method_counts = df['method'].value_counts()
        axes[1, 1].pie(method_counts.values, labels=method_counts.index, autopct='%1.1f%%')
        axes[1, 1].set_title('Prediction Method Distribution')
    else:
        axes[1, 1].text(0.5, 0.5, 'No method data', ha='center', va='center')
        axes[1, 1].set_title('Prediction Method Distribution')

    plt.tight_layout()

    # Save to BytesIO
    buf = BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
    plt.close()

    # Calculate stats
    ok_count = int((df['prediction'] == 'OK').sum())
    marginal_count = int((df['prediction'] == 'MARGINAL').sum())
    reject_count = int((df['prediction'] == 'REJECT').sum())

    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>SwimSensei - Validation Dashboard</title>
        <style>
            body {{
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                margin: 0;
                padding: 20px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: #333;
            }}
            .container {{
                max-width: 1400px;
                margin: 0 auto;
                background: white;
                border-radius: 15px;
                box-shadow: 0 10px 40px rgba(0,0,0,0.3);
                padding: 30px;
            }}
            h1 {{
                color: #667eea;
                text-align: center;
                margin-bottom: 10px;
            }}
            .subtitle {{
                text-align: center;
                color: #666;
                margin-bottom: 30px;
            }}
            .metrics {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }}
            .metric-card {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 20px;
                border-radius: 10px;
                text-align: center;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            }}
            .metric-value {{
                font-size: 2em;
                font-weight: bold;
                margin: 10px 0;
            }}
            .metric-label {{
                font-size: 0.9em;
                opacity: 0.9;
            }}
            .chart-container {{
                margin: 30px 0;
                text-align: center;
            }}
            img {{
                max-width: 100%;
                height: auto;
                border-radius: 10px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            }}
            .footer {{
                text-align: center;
                margin-top: 30px;
                padding-top: 20px;
                border-top: 1px solid #ddd;
                color: #666;
                font-size: 0.9em;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🏊 SwimSensei Quality Assessment Dashboard</h1>
            <p class="subtitle">Production Validation Report - Phase 4</p>

            <div class="metrics">
                <div class="metric-card">
                    <div class="metric-label">Total Frames</div>
                    <div class="metric-value">{len(df)}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">OK Frames</div>
                    <div class="metric-value">{ok_count}</div>
                    <div class="metric-label">{ok_count / len(df) * 100:.1f}%</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">Marginal Frames</div>
                    <div class="metric-value">{marginal_count}</div>
                    <div class="metric-label">{marginal_count / len(df) * 100:.1f}%</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">Reject Frames</div>
                    <div class="metric-value">{reject_count}</div>
                    <div class="metric-label">{reject_count / len(df) * 100:.1f}%</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">Avg Quality Score</div>
                    <div class="metric-value">{df['score'].mean():.3f}</div>
                </div>
                {'<div class="metric-card"><div class="metric-label">Avg Confidence</div><div class="metric-value">' + f"{df['confidence'].mean():.3f}" + '</div></div>' if 'confidence' in df.columns else ''}
            </div>

            <div class="chart-container">
                <h2>Detailed Analytics</h2>
                <img src="data:image/png;base64,{img_base64}" alt="Validation Charts">
            </div>

            <div class="footer">
                <p>Generated by SwimSensei Phase 4 Production System</p>
                <p>Powered by ML + Computer Vision Quality Assessment</p>
            </div>
        </div>
    </body>
    </html>
    """

    with open(output_html, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"[✓] Validation dashboard generated → {output_html}")
    return output_html


# ==================== VIDEO BATCH PROCESSING ====================
def process_video_directory(
        videos_dir: str,
        ml_model_path: str,
        output_dir: str,
        frame_interval: int = 30
):
    """
    Process all videos in directory: extract frames → assess quality → save reports

    Args:
        videos_dir: Directory containing video files
        ml_model_path: Path to trained ML model
        output_dir: Output directory for results
        frame_interval: Extract every Nth frame
    """
    import subprocess

    videos_path = Path(videos_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    video_files = sorted([f for f in videos_path.iterdir() if f.suffix.lower() in ['.mp4', '.avi', '.mov', '.mkv']])

    if not video_files:
        print(f"[⚠️] No video files found in {videos_dir}")
        return

    print(f"\n{'=' * 70}")
    print(f"BATCH VIDEO PROCESSING")
    print(f"{'=' * 70}")
    print(f"Videos found: {len(video_files)}")
    print(f"Frame interval: {frame_interval}")
    print(f"{'=' * 70}\n")

    all_results = {}

    for video_file in tqdm(video_files, desc="Processing videos"):
        video_name = video_file.stem
        print(f"\n[Processing] {video_name}")

        # Create output folders
        frames_dir = output_path / video_name / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)

        # Extract frames using ffmpeg (if available) or OpenCV
        try:
            # Try ffmpeg first (faster)
            cmd = [
                'ffmpeg', '-i', str(video_file),
                '-vf', f'select=not(mod(n\\,{frame_interval}))',
                '-vsync', 'vfr',
                str(frames_dir / 'frame_%04d.jpg')
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            print(f"[✓] Frames extracted using ffmpeg")
        except:
            # Fallback to OpenCV
            print(f"[ℹ️] ffmpeg not available, using OpenCV...")
            cap = cv2.VideoCapture(str(video_file))
            frame_count = 0
            saved_count = 0
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                if frame_count % frame_interval == 0:
                    cv2.imwrite(str(frames_dir / f'frame_{saved_count:04d}.jpg'), frame)
                    saved_count += 1
                frame_count += 1
            cap.release()
            print(f"[✓] Extracted {saved_count} frames using OpenCV")

        # Run quality assessment
        predictions_csv = output_path / video_name / "predictions.csv"
        clean_frames_dir = output_path / video_name / "clean_frames"

        try:
            df = batch_inference(
                input_folder=str(frames_dir),
                output_csv=str(predictions_csv),
                ml_model_path=ml_model_path,
                clean_output=str(clean_frames_dir)
            )

            # Generate dashboard
            dashboard_html = output_path / video_name / "dashboard.html"
            generate_validation_dashboard(str(predictions_csv), str(dashboard_html))

            # Store summary
            all_results[video_name] = {
                'total_frames': int(len(df)),
                'ok_frames': int((df['prediction'] == 'OK').sum()),
                'avg_score': round(float(df['score'].mean()), 3),
                'video_rating': 'GOOD' if df['score'].mean() > 0.65 else 'ACCEPTABLE' if df[
                                                                                             'score'].mean() > 0.45 else 'POOR'
            }
        except Exception as e:
            print(f"[⚠️] Error processing {video_name}: {e}")
            all_results[video_name] = {
                'total_frames': 0,
                'ok_frames': 0,
                'avg_score': 0.0,
                'video_rating': 'ERROR',
                'error': str(e)
            }

    # Save batch summary
    summary_path = output_path / "batch_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(all_results, f, indent=2)

    print(f"\n{'=' * 70}")
    print(f"BATCH PROCESSING COMPLETE")
    print(f"{'=' * 70}")
    print(f"[✓] Results saved to: {output_path}")
    print(f"[✓] Batch summary: {summary_path}")
    print(f"{'=' * 70}\n")


# ==================== CLI ENTRY POINT ====================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Phase 4: Production Deployment & Inference",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example Usage:

  # Batch inference on frames with ML model
  python 1.5.4_ml_frame_quality_assessment.py inference \\
      --input_folder ./frames \\
      --output_csv ./results.csv \\
      --ml_model ./models/random_forest/model.pkl \\
      --clean_output ./clean_frames

  # Generate validation dashboard
  python 1.5.4_ml_frame_quality_assessment.py dashboard \\
      --predictions_csv ./results.csv \\
      --output_html ./dashboard.html

  # Process entire video directory
  python 1.5.4_ml_frame_quality_assessment.py batch_videos \\
      --videos_dir ./raw_videos \\
      --ml_model ./models/random_forest/model.pkl \\
      --output_dir ./processed_results
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='Command to run')

    # Inference command
    inference_parser = subparsers.add_parser('inference', help='Run batch inference')
    inference_parser.add_argument('--input_folder', required=True, help='Folder with frames')
    inference_parser.add_argument('--output_csv', required=True, help='Output CSV path')
    inference_parser.add_argument('--ml_model', default=None, help='Path to ML model (.pkl)')
    inference_parser.add_argument('--clean_output', default=None, help='Folder to save OK frames')
    inference_parser.add_argument('--use_ensemble', action='store_true', help='Use ensemble (rule + ML)')

    # Dashboard command
    dashboard_parser = subparsers.add_parser('dashboard', help='Generate validation dashboard')
    dashboard_parser.add_argument('--predictions_csv', required=True, help='CSV with predictions')
    dashboard_parser.add_argument('--output_html', default='dashboard.html', help='Output HTML path')

    # Batch video processing
    batch_parser = subparsers.add_parser('batch_videos', help='Process video directory')
    batch_parser.add_argument('--videos_dir', required=True, help='Directory with videos')
    batch_parser.add_argument('--ml_model', required=True, help='Path to ML model')
    batch_parser.add_argument('--output_dir', required=True, help='Output directory')
    batch_parser.add_argument('--frame_interval', type=int, default=30, help='Extract every Nth frame')

    args = parser.parse_args()

    if args.command == 'inference':
        config = ProductionConfig()
        config.ml_model_path = args.ml_model
        config.use_ensemble = args.use_ensemble

        batch_inference(
            input_folder=args.input_folder,
            output_csv=args.output_csv,
            ml_model_path=args.ml_model,
            config=config,
            clean_output=args.clean_output
        )

    elif args.command == 'dashboard':
        generate_validation_dashboard(
            predictions_csv=args.predictions_csv,
            output_html=args.output_html
        )

    elif args.command == 'batch_videos':
        process_video_directory(
            videos_dir=args.videos_dir,
            ml_model_path=args.ml_model,
            output_dir=args.output_dir,
            frame_interval=args.frame_interval
        )

    else:
        parser.print_help()