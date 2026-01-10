# services/sensing/clahe.py

import cv2
import numpy as np

def apply_clahe(frame, clip_limit=2.0, tile_grid_size=(8, 8)):
    print("🔍 apply_clahe received:", type(frame))   # DEBUG

    # If frame is a *path string*, load from disk
    if isinstance(frame, str):
        print("⚠ Warning: CLAHE called with string path instead of image. Loading image manually.")
        img = cv2.imread(frame)
        if img is None:
            raise ValueError(f"Cannot read image from path: {frame}")
    else:
        img = frame  # ✅ already a NumPy array

    # Convert to LAB and apply CLAHE properly
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid_size)
    l_clahe = clahe.apply(l)
    lab_clahe = cv2.merge((l_clahe, a, b))
    enhanced_img = cv2.cvtColor(lab_clahe, cv2.COLOR_LAB2BGR)

    return enhanced_img
