# Forward-Physics Landscape Evolution Engine & Multiscale Local-Detail Evaluator (`release_src`)

Clean, path-independent, source-only reference package for forward-physics geomorphology simulation (SPACE 1.0 + Roering nonlinear hillslope diffusion + 3D Lagrangian advected stratigraphy + Multi-Pass Implicit Coupled Holmgren MFD) and multiscale local-terrain-detail evaluation.

## Contents

- `engine/space_lem.cpp` — Self-contained C++17 forward landscape evolution kernel (`routing_mode=0` implicit D8, `routing_mode=1` explicit MFD fan, `routing_mode=2` multi-pass implicit coupled Holmgren MFD, exact per-step solid-equivalent mass conservation `< 1e-12`).
- `engine/build.py` — Out-of-tree on-demand compiler (`-O3 -std=c++17 -Wall -Wextra -fno-math-errno -shared -fPIC`) writing compiled shared libraries to `$SPACE_LEM_BUILD_DIR` or system temp so the source tree remains 100% binary-free.
- `engine/space_wrapper.py` — Python `ctypes` wrapper, deterministic target-independent 2D `1/f^beta` fractal roughness generator, and Barnes Priority-Flood D8 accumulation helper.
- `eval/multiscale_metrics.py` — Pure NumPy/SciPy multiscale evaluator separating partitioned elevation RMSE (vs `B0`/`B1` simple baselines) from local terrain detail: ridgeline extraction & displacement, channel network alignment & density, bimodal cliff/bench slope PDF, 2D radial FFT local roughness PSD (`60–250 m` & `250–800 m`), and composite `local_detail_index_0_100`.
- `eval/render_diagnostics.py` — Upgraded 8-panel `2000x1250` synchronized diagnostic sheet renderer (observed & simulated hillshades, translucent cyan/amber hillshade+contour overlay, ridgeline & channel skeleton overlay, residual map, matched 3D oblique perspectives, cross-front E–W profiles, slope PDF, and 2D roughness PSD).
- `tests/test_release_baseline.py` — End-to-end verification suite (0-warning build, `V1–V7 + V4d`, multiscale metric unit checks, 8-panel renderer smoke test, and source-tree hygiene check).

## Quick Start

```bash
python3 tests/test_release_baseline.py
```

Requirements: Python 3.9+, `numpy`, `scipy`, `matplotlib`, `Pillow`, and a C++17 compiler (`clang++` or `g++`).

## Scientific Disclaimer

All forward simulations evolve from independent initial surfaces (`tilted plane + deterministic target-independent 1/f^2 micro-roughness`) under explicit PDEs with exact solid-equivalent mass closure. Fitted parameter vectors represent physically plausible candidate histories under known rate–duration scaling symmetry (`0.5x / 2x` exact invariance) and are not externally dated site chronologies.
