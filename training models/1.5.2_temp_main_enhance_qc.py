"""
SwimSensei – Main Program for Phase 2 (Enhanced QC + Dashboard + Heatmap)
--------------------------------------------------------------------------
Builds on Phase 1 outputs and generates:
  ✅ Per-stroke underwater QC (turbidity, reflection, motion, temporal stability)
  ✅ Combined summary CSV
  ✅ Dashboard + Video-Rating Heatmap
"""

import importlib.util
import sys
from pathlib import Path
import os
import json
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# --- Dynamic import for Phase 2 ---
phase2_path = Path(__file__).parent / "1.5.2_enhance_frame_quality_assessment.py"
spec = importlib.util.spec_from_file_location("phase2_enhance_frame_quality_assessment", phase2_path)
phase2_module = importlib.util.module_from_spec(spec)
sys.modules["phase2_enhance_frame_quality_assessment"] = phase2_module
spec.loader.exec_module(phase2_module)

EnhancedConfig = phase2_module.EnhancedConfig
enhanced_quality_assessment = phase2_module.enhanced_quality_assessment

# --- Dynamic import for Phase 1 (to load QualityConfig) ---
phase1_path = Path(__file__).parent / "1.5.1_frame_quality_assessment.py"
spec1 = importlib.util.spec_from_file_location("phase1_frame_quality_assessment", phase1_path)
phase1_module = importlib.util.module_from_spec(spec1)
sys.modules["phase1_frame_quality_assessment"] = phase1_module
spec1.loader.exec_module(phase1_module)

QualityConfig = phase1_module.QualityConfig


# ---------------- Configuration ----------------
BASE_PHASE1 = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\outputs_phase1"
BASE_PHASE2 = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\outputs_phase2"

STROKES = ["breaststroke", "butterfly", "freestyle"]
SUBFOLDERS = ["correct", "wrong"]
# ------------------------------------------------


def run_phase2():
    combined_summary = []

    for stroke in STROKES:
        print(f"\n{'='*75}\n🌊  Processing {stroke.upper()} (Phase-2 Enhanced QC)\n{'='*75}")

        stroke_input = Path(BASE_PHASE1) / stroke
        stroke_output = Path(BASE_PHASE2) / stroke
        stroke_output.mkdir(parents=True, exist_ok=True)

        # ---- Load calibrated config from Phase-1 ----
        calib_file = stroke_input / f"{stroke}_calibrated_config.yaml"
        if calib_file.exists():
            base_config = QualityConfig.from_yaml(str(calib_file))
            print(f"[✓] Loaded Phase-1 config → {calib_file}")
        else:
            print(f"[⚠️] No calibrated config found for {stroke}, using defaults.")
            base_config = QualityConfig()

        # ---- Initialize Phase-2 config ----
        enh_config = EnhancedConfig(
            blur_threshold=base_config.blur_good,
            brightness_optimal=base_config.bright_optimal,
            contrast_threshold=base_config.contrast_good,
            edge_threshold=base_config.edge_good
        )

        # ---- Run QC for both subfolders ----
        for sub in SUBFOLDERS:
            clean_input = stroke_input / sub / "clean_frames"
            if not clean_input.exists():
                print(f"[⚠️] Missing: {clean_input}")
                continue

            out_dir = stroke_output / sub
            out_dir.mkdir(parents=True, exist_ok=True)
            out_csv = out_dir / "enhanced_qc.csv"

            print(f"\n[▶] Enhanced QC → {stroke}/{sub}")
            enhanced_quality_assessment(
                input_folder=str(clean_input),
                output_csv=str(out_csv),
                config=enh_config,
                parallel=True,
                temporal_analysis=True,
                save_video_summary=True
            )

            # Load summary JSON for aggregation
            summary_file = next(out_dir.glob("*video_summary.json"), None)
            if summary_file:
                with open(summary_file, "r") as f:
                    data = json.load(f)
                    data.update({"stroke": stroke, "subset": sub})
                    combined_summary.append(data)
                    print(f"[✓] Added summary for {stroke}/{sub}")

    # ---- Combined Summary ----
    if not combined_summary:
        print("\n[⚠️] No summaries found — dashboard not created.")
        return

    df = pd.DataFrame(combined_summary)
    combined_csv = Path(BASE_PHASE2) / "phase2_combined_summary.csv"
    df.to_csv(combined_csv, index=False)
    print(f"\n[✓] Combined summary CSV → {combined_csv}")

    # ---- Dashboard with Heatmap ----
    dashboard_path = Path(BASE_PHASE2) / "phase2_summary.html"
    generate_dashboard(df, dashboard_path)
    print(f"[✓] Combined dashboard generated → {dashboard_path}")


# ---------------------------------------------------------------------
def generate_dashboard(df: pd.DataFrame, output_html: Path):
    """Generate comparative dashboard + video rating heatmap."""
    plt.style.use("seaborn-v0_8")
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    # 1️⃣ Mean Frame Score by Stroke/Subset
    df.groupby(["stroke", "subset"])["mean_frame_score"].mean().unstack().plot.bar(
        ax=axes[0, 0], title="Mean Frame Quality Score", rot=0
    )

    # 2️⃣ Video Quality Score by Stroke
    df.groupby("stroke")["video_quality_score"].mean().plot.bar(
        ax=axes[0, 1], color="skyblue", title="Overall Video Quality (Composite)"
    )

    # 3️⃣ Temporal Stability
    df.groupby("stroke")["temporal_stability"].mean().plot.bar(
        ax=axes[1, 0], color="lightgreen", title="Temporal Stability (1 = Stable)"
    )

    # 4️⃣ OK Frame Percentage
    df.groupby(["stroke", "subset"])["ok_percentage"].mean().unstack().plot.bar(
        ax=axes[1, 1], color=["lightcoral", "gold"], title="OK % per Stroke/Subset", rot=0
    )

    plt.tight_layout()
    chart_img = output_html.with_suffix(".png")
    plt.savefig(chart_img, dpi=150)
    plt.close(fig)

    # -----------------------------------------------------------------
    # 🎨 Video Rating Heatmap
    rating_map = {"EXCELLENT": 4, "GOOD": 3, "ACCEPTABLE": 2, "POOR": 1}
    heat_data = (
        df.pivot(index="stroke", columns="subset", values="video_rating")
        .replace(rating_map)
        .fillna(0)
    )
    plt.figure(figsize=(6, 3))
    sns.heatmap(
        heat_data,
        annot=df.pivot(index="stroke", columns="subset", values="video_rating"),
        fmt="",
        cmap="YlGnBu",
        cbar=False,
        linewidths=0.5,
        annot_kws={"fontsize": 11, "fontweight": "bold"},
    )
    plt.title("Video Rating Heatmap (EXCELLENT → POOR)")
    heat_img = output_html.with_name("phase2_heatmap.png")
    plt.tight_layout()
    plt.savefig(heat_img, dpi=150)
    plt.close()

    # -----------------------------------------------------------------
    # Embed both charts into HTML
    html = f"""
    <html>
    <head><title>SwimSensei – Phase 2 Combined Dashboard</title></head>
    <body style="font-family:Segoe UI;background:#f5f5f5;padding:20px;">
      <h1 style="text-align:center;">🏊 SwimSensei Phase 2 Quality Summary</h1>
      <p style="text-align:center;color:#666;">Comparison of underwater quality across all strokes</p>
      <img src="{chart_img.name}" style="width:100%;border-radius:10px;box-shadow:0 0 10px rgba(0,0,0,0.2);margin-bottom:20px;">
      <h2 style="text-align:center;color:#333;">📊 Video Rating Heatmap</h2>
      <p style="text-align:center;color:#777;">Qualitative overview of dataset health (EXCELLENT → POOR)</p>
      <img src="{heat_img.name}" style="display:block;margin:auto;border-radius:10px;box-shadow:0 0 10px rgba(0,0,0,0.2);">
      <p style="text-align:center;color:#999;font-size:0.9em;margin-top:20px;">Generated automatically from Phase 2 outputs.</p>
    </body></html>
    """
    output_html.write_text(html, encoding="utf-8")


# ---------------------------------------------------------------------
if __name__ == "__main__":
    run_phase2()
