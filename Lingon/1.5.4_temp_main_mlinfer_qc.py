"""
SwimSensei - Main Program for Phase 4
-------------------------------------
Runs production inference and dashboard generation using 1.5.4_ml_frame_quality_assessment.py

Features:
  - Auto-detects best model per stroke from Phase 3 results
  - Processes videos with ML quality assessment
  - Generates interactive dashboards
  - Robust error handling

Author: SwimIQ
Version: 2.0 (Updated)
"""

from pathlib import Path
import importlib.util
import pandas as pd
import json

# === Dynamic import to handle dotted filename ===
module_path = Path(__file__).parent / "1.5.4_ml_frame_quality_assessment.py"
spec = importlib.util.spec_from_file_location("ml_phase4_module", module_path)
ml_phase4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ml_phase4)

# Bring required functions into scope
batch_inference = ml_phase4.batch_inference
generate_validation_dashboard = ml_phase4.generate_validation_dashboard
process_video_directory = ml_phase4.process_video_directory
ProductionConfig = ml_phase4.ProductionConfig

# ==================== CONFIGURATION ====================
# Adjust these paths to match your setup
BASE_VIDEOS = Path(r"./videos/inputs")
BASE_PHASE3 = Path(r"./outputs_phase3")
BASE_PHASE4 = Path(r"./outputs_phase4/production_results")

#STROKES = ["breaststroke", "butterfly", "freestyle"]
STROKES = ["freestyle", "butterfly"]
FRAME_INTERVAL = 30  # Extract every Nth frame


# ==================== HELPER FUNCTIONS ====================
def auto_detect_best_models(phase3_dir: Path) -> dict:
    """
    Auto-detect best model per stroke from Phase 3 model_comparison.csv
    Falls back to defaults if files not found

    Returns:
        dict: {stroke: model_name}
    """
    best_models = {}

    for stroke in STROKES:
        comparison_csv = phase3_dir / stroke / "model_comparison.csv"

        if comparison_csv.exists():
            try:
                df = pd.read_csv(comparison_csv)
                # Find model with highest F1 score
                if 'f1_score' in df.columns:
                    # Handle both index as column name or 'model' column
                    if 'model' in df.columns:
                        best_idx = df['f1_score'].idxmax()
                        best_model = df.loc[best_idx, 'model']
                    elif 'Unnamed: 0' in df.columns:
                        best_idx = df['f1_score'].idxmax()
                        best_model = df.loc[best_idx, 'Unnamed: 0']
                    else:
                        # Model name is in index
                        best_idx = df['f1_score'].idxmax()
                        best_model = df.index[best_idx]

                    best_models[stroke] = best_model
                    print(
                        f"[✓] {stroke}: Auto-detected best model = {best_model} (F1={df.loc[best_idx, 'f1_score']:.4f})")
                else:
                    print(f"[⚠️] {stroke}: No f1_score column in comparison CSV")
                    best_models[stroke] = "random_forest"  # Default fallback
            except Exception as e:
                print(f"[⚠️] {stroke}: Failed to read comparison CSV: {e}")
                best_models[stroke] = "random_forest"  # Default fallback
        else:
            print(f"[⚠️] {stroke}: model_comparison.csv not found, using default (random_forest)")
            best_models[stroke] = "random_forest"  # Default fallback

    return best_models


def validate_paths():
    """Validate required directories exist and are set up correctly"""
    issues = []

    # Check Phase 3 output exists
    if not BASE_PHASE3.exists():
        issues.append(f"Phase 3 output directory not found: {BASE_PHASE3}")
    else:
        # Check each stroke has models
        for stroke in STROKES:
            stroke_dir = BASE_PHASE3 / stroke
            if not stroke_dir.exists():
                issues.append(f"No Phase 3 results for {stroke}: {stroke_dir}")

    # Check video directory structure
    if not BASE_VIDEOS.exists():
        issues.append(f"Video input directory not found: {BASE_VIDEOS}")
        issues.append("  → Create this directory and add videos")
        issues.append(f"  → Expected structure: {BASE_VIDEOS}/<stroke>/*.mp4")
    else:
        # Check for videos per stroke
        video_count = 0
        for stroke in STROKES:
            stroke_videos = BASE_VIDEOS / stroke
            if stroke_videos.exists():
                videos = list(stroke_videos.glob("*.mp4")) + list(stroke_videos.glob("*.avi")) + list(
                    stroke_videos.glob("*.mov"))
                if videos:
                    print(f"[✓] Found {len(videos)} videos for {stroke}")
                    video_count += len(videos)
                else:
                    print(f"[⚠️] No videos found for {stroke} in {stroke_videos}")
            else:
                print(f"[⚠️] Video subfolder missing: {stroke_videos}")

        if video_count == 0:
            issues.append("No videos found in any stroke subfolder")
            issues.append(f"  → Add videos to: {BASE_VIDEOS}/<stroke>/")

    return issues


# ==================== MAIN EXECUTION ====================
def main():
    print("\n" + "=" * 70)
    print("🚀 PHASE 4: ML INFERENCE & PRODUCTION DEPLOYMENT")
    print("=" * 70)

    # 1. Validate setup
    print("\n[1/4] Validating setup...")
    issues = validate_paths()

    if issues:
        print("\n[❌] Setup issues detected:")
        for issue in issues:
            print(f"  {issue}")
        print("\n[ℹ️] Please fix these issues before running Phase 4.")
        return

    print("[✓] All paths validated")

    # 2. Auto-detect best models
    print("\n[2/4] Auto-detecting best models from Phase 3...")
    best_models = auto_detect_best_models(BASE_PHASE3)

    print("\n[📊] Best Models Per Stroke:")
    for stroke, model in best_models.items():
        print(f"  • {stroke.capitalize():15} → {model}")

    # 3. Create output directory
    BASE_PHASE4.mkdir(parents=True, exist_ok=True)

    # 4. Process each stroke
    print("\n[3/4] Processing videos...")

    summary = {}

    for stroke in STROKES:
        model_name = best_models[stroke]

        print(f"\n{'=' * 70}")
        print(f"🔮 Processing: {stroke.upper()}")
        print(f"{'=' * 70}")

        # Check model exists
        model_path = BASE_PHASE3 / stroke / model_name / "model.pkl"
        if not model_path.exists():
            print(f"[❌] Model file not found: {model_path}")
            summary[stroke] = {"status": "ERROR", "reason": "Model file not found"}
            continue

        # Check videos exist
        stroke_videos_dir = BASE_VIDEOS / stroke
        if not stroke_videos_dir.exists():
            print(f"[⚠️] No video directory for {stroke}: {stroke_videos_dir}")
            summary[stroke] = {"status": "SKIPPED", "reason": "No video directory"}
            continue

        videos = list(stroke_videos_dir.glob("*.mp4")) + list(stroke_videos_dir.glob("*.avi")) + list(
            stroke_videos_dir.glob("*.mov"))
        if not videos:
            print(f"[⚠️] No videos found in {stroke_videos_dir}")
            summary[stroke] = {"status": "SKIPPED", "reason": "No videos found"}
            continue

        # Create output directory
        stroke_out = BASE_PHASE4 / stroke
        stroke_out.mkdir(parents=True, exist_ok=True)

        # Process videos
        try:
            process_video_directory(
                videos_dir=str(stroke_videos_dir),
                ml_model_path=str(model_path),
                output_dir=str(stroke_out),
                frame_interval=FRAME_INTERVAL,
            )

            # Load batch summary for reporting
            batch_summary_path = stroke_out / "batch_summary.json"
            if batch_summary_path.exists():
                with open(batch_summary_path, 'r') as f:
                    batch_data = json.load(f)
                    total_videos = len(batch_data)
                    total_frames = sum(v.get('total_frames', 0) for v in batch_data.values())
                    total_ok = sum(v.get('ok_frames', 0) for v in batch_data.values())

                    summary[stroke] = {
                        "status": "SUCCESS",
                        "model": model_name,
                        "videos_processed": total_videos,
                        "total_frames": total_frames,
                        "ok_frames": total_ok,
                        "ok_percentage": round(total_ok / total_frames * 100, 1) if total_frames > 0 else 0
                    }
            else:
                summary[stroke] = {"status": "COMPLETED", "model": model_name}

            print(f"\n[✓] Completed: {stroke.upper()}")
            print(f"[📁] Results: {stroke_out}")

        except Exception as e:
            print(f"\n[❌] Error processing {stroke}: {e}")
            summary[stroke] = {"status": "ERROR", "reason": str(e)}

    # 5. Final summary
    print("\n" + "=" * 70)
    print("📊 PHASE 4 SUMMARY")
    print("=" * 70)

    for stroke, data in summary.items():
        status = data.get("status", "UNKNOWN")
        print(f"\n{stroke.upper()}:")
        print(f"  Status: {status}")

        if status == "SUCCESS":
            print(f"  Model: {data['model']}")
            print(f"  Videos: {data['videos_processed']}")
            print(f"  Frames: {data['total_frames']}")
            print(f"  OK Frames: {data['ok_frames']} ({data['ok_percentage']}%)")
        elif status in ["ERROR", "SKIPPED"]:
            print(f"  Reason: {data.get('reason', 'Unknown')}")

    # Save summary
    summary_path = BASE_PHASE4 / "phase4_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\n[✓] Summary saved: {summary_path}")
    print(f"[✓] All results: {BASE_PHASE4}")
    print("\n" + "=" * 70)
    print("🎉 PHASE 4 COMPLETE!")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()