"""
SwimSensei - main_temp_quality (Recursive QC Runner – Safe Version)
-------------------------------------------------------------------
Recursively scans all folders under 'vframes' and runs
1.5_frame_quality_assessment.py on each folder containing frames.

Skips QC output folders ('Correct', 'Incorrect', 'qc_reports') to prevent
self-processing loops or accidental reprocessing of generated data.
"""

import os
import shutil
import time
import pandas as pd
from pathlib import Path
from subprocess import run, CalledProcessError

# ---------- Base Paths ----------
BASE_VFRAMES = Path(r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames\vframes")
RESULTS_DIR = Path(r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\results\qc_reports")
SCRIPT_PATH = Path(__file__).parent / "1.5_frame_quality_assessment.py"

# ---------- Utility ----------
def folder_contains_images(folder: Path):
    """Return True if folder has any .jpg or .png files."""
    return any(folder.glob("*.jpg")) or any(folder.glob("*.png"))

# ---------- Core Function ----------
def run_qc_on_folder(folder_path: Path):
    """Run Frame Quality Assessment on a single folder."""
    relative_name = folder_path.relative_to(BASE_VFRAMES).as_posix().replace("/", "_")
    output_csv = RESULTS_DIR / f"frame_qc_{relative_name}.csv"
    correct_folder = folder_path / "Correct"
    incorrect_folder = folder_path / "Incorrect"

    print(f"\n🏊 Processing: {folder_path}")

    try:
        cmd = [
            "python", str(SCRIPT_PATH),
            "--input_folder", str(folder_path),
            "--output_csv", str(output_csv),
            "--clean_output", str(correct_folder)
        ]
        # Run QC script but don't stop the loop if one fails
        run(cmd, check=False)

        # Load QC results
        if not output_csv.exists():
            print(f"[⚠️] No QC CSV found for {folder_path}, skipping.")
            return

        df = pd.read_csv(output_csv)
        bad_frames = df[df["status"].isin(["REJECT", "MARGINAL"])]["frame_file"].tolist()

        incorrect_folder.mkdir(exist_ok=True)
        moved = 0
        for f in bad_frames:
            src = folder_path / f
            dst = incorrect_folder / f
            if src.exists():
                try:
                    shutil.move(src, dst)
                    moved += 1
                except PermissionError:
                    time.sleep(0.2)
                    try:
                        shutil.move(src, dst)
                        moved += 1
                    except Exception as e:
                        print(f"[⚠️] Skipped locked file: {src.name} ({e})")

        ok_count = (df["status"] == "OK").sum()
        print(f"[✓] {ok_count} OK frames → {correct_folder}")
        print(f"[⚠️] {moved} low-quality frames → {incorrect_folder}")
        print(f"[📄] QC report saved → {output_csv}")

    except CalledProcessError as e:
        print(f"[❌] QC script failed for {folder_path}: {e}")
    except Exception as ex:
        print(f"[❌] Unexpected error in {folder_path}: {ex}")

# ---------- Main Driver ----------
def main():
    print("🚀 Starting recursive Frame QC for all subfolders under vframes...")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    for folder in BASE_VFRAMES.rglob("*"):
        if not folder.is_dir():
            continue

        # 🚫 Skip generated folders to prevent infinite recursion
        if folder.name in ["Correct", "Incorrect", "qc_reports"]:
            continue

        if folder_contains_images(folder):
            run_qc_on_folder(folder)

    print("\n✅ QC completed for all valid folders!")

if __name__ == "__main__":
    main()
