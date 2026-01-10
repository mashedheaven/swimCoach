"""
SwimSensei – Main Program for Phase 3 (ML Training)
---------------------------------------------------
Trains per-stroke models using the labeled folders:
  frames/<stroke>/{correct,wrong}

Outputs:
  outputs_phase3/<stroke>/model_comparison.csv
  outputs_phase3/phase3_all_models_summary.csv  (aggregated)
"""

import importlib.util
import sys
from pathlib import Path
import pandas as pd

# -------- Paths (edit if needed) --------
BASE_FRAMES = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames"
BASE_OUT    = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\outputs_phase3"
STROKES     = ["breaststroke", "butterfly", "freestyle"]

# Training options
FEATURE_SET = "comprehensive"              # "basic" | "comprehensive" | "advanced"
MODELS      = ["random_forest", "gradient_boosting", "svm"]  # add "xgboost" if XGBoost is installed
TEST_SIZE   = 0.2
INCLUDE_MARGINAL = False                   # set True if you also have a "marginal" class
# ----------------------------------------


# --- Dynamic import for Phase 3 module (filename has dots) ---
phase3_path = Path(__file__).parent / "1.5.3_mlmodel_label_frame_quality_assessment.py"
spec = importlib.util.spec_from_file_location("phase3_ml", phase3_path)
phase3_module = importlib.util.module_from_spec(spec)
sys.modules["phase3_ml"] = phase3_module
spec.loader.exec_module(phase3_module)

train_ml_pipeline = phase3_module.train_ml_pipeline


def train_per_stroke():
    Path(BASE_OUT).mkdir(parents=True, exist_ok=True)
    summary_rows = []

    for stroke in STROKES:
        print(f"\n{'='*70}\n🤖 Training models for: {stroke.upper()}\n{'='*70}")
        labeled_data_folder = str(Path(BASE_FRAMES) / stroke)   # expects correct/ and wrong/ inside
        output_dir          = str(Path(BASE_OUT) / stroke)
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        # Sanity check: must have correct/ and wrong/
        missing = []
        for sub in ["correct", "wrong"]:
            if not (Path(labeled_data_folder) / sub).exists():
                missing.append(sub)
        if missing:
            print(f"[⚠] Skipping {stroke}: missing subfolders {missing} in {labeled_data_folder}")
            continue

        # Train & evaluate
        train_ml_pipeline(
            labeled_data_folder=labeled_data_folder,
            output_dir=output_dir,
            feature_set=FEATURE_SET,
            models=MODELS,
            test_size=TEST_SIZE,
            include_marginal=INCLUDE_MARGINAL
        )

        # Pull back the per-stroke comparison CSV
        comp_csv = Path(output_dir) / "model_comparison.csv"
        if comp_csv.exists():
            df = pd.read_csv(comp_csv)
            df.insert(0, "stroke", stroke)
            summary_rows.append(df)
            print(f"[✓] Added {comp_csv} to global summary.")
        else:
            print(f"[⚠] model_comparison.csv not found for {stroke}.")

    # Aggregate all strokes into one summary CSV
    if summary_rows:
        all_df = pd.concat(summary_rows, ignore_index=True)
        agg_csv = Path(BASE_OUT) / "phase3_all_models_summary.csv"
        all_df.to_csv(agg_csv, index=False)
        print(f"\n[🏁] Global summary saved → {agg_csv}")
        # Show the best model per stroke (by F1)
        try:
            best = all_df.sort_values(["stroke", "f1_score"], ascending=[True, False]).groupby("stroke").head(1)
            print("\n[🏆] Best model per stroke (by F1):")
            print(best[["stroke", "Unnamed: 0", "f1_score", "accuracy", "precision", "recall"]])
        except Exception:
            pass
    else:
        print("\n[ℹ] No per-stroke CSVs gathered; check earlier warnings.")


if __name__ == "__main__":
    train_per_stroke()
