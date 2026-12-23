"""Collect job outputs into one folder: text as is, screenshots as small JPEGs."""
import os, shutil, sys
from PIL import Image
src, dst = sys.argv[1:3]
for d, _, fs in os.walk(src):
    for f in fs:
        p = os.path.join(d, f); q = os.path.join(dst, os.path.relpath(p, src)); os.makedirs(os.path.dirname(q), exist_ok=True)
        if f.lower().endswith(".png"):
            im = Image.open(p).convert("RGB"); im.thumbnail((1400, 1400)); im.save(q[:-4] + ".jpg", quality=82)
        elif os.path.getsize(p) < 3_000_000: shutil.copy(p, q)
