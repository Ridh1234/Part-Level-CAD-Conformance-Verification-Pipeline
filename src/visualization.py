from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

import cv2
import numpy as np

from .part_extraction import contour_from_mask


STATUS_COLORS_BGR: Dict[str, Tuple[int, int, int]] = {
    "present": (0, 180, 0),  # green
    "absent": (0, 0, 220),  # red
    "uncertain": (0, 200, 255),  # yellow-ish (BGR)
}


def _alpha_blend(base_bgr: np.ndarray, color_bgr: Tuple[int, int, int], mask_bin: np.ndarray, alpha: float) -> np.ndarray:
    out = base_bgr.copy()
    m = (mask_bin > 0)
    if not np.any(m):
        return out
    overlay = np.zeros_like(out)
    overlay[:, :] = color_bgr
    out[m] = (out[m].astype(np.float32) * (1.0 - alpha) + overlay[m].astype(np.float32) * alpha).astype(np.uint8)
    return out


def _draw_hatch(img: np.ndarray, bbox: Tuple[int, int, int, int], color: Tuple[int, int, int], step: int = 12, thickness: int = 1) -> None:
    x, y, w, h = bbox
    x2, y2 = x + w - 1, y + h - 1
    for k in range(-h, w, step):
        p1 = (x + max(0, k), y + max(0, -k))
        p2 = (x + min(w - 1, k + h), y + min(h - 1, h - 1 - max(0, k)))
        cv2.line(img, p1, p2, color, thickness, lineType=cv2.LINE_AA)


def _put_label(img: np.ndarray, text: str, org: Tuple[int, int], color: Tuple[int, int, int]) -> None:
    x, y = org
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.45
    thickness = 1
    (tw, th), _ = cv2.getTextSize(text, font, scale, thickness)
    pad = 4
    cv2.rectangle(img, (x, y - th - pad * 2), (x + tw + pad * 2, y + pad), (20, 20, 20), -1)
    cv2.putText(img, text, (x + pad, y - pad), font, scale, color, thickness, lineType=cv2.LINE_AA)


def render_cad_overlay(
    cad_bgr: np.ndarray,
    mask_gray: np.ndarray,
    part_results: List[Dict],
    alpha: float = 0.35,
) -> np.ndarray:
    """
    CAD image with per-part colored overlays.
    """
    out = cad_bgr.copy()
    for pr in part_results:
        status = pr["status"]
        stencil = int(pr["stencil_value"])
        color = STATUS_COLORS_BGR.get(status, (255, 255, 255))
        m = (mask_gray == stencil).astype(np.uint8) * 255
        out = _alpha_blend(out, color, m, alpha=alpha)

        # contour for clarity
        cnts = contour_from_mask(m)
        if cnts:
            cv2.drawContours(out, cnts[:1], -1, color, thickness=2, lineType=cv2.LINE_AA)
    return out


def render_real_overlay(
    real_bgr: np.ndarray,
    mask_gray: np.ndarray,
    part_results: List[Dict],
    label_non_present_only: bool = True,
) -> np.ndarray:
    """
    Real image with projected CAD contours and missing/uncertain labels.
    """
    out = real_bgr.copy()
    for pr in part_results:
        status = pr["status"]
        stencil = int(pr["stencil_value"])
        color = STATUS_COLORS_BGR.get(status, (255, 255, 255))
        bbox = tuple(int(v) for v in pr["bbox"])  # x,y,w,h

        m = (mask_gray == stencil).astype(np.uint8) * 255
        cnts = contour_from_mask(m)
        if cnts:
            cv2.drawContours(out, cnts[:1], -1, color, thickness=3 if status != "present" else 2, lineType=cv2.LINE_AA)

        # mark missing clearly
        if status == "absent":
            cv2.rectangle(out, (bbox[0], bbox[1]), (bbox[0] + bbox[2], bbox[1] + bbox[3]), color, 2)
            _draw_hatch(out, bbox, color, step=14, thickness=1)
            _put_label(out, f"{pr['name']}  MISSING", (bbox[0], max(12, bbox[1] - 2)), color)
        elif status == "uncertain":
            cv2.rectangle(out, (bbox[0], bbox[1]), (bbox[0] + bbox[2], bbox[1] + bbox[3]), color, 2)
            if not label_non_present_only:
                _put_label(out, f"{pr['name']}  UNCERTAIN", (bbox[0], max(12, bbox[1] - 2)), color)
            else:
                _put_label(out, f"{pr['name']}  ?", (bbox[0], max(12, bbox[1] - 2)), color)
        else:
            if not label_non_present_only:
                _put_label(out, f"{pr['name']}", (bbox[0], max(12, bbox[1] - 2)), color)
    return out


