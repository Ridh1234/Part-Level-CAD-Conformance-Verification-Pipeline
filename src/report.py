from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def _escape_json_for_script_tag(obj: Dict[str, Any]) -> str:
    """
    Embed JSON safely into a <script type="application/json"> tag.

    Prevents the substring '</script' from terminating the tag.
    """
    s = json.dumps(obj, ensure_ascii=False)
    return s.replace("</", "<\\/")


def write_static_report(output_dir: Path, results: Dict[str, Any]) -> None:
    """
    Writes:
    - output/results.json
    - output/index.html (static, loads results.json)
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results_path = output_dir / "results.json"
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    html = _html_template(_escape_json_for_script_tag(results))
    (output_dir / "index.html").write_text(html, encoding="utf-8")


def _html_template(embedded_results_json: str) -> str:
    # Static HTML + minimal JS (no frameworks). Includes embedded results fallback for file:// usage.
    tpl = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>CAD vs Real Verification Report</title>
  <!-- DOCX export (small client-side lib, no backend). If offline, PDF export still works. -->
  <script defer src="https://cdn.jsdelivr.net/npm/docx@8.5.0/build/index.umd.js"></script>
  <!-- KaTeX for math rendering -->
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/contrib/auto-render.min.js"
    onload="renderMathInElement(document.body,{delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}]});"></script>
  <style>
    :root{
      --bg:#0b1020;
      --panel:#121a33;
      --text:#e7ebff;
      --muted:#aeb7e6;
      --grid:#24305a;
      --green:#22c55e;
      --red:#ef4444;
      --yellow:#f59e0b;
      --cyan:#22d3ee;
    }
    *{box-sizing:border-box}
    body{
      margin:0; background:linear-gradient(180deg,#0b1020,#0a0f1e);
      color:var(--text); font:14px/1.4 system-ui,-apple-system,Segoe UI,Roboto,Ubuntu,Cantarell,Noto Sans,Arial;
    }
    .wrap{max-width:1200px;margin:0 auto;padding:20px}
    .top{
      display:flex; gap:14px; align-items:center; justify-content:space-between; flex-wrap:wrap;
      margin-bottom:14px;
    }
    .title{font-size:18px;font-weight:700}
    .controls{display:flex; gap:10px; align-items:center; flex-wrap:wrap}
    select,input{
      background:var(--panel); color:var(--text);
      border:1px solid var(--grid); border-radius:8px; padding:8px 10px;
      outline:none;
    }
    button{
      background:rgba(255,255,255,.06); color:var(--text);
      border:1px solid var(--grid); border-radius:10px; padding:8px 10px;
      cursor:pointer; font-weight:700;
    }
    button:hover{background:rgba(34,211,238,.10)}
    button:active{transform:translateY(1px)}
    button:disabled{opacity:.5; cursor:not-allowed}
    .legend{display:flex; gap:10px; align-items:center; color:var(--muted); font-size:13px}
    .pill{display:inline-flex; gap:8px; align-items:center; padding:6px 10px; border:1px solid var(--grid); border-radius:999px; background:rgba(255,255,255,.03)}
    .dot{width:10px;height:10px;border-radius:999px;display:inline-block}
    .grid2{display:grid; grid-template-columns:1fr 1fr; gap:12px}
    @media (max-width: 980px){ .grid2{grid-template-columns:1fr} }
    .panel{
      background:rgba(18,26,51,.85); border:1px solid var(--grid); border-radius:14px; padding:12px;
      box-shadow:0 10px 30px rgba(0,0,0,.25);
    }
    .panel h3{margin:0 0 10px 0; font-size:13px; letter-spacing:.02em; color:var(--muted); font-weight:700; text-transform:uppercase}
    .imgRow{display:grid; grid-template-columns:1fr 1fr; gap:12px}
    @media (max-width: 980px){ .imgRow{grid-template-columns:1fr} }
    .imgWrap{position:relative; border-radius:12px; overflow:hidden; border:1px solid var(--grid); background:#070b16}
    .imgWrap img{display:block; width:100%; height:auto}
    .imgWrap canvas{position:absolute; inset:0; pointer-events:none}
    table{width:100%; border-collapse:separate; border-spacing:0; overflow:hidden}
    thead th{
      text-align:left; font-size:12px; color:var(--muted);
      border-bottom:1px solid var(--grid); padding:10px 10px;
    }
    tbody td{padding:9px 10px; border-bottom:1px solid rgba(36,48,90,.55)}
    tbody tr{cursor:pointer}
    tbody tr:hover{background:rgba(34,211,238,.06)}
    .row-present{background:rgba(34,197,94,.10)}
    .row-absent{background:rgba(239,68,68,.10)}
    .row-uncertain{background:rgba(245,158,11,.12)}
    .badge{
      display:inline-flex; align-items:center; gap:8px;
      padding:3px 10px; border-radius:999px; border:1px solid var(--grid);
      font-weight:600; font-size:12px;
    }
    .badge .dot{width:8px;height:8px}
    .mono{font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace}
    details{margin-top:12px}
    details summary{cursor:pointer; color:var(--muted); font-weight:700}
    .arch{color:var(--muted)}
    .arch code{color:var(--text)}
  </style>
</head>
<body>
  <!-- Embedded JSON fallback for when browsers block fetch() on file:// -->
  <script id="embeddedResults" type="application/json">__EMBEDDED_RESULTS_JSON__</script>

  <div class="wrap">
    <div class="top">
      <div>
        <div class="title">CAD vs Real Part Presence Verification</div>
        <div style="color:var(--muted); margin-top:2px">Deterministic CAD + mask ground truth; evidence from real-image edges/contours.</div>
      </div>
      <div class="controls">
        <label class="mono" style="color:var(--muted)">Sample</label>
        <select id="sampleSelect"></select>
        <input id="filter" type="text" placeholder="Filter parts..." />
        <button id="btnPdf" title="Opens a print view; choose “Save as PDF” in the print dialog">Download PDF</button>
        <button id="btnDocx" title="Downloads a Word .docx file of the current table">Download DOCX</button>
        <button id="btnCsv" title="Downloads a CSV file (works offline, opens in Excel)">Download CSV</button>
      </div>
    </div>

    <div class="legend">
      <span class="pill"><span class="dot" style="background:var(--green)"></span>Green = present</span>
      <span class="pill"><span class="dot" style="background:var(--red)"></span>Red = missing</span>
      <span class="pill"><span class="dot" style="background:var(--yellow)"></span>Yellow = uncertain</span>
      <span class="pill"><span class="dot" style="background:var(--cyan)"></span>Click a row to highlight its ROI</span>
    </div>

    <div class="panel" style="margin-top:12px">
      <h3>Images</h3>
      <div class="imgRow">
        <div>
          <div style="color:var(--muted); font-weight:700; margin:0 0 6px 0">CAD (original) vs CAD (overlays)</div>
          <div class="grid2">
            <div class="imgWrap">
              <img id="cadOrig" alt="CAD original" />
            </div>
            <div class="imgWrap">
              <img id="cadOverlay" alt="CAD overlay" />
              <canvas id="cadCanvas"></canvas>
            </div>
          </div>
        </div>
        <div>
          <div style="color:var(--muted); font-weight:700; margin:0 0 6px 0">Real (original) vs Real (overlays)</div>
          <div class="grid2">
            <div class="imgWrap">
              <img id="realOrig" alt="Real original" />
            </div>
            <div class="imgWrap">
              <img id="realOverlay" alt="Real overlay" />
              <canvas id="realCanvas"></canvas>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="panel" style="margin-top:12px">
      <h3>Per-part results</h3>
      <div style="color:var(--muted); margin-bottom:8px">
        Columns: <span class="mono">presence_score</span> (fused evidence, 0..1) and <span class="mono">confidence</span> (for the chosen status, 0..1).
      </div>
      <div style="overflow:auto">
        <table>
          <thead>
            <tr>
              <th style="min-width:260px">Part</th>
              <th>Status</th>
              <th class="mono">presence_score</th>
              <th class="mono">confidence</th>
              <th class="mono">edge_f1</th>
              <th class="mono">boundary_support</th>
              <th class="mono">contour_support</th>
              <th class="mono">edge_ssim</th>
            </tr>
          </thead>
          <tbody id="partsBody"></tbody>
        </table>
      </div>
    </div>

    <div class="panel" style="margin-top:12px">
      <h3>Problem Statement 2 — High-level architecture (location/dimensions/orientation)</h3>
      
      <!-- Visual Pipeline Diagram -->
      <div style="margin:16px 0; overflow-x:auto">
        <svg viewBox="0 0 900 320" style="max-width:100%; height:auto; min-width:700px">
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#22d3ee"/>
            </marker>
            <linearGradient id="boxGrad" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" style="stop-color:#1e3a5f"/>
              <stop offset="100%" style="stop-color:#0f2744"/>
            </linearGradient>
          </defs>
          
          <!-- Stage 1: Input -->
          <g transform="translate(20,20)">
            <rect width="120" height="80" rx="10" fill="url(#boxGrad)" stroke="#22d3ee" stroke-width="2"/>
            <text x="60" y="35" text-anchor="middle" fill="#22d3ee" font-weight="bold" font-size="11">INPUT</text>
            <text x="60" y="52" text-anchor="middle" fill="#aeb7e6" font-size="10">CAD + Mask</text>
            <text x="60" y="66" text-anchor="middle" fill="#aeb7e6" font-size="10">Real Image</text>
          </g>
          <line x1="140" y1="60" x2="170" y2="60" stroke="#22d3ee" stroke-width="2" marker-end="url(#arrow)"/>
          
          <!-- Stage 2: Alignment -->
          <g transform="translate(175,20)">
            <rect width="130" height="80" rx="10" fill="url(#boxGrad)" stroke="#f59e0b" stroke-width="2"/>
            <text x="65" y="28" text-anchor="middle" fill="#f59e0b" font-weight="bold" font-size="11">1. ALIGNMENT</text>
            <text x="65" y="45" text-anchor="middle" fill="#aeb7e6" font-size="9">Homography /</text>
            <text x="65" y="57" text-anchor="middle" fill="#aeb7e6" font-size="9">Similarity Transform</text>
            <text x="65" y="72" text-anchor="middle" fill="#64748b" font-size="8">Keypoints / Fiducials</text>
          </g>
          <line x1="305" y1="60" x2="335" y2="60" stroke="#22d3ee" stroke-width="2" marker-end="url(#arrow)"/>
          
          <!-- Stage 3: Part Proposal -->
          <g transform="translate(340,20)">
            <rect width="130" height="80" rx="10" fill="url(#boxGrad)" stroke="#a855f7" stroke-width="2"/>
            <text x="65" y="28" text-anchor="middle" fill="#a855f7" font-weight="bold" font-size="11">2. PART PROPOSAL</text>
            <text x="65" y="45" text-anchor="middle" fill="#aeb7e6" font-size="9">Project CAD masks</text>
            <text x="65" y="57" text-anchor="middle" fill="#aeb7e6" font-size="9">Segment real ROIs</text>
            <text x="65" y="72" text-anchor="middle" fill="#64748b" font-size="8">Match candidates</text>
          </g>
          <line x1="470" y1="60" x2="500" y2="60" stroke="#22d3ee" stroke-width="2" marker-end="url(#arrow)"/>
          
          <!-- Stage 4: Verification (large box) -->
          <g transform="translate(505,10)">
            <rect width="220" height="180" rx="10" fill="url(#boxGrad)" stroke="#22c55e" stroke-width="2"/>
            <text x="110" y="25" text-anchor="middle" fill="#22c55e" font-weight="bold" font-size="12">3. VERIFICATION</text>
            
            <!-- Sub-boxes -->
            <g transform="translate(10,35)">
              <rect width="95" height="55" rx="6" fill="rgba(34,197,94,0.1)" stroke="#22c55e" stroke-width="1"/>
              <text x="48" y="16" text-anchor="middle" fill="#22c55e" font-size="9" font-weight="bold">Location</text>
              <text x="48" y="30" text-anchor="middle" fill="#aeb7e6" font-size="8">IoU</text>
              <text x="48" y="42" text-anchor="middle" fill="#aeb7e6" font-size="8">Centroid Δc</text>
            </g>
            <g transform="translate(115,35)">
              <rect width="95" height="55" rx="6" fill="rgba(59,130,246,0.1)" stroke="#3b82f6" stroke-width="1"/>
              <text x="48" y="16" text-anchor="middle" fill="#3b82f6" font-size="9" font-weight="bold">Dimensions</text>
              <text x="48" y="30" text-anchor="middle" fill="#aeb7e6" font-size="8">Area ratio</text>
              <text x="48" y="42" text-anchor="middle" fill="#aeb7e6" font-size="8">BBox scale</text>
            </g>
            <g transform="translate(10,100)">
              <rect width="200" height="55" rx="6" fill="rgba(245,158,11,0.1)" stroke="#f59e0b" stroke-width="1"/>
              <text x="100" y="16" text-anchor="middle" fill="#f59e0b" font-size="9" font-weight="bold">Orientation</text>
              <text x="100" y="30" text-anchor="middle" fill="#aeb7e6" font-size="8">Rotation error Δθ (PCA / ellipse)</text>
              <text x="100" y="42" text-anchor="middle" fill="#aeb7e6" font-size="8">Edge angle consistency (Hough)</text>
            </g>
          </g>
          <line x1="725" y1="100" x2="755" y2="100" stroke="#22d3ee" stroke-width="2" marker-end="url(#arrow)"/>
          
          <!-- Stage 5: Decision -->
          <g transform="translate(760,60)">
            <rect width="120" height="80" rx="10" fill="url(#boxGrad)" stroke="#ef4444" stroke-width="2"/>
            <text x="60" y="28" text-anchor="middle" fill="#ef4444" font-weight="bold" font-size="11">4. DECISION</text>
            <text x="60" y="45" text-anchor="middle" fill="#aeb7e6" font-size="9">Fuse metrics</text>
            <text x="60" y="57" text-anchor="middle" fill="#22c55e" font-size="10" font-weight="bold">PASS</text>
            <text x="60" y="57" text-anchor="middle" fill="#aeb7e6" font-size="10"> / </text>
            <text x="85" y="57" text-anchor="middle" fill="#ef4444" font-size="10" font-weight="bold">FAIL</text>
            <text x="60" y="72" text-anchor="middle" fill="#64748b" font-size="8">+ confidence</text>
          </g>
          
          <!-- Output arrow -->
          <g transform="translate(20,220)">
            <rect width="860" height="70" rx="10" fill="rgba(34,211,238,0.05)" stroke="#24305a" stroke-width="1"/>
            <text x="430" y="22" text-anchor="middle" fill="#22d3ee" font-weight="bold" font-size="11">OUTPUT ARTIFACTS</text>
            <text x="150" y="45" text-anchor="middle" fill="#aeb7e6" font-size="10">📊 Per-part metrics</text>
            <text x="350" y="45" text-anchor="middle" fill="#aeb7e6" font-size="10">🖼️ Overlay visualizations</text>
            <text x="550" y="45" text-anchor="middle" fill="#aeb7e6" font-size="10">📈 Score plots</text>
            <text x="750" y="45" text-anchor="middle" fill="#aeb7e6" font-size="10">📋 Audit report</text>
          </g>
        </svg>
      </div>

      <div class="arch">
        <details open>
          <summary>Pipeline stages + metrics (detailed)</summary>
          <ul>
            <li><b>Calibration & alignment</b>: estimate CAD→Real transform (homography or similarity) using fiducials / keypoints; validate with reprojection error.</li>
            <li><b>Part proposal</b>: use CAD masks (expected ROIs) + optional real segmentation/detection (classical or pretrained) to propose candidate part regions.</li>
            <li><b>Localization verification</b>:
              <ul>
                <li><b>IoU</b> (Intersection over Union) between projected CAD mask and detected real mask: $\\text{IoU} = \\frac{|M_{cad} \\cap M_{real}|}{|M_{cad} \\cup M_{real}|}$</li>
                <li><b>Centroid shift</b>: $\\Delta c = \\| \\mathbf{c}_{real} - \\mathbf{c}_{cad} \\|_2$ in pixels or mm</li>
              </ul>
            </li>
            <li><b>Dimension verification</b>:
              <ul>
                <li><b>Area ratio</b>: $r_A = \\frac{A_{real}}{A_{cad}}$ (ideal = 1.0)</li>
                <li><b>Bounding-box scale</b>: $r_w = \\frac{w_{real}}{w_{cad}}$, $r_h = \\frac{h_{real}}{h_{cad}}$</li>
                <li>Optionally fit primitives (circles/lines) and compare radii/lengths</li>
              </ul>
            </li>
            <li><b>Orientation verification</b>:
              <ul>
                <li><b>Rotation error</b> from PCA or ellipse fit: $\\Delta\\theta = |\\theta_{real} - \\theta_{cad}|$</li>
                <li><b>Signed angle</b> consistency of dominant edges (Hough lines) vs CAD</li>
              </ul>
            </li>
            <li><b>Decision layer</b>: fuse metrics with interpretable weighting; output per-part <span style="color:var(--green)">PASS</span>/<span style="color:var(--red)">FAIL</span> with thresholds + confidence and audit artifacts (overlays, plots, per-metric scores).</li>
          </ul>
        </details>
        
        <details>
          <summary>Metric thresholds (example)</summary>
          <table style="margin-top:10px; font-size:12px">
            <thead>
              <tr>
                <th style="text-align:left; padding:6px; border-bottom:1px solid var(--grid)">Metric</th>
                <th style="text-align:left; padding:6px; border-bottom:1px solid var(--grid)">Formula</th>
                <th style="text-align:center; padding:6px; border-bottom:1px solid var(--grid)">PASS</th>
                <th style="text-align:center; padding:6px; border-bottom:1px solid var(--grid)">WARN</th>
                <th style="text-align:center; padding:6px; border-bottom:1px solid var(--grid)">FAIL</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td style="padding:6px">Location (IoU)</td>
                <td style="padding:6px; font-family:monospace">$\\frac{|A \\cap B|}{|A \\cup B|}$</td>
                <td style="padding:6px; text-align:center; color:var(--green)">≥ 0.7</td>
                <td style="padding:6px; text-align:center; color:var(--yellow)">0.4–0.7</td>
                <td style="padding:6px; text-align:center; color:var(--red)">< 0.4</td>
              </tr>
              <tr>
                <td style="padding:6px">Centroid shift</td>
                <td style="padding:6px; font-family:monospace">$\\|\\mathbf{c}_1 - \\mathbf{c}_2\\|$</td>
                <td style="padding:6px; text-align:center; color:var(--green)">< 5 px</td>
                <td style="padding:6px; text-align:center; color:var(--yellow)">5–15 px</td>
                <td style="padding:6px; text-align:center; color:var(--red)">> 15 px</td>
              </tr>
              <tr>
                <td style="padding:6px">Area ratio</td>
                <td style="padding:6px; font-family:monospace">$A_{real} / A_{cad}$</td>
                <td style="padding:6px; text-align:center; color:var(--green)">0.9–1.1</td>
                <td style="padding:6px; text-align:center; color:var(--yellow)">0.8–1.2</td>
                <td style="padding:6px; text-align:center; color:var(--red)">< 0.8 or > 1.2</td>
              </tr>
              <tr>
                <td style="padding:6px">Rotation error</td>
                <td style="padding:6px; font-family:monospace">$|\\theta_1 - \\theta_2|$</td>
                <td style="padding:6px; text-align:center; color:var(--green)">< 5°</td>
                <td style="padding:6px; text-align:center; color:var(--yellow)">5°–15°</td>
                <td style="padding:6px; text-align:center; color:var(--red)">> 15°</td>
              </tr>
            </tbody>
          </table>
        </details>
      </div>
    </div>

  </div>

  <script>
    const $ = (id) => document.getElementById(id);
    let RESULTS = null;
    let CURRENT = null;

    async function loadResults(){
      // Prefer results.json, but fall back to embedded JSON so the report works when opened directly from disk.
      try{
        const res = await fetch("results.json", {cache:"no-store"});
        if(!res.ok) throw new Error("HTTP " + res.status);
        return await res.json();
      } catch (e) {
        const el = $("embeddedResults");
        if(el && el.textContent && el.textContent.trim().length){
          return JSON.parse(el.textContent);
        }
        throw e;
      }
    }

    function statusClass(s){
      if(s === "present") return "row-present";
      if(s === "absent") return "row-absent";
      return "row-uncertain";
    }
    function badgeHTML(s){
      const color = (s==="present") ? "var(--green)" : (s==="absent" ? "var(--red)" : "var(--yellow)");
      return `<span class="badge"><span class="dot" style="background:${color}"></span>${s.toUpperCase()}</span>`;
    }

    function setImages(sample){
      $("cadOrig").src = sample.cad_original;
      $("cadOverlay").src = sample.cad_overlay;
      $("realOrig").src = sample.real_original;
      $("realOverlay").src = sample.real_overlay;
    }

    function fitCanvasToImage(canvas, img, naturalW, naturalH){
      // match CSS pixels
      const w = img.clientWidth;
      const h = img.clientHeight;
      canvas.width = w;
      canvas.height = h;
      canvas.style.width = w + "px";
      canvas.style.height = h + "px";
      return {sx: w / naturalW, sy: h / naturalH};
    }

    function clearCanvas(canvas){
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0,0,canvas.width,canvas.height);
    }

    function drawHighlight(sample, part){
      const cadImg = $("cadOverlay");
      const realImg = $("realOverlay");
      const cadCanvas = $("cadCanvas");
      const realCanvas = $("realCanvas");
      clearCanvas(cadCanvas); clearCanvas(realCanvas);
      if(!part) return;

      const [iw, ih] = sample.image_size;
      const {sx:csx, sy:csy} = fitCanvasToImage(cadCanvas, cadImg, iw, ih);
      const {sx:rsx, sy:rsy} = fitCanvasToImage(realCanvas, realImg, iw, ih);

      const [x,y,w,h] = part.bbox;
      const ctx1 = cadCanvas.getContext("2d");
      const ctx2 = realCanvas.getContext("2d");
      [ctx1, ctx2].forEach(ctx => {
        ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--cyan").trim();
        ctx.lineWidth = 3;
      });
      ctx1.strokeRect(x*csx, y*csy, w*csx, h*csy);
      ctx2.strokeRect(x*rsx, y*rsy, w*rsx, h*rsy);
    }

    function renderTable(sample){
      const q = $("filter").value.trim().toLowerCase();
      const body = $("partsBody");
      body.innerHTML = "";
      const parts = sample.parts.filter(p => !q || p.name.toLowerCase().includes(q) || (p.status||"").includes(q));
      for(const p of parts){
        const tr = document.createElement("tr");
        tr.className = statusClass(p.status);
        tr.innerHTML = `
          <td class="mono">${p.name}</td>
          <td>${badgeHTML(p.status)}</td>
          <td class="mono">${p.presence_score.toFixed(3)}</td>
          <td class="mono">${p.confidence.toFixed(3)}</td>
          <td class="mono">${p.evidence.edge_f1.toFixed(3)}</td>
          <td class="mono">${(((p.evidence && p.evidence.boundary_support != null) ? p.evidence.boundary_support : 0)).toFixed(3)}</td>
          <td class="mono">${p.evidence.contour_support.toFixed(3)}</td>
          <td class="mono">${p.evidence.edge_ssim.toFixed(3)}</td>
        `;
        tr.addEventListener("click", () => drawHighlight(sample, p));
        body.appendChild(tr);
      }
    }

    function getVisibleParts(sample){
      const q = $("filter").value.trim().toLowerCase();
      return sample.parts.filter(p => !q || p.name.toLowerCase().includes(q) || (p.status||"").includes(q));
    }

    function downloadBlob(blob, filename){
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    function exportCsv(sample, parts){
      // CSV export - works 100% offline, no external libraries
      const escCsv = (s) => {
        s = String(s);
        if(s.includes(",") || s.includes('"') || s.includes("\\n")) return '"' + s.replace(/"/g, '""') + '"';
        return s;
      };
      const headers = ["Part","Status","presence_score","confidence","edge_f1","boundary_support","contour_support","edge_ssim"];
      const rows = parts.map(p => [
        p.name,
        (p.status || "uncertain").toUpperCase(),
        Number(p.presence_score).toFixed(4),
        Number(p.confidence).toFixed(4),
        Number((p.evidence && p.evidence.edge_f1 != null) ? p.evidence.edge_f1 : 0).toFixed(4),
        Number((p.evidence && p.evidence.boundary_support != null) ? p.evidence.boundary_support : 0).toFixed(4),
        Number((p.evidence && p.evidence.contour_support != null) ? p.evidence.contour_support : 0).toFixed(4),
        Number((p.evidence && p.evidence.edge_ssim != null) ? p.evidence.edge_ssim : 0).toFixed(4),
      ].map(escCsv).join(","));
      const csv = [headers.join(","), ...rows].join("\\n");
      const blob = new Blob([csv], {type: "text/csv;charset=utf-8"});
      downloadBlob(blob, sample.sample_id + "_per_part_results.csv");
    }

    function openPrintView(sample, parts){
      const now = new Date();
      const esc = (s) => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");

      const rows = parts.map(p => {
        const s = p.status || "uncertain";
        const bg = (s==="present") ? "#e8fff0" : (s==="absent" ? "#ffecec" : "#fff7e8");
        return `
          <tr style="background:${bg}">
            <td>${esc(p.name)}</td>
            <td>${esc(s.toUpperCase())}</td>
            <td>${Number(p.presence_score).toFixed(3)}</td>
            <td>${Number(p.confidence).toFixed(3)}</td>
            <td>${Number((p.evidence && p.evidence.edge_f1 != null) ? p.evidence.edge_f1 : 0).toFixed(3)}</td>
            <td>${Number((p.evidence && p.evidence.boundary_support != null) ? p.evidence.boundary_support : 0).toFixed(3)}</td>
            <td>${Number((p.evidence && p.evidence.contour_support != null) ? p.evidence.contour_support : 0).toFixed(3)}</td>
            <td>${Number((p.evidence && p.evidence.edge_ssim != null) ? p.evidence.edge_ssim : 0).toFixed(3)}</td>
          </tr>
        `;
      }).join("");

      const html = `<!doctype html>
        <html><head><meta charset="utf-8"/>
        <title>Parts Report - ${esc(sample.sample_id)}</title>
        <style>
          @page { size: A4 landscape; margin: 12mm; }
          body{ font: 12px/1.35 system-ui,Segoe UI,Roboto,Arial; color:#111; }
          h1{ font-size:16px; margin:0 0 6px 0; }
          .meta{ color:#444; margin-bottom:10px; }
          table{ width:100%; border-collapse:collapse; }
          th,td{ border:1px solid #ddd; padding:6px 6px; vertical-align:top; }
          th{ background:#f5f6fb; text-align:left; }
          .mono{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }
        </style></head>
        <body>
          <h1>CAD vs Real — Per-part Results</h1>
          <div class="meta">
            <div><b>Sample</b>: <span class="mono">${esc(sample.sample_id)}</span></div>
            <div><b>Generated</b>: ${esc(now.toLocaleString())}</div>
            <div><b>Filter</b>: <span class="mono">${esc($("filter").value || "(none)")}</span></div>
          </div>
          <table>
            <thead>
              <tr>
                <th>Part</th>
                <th>Status</th>
                <th class="mono">presence_score</th>
                <th class="mono">confidence</th>
                <th class="mono">edge_f1</th>
                <th class="mono">boundary_support</th>
                <th class="mono">contour_support</th>
                <th class="mono">edge_ssim</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </body></html>`;

      const w = window.open("", "_blank");
      w.document.open();
      w.document.write(html);
      w.document.close();
      w.focus();
      w.onafterprint = () => w.close();
      w.print();
    }

    async function exportDocx(sample, parts){
      if(!window.docx){
        alert("DOCX export library failed to load (offline?). PDF export still works.");
        return;
      }
      const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType } = window.docx;

      const header = new Paragraph({
        children: [
          new TextRun({ text: "CAD vs Real — Per-part Results", bold: true, size: 28 }),
        ],
      });
      const meta = new Paragraph({
        children: [
          new TextRun({ text: `Sample: ${sample.sample_id}   ` }),
          new TextRun({ text: `Filter: ${$("filter").value || "(none)"}   ` }),
          new TextRun({ text: `Exported: ${new Date().toLocaleString()}` }),
        ],
      });

      const headCells = ["Part","Status","presence_score","confidence","edge_f1","boundary_support","contour_support","edge_ssim"].map(t =>
        new TableCell({
          shading: { type: ShadingType.CLEAR, color: "FFFFFF", fill: "EEF2FF" },
          children: [new Paragraph({ children: [new TextRun({ text: t, bold: true })] })],
        })
      );
      const rows = [
        new TableRow({ children: headCells }),
        ...parts.map(p => {
          const s = (p.status || "uncertain");
          const fill = (s==="present") ? "E8FFF0" : (s==="absent" ? "FFECEC" : "FFF7E8");
          const cell = (txt, mono=false) =>
            new TableCell({
              shading: { type: ShadingType.CLEAR, color: "FFFFFF", fill },
              children: [new Paragraph({ children: [new TextRun({ text: String(txt), font: mono ? "Consolas" : "Calibri" })] })],
            });
          return new TableRow({
            children: [
              cell(p.name),
              cell(s.toUpperCase()),
              cell(Number(p.presence_score).toFixed(3), true),
              cell(Number(p.confidence).toFixed(3), true),
              cell(Number((p.evidence && p.evidence.edge_f1 != null) ? p.evidence.edge_f1 : 0).toFixed(3), true),
              cell(Number((p.evidence && p.evidence.boundary_support != null) ? p.evidence.boundary_support : 0).toFixed(3), true),
              cell(Number((p.evidence && p.evidence.contour_support != null) ? p.evidence.contour_support : 0).toFixed(3), true),
              cell(Number((p.evidence && p.evidence.edge_ssim != null) ? p.evidence.edge_ssim : 0).toFixed(3), true),
            ],
          });
        }),
      ];

      const table = new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows,
      });

      const doc = new Document({
        sections: [{ children: [header, meta, table] }],
      });

      const blob = await Packer.toBlob(doc);
      downloadBlob(blob, `${sample.sample_id}_per_part_results.docx`);
    }

    async function main(){
      RESULTS = await loadResults();
      const sel = $("sampleSelect");
      sel.innerHTML = "";
      for(const s of RESULTS.samples){
        const opt = document.createElement("option");
        opt.value = s.sample_id;
        opt.textContent = s.sample_id;
        sel.appendChild(opt);
      }
      CURRENT = RESULTS.samples[0];
      setImages(CURRENT);
      renderTable(CURRENT);

      sel.addEventListener("change", () => {
        const id = sel.value;
        CURRENT = RESULTS.samples.find(s => s.sample_id === id);
        setImages(CURRENT);
        renderTable(CURRENT);
        drawHighlight(CURRENT, null);
      });
      $("filter").addEventListener("input", () => renderTable(CURRENT));

      $("btnPdf").addEventListener("click", () => {
        if(!CURRENT) return;
        openPrintView(CURRENT, getVisibleParts(CURRENT));
      });
      $("btnDocx").addEventListener("click", async () => {
        if(!CURRENT) return;
        $("btnDocx").disabled = true;
        try{
          await exportDocx(CURRENT, getVisibleParts(CURRENT));
        } finally {
          $("btnDocx").disabled = false;
        }
      });
      $("btnCsv").addEventListener("click", () => {
        if(!CURRENT) return;
        exportCsv(CURRENT, getVisibleParts(CURRENT));
      });

      // resize canvases on image load / window resize
      const onResize = () => drawHighlight(CURRENT, null);
      window.addEventListener("resize", onResize);
      ["cadOverlay","realOverlay"].forEach(id => $(id).addEventListener("load", onResize));
    }
    main().catch(err => {
      console.error("main() error:", err);
      var msg = "Error initializing report:\\n\\n" + (err && err.stack ? err.stack : err);
      document.body.innerHTML = "<pre style='color:#fff;background:#111;padding:20px;white-space:pre-wrap'>" + msg + "</pre>";
    });
  </script>
</body>
</html>
"""
    return tpl.replace("__EMBEDDED_RESULTS_JSON__", embedded_results_json)


