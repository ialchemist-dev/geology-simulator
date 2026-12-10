# Geology Simulator: delivery program

## Ship a tool, not a video of a mockup
A geologist must be able to start blank, sketch a horizon, define strata, add/edit and replay geological events, inspect the same three-dimensional material volume from multiple cuts, run erosion/deposition, then save, reopen, and export. Match behavior observed in the public [reference export](https://rapidgeology.com/examples/fault-erosion-3d.html); no claim that the authoring solver has been inferred.

## Roles and gates

| Role | Owns | Evidence |
| --- | --- | --- |
| Geoscience lead | Units, event semantics, geological plausibility, independent references | Scientific assumptions & claim register |
| Kinematics engineer | Stratigraphy, planar and listric fault models, fold event representation | Analytical marker offset, footwall, inverse, and Jacobian |
| Landscape engineer | Erosion, transport, deposition, surface-to-volume coupling | Analytic slope, open/closed budget, timestep and grid sensitivity |
| Interaction designer | Sketching, timeline, edits/solve, 3D cuts, save/reopen/export | Reproducible blank-project desktop walkthrough |
| Performance engineer | Solve/mesh/render measurements; optimization only after baseline | Hardware, grid, wall time, renderer; regressions recorded |
| Independent tester/evaluator | Owns test fixtures, parity matrix and failure criteria; no self-approval | CI checks, measured-vs-expected, negative results |
| Release producer | Records and verifies continuous real-app demonstration | Private MP4, tested commit, chapters, limitations |
| Coordinator | Worktrees, conflict resolution, checkpoints and release gate | Decisions in tracker; promotion to owner for sign-off |

Antigravity [Teamwork](https://antigravity.google/docs/teamwork/) for milestone coordination, [Swarm](https://antigravity.google/docs/swarm/) for bounded independent reviews. Neither replaces durable issue state, Git commits, named benchmark files or verification. Use scripted deterministic testing and the CLI as restartable fallbacks; jobs only receive necessary project inputs. No cross-vendor popularity ranking is assumed.

## Milestones / tracker seed

1. **Foundation:** public sanitized repository, local reproducible run, CI, owner lanes, safe state recovery. No generated logs or local settings.
2. **Authoring:** sketch plus layer editing, visible sequence, variable slip, intermediate replay. Numerically validate a planar marker and inspect an incised profile.
3. **Volume and landscape:** explicit process order, independently integrated solid-volume budget, convergence and directional sensitivity. Separate prescribed geometry from physically validated mechanisms.
4. **Inspection and persistence:** XYZ cuts, useful exploded strata and visibility controls, explicit folder-free JSON reopen and independent VTK reader verification.
5. **Performance:** separate solve/mesh/interaction timings; compare warm vs cold and two resolutions; optimize only bottlenecks.
6. **Acceptance video:** record a continuous real-app run from blank through independent VTK reopening. Show the pinned commit, exact units, measured numerical cross-checks and limitations. Report observed vendor behavior separately from science. Owner gets video and test evidence; no public video publication assumed.

Public baseline passes 26 Node tests. Desktop edit, solve, and X cut were exercised on the original baseline. Broader UI and download/re-import verification are still open.
