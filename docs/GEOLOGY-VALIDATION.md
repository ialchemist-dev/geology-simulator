# Geological validation and claim limits

This is a synthetic, prescribed **kinematic** forward model. Scientific
verification means agreement with independently derived geometry and budgets,
not visual similarity. The public [RapidGeology fault/erosion export][rapid]
is a reference for the visible workflow and outputs only. Its authoring
controls, units, numerical solver, and quantitative accuracy are not
established by the export. Do not label our model equivalent, field calibrated,
a stress solver, a restoration with measured strain, or a forecast.

## Implemented controls and acceptance tests

Coordinates and displacements are in metres, z positive upward; time
parameters in this project are years. Use unexaggerated coordinates for every
measurement. Dimensions and origins are also required in exported fixtures.
Compare the analytic point sampler before rasterization, then check the same
fixture in the cell-centre volume. Near an interface compare distances,
not label equality at exactly the discontinuity.

| Event / control | What is actually computed / what is not | Independent verification gate |
| --- | --- | --- |
| Base and strata | Piecewise-linear profile in x, constant beyond its ends, plus linear rise or fall along y; units stack by **vertical** thickness. No true-normal thickness on dipping horizons, compaction, pinch-outs, facies or age inference. | Horizontal marker at 100 m with 20 m and 30 m units: rock contacts at 100, 120 and 150 m, sampled just either side. With a 0.1 strike gradient, sections 100 m apart in y move contacts by 10 m without changing the vertical thickness. |
| Planar fault | Analytic fault plane; signed vertical throw applied only to the hanging wall. The associated heave follows the plane in x at constant y. Throw is not total slip; the section dip is not necessarily true plane dip when strike slope is nonzero. Finite strike uses a cosine taper and drag uses Gaussian decay across the signed x offset, not stress-derived displacement. | At zero strike slope, 45° section dip, direction +1 and throw −20 m: a hanging-wall marker drops 20 m and moves +20 m in x; footwall unchanged. Check opposite throw and dip direction, signed distance to the fault preserved and forward→inverse error below 1e−8 m on an ordinary kilometre-scale fixture away from the fault. Zero throw must give coordinate identity (fault block labels may remain). |
| Listric fault | Prescribed square-root curvature matched to the two section dips; below the nominated detachment it continues with the minimum dip. Motion follows curves offset in x from the fault surface. This is neither a physical décollement nor a calibrated rollover geometry. | For surface/minimum dips of 60°/15° and z anchors of 800/100 m, independently measure local slopes at anchors, check tangent continuity across 100 m, test inverse on both sides of the join, and verify heave is larger at the shallower **dip angle** for equal small vertical displacement, with no footwall motion. |
| Fold | A cosine displacement strictly in z; optional envelopes localize it in x and y. Not a buckle/slip-fold mechanism and not normal-thickness-preserving. | With zero phase/envelopes, wavelength 400 m and amplitude 30 m, check +30, 0, −30 m at offsets 0, 100, 200 m at fixed y. Verify x and y are unchanged and contact ordering survives. |
| Sequence and volume | Forward order is chronological, inverse reverses it; regular cells classify at their centres. Landscape acts after structure, on a single top per x–y column. Roof clipping, footprint holes and internal air may invalidate height-field interpretations. Not simultaneous deformation and deposition. | Run A→B and B→A for an overlapping, non-commuting fold/fault fixture. Each must round-trip away from discontinuities, but give different predictions at selected sites. For the same plane compare exact vs raster interfaces at three spacings and bound simple axis-aligned contact error by half the vertical spacing. Test clipped/holed columns and verify that cross-sections and VTK show the same labeled volume. |
| Erosion / transport / deposition | D8 slopes use metric distances; drainage area is a proxy for discharge. Incision uses E = K A^m S^n with dimensionless slope and [K] = m^(1−2m)/yr. Settling is a prescribed slope/step-length fraction; zero porosity, no rainfall field, grain sizes or hydrodynamics. Open edge sinks export sediment; closed and interior sinks store it. The cap/substeps can affect effective incision; neither mass closure nor mesh refinement implies physical accuracy. | For a sloping plane and small cap-inactive dt, recompute drainage area, height loss = E × dt in m, volume = height loss × cell area in m³ independently. Test zero forcing and flat terrain, open vs closed outlet, and storage in an interior sink. Use height differences, not voxel counts, for the balance: rock removed minus net stored solids minus export; require absolute residual ≤ 1e−8 m³ or relative ≤ 1e−9 of the mobilized volume, whichever allows more. Report separate grid, rotation (D8 bias) and timestep sensitivity; on a prescribed routing fixture refinement should improve the error, not just preserve a bounded run. |

Also test finite-strike symmetry and zero displacement at the taper endpoint;
a zero strike length means unbounded along strike in this implementation.
Away from discontinuities the current fold is a vertical shear, and each fault
is a vertical shear in fault-relative coordinates, so their local Jacobian
determinants should approximate 1 for the individual event and for compositions.
That does not prove conservation of resolved voxel volumes in a clipped domain.

## Next science gates, not yet capabilities

1. **Structural benchmark:** compare a known synthetic offset marker, rollover
   and fault intersection against independent equations and a separate
   implementation such as [LoopStructural][loop] and its [fault-frame
   benchmarks][loopfault]. Record event order and sign; export point errors,
   horizon distances and topology rather than select agreeable screenshots.
2. **Surface benchmark:** compare the zero-settling incision limit and idealized
   deposition cases to [SPACE][space] as a literature baseline, not a promise
   of identical formulations. Add rotated and non-square grids, and document
   whether sinks are deliberately retained or routed across flats/spill
   points. [Priority-Flood][priority] is a reference for a future, explicit
   routing alternative, not the current solver.
3. **Data conditioning:** begin with a public, explicitly licensed map + DEM
   and documented contacts/orientations or borehole picks. Store source
   version, coordinate reference system, datum, uncertainty, and observation
   type. Separate hard constraints from uncertain picks; independently hold
   out whole boreholes or section transects rather than random nearby points.
   Report contact residuals in m, angular residuals in degrees, failures to
   honor cross-cutting topology, and parameter sensitivity before considering
   any inverse fitting. Multiple geometries may fit sparse picks. Until that
   gate passes, no claims about subsurface accuracy, drilling, or forecasting.

[rapid]: https://rapidgeology.com/examples/fault-erosion-3d.html
[loop]: https://doi.org/10.5194/gmd-14-3915-2021
[loopfault]: https://doi.org/10.5194/gmd-14-6197-2021
[space]: https://doi.org/10.5194/gmd-10-4577-2017
[priority]: https://doi.org/10.1016/j.cageo.2013.04.024
