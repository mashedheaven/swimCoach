# services/sensing/clahe.py
"""Contrast Limited Adaptive Histogram Equalisation for murky / low-contrast pool footage."""

import cv2


def apply_clahe(frame, clip_limit=2.0, tile_grid_size=(8, 8)):
    """Enhance luminance contrast while preserving colour. Accepts a BGR array or an image path."""
    img = cv2.imread(frame) if isinstance(frame, str) else frame
    if img is None:
        raise ValueError(f"Cannot read image: {frame}")
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid_size).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)
