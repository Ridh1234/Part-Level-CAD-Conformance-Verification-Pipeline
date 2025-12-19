from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim


@dataclass(frozen=True)
class Thresholds:
    # Calibrated for this assignment's deterministic evidence fusion.
    # (With coarse alignment and gradient-based edge extraction, typical "strong present" parts land ~0.45-0.55.)
    present_threshold: float = 0.40
    absent_threshold: float = 0.18


def _to_gray(bgr: np.ndarray) -> np.ndarray:
    if bgr.ndim == 2:
        return bgr
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)


def _auto_canny(gray: np.ndarray, sigma: float = 0.33) -> np.ndarray:
    """
    Auto Canny edge detection using median-based thresholds.
    Returns uint8 binary image (0/255).
    """
    v = float(np.median(gray))
    lower = int(max(0, (1.0 - sigma) * v))
    upper = int(min(255, (1.0 + sigma) * v))
    e = cv2.Canny(gray, lower, upper)
    return e


def _safe_ssim(a01: np.ndarray, b01: np.ndarray) -> float:
    """
    SSIM for float arrays in [0,1]. Returns [0,1].
    """
    a = a01.astype(np.float32)
    b = b01.astype(np.float32)
    if a.shape != b.shape:
        raise ValueError("SSIM inputs must have same shape")
    if min(a.shape[:2]) < 7:
        return 0.0
    val = float(ssim(a, b, data_range=1.0))
    return max(0.0, min(1.0, (val + 1.0) / 2.0))


def _edge_f1(cad_edge: np.ndarray, real_edge: np.ndarray, eps: float = 1e-6) -> float:
    """
    Computes F1 overlap between two binary edge maps.
    """
    cad = (cad_edge > 0).astype(np.uint8)
    rea = (real_edge > 0).astype(np.uint8)
    inter = float((cad & rea).sum())
    prec = inter / (float(rea.sum()) + eps)
    rec = inter / (float(cad.sum()) + eps)
    if (prec + rec) <= eps:
        return 0.0
    return float(2.0 * prec * rec / (prec + rec + eps))


def _contour_support_score(real_gray: np.ndarray, cad_boundary: np.ndarray) -> float:
    """
    Measures how much gradient energy aligns with the CAD boundary in the real image.
    Returns [0,1].
    """
    sobx = cv2.Sobel(real_gray, cv2.CV_32F, 1, 0, ksize=3)
    soby = cv2.Sobel(real_gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(sobx, soby)

    line = (cad_boundary > 0).astype(np.uint8) * 255
    k3 = np.ones((3, 3), np.uint8)
    k7 = np.ones((7, 7), np.uint8)
    thin = cv2.dilate(line, k3, iterations=1)
    thick = cv2.dilate(line, k7, iterations=1)
    ring = cv2.subtract(thick, thin)

    eps = 1e-6
    line_vals = mag[thin > 0]
    ring_vals = mag[ring > 0]
    if line_vals.size == 0 or ring_vals.size == 0:
        return 0.0

    # Use high-percentile energy to reduce sensitivity to averaging over smooth regions.
    p = 80.0
    v_line = float(np.percentile(line_vals, p))
    v_ring = float(np.percentile(ring_vals, p))

    # normalized contrast in [-1,1] -> [0,1]
    contrast = (v_line - v_ring) / (v_line + v_ring + eps)
    return float(max(0.0, min(1.0, (contrast + 1.0) / 2.0)))


def _gradient_edges(gray: np.ndarray, support_mask: np.ndarray, percentile: float = 90.0) -> np.ndarray:
    """
    Edge map from gradient magnitude thresholded by a percentile within support_mask.
    Returns uint8 binary (0/255).
    """
    sobx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    soby = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(sobx, soby)
    vals = mag[support_mask > 0]
    if vals.size == 0:
        return np.zeros_like(gray, dtype=np.uint8)
    thr = float(np.percentile(vals, percentile))
    e = (mag >= thr).astype(np.uint8) * 255
    return e


def compute_presence_score(
    cad_bgr: np.ndarray,
    real_bgr: np.ndarray,
    part_mask_bin: np.ndarray,
    bbox: Tuple[int, int, int, int],
) -> Tuple[float, Dict[str, float]]:
    """
    Compute a fused presence score in [0,1] for one part using:
    - edge overlap (F1) between CAD boundary and real edges
    - contour support (gradient energy along CAD boundary in real)
    - SSIM between binary edge maps
    """
    x, y, w, h = bbox
    cad_gray = _to_gray(cad_bgr)
    real_gray = _to_gray(real_bgr)

    cad_roi = cad_gray[y : y + h, x : x + w]
    real_roi = real_gray[y : y + h, x : x + w]
    mask_roi = part_mask_bin[y : y + h, x : x + w]

    # CAD boundary from mask (more stable than CAD render shading)
    k3 = np.ones((3, 3), np.uint8)
    cad_boundary = cv2.morphologyEx(mask_roi, cv2.MORPH_GRADIENT, k3)

    # Real edges restricted to near the expected part region
    roi_support = cv2.dilate(mask_roi, np.ones((9, 9), np.uint8), iterations=1)
    # Use gradient-percentile edges to be more robust to low-contrast boundaries.
    real_edges = _gradient_edges(cv2.GaussianBlur(real_roi, (5, 5), 0), roi_support, percentile=90.0)
    real_edges = cv2.bitwise_and(real_edges, real_edges, mask=roi_support)

    # tolerate small misalignment
    cad_edge_d = cv2.dilate(cad_boundary, k3, iterations=1)
    real_edge_d = cv2.dilate(real_edges, k3, iterations=1)

    edge_f1 = _edge_f1(cad_edge_d, real_edge_d)
    contour_support = _contour_support_score(real_roi, cad_boundary)
    edge_ssim = _safe_ssim((cad_edge_d > 0).astype(np.float32), (real_edge_d > 0).astype(np.float32))

    # Boundary support fraction: how much of the CAD boundary aligns with strong gradients in real ROI.
    sobx = cv2.Sobel(real_roi, cv2.CV_32F, 1, 0, ksize=3)
    soby = cv2.Sobel(real_roi, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(sobx, soby)
    line = (cad_boundary > 0)
    ring = cv2.subtract(cv2.dilate(cad_boundary, np.ones((7, 7), np.uint8), iterations=1), cv2.dilate(cad_boundary, np.ones((3, 3), np.uint8), iterations=1)) > 0
    ring_vals = mag[ring]
    if ring_vals.size > 0 and int(line.sum()) > 0:
        thr = float(np.percentile(ring_vals, 90.0))
        boundary_support = float((mag[line] >= thr).mean())
    else:
        boundary_support = 0.0

    # Fuse
    score = 0.50 * edge_f1 + 0.25 * boundary_support + 0.15 * contour_support + 0.10 * edge_ssim
    score = float(max(0.0, min(1.0, score)))

    evidence = {
        "edge_f1": float(edge_f1),
        "contour_support": float(contour_support),
        "edge_ssim": float(edge_ssim),
        "boundary_support": float(boundary_support),
        "edge_density_real": float((real_edges > 0).mean()),
        "boundary_pixels": float((cad_boundary > 0).sum()),
    }
    return score, evidence


def decide_status(score: float, thresholds: Thresholds) -> Tuple[str, float]:
    """
    Returns (status, confidence) where confidence is for the chosen status in [0,1].
    """
    t_p = thresholds.present_threshold
    t_a = thresholds.absent_threshold
    mid = (t_p + t_a) / 2.0
    half = max(1e-6, (t_p - t_a) / 2.0)

    if score >= t_p:
        # how far into the "present" region
        conf = (score - t_p) / max(1e-6, (1.0 - t_p))
        return "present", float(max(0.0, min(1.0, conf)))
    if score <= t_a:
        conf = (t_a - score) / max(1e-6, t_a)
        return "absent", float(max(0.0, min(1.0, conf)))

    # uncertain: confidence is highest near the middle of the uncertain band
    conf = 1.0 - (abs(score - mid) / half)
    return "uncertain", float(max(0.0, min(1.0, conf)))


