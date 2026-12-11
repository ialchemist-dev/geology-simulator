# Provenance & Open-Source Scientific Lineage

## License
Source code in `release_src/` is provided under the MIT License (original C++17 and Python implementation written cleanly from published geophysical equations).

## Published Algorithmic & Physical References

1. **Coupled Bedrock–Alluvial Fluvial Incision & Deposition (SPACE 1.0)**
   - Shobe, C. M., Tucker, G. E., & Barnhart, K. R. (2017). *The SPACE 1.0 model: a Landlab component for 2-D calculation of sediment transport, bedrock erosion, and landscape evolution.* Geoscientific Model Development, 10, 4577–4604.
2. **Nonlinear Critical-Slope Hillslope Diffusion**
   - Roering, J. J., Kirchner, J. W., & Dietrich, W. E. (1999). *Evidence for nonlinear, diffusive sediment transport on hillslopes and implications for landscape morphology.* Water Resources Research, 35(3), 853–870.
   - Hanks, T. C., Bucknam, R. C., Lajoie, K. R., & Wallace, R. E. (1984). *Modification of wave-cut and faulting-controlled landforms.* Journal of Geophysical Research, 89(B7), 5771–5790.
3. **Exact Priority-Flood Depression Filling**
   - Barnes, R., Lehman, C., & Mulla, D. (2014). *Priority-Flood: An optimal depression-filling and watershed-labeling algorithm for digital elevation models.* Computers & Geosciences, 62, 117–127.
4. **Multiple Flow Direction Partitioning**
   - Holmgren, P. (1994). *Multiple flow direction algorithms for runoff modelling in grid based elevation models: An empirical evaluation.* Hydrological Processes, 8(4), 327–334.

## Elevation Data Policy
- No raw DEMs, GeoTIFFs, binary caches, rendered PNGs, or videos are bundled inside `release_src/`.
- Reference terrain evaluations use official **USGS 3D Elevation Program (3DEP)** 1/3 arc-second (~10 m) digital elevation models (U.S. Geological Survey, Public Domain / CC0) and **Utah Geological Survey (UGS)** public quaternary fault traces where applicable.
