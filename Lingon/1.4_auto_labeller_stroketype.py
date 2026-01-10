"""
SwimSensei - 1.4 Auto-Labeller (Stroke Type via CLIP, Robust, Optimized)
-----------------------------------------------------------------------
Automatically assigns stroke type to each .mp4 video in a folder
using CLIP zero-shot with:
  • richer prompts
  • more diverse frame sampling (num_frames=24, oversample=80)
  • filename prior enabled by default
  • relaxed confidence threshold (0.45)
  • higher-resolution CLIP model (ViT-B/16)
  • optional auto-create of result folders

Usage (CLI):
  python 1.4_auto_labeller_stroketype.py ^
    --input_folder "G:\\...\\videos\\inputs" ^
    --output_csv   "G:\\...\\results\\auto_labels_clip.csv"

Dependencies:
  pip install torch torchvision torchaudio
  pip install git+https://github.com/openai/CLIP.git
  pip install opencv-python pillow tqdm
"""

from pathlib import Path
import os, csv, cv2, numpy as np, torch, clip
from PIL import Image
from tqdm import tqdm
from typing import Optional

# ---------- Prompt ensemble per label ----------
PROMPTS = {
    "freestyle": [
        "front crawl swimming with alternating arms, body rolling and flutter kick, face turned sideways to breathe",
        "freestyle front crawl swimmer extending one arm forward while the other recovers over the water",
        "freestyle swimming with rhythmic side breathing and straight streamlined body"
    ],
    "breaststroke": [
        "breaststroke swimming with frog kick and both arms sweeping together in front of the chest",
        "breaststroke technique, head above water, simultaneous arm pull and glide phase",
        "swimmer performing breaststroke with symmetrical arm and leg movements"
    ],
    "butterfly": [
        "butterfly swimming with both arms moving together over water and dolphin kick motion",
        "butterfly stroke showing body undulation and two arm recovery over the surface",
        "swimmer performing butterfly stroke with symmetric arm pull and dolphin-like kick"
    ],
}


# ---------- Frame sampling helpers ----------
def _sharpness_score(bgr) -> float:
    """Variance of Laplacian (focus measure). Higher = sharper."""
    return cv2.Laplacian(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()


def sample_best_frames(video_path: str, num_frames: int = 24, oversample: int = 80):
    """Uniformly oversample frames, keep the top-k sharpest."""
    cap = cv2.VideoCapture(video_path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    if total == 0:
        cap.release()
        return []

    step = max(total // oversample, 1)
    candidates = []
    for idx in range(0, total, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret:
            break
        s = _sharpness_score(frame)
        candidates.append((s, frame))
    cap.release()

    if not candidates:
        return []

    candidates.sort(key=lambda x: x[0], reverse=True)
    chosen = [Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
              for _, fr in candidates[:num_frames]]
    return chosen


# ---------- Text feature builder ----------
@torch.no_grad()
def build_text_features(model, device):
    labels = list(PROMPTS.keys())
    all_prompts = sum([PROMPTS[l] for l in labels], [])
    text_tokens = clip.tokenize(all_prompts).to(device)
    text_feats = model.encode_text(text_tokens)
    text_feats = text_feats / text_feats.norm(dim=-1, keepdim=True)

    class_feats = []
    start = 0
    for l in labels:
        k = len(PROMPTS[l])
        avg = text_feats[start:start+k].mean(dim=0)
        avg = avg / avg.norm()
        class_feats.append(avg)
        start += k
    class_feats = torch.stack(class_feats, dim=0)
    return labels, class_feats


def filename_prior(filename: str, labels: list[str]) -> np.ndarray:
    """Tiny bias (+0.05) if stroke keyword appears in filename."""
    name = filename.lower()
    bias = np.zeros(len(labels), dtype=np.float32)
    if "freestyle" in name: bias[labels.index("freestyle")] += 0.05
    if "breaststroke" in name: bias[labels.index("breaststroke")] += 0.05
    if "butterfly" in name: bias[labels.index("butterfly")] += 0.05
    return bias


# ---------- Core classification ----------
@torch.no_grad()
def classify_video_clip_robust(
    video_path: str,
    model,
    preprocess,
    class_feats: torch.Tensor,
    labels: list[str],
    device: str,
    num_frames: int = 24,
    oversample: int = 80,
    conf_threshold: float = 0.45,
    fname_for_prior: Optional[str] = None,
    use_filename_prior: bool = True,
):
    """Return (label, confidence)."""
    frames = sample_best_frames(video_path, num_frames=num_frames, oversample=oversample)
    if not frames:
        return "unknown", 0.0

    scores = torch.zeros(len(labels), device=device)
    for img in frames:
        img_in = preprocess(img).unsqueeze(0).to(device)
        img_feat = model.encode_image(img_in)
        img_feat = img_feat / img_feat.norm(dim=-1, keepdim=True)
        logits = (100.0 * img_feat @ class_feats.T).softmax(dim=-1).squeeze(0)
        scores = torch.maximum(scores, logits)  # use max pooling

    avg_scores = scores / scores.sum()  # normalize again

    if use_filename_prior and fname_for_prior:
        bias = torch.tensor(filename_prior(fname_for_prior, labels), device=device)
        avg_scores = torch.clamp(avg_scores + bias, 0, 1)

    best_idx = int(torch.argmax(avg_scores).item())
    best_label = labels[best_idx]
    confidence = float(avg_scores[best_idx].item())

    if confidence < conf_threshold:
        return "uncertain", confidence
    return best_label, confidence


# ---------- Public API ----------
def auto_label_stroke_type(
    input_folder: str,
    output_csv: Optional[str] = None,
    num_frames: int = 24,
    oversample: int = 80,
    conf_threshold: float = 0.45,
    use_filename_prior: bool = True,
    device: Optional[str] = None,
):
    """Auto-label all .mp4 videos in a folder with stroke type."""
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    print(f"🧠 Using device: {device}")
    model, preprocess = clip.load("ViT-B/16", device=device)  # higher resolution model
    labels, class_feats = build_text_features(model, device)

    folder = Path(input_folder)
    videos = [v for v in folder.iterdir() if v.suffix.lower() == ".mp4"]
    if not videos:
        raise FileNotFoundError(f"No .mp4 files found in: {input_folder}")

    if output_csv is None:
        output_csv = folder / "auto_labels_clip.csv"

    os.makedirs(os.path.dirname(output_csv), exist_ok=True)

    results = []
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["video_file", "label", "confidence", "method"])
        for v in tqdm(videos, desc="Auto-labelling videos"):
            label, conf = classify_video_clip_robust(
                str(v), model, preprocess, class_feats, labels, device,
                num_frames, oversample, conf_threshold, v.name, use_filename_prior
            )
            results.append((v.name, label, conf))
            w.writerow([v.name, label, round(conf, 4), "CLIP-robust"])

    # simple summary
    n = len(results)
    avg_conf = sum(r[2] for r in results) / n
    counts = {l: sum(1 for r in results if r[1] == l) for l in set(r[1] for r in results)}
    print(f"[✓] Auto-labelling complete → {output_csv}")
    print(f"Summary: {n} videos processed | avg confidence {avg_conf:.3f}")
    for k, v in counts.items():
        print(f"  {k:12s}: {v}")

    return str(output_csv)


# ---------- CLI entry ----------
if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Auto-label swim stroke type using CLIP (robust optimized).")
    p.add_argument("--input_folder", required=True)
    p.add_argument("--output_csv", default=None)
    p.add_argument("--num_frames", type=int, default=24)
    p.add_argument("--oversample", type=int, default=80)
    p.add_argument("--conf_threshold", type=float, default=0.45)
    p.add_argument("--use_filename_prior", action="store_true")
    p.add_argument("--device", default=None)
    args = p.parse_args()

    auto_label_stroke_type(
        input_folder=args.input_folder,
        output_csv=args.output_csv,
        num_frames=args.num_frames,
        oversample=args.oversample,
        conf_threshold=args.conf_threshold,
        use_filename_prior=args.use_filename_prior,
        device=args.device,
    )
