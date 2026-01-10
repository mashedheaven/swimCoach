"""
SwimSensei - 1.5 Frame Quality Assessment (Adaptive Sensor QC / Noise Handling)
-------------------------------------------------------------------------------
Evaluates extracted video frames using adaptive statistical QC filters,
tuned for underwater swimming conditions.

Metrics:
  - Blur (Laplacian variance)
  - Brightness (mean pixel intensity)
  - Contrast (RMS intensity spread)
  - Edge density (Canny edge ratio)

Implements ISSM Module 2 concept: "Simple Statistical QC Filters"
with adaptive scoring (0–1 normalized) for swimming footage.

Usage (CLI):
  python 1.5_frame_quality_assessment.py ^
      --input_folder "G:\\SwimSensei\\frames\\vframes\\freestyle" ^
      --output_csv   "G:\\SwimSensei\\results\\qc_reports\\frame_qc_freestyle.csv" ^
      --clean_output "G:\\SwimSensei\\frames\\vframes_clean\\freestyle"

Dependencies:
  pip install opencv-python pillow numpy pandas tqdm
"""

import os
import cv2
import numpy as np
import pandas as pd
from tqdm import tqdm
from pathlib import Path
import shutil

# ---------- Adaptive QC Parameters (Swimming-Tuned) ----------
BLUR_GOOD = 5.0           # underwater acceptable sharpness threshold
BRIGHT_MID = 135.0        # mid brightness for normalization
CONTRAST_GOOD = 10.0      # expected RMS contrast in pools
EDGE_GOOD = 0.001         # expected edge ratio for swimming
BRIGHT_LOW = 20.0
BRIGHT_HIGH = 250.0

# ---------- Helper Functions ----------
def assess_frame_quality(image_path: str):
    """Compute adaptive QC metrics for swimming videos."""
    img = cv2.imread(image_path)
    if img is None:
        return None, None, None, None, 0.0, "INVALID"

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Compute metrics
    blur_val = cv2.Laplacian(gray, cv2.CV_64F).var()
    bright_val = float(np.mean(gray))
    contrast_val = float(np.std(gray))
    edges = cv2.Canny(gray, 50, 150)
    edge_density = float(np.count_nonzero(edges) / edges.size)

    # Normalize metrics to [0,1]
    blur_score = min(1.0, blur_val / BLUR_GOOD)
    bright_score = 1.0 if BRIGHT_LOW <= bright_val <= BRIGHT_HIGH else max(0, 1 - abs(bright_val - BRIGHT_MID) / BRIGHT_MID)
    contrast_score = min(1.0, contrast_val / CONTRAST_GOOD)
    edge_score = min(1.0, edge_density / EDGE_GOOD)

    # Weighted average quality score
    score = round((0.4 * blur_score + 0.3 * bright_score + 0.2 * contrast_score + 0.1 * edge_score), 3)

    if score >= 0.5:
        status = "OK"
    elif score >= 0.3:
        status = "MARGINAL"
    else:
        status = "REJECT"

    return blur_val, bright_val, contrast_val, edge_density, score, status


def frame_quality_assessment(
    input_folder: str,
    output_csv: str,
    clean_output: str = None,
    move_clean: bool = False,
):
    """Run QC assessment on all frames and optionally export clean ones."""
    folder = Path(input_folder)
    frames = sorted([f for f in folder.iterdir() if f.suffix.lower() in [".jpg", ".png"]])
    if not frames:
        raise FileNotFoundError(f"No image frames found in {input_folder}")

    results = []
    if clean_output:
        Path(clean_output).mkdir(parents=True, exist_ok=True)

    for f in tqdm(frames, desc=f"Assessing {folder.name}"):
        blur, bright, contrast, edge, score, status = assess_frame_quality(str(f))
        results.append({
            "frame_file": f.name,
            "blur": round(blur or 0, 3),
            "brightness": round(bright or 0, 3),
            "contrast": round(contrast or 0, 3),
            "edge_density": round(edge or 0, 4),
            "score": score,
            "status": status
        })

        # Save good frames
        if clean_output and status == "OK":
            dest = Path(clean_output) / f.name
            try:
                if move_clean:
                    shutil.move(f, dest)
                else:
                    shutil.copy2(f, dest)
            except Exception as e:
                print(f"[⚠️] Could not move/copy {f.name}: {e}")

    df = pd.DataFrame(results)
    df.to_csv(output_csv, index=False)
    print(f"[✓] QC report saved → {output_csv}")

    # ---------- Summary Statistics ----------
    total = len(df)
    ok_count = (df["status"] == "OK").sum()
    marginal_count = (df["status"] == "MARGINAL").sum()
    reject_count = (df["status"] == "REJECT").sum()

    print(f"[Summary] Total: {total} | OK: {ok_count} | MARGINAL: {marginal_count} | REJECT: {reject_count}")
    print(f"[Averages] Blur={df['blur'].mean():.2f}, Bright={df['brightness'].mean():.1f}, Contrast={df['contrast'].mean():.1f}, Edge={df['edge_density'].mean():.4f}")

    if clean_output:
        print(f"[✓] Clean frames stored → {clean_output}")

    return output_csv


# ---------- CLI Entry ----------
if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Adaptive Frame Quality Assessment for swimming videos.")
    p.add_argument("--input_folder", required=True, help="Folder of extracted frames")
    p.add_argument("--output_csv", required=True, help="Path to save QC results")
    p.add_argument("--clean_output", default=None, help="Optional folder to save clean frames (status=OK)")
    p.add_argument("--move_clean", action="store_true", help="Move instead of copy clean frames to output folder")
    args = p.parse_args()

    frame_quality_assessment(
        input_folder=args.input_folder,
        output_csv=args.output_csv,
        clean_output=args.clean_output,
        move_clean=args.move_clean,
    )
