from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).resolve().parent

# Data directories
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
KEYPOINTS_DIR = PROCESSED_DIR / "keypoints"
DATASET_DIR = PROCESSED_DIR / "dataset"

# Static / output directories
STATIC_DIR = PROJECT_ROOT / "static"
FEEDBACK_FRAMES_DIR = STATIC_DIR / "feedback_frames"

# Model directory
MODEL_DIR = PROJECT_ROOT / "models" / "pretrained-models"

# Ensure all directories exist
for dir_path in [
    DATA_DIR, RAW_DATA_DIR, PROCESSED_DIR, KEYPOINTS_DIR, DATASET_DIR,
    STATIC_DIR, FEEDBACK_FRAMES_DIR, MODEL_DIR
]:
    dir_path.mkdir(parents=True, exist_ok=True)
