"""
Temporary Main - CLIP Auto-Labeller for Stroke Type
---------------------------------------------------
Runs the parameterized auto_labeller_stroketype module for local testing.

Academic Mapping:
    - PRMLS: Weakly-supervised data labelling (feature identification)
    - ISSM: Sense-making from sensory signals (semantic mapping)
"""

import importlib.util
import sys
from pathlib import Path

# ---------------------------------------------------------------
# 🧠 Dynamic import for "1.4_auto_labeller_stroketype.py"
# (keeps filename versioning intact but allows clean import)
# ---------------------------------------------------------------
module_path = Path(__file__).parent / "1.4_auto_labeller_stroketype.py"
spec = importlib.util.spec_from_file_location("auto_labeller_stroketype", module_path)
auto_labeller_stroketype = importlib.util.module_from_spec(spec)
sys.modules["auto_labeller_stroketype"] = auto_labeller_stroketype
spec.loader.exec_module(auto_labeller_stroketype)

auto_label_stroke_type = auto_labeller_stroketype.auto_label_stroke_type


# ---------------------------------------------------------------
# 🧩 MAIN TEST FUNCTION
# ---------------------------------------------------------------
def main():
    # ---- Configuration Section ----
    input_folder = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\videos\inputs"
    output_csv   = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\videos\inputs\auto_labels_clip.csv"

    num_frames        = 16       # number of sharp frames aggregated per video
    oversample        = 40       # how many frames sampled before sharpness filtering
    conf_threshold    = 0.60     # below this -> 'uncertain'
    use_filename_prior = True    # adds small bias if filename contains stroke name
    device            = None     # auto-detect (cuda if available)

    # ---- Execution ----
    print("\n🏊‍♀️ Running CLIP Auto-Labeller (Stroke Type, Robust)...\n")
    result_csv = auto_label_stroke_type(
        input_folder=input_folder,
        output_csv=output_csv,
        num_frames=num_frames,
        oversample=oversample,
        conf_threshold=conf_threshold,
        use_filename_prior=use_filename_prior,
        device=device
    )

    print(f"\n✅ Auto-labelling complete.\nOutput stored at:\n{result_csv}")


# ---------------------------------------------------------------
if __name__ == "__main__":
    main()
