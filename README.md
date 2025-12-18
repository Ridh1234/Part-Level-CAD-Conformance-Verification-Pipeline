# CAD vs Real Image Verification (Static Report)

This project implements a complete **CAD vs Real** verification pipeline for **per-part presence/absence** using:
- **Deterministic CAD + pixel-wise mask** as ground truth
- Evidence in the real image via **edge overlap**, **contour support**, and **edge-map SSIM**
- A **static HTML report** (`output/index.html`) that loads generated images + `results.json` (no server required)

## Project structure

```
.
├── AI_sample_CAD-*/AI_sample_CAD/     # provided dataset (input)
├── src/
│   ├── load_data.py                   # auto-matches CAD/Mask/JSON/Real by ID
│   ├── part_extraction.py             # mask extraction, cleanup, bbox/contour utilities
│   ├── verification.py                # evidence + fused presence score + decision
│   ├── visualization.py               # CAD/Real overlay rendering
│   ├── report.py                      # writes results.json + static index.html
│   └── main.py                        # end-to-end runner
├── output/
│   ├── images/                        # generated images for the report
│   ├── results.json                   # all per-part outputs and evidence
│   └── index.html                     # static report (open in browser)
├── requirements.txt
└── README.md
```

## Setup

Create a Python environment and install dependencies:

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

If your dataset folder matches the provided sample layout, the default should work:

```bash
python -m src.main
```

Or specify the input directory explicitly:

```bash
python -m src.main --data_dir "AI_sample_CAD-20251218T044908Z-3-001/AI_sample_CAD" --output_dir output
```

Then view the report:

```bash
# Option A: Start local server (recommended for PDF/DOCX export)
cd output
python -m http.server 8080
# Open http://localhost:8080 in your browser

# Option B: Just double-click output/index.html (PDF export works; DOCX/CSV need server)
```

## Method (Problem Statement 1)

For each part in `*_PartNamesToPixelMap.json`:
- Extract part mask from `*_Mask.bmp` using `StencilValue`
- Coarsely align CAD/mask into the real image frame (try 0/90/180/270 rotations; scale+translate by bounding boxes)
- Compute deterministic **CAD boundary** as a morphological gradient of the mask
- In the real image, evaluate evidence within the mask ROI:
  - **edge_f1**: F1 overlap of (dilated) CAD boundary vs real **gradient-threshold** edges in the ROI
  - **boundary_support**: fraction of CAD boundary pixels supported by strong real-image gradients
  - **contour_support**: high-percentile gradient energy along the CAD boundary vs a nearby ring (contrast)
  - **edge_ssim**: SSIM between binary edge maps (mapped to [0,1])
- Fuse into `presence_score` in [0,1], then decide:
  - `present` if score ≥ 0.55
  - `absent` if score ≤ 0.30
  - else `uncertain`

Visuals:
- CAD overlay: per-part fill + outline (green/red/yellow)
- Real overlay: projected CAD contour + bbox + missing hatch for absent parts

## Assumptions

- CAD/mask are correct ground truth for *expected* parts.
- Real image is **approximately aligned**; if resolution differs, CAD/mask are resized to real size.
- The task is presence/absence (not full pose/dimension verification).

## Limitations

- No explicit CAD→Real registration step (homography/pose); large misalignment will hurt scores.
- Real image lighting/texture can produce edges that confuse simple edge overlap.
- No per-part real segmentation is performed (only evidence within expected ROI).

## Future improvements

- Add an explicit **registration** stage (feature-based homography or marker-based alignment).
- Add robust **shape matching** (Chamfer distance / distance transform).
- Optional pretrained feature embedding similarity (ResNet/DINO) for difficult textures.
- Extend to Problem Statement 2 metrics (IoU, centroid shift, area ratio, rotation error) as a full QA system.


