"""
SwimSensei - Main Program for Phase 1
-------------------------------------
Core Frame Quality Assessment with per-stroke auto-calibration.

This program:
  ✅ Auto-calibrates quality thresholds (blur, brightness, contrast, edges)
     separately for each swimming stroke.
  ✅ Processes both 'correct' and 'wrong' subfolders using calibrated config.
  ✅ Generates CSV reports + clean_frames/ folders.
  ✅ Keeps labeled dataset intact (safe for Phase-3 ML use).

Author: AI/ML Engineer & Architect
Version: 2.1 (Adaptive Calibration)
"""

import importlib.util
import sys
from pathlib import Path
import random

phase1_path = Path(__file__).parent / "1.5.1_frame_quality_assessment.py"
spec = importlib.util.spec_from_file_location("phase1_frame_quality_assessment", phase1_path)
phase1_module = importlib.util.module_from_spec(spec)
sys.modules["phase1_frame_quality_assessment"] = phase1_module
spec.loader.exec_module(phase1_module)

QualityConfig = phase1_module.QualityConfig
frame_quality_assessment = phase1_module.frame_quality_assessment

# ---------------- Configuration ----------------
BASE_INPUT = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames"
BASE_OUTPUT = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\outputs_phase1"

STROKES = ["breaststroke", "butterfly", "freestyle"]
SUBFOLDERS = ["correct", "wrong"]
CALIBRATION_SAMPLE_SIZE = 120   # adjust depending on available frames
# ------------------------------------------------


def collect_sample_frames(stroke_folder: Path, max_samples: int = 120):
    """Collect a random subset of frames from both subfolders for calibration."""
    frames = []
    for sub in SUBFOLDERS:
        folder = stroke_folder / sub
        if not folder.exists():
            continue
        all_imgs = [f for f in folder.iterdir() if f.suffix.lower() in [".jpg", ".png", ".jpeg"]]
        frames.extend(all_imgs)
    random.shuffle(frames)
    return frames[:min(len(frames), max_samples)]


def main():
    for stroke in STROKES:
        print(f"\n{'='*75}\n🏊  Processing {stroke.upper()} (Phase-1 Core QC)\n{'='*75}")

        stroke_input = Path(BASE_INPUT) / stroke
        stroke_output = Path(BASE_OUTPUT) / stroke
        stroke_output.mkdir(parents=True, exist_ok=True)

        # ---------- Step 1: Auto-calibrate thresholds ----------
        sample_frames = collect_sample_frames(stroke_input, CALIBRATION_SAMPLE_SIZE)
        if not sample_frames:
            print(f"[⚠️] No frames found for {stroke}. Skipping...")
            continue

        print(f"[Calibration] Using {len(sample_frames)} sample frames for {stroke} ...")
        config = QualityConfig.from_calibration(sample_frames)
        calib_path = stroke_output / f"{stroke}_calibrated_config.yaml"
        config.to_yaml(str(calib_path))
        print(f"[✓] Saved calibrated config → {calib_path}")

        # ---------- Step 2: Run QC for both subfolders ----------
        for sub in SUBFOLDERS:
            input_folder = stroke_input / sub
            if not input_folder.exists():
                print(f"[⚠️] Missing: {input_folder}")
                continue

            output_dir = stroke_output / sub
            output_dir.mkdir(parents=True, exist_ok=True)

            output_csv = output_dir / f"{stroke}_{sub}_qc.csv"
            clean_output = output_dir / "clean_frames"
            clean_output.mkdir(parents=True, exist_ok=True)

            print(f"\n[▶] Running QC → {stroke}/{sub}")
            frame_quality_assessment(
                input_folder=str(input_folder),
                output_csv=str(output_csv),
                config=config,
                clean_output=str(clean_output),
                move_clean=False
            )

            print(f"[✓] QC complete: {stroke}/{sub} → {output_csv}")

    print("\n✅ All strokes processed successfully.")


if __name__ == "__main__":
    main()
