from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import cv2
import numpy as np


@dataclass(frozen=True)
class AlignmentInfo:
    rotation_k: int  # 0,1,2,3 meaning 0/90/180/270 clockwise
    scale: float
    translate_xy: Tuple[float, float]
    score: float
    cad_bbox: Tuple[int, int, int, int]
    real_bbox: Tuple[int, int, int, int]


def _auto_canny(gray: np.ndarray, sigma: float = 0.33) -> np.ndarray:
    v = float(np.median(gray))
    lower = int(max(0, (1.0 - sigma) * v))
    upper = int(min(255, (1.0 + sigma) * v))
    return cv2.Canny(gray, lower, upper)


def _rotate(img: np.ndarray, k: int) -> np.ndarray:
    k = k % 4
    if k == 0:
        return img
    if k == 1:
        return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    if k == 2:
        return cv2.rotate(img, cv2.ROTATE_180)
    return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)


def _bbox_from_mask(mask_bin: np.ndarray) -> Tuple[int, int, int, int]:
    ys, xs = np.where(mask_bin > 0)
    if len(xs) == 0:
        h, w = mask_bin.shape[:2]
        return 0, 0, w, h
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    return x0, y0, (x1 - x0 + 1), (y1 - y0 + 1)


def _real_object_bbox(real_bgr: np.ndarray) -> Tuple[int, int, int, int]:
    gray = cv2.cvtColor(real_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    e = _auto_canny(gray)
    e = cv2.dilate(e, np.ones((5, 5), np.uint8), iterations=2)
    e = cv2.morphologyEx(e, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8), iterations=2)
    cnts, _ = cv2.findContours(e, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        h, w = gray.shape[:2]
        return 0, 0, w, h
    c = max(cnts, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(c)
    # pad slightly
    pad = 8
    H, W = gray.shape[:2]
    x0 = max(0, x - pad)
    y0 = max(0, y - pad)
    x1 = min(W - 1, x + w - 1 + pad)
    y1 = min(H - 1, y + h - 1 + pad)
    return x0, y0, (x1 - x0 + 1), (y1 - y0 + 1)


def _warp_to_real(
    cad_bgr: np.ndarray,
    mask_gray: np.ndarray,
    real_shape_hw: Tuple[int, int],
    rotation_k: int,
    cad_bbox: Tuple[int, int, int, int],
    real_bbox: Tuple[int, int, int, int],
) -> Tuple[np.ndarray, np.ndarray, float, Tuple[float, float]]:
    """
    Rotate CAD/mask by k*90deg clockwise, then scale+translate bbox-center to bbox-center.
    Returns (cad_aligned_bgr, mask_aligned_gray, scale, (tx,ty))
    """
    cad_r = _rotate(cad_bgr, rotation_k)
    mask_r = _rotate(mask_gray, rotation_k)

    cad_union = (mask_r > 0).astype(np.uint8)
    x, y, w, h = _bbox_from_mask(cad_union)
    rx, ry, rw, rh = real_bbox

    # uniform scale to fit rotated CAD bbox inside real bbox
    scale = min(rw / max(1.0, w), rh / max(1.0, h))

    cad_cx = x + w / 2.0
    cad_cy = y + h / 2.0
    real_cx = rx + rw / 2.0
    real_cy = ry + rh / 2.0

    tx = real_cx - scale * cad_cx
    ty = real_cy - scale * cad_cy

    M = np.array([[scale, 0.0, tx], [0.0, scale, ty]], dtype=np.float32)
    H, W = real_shape_hw
    cad_a = cv2.warpAffine(cad_r, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    mask_a = cv2.warpAffine(mask_r, M, (W, H), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return cad_a, mask_a, float(scale), (float(tx), float(ty))


def align_cad_and_mask_to_real(
    cad_bgr: np.ndarray,
    mask_gray: np.ndarray,
    real_bgr: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, AlignmentInfo]:
    """
    Coarse deterministic alignment:
    - Estimate real object's bbox from edges
    - Try 4 rotations of CAD/mask
    - For each, scale+translate bbox center to bbox center
    - Pick transform with best edge-overlap score between CAD silhouette boundary and real edges
    """
    H, W = real_bgr.shape[:2]
    real_bbox = _real_object_bbox(real_bgr)

    best: Dict[str, object] = {"score": -1.0}
    gray_real = cv2.cvtColor(real_bgr, cv2.COLOR_BGR2GRAY)
    real_edges = _auto_canny(cv2.GaussianBlur(gray_real, (5, 5), 0))
    # restrict edges to the object bbox region
    rx, ry, rw, rh = real_bbox
    roi_mask = np.zeros((H, W), np.uint8)
    cv2.rectangle(roi_mask, (rx, ry), (rx + rw - 1, ry + rh - 1), 255, -1)
    real_edges = cv2.bitwise_and(real_edges, real_edges, mask=roi_mask)

    for k in (0, 1, 2, 3):
        mask_r = _rotate(mask_gray, k)
        cad_union = (mask_r > 0).astype(np.uint8)
        cad_bbox = _bbox_from_mask(cad_union)

        cad_a, mask_a, scale, (tx, ty) = _warp_to_real(cad_bgr, mask_gray, (H, W), k, cad_bbox, real_bbox)

        union_a = (mask_a > 0).astype(np.uint8) * 255
        boundary = cv2.morphologyEx(union_a, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
        # tolerate misalignment
        boundary_d = cv2.dilate(boundary, np.ones((3, 3), np.uint8), iterations=2)
        real_d = cv2.dilate(real_edges, np.ones((3, 3), np.uint8), iterations=2)
        inter = float(((boundary_d > 0) & (real_d > 0)).sum())
        denom = float((boundary_d > 0).sum()) + 1e-6
        score = inter / denom  # "recall" of boundary supported by real edges

        if score > float(best["score"]):
            best = {
                "score": float(score),
                "k": k,
                "cad_bbox": cad_bbox,
                "cad_a": cad_a,
                "mask_a": mask_a,
                "scale": scale,
                "tx": tx,
                "ty": ty,
                "real_bbox": real_bbox,
            }

    info = AlignmentInfo(
        rotation_k=int(best["k"]),
        scale=float(best["scale"]),
        translate_xy=(float(best["tx"]), float(best["ty"])),
        score=float(best["score"]),
        cad_bbox=tuple(int(v) for v in best["cad_bbox"]),
        real_bbox=tuple(int(v) for v in best["real_bbox"]),
    )
    return best["cad_a"], best["mask_a"], info


