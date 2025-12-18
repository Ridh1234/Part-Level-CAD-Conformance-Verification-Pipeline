from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
from tqdm import tqdm

from .alignment import align_cad_and_mask_to_real
from .load_data import default_data_dir, discover_samples
from .part_extraction import clean_mask, extract_binary_mask, load_part_specs, mask_bbox
from .report import write_static_report
from .verification import Thresholds, compute_presence_score, decide_status
from .visualization import render_cad_overlay, render_real_overlay


def _imread_any(path: Path) -> np.ndarray:
    img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"Failed to read image: {path}")
    return img


def _ensure_bgr3(img: np.ndarray) -> np.ndarray:
    """
    Ensure OpenCV BGR 3-channel image (drop alpha if present).
    """
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


def _write_image(path: Path, img: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix.lower()
    ok, buf = cv2.imencode(ext, img)
    if not ok:
        raise RuntimeError(f"Failed to encode image: {path}")
    buf.tofile(str(path))


def process_sample(
    sample_id: str,
    cad_bgr: np.ndarray,
    real_bgr: np.ndarray,
    mask_gray: np.ndarray,
    part_specs,
    thresholds: Thresholds,
) -> Dict[str, Any]:
    parts_out: List[Dict[str, Any]] = []

    for spec in part_specs:
        mask_bin = extract_binary_mask(mask_gray, spec.stencil_value)
        mask_bin = clean_mask(mask_bin)
        bbox = mask_bbox(mask_bin, pad=10)
        if bbox is None:
            score = 0.0
            evidence = {"edge_f1": 0.0, "contour_support": 0.0, "edge_ssim": 0.0, "edge_density_real": 0.0, "boundary_pixels": 0.0}
            status, conf = "absent", 1.0
            bbox = (0, 0, 1, 1)
        else:
            score, evidence = compute_presence_score(cad_bgr, real_bgr, mask_bin, bbox)
            status, conf = decide_status(score, thresholds)

        parts_out.append(
            {
                "name": spec.name,
                "node_id": spec.node_id,
                "stencil_value": spec.stencil_value,
                "bbox": [int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])],
                "status": status,
                "presence_score": float(score),
                "confidence": float(conf),
                "evidence": evidence,
            }
        )

    parts_out.sort(key=lambda p: (p["status"] != "absent", p["status"] != "uncertain", -p["presence_score"]))
    return {"sample_id": sample_id, "parts": parts_out}


def main() -> int:
    ap = argparse.ArgumentParser(description="CAD vs Real part presence verification (static report generator).")
    ap.add_argument("--data_dir", type=str, default=None, help="Directory containing CAD/Mask/JSON/Real files.")
    ap.add_argument("--output_dir", type=str, default="output", help="Where to write outputs.")
    ap.add_argument("--max_samples", type=int, default=0, help="If >0, limit to first N samples.")
    args = ap.parse_args()

    workspace_root = Path(__file__).resolve().parents[1]
    data_dir = Path(args.data_dir) if args.data_dir else (default_data_dir(workspace_root) or workspace_root)
    out_dir = workspace_root / args.output_dir
    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    samples = discover_samples(data_dir)
    if args.max_samples and args.max_samples > 0:
        samples = samples[: args.max_samples]
    if not samples:
        raise RuntimeError(f"No complete samples found in {data_dir}")

    thresholds = Thresholds()
    results: Dict[str, Any] = {
        "generated_at": dt.datetime.utcnow().isoformat() + "Z",
        "data_dir": str(data_dir),
        "thresholds": {"present": thresholds.present_threshold, "absent": thresholds.absent_threshold},
        "samples": [],
    }

    for s in tqdm(samples, desc="Processing samples"):
        cad_bgr = _imread_any(s.cad_path)
        real_bgr = _imread_any(s.real_path)
        mask = _imread_any(s.mask_path)
        # mask.bmp is 3-channel but channels are equal to label id; take channel 0 to preserve labels exactly
        mask_gray = mask if mask.ndim == 2 else mask[:, :, 0]

        # ensure 3-channel BGR for CAD/Real (drop alpha if present)
        cad_bgr = _ensure_bgr3(cad_bgr)
        real_bgr = _ensure_bgr3(real_bgr)

        # Coarse alignment: rotate/scale/translate CAD+mask into real frame
        cad_bgr, mask_gray, align_info = align_cad_and_mask_to_real(cad_bgr, mask_gray, real_bgr)

        part_specs = load_part_specs(s.json_path)
        sample_res = process_sample(s.sample_id, cad_bgr, real_bgr, mask_gray, part_specs, thresholds)

        # Save images for report
        cad_orig_out = images_dir / f"{s.sample_id}_cad.png"
        real_orig_out = images_dir / f"{s.sample_id}_real.jpg"
        cad_overlay_out = images_dir / f"{s.sample_id}_cad_overlay.png"
        real_overlay_out = images_dir / f"{s.sample_id}_real_overlay.jpg"

        _write_image(cad_orig_out, cad_bgr)
        _write_image(real_orig_out, real_bgr)

        cad_overlay = render_cad_overlay(cad_bgr, mask_gray, sample_res["parts"])
        real_overlay = render_real_overlay(real_bgr, mask_gray, sample_res["parts"], label_non_present_only=True)
        _write_image(cad_overlay_out, cad_overlay)
        _write_image(real_overlay_out, real_overlay)

        h, w = real_bgr.shape[:2]
        results["samples"].append(
            {
                "sample_id": s.sample_id,
                "image_size": [int(w), int(h)],
                "alignment": {
                    "rotation_k": align_info.rotation_k,
                    "scale": align_info.scale,
                    "translate_xy": list(align_info.translate_xy),
                    "score": align_info.score,
                    "cad_bbox": list(align_info.cad_bbox),
                    "real_bbox": list(align_info.real_bbox),
                },
                "cad_original": f"images/{cad_orig_out.name}",
                "cad_overlay": f"images/{cad_overlay_out.name}",
                "real_original": f"images/{real_orig_out.name}",
                "real_overlay": f"images/{real_overlay_out.name}",
                "parts": sample_res["parts"],
            }
        )

    write_static_report(out_dir, results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


