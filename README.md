# VectorDrifting

A minimal SVG-to-image playground with independent inputs, two modes, and SVG/GIF exports.

- **Drift** — extracts target contours and computes a fresh correspondence on Run; source paths split, move, reshape, and regroup in a browser physics simulation.
- **Optimize Lite** — a real pixel-loss solver in a browser Worker. Each candidate renders the current SVG against the target, then accepts improving point, color, and opacity updates. Current residuals drive path splitting and new detail. No fitted endpoint or replay is loaded. This portable solver uses coordinate search, **not DiffVG**; quality and speed differ from the original native DiffVG experiment.
- Optimize has no default step limit and stops when normalized pixel error falls below 0.1% (loss < 0.001). Enter a positive whole-number step limit in Settings to cap a run; leave it empty for no cap. This is a pixel metric, not semantic accuracy. Some inputs may not reach the threshold; Pause and Reset remain available.
- Source SVG and Target Image examples are independent. Supported formats are listed on each panel: Source `.svg`; Target PNG / JPEG (`.jpg`, `.jpeg`) / WebP; Output SVG / animated GIF.
- Info contains run metrics and method details. Settings contains calculation and motion controls.
- **Final cleanup** (enabled in Settings) proposes topology-preserving polygon simplification, safe same/near-color unions and 0.2 px grid snapping. It preserves overlapping translucent paint and layer order. Browser render checks reject candidates with excessive appearance change or loss, and retain the original result on failure. Path count may decrease by grouping disconnected contours as compound paths; this does not imply semantic reconstruction.
- SVG exports current editable paths. GIF exports actual states from the current run at 384×384, with bounded temporal sampling for long runs. No precomputed animation is bundled.

## Run locally

Requires Python 3.12+ and a modern browser with Workers and OffscreenCanvas.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/serve.py --port 8770
```

Open `http://127.0.0.1:8770` and press Run. The default mode is Drift.

## Deploy on Vercel

Import this repository. `vercel.json` serves `public/` and the synchronous Python endpoint `api/prepare.py`. No database, API keys, or native DiffVG build is required.

```sh
vercel --prod
```

The stateless endpoint computes every request in memory. Drift sends both normalized inputs to the server. Optimize sends only the source SVG for parsing; target pixels and optimization remain in the browser. If final cleanup is enabled, the resulting vector paths (including target-derived geometry and colors) are sent to the server for simplification; no target raster is sent in that mode. The app does not persist uploads or results on the server. Vercel may retain operational request logs according to the deployment settings.

Limits: combined JSON input ≤4 MB; source SVG ≤2 MB; normalized target 512×512. Pure-color paths, basic shapes, holes, strokes, transforms and basic clipPath geometry are supported. Harmless SVG Repo / Iconify metadata and legacy external DOCTYPE declarations are cleaned automatically (no DTD is fetched). Linear and concentric radial gradients with pad spread are approximated by clipped vector color bands for the solvers; the original gradient remains in the input preview. Expand text, filters, masks, external references, off-center/repeating gradients and nested or group objectBoundingBox clips first. Computation timing depends on input complexity, browser, and server cold starts.

## Algorithms and limits

Drift uses Lab palette reduction, contour extraction, spatial nearest-neighbor candidates, candidate-restricted one-to-one matching (dense assignment avoids degeneracy with repeated centroids), polygon cutting/union, damped springs and spatial-hash contacts. This mode prepares target contours before motion; it is not iterative raster optimization.

Optimize uses Canvas rasterization, a three-scale RGB objective (0.75 / 0.18 / 0.07), analytic color/alpha proposals, coordinate search, and residual-driven topology proposals. It is a fitting prototype: it may settle in a local minimum, create fragments, or fold curves. No semantic tree skeleton, topology guarantee for the whole fitting process, or GPU acceleration is claimed. Cleanup separately checks polygon topology and validates raster appearance at 256 px; this finite-resolution check cannot guarantee identical appearance at arbitrary zoom. Source cubics remain editable; arcs and strokes are converted during parsing.

The native DiffVG CPU research prototype remains in the original local research project; it is not included in this deployment.

## Validation

```sh
python -m unittest discover -s tests -p 'test_*.py'
npm test
```

Browser QA checks both modes, independent example selection, pause/resume, hidden settings/info, and actual GIF encoding.

## Credits

- Tree SVG: Google Noto Emoji, Apache-2.0; see `licenses/NOTO_LICENSE*` and [Noto Emoji](https://github.com/googlefonts/noto-emoji).
- Autumn target: user-provided artwork, supplied for this project.
- Flower, house, ring, butterfly, castle and star examples: project-authored illustrations.
- polygon-clipping 0.15.7 and gifenc 1.0.3: MIT; notices in `licenses/`.
- Related work: [Obamify](https://github.com/Spu7Nix/obamify), [DiffVG](https://github.com/BachiLi/diffvg), [LIVE](https://github.com/Picsart-AI-Research/LIVE-Layerwise-Image-Vectorization).
