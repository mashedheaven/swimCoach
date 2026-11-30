"""
Video-level evaluation of the deployed stroke ensemble on held-out clips
=======================================================================

The report's accuracies (GB 98 %, SVM 97.7 % …) come from a random 80/20 split of
*windows*. Windows from the same video then sit in both train and test, so the
score mostly measures how well the models recognise a video they've already seen.
This script measures what a user experiences: run the full backend pipeline
(10 fps → MediaPipe → 1.5 s windows → 5-model weighted vote) on whole videos the
models never saw (supporting-files/test-videos) and report per-video accuracy.

Run:  backend/venv/bin/python models/evaluate_on_test_videos.py [folder]
Labels are taken from the file name (must contain freestyle / breast / butterfly).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from services.swimcoach import AnalysisError, get_coach  # noqa: E402


def label_from_name(name: str):
    n = name.lower()
    for key, label in (("butter", "butterfly"), ("brea", "breaststroke"), ("free", "freestyle")):
        if key in n:
            return label
    return None


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "supporting-files" / "test-videos"
    coach = get_coach()
    rows, correct, total = [], 0, 0
    per_model = {}
    for video in sorted(folder.glob("*.mp4")):
        truth = label_from_name(video.name)
        if not truth:
            continue
        frames, times, quality, meta = coach.sample_frames(str(video))
        kps = coach.extract_poses(frames, quality)
        agg = coach.aggregator.aggregate_keypoints(kps, return_windows=True)
        if agg["status"] != "success":
            rows.append((video.name, truth, "— (no pose)", "", ""))
            continue
        clf = coach.classifier.predict_windows(agg["windows"])
        ok = clf["stroke"] == truth
        total += 1
        correct += ok
        for m in clf["models"]:
            if m["available"]:
                per_model.setdefault(m["key"], 0)
                per_model[m["key"]] += m["prediction"] == truth
        rows.append((video.name, truth, clf["stroke"], f"{clf['confidence']:.2f}", "✓" if ok else "✗"))

    print(f"\n{'video':32s} {'truth':13s} {'predicted':13s} conf  ok")
    for r in rows:
        print(f"{r[0]:32s} {r[1]:13s} {r[2]:13s} {r[3]:5s} {r[4]}")
    if total:
        print(f"\nEnsemble video-level accuracy: {correct}/{total} = {correct / total:.0%}")
        print("Per model:", ", ".join(f"{k} {v}/{total}" for k, v in per_model.items()))


if __name__ == "__main__":
    import os
    try:
        main()
    except AnalysisError as e:
        print("Error:", e)
    sys.stdout.flush()
    os._exit(0)  # MediaPipe/TensorFlow threads can hang normal interpreter shutdown
