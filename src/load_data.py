from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class SamplePaths:
    """Filepaths for one sample."""

    sample_int_id: int
    sample_id: str  # zero-padded for display (e.g. "0006")
    cad_path: Path
    mask_path: Path
    json_path: Path
    real_path: Path


def _extract_first_int(text: str) -> Optional[int]:
    m = re.search(r"(\d+)", text)
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


def _pad_id(n: int, width: int = 4) -> str:
    return str(n).zfill(width)


def discover_samples(data_dir: Path) -> List[SamplePaths]:
    """
    Discover and match CAD/Mask/JSON/Real files by extracting the integer ID from filenames.

    Expected patterns (case-insensitive):
    - *_CAD.png
    - *_Mask.bmp
    - *_PartNamesToPixelMap.json
    - *_real.jpeg / *_Real.jpeg
    """
    data_dir = Path(data_dir)
    if not data_dir.exists():
        raise FileNotFoundError(f"data_dir does not exist: {data_dir}")

    by_id: Dict[int, Dict[str, Path]] = {}
    for p in data_dir.iterdir():
        if not p.is_file():
            continue
        name_lower = p.name.lower()

        kind: Optional[str] = None
        if name_lower.endswith("_cad.png"):
            kind = "cad"
        elif name_lower.endswith("_mask.bmp"):
            kind = "mask"
        elif name_lower.endswith("_partnamestopixelmap.json"):
            kind = "json"
        elif name_lower.endswith("_real.jpeg") or name_lower.endswith("_real.jpg"):
            kind = "real"
        else:
            continue

        sid = _extract_first_int(p.stem)
        if sid is None:
            continue
        by_id.setdefault(sid, {})[kind] = p

    samples: List[SamplePaths] = []
    for sid, d in sorted(by_id.items(), key=lambda kv: kv[0]):
        if not {"cad", "mask", "json", "real"}.issubset(d.keys()):
            continue
        samples.append(
            SamplePaths(
                sample_int_id=sid,
                sample_id=_pad_id(sid, 4),
                cad_path=d["cad"],
                mask_path=d["mask"],
                json_path=d["json"],
                real_path=d["real"],
            )
        )
    return samples


def default_data_dir(workspace_root: Path) -> Optional[Path]:
    """
    Heuristic: pick the provided sample folder if present.
    """
    root = Path(workspace_root)
    candidates = list(root.glob("AI_sample_CAD-*/AI_sample_CAD"))
    for c in candidates:
        if c.exists() and c.is_dir():
            return c
    return None


