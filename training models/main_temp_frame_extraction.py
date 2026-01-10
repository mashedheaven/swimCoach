"""
SwimSensei - Temporary Main for Frame Extraction (Custom Routing)
-----------------------------------------------------------------
Routes frames by stroke into specific, hard-coded output folders.

Mapping (as requested):
- butterfly   → ...\frames\vframes\breaststroke
- freestyle   → ...\frames\vframes\freestyle
- breaststroke→ ...\frames\vframes\breaststroke
"""

import importlib.util
import sys
from pathlib import Path

 #--- dynamic import of 1.2-frame_extractor.py ---
module_path = Path(__file__).parent / "1.2-frame_extractor.py"
spec = importlib.util.spec_from_file_location("frame_extractor", module_path)
frame_extractor = importlib.util.module_from_spec(spec)
sys.modules["frame_extractor"] = frame_extractor
spec.loader.exec_module(frame_extractor)

extract_frames = frame_extractor.extract_frames

# ------------ INPUTS (hard-coded list of videos to process) ---------------
INPUT_FOLDER = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\videos\inputs"
VIDEO_FILES = [
#"How_to_swim_Breaststroke_edited.mp4"
   "Butterfly_edited.mp4",
   "Butterfly_Swimming_Technique_Stroke_edited.mp4",
    "Learn_to_Swim_Breaststroke_Part1_edited.mp4",
    "Freestyle_Breathing_How_to_breathe_while_swimming_edited.mp4",
    "Smooth_swimming_step_by_step_Freestyle_edited.mp4",
    "Learn_To_Swim_Butterfly_The_Butterfly_Swim_Technique_edited.mp4",
   "The_Secret_to_Perfect_Breaststroke_Technique_edited.mp4",
   "How_to_Swim_Freestyle_Hand_Entry_edited.mp4",
   "How_to_Breathe_Whilst_Swimming_Freestyle_Swim_Technique_edited.mp4",
]

# ------------ ROUTING (exact paths you requested) -------------------------
ROUTE = {
    "butterfly":  r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames\vframes\breaststroke",
    "freestyle":  r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames\vframes\freestyle",
    "breaststroke": r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames\vframes\breaststroke",
}
UNKNOWN_ROUTE = r"G:\My Drive\MTech\Course material\Semester 2\SemProject\SwimIQ\frames\vframes\unknown"

FRAME_RATE = 5  # silent extraction rate (fps)


def infer_label_from_filename(filename: str) -> str:
    name = filename.lower()
    if "freestyle" in name:    return "freestyle"
    if "breaststroke" in name: return "breaststroke"
    if "butterfly" in name:    return "butterfly"
    return "unknown"


def main():
    input_dir = Path(INPUT_FOLDER)

    print("\n🎬 SwimSensei: Frame Extraction (Silent)")
    print(f"📁 Input : {INPUT_FOLDER}")
    print(f"🎞️ Rate  : {FRAME_RATE} fps\n")

    for fname in VIDEO_FILES:
        src = input_dir / fname
        if not src.exists():
            print(f"[⚠️] Missing file, skipped: {src}")
            continue

        label = infer_label_from_filename(fname)
        base_out = Path(ROUTE.get(label, UNKNOWN_ROUTE))
        # put each video in its own subfolder under the routed base
        out_dir = base_out / Path(fname).stem
        out_dir.mkdir(parents=True, exist_ok=True)

        try:
            saved = extract_frames(
                video_path=str(src),
                output_dir=str(out_dir),
                frame_rate=FRAME_RATE,
                show_progress=False  # silent
            )
            print(f"[✓] {fname}: {saved} frames → {out_dir}")
        except Exception as e:
            print(f"[✗] {fname}: {e}")

    print("\n✅ Completed.")


if __name__ == "__main__":
    main()
