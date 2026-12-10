# Independent numerical references

Run with Node 22: `node --test benchmarks/structural-reference.test.cjs`, or include the fixtures automatically with `node --test`.

The fixture is synthetic, uses meters, has a z-up frame, and disables erosion. It is not derived by running the solver or tracing the proprietary viewer. A 45° planar fault with strike slope 1/4 has plane equation `x+z = 380 +(y-80)/4`. For the hanging wall, a 35 m vertical drop implies 35 m eastward movement along this plane at fixed y; a two-bed marker moves from 240 m to 205 m. The footwall marker stays at 240 m. An edited 75 m drop moves the hanging-wall marker to 165 m. The fixture samples on both sides of contacts and compares all 1,600 material/block cells of both model states against those closed-form planes. A separate bounded 250 m solve verifies that an out-of-domain roof is flagged rather than used as a geological horizon.

Exact coordinate checks use 1e-9 m tolerance on noninteger arithmetic and exact equality for integers. Discrete IDs are exact at the stated voxel centers. Surface heights are checked within the declared bisection precision; a matching clip is not a claim of strata extending to that elevation. These checks do not validate a stress solver, natural geology, the renderer, or Rapid Geology parity.
