"""Collect job outputs into one folder: text as is, screenshots as small JPEGs."""
import os, shutil, sys
from PIL import Image
src, dst = sys.argv[1:3]
for d, _, fs in os.walk(src):
    for f in fs:
        p = os.path.join(d, f); q = os.path.join(dst, os.path.relpath(p, src)); os.makedirs(os.path.dirname(q), exist_ok=True)
        try:
            if f.lower().endswith(".png"):
                im = Image.open(p).convert("RGB"); im.thumbnail((1100, 1100)); im.save(q[:-4] + ".jpg", quality=72)
            elif os.path.getsize(p) < 1_000_000: shutil.copy(p, q)
        except Exception as e: print("skipped", p, e)
