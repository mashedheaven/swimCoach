from pathlib import Path
import os

# Project root
PROJECT_ROOT = Path(__file__).resolve().parent

# Data directories
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
KEYPOINTS_DIR = PROCESSED_DIR / "keypoints"
DATASET_DIR = PROCESSED_DIR / "dataset"
DATASETS_DIR = DATA_DIR / "datasets"          # curated training data shipped with the repo

# Static / output directories
STATIC_DIR = PROJECT_ROOT / "static"
FEEDBACK_FRAMES_DIR = STATIC_DIR / "feedback_frames"
UPLOAD_DIR = PROJECT_ROOT / "backend" / "uploads"

# Drill demo videos: first folder that exists wins when serving a file
DRILL_VIDEO_DIRS = [
    PROJECT_ROOT / "backend" / "videos" / "drills",
    PROJECT_ROOT / "supporting-files" / "drills",
    PROJECT_ROOT / "web-client" / "public" / "drills",
]


def _resolve_model_dir() -> Path:
    """Trained artefacts live in models/ (older code expected models/pretrained-models/).

    SWIMSENSEI_MODEL_DIR overrides; otherwise pick the first folder that actually
    contains the scaler produced by the training script.
    """
    env = os.environ.get("SWIMSENSEI_MODEL_DIR")
    candidates = [Path(env)] if env else []
    candidates += [PROJECT_ROOT / "models", PROJECT_ROOT / "models" / "pretrained-models"]
    for c in candidates:
        if (c / "scaler.pkl").exists():
            return c
    return PROJECT_ROOT / "models"


MODEL_DIR = _resolve_model_dir()
REFERENCE_PROFILES = PROJECT_ROOT / "models" / "reference_profiles.json"
ANOMALY_MODELS = PROJECT_ROOT / "models" / "anomaly_models.pkl"
STROKE_CLIP_PROBE = PROJECT_ROOT / "models" / "stroke_clip_v2.json"   # v2 stroke classifier head
USE_CLIP = os.environ.get("SWIMSENSEI_USE_CLIP", "1") == "1"
STROKE_VIDEO_HEADS = PROJECT_ROOT / "models" / "stroke_video_v3.json"  # v3 stroke classifier heads (VideoMAE)
USE_VIDEO = os.environ.get("SWIMSENSEI_USE_VIDEO", "1") == "1"
STROKE_WRIST_MODEL = PROJECT_ROOT / "models" / "stroke_wrist_v1.joblib"  # stroke style from watch motion
MOTION_DIR = UPLOAD_DIR / "motion"   # watch accelerometer/gyroscope recordings, one .npz per swim

# Analysis settings (kept identical to the training pipeline)
ANALYSIS_FPS = 10            # frames sampled per second (training frames were ~10 fps)
WINDOW_SEC = 1.5             # temporal window length
WINDOW_OVERLAP = 0.67        # window overlap
MAX_ANALYSIS_SECONDS = 60    # cap processing time for long uploads

# Ensure all directories exist
for dir_path in [
    DATA_DIR, PROCESSED_DIR, KEYPOINTS_DIR, DATASET_DIR,
    STATIC_DIR, FEEDBACK_FRAMES_DIR, UPLOAD_DIR,
]:
    dir_path.mkdir(parents=True, exist_ok=True)
