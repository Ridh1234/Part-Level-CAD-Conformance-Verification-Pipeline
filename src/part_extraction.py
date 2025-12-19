from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np


@dataclass(frozen=True)
class PartSpec:
    name: str
    stencil_value: int
    node_id: Optional[int] = None


def load_part_specs(json_path: Path) -> List[PartSpec]:
    """
    Loads the part list from *_PartNamesToPixelMap.json.

    Supports two common layouts:
    - { "<something>": [ {Name, StencilValue, NodeId}, ... ] }
    - [ {Name, StencilValue, NodeId}, ... ]
    """
    data: Any
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    items: Sequence[Dict[str, Any]]
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        # often a single top-level key -> list
        if len(data) == 1 and isinstance(next(iter(data.values())), list):
            items = next(iter(data.values()))
        else:
            # fall back: search for the first list value
            list_values = [v for v in data.values() if isinstance(v, list)]
            if not list_values:
                raise ValueError(f"Unsupported JSON schema in {json_path}")
            items = list_values[0]
    else:
        raise ValueError(f"Unsupported JSON schema in {json_path}")

    specs: List[PartSpec] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("Name", ""))
        stencil = int(it.get("StencilValue"))
        node_id = it.get("NodeId")
        node_id_int = int(node_id) if node_id is not None else None
        specs.append(PartSpec(name=name, stencil_value=stencil, node_id=node_id_int))

    specs.sort(key=lambda s: s.stencil_value)
    return specs


def extract_binary_mask(mask_gray: np.ndarray, stencil_value: int) -> np.ndarray:
    """
    Extracts a binary mask (uint8 0/255) for a specific part stencil value.
    """
    if mask_gray.ndim != 2:
        raise ValueError("mask_gray must be grayscale")
    m = (mask_gray == stencil_value).astype(np.uint8) * 255
    return m


def clean_mask(mask_bin: np.ndarray, min_area: int = 20) -> np.ndarray:
    """
    Light morphological cleanup for tiny artifacts.
    """
    k3 = np.ones((3, 3), np.uint8)
    cleaned = cv2.morphologyEx(mask_bin, cv2.MORPH_OPEN, k3, iterations=1)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, k3, iterations=1)

    cnts, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    keep = np.zeros_like(cleaned)
    for c in cnts:
        area = cv2.contourArea(c)
        if area >= float(min_area):
            cv2.drawContours(keep, [c], -1, 255, thickness=cv2.FILLED)
    return keep


def mask_bbox(mask_bin: np.ndarray, pad: int = 8) -> Optional[Tuple[int, int, int, int]]:
    """
    Returns (x, y, w, h) bbox for a binary mask, padded and clipped to image bounds.
    """
    ys, xs = np.where(mask_bin > 0)
    if len(xs) == 0:
        return None
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())

    h_img, w_img = mask_bin.shape[:2]
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(w_img - 1, x1 + pad)
    y1 = min(h_img - 1, y1 + pad)
    return x0, y0, (x1 - x0 + 1), (y1 - y0 + 1)


def contour_from_mask(mask_bin: np.ndarray) -> List[np.ndarray]:
    """
    Returns external contours for a binary mask.
    """
    cnts, _ = cv2.findContours(mask_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    # sort largest first for stable drawing
    cnts = sorted(cnts, key=cv2.contourArea, reverse=True)
    return cnts


