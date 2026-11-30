# Isolated Charge Attack FLIP study

The two prior prototypes are preserved under [checkpoints](../checkpoints/2026-11-26-flip-study/SHA256SUMS.txt), plus a checksum-verified copy of the first FLIP bake in the generated Preserved directory. This study uses the existing Charge preview renderer in an isolated DW3R sandbox. The comparisons use the existing opaque stock finish and the same strike origin, direction and paused camera within each game capture group.

## What the measurements describe

- Primary markers are the liquid solver's FLIP particles. The raw render shows those exact positions as amber points. It excludes secondary spray, and dot size is a visualization convention. The same coordinates were read from Blender's evaluated FLIP system and independently from a Mantaflow VDB cache. The two paths agreed within 2 µm in the checked frames.
- Raw connectivity uses face-connected occupied solver cells. It is a proxy for whether the marker support remains connected. A marker's volume can change through reseeding, so its group fraction is neither a physical mass fraction nor a conserved quantity.
- The diagnostic surface called SolverInterface is the zero contour of the cached solver level set. Its extraction region is padded around the primary markers and checked for liquid on each crop boundary. The production-style Blender mesh is a separate surface built from the same fluid data by Blender's Mantaflow particle mesher.
- Mesh components are connected by shared vertices. Volume and volume-equivalent fragment diameter use closed surfaces. Diameter bins are under 1 cm, 1–3 cm, 3–12 cm, 12–25 cm and at least 25 cm. A ray from a sampled triangle measures thickness only when it leaves through an opposing face of the same closed component. The tabulated quantiles are area-weighted estimates.
- The same-state mesh variants keep the cache byte-for-byte identical. They change the render-mesh radius, upscale factor and positive/negative smoothing in separate bakes. The solver's own particle radius is a separate study input and changes the simulation state.
- Boundary margins use the primary marker positions in the original simulation domain. A late burst can also leave the parked game camera. Camera framing is not evidence of solver clipping.

## Units and parameter mapping

The domain is 4.55 × 2.80 × 2.44 Blender length units with a one-metre scene scale. Manta's nominal cell size is the longest axis divided by the longest-axis resolution. The cache records the rounded grid dimensions and nominal cell width. The authored lamella center thicknesses are 52–76 mm, with tapered rims below those values. Surface thickness measured after solve and reconstruction differs from those source values.

| Longest axis resolution | Grid | Nominal cell | Authored center thickness in cells |
| ---: | --- | ---: | ---: |
| 184, first FLIP checkpoint | 6.40 m longest side | 34.78 mm | 1.78–2.93 for that checkpoint's 62–102 mm sources |
| 256 | 256 × 158 × 137 | 17.77 mm | 2.93–4.28 |
| 384 | 384 × 236 × 206 | 11.85 mm | 4.39–6.41 |
| 512 | 512 × 315 × 275 | 8.89 mm | 5.85–8.55 |

Blender computes kinematic viscosity as base × 10^-exponent. Mantaflow normalizes by the longest domain side squared and applies velocity diffusion proportional to νΔt/Δx². The base test submits 3 × 10⁻⁶ m²/s. The lower-viscosity test submits 3 × 10⁻⁷ m²/s, which the six-decimal parameter serialization rounds to zero. The exported Mantaflow script confirmed both values before domain normalization. Surface tension is passed directly into the pressure solve as a coefficient of the curvature term. The verified source gives no conversion for interpreting the field as a physical N/m value. The emitted coefficient changed in the exported Mantaflow script, yet marker snapshots were bit-identical for 0.08 versus 0.008 at 256 across 73 frames and 0.08 versus 10 at 112 across 30 frames. This is a result for this setup and build. The source and cache evidence do not explain the lack of response. [Blender parameter mapping](https://raw.githubusercontent.com/blender/blender/2f5ec98689b8/intern/mantaflow/intern/MANTA_main.cpp) · [Mantaflow unit conversion](https://raw.githubusercontent.com/blender/blender/2f5ec98689b8/intern/mantaflow/intern/strings/fluid_script.h) · [Pressure solver](https://raw.githubusercontent.com/blender/blender/2f5ec98689b8/extern/mantaflow/preprocessed/plugin/pressure.cpp)

The three overlapping source shapes, gravity and base initial velocity are held fixed across resolution and reconstruction controls. The source-separated test moves the three shapes apart while keeping their nominal volumes. Moving them changes overlap and the total union volume. Directional strain tests vary the relative velocities using the same sources. Blender selects the strongest source velocity where the emitters overlap, so a steep velocity setting cannot represent an arbitrary continuous velocity field inside a single overlapping volume. [Blender flow sampling and merge](https://raw.githubusercontent.com/blender/blender/2f5ec98689b8/source/blender/blenkernel/intern/fluid.cc)

## Findings

- Increasing the grid resolution resolved finer surface features. The matched 256 and 384 domains ran through 360 ms. The 512 bake was stopped after a verified 105 ms snapshot when free physical memory fell below 1 GiB. At 105 ms, the 512 solver interface had a 28.6 mm median opposing-face thickness and two 3–12 cm volume-equivalent components. Its largest closed component still contained 99.71% of the closed volume, and one occupied-cell group held 99.956% of the primary markers. The 384 solver interface still held 99.96% in its largest closed component at 195 ms.
- The 256 base result develops some openings after the first ejection, but one group still holds 99.96% of the primary markers at 145 ms. A zero-contour measurement of the solver state grows from 32.3 L at ejection to 96.3 L at 350 ms, estimated by counting negative cells. The Blender reconstruction grows from 23.9 L to 53.4 L over the same interval. These values describe the enlarged simulation volume used for staging. They are evidence of numerical thickening and volume drift, not a direct measurement of physical liquid mass.
- Reconstruction makes a separate contribution. At 260 ms, reducing only the Blender mesh radius from 1.30 to 0.95 raises the component count from 5 to 27 and recovers three 3–12 cm components from the same cache. Median thickness falls from 24.8 to 18.7 mm. At 350 ms, 43 of the 63 components in the smaller-radius reconstruction are below 1 cm in volume-equivalent diameter. More components alone do not produce a readable spray. The radius parameter is in mesh-grid units, so raising upscale with the same numeric radius also changes the effective world-space support.
- Separating the sources eliminates the central merge at release, but the emission starts as three independent masses. Increasing shear and longitudinal velocity spread stretches the rim and creates clearer openings around 105 ms. The stretched run still holds essentially all its interface volume in one component at 260 ms. Its primary markers come to within one nominal cell of the domain bounds late in the run, so that run is not the staging candidate.
- Lowering the solver particle radius from 1.0 to 0.72 reduces the volume growth, but the primary support remains essentially one cluster at 260 ms. The lower-viscosity control changes the raw solver positions without freeing the main mass. Lower tension alone gives no measurable change for this setup.
- The compact default and deflector domains contain all 73 primary marker sets with zero markers within two nominal resolution cells of the boundary. The closest deflector marker is 178 mm from the domain boundary. The independent fragments in that candidate occur inside the solved domain, away from the boundaries.

## Review candidate

The selected candidate uses three offset oblique deflectors at resolution 224, with a 1.5 m/s longitudinal speed offset between adjacent sources, a solver particle-radius factor of 0.85 and a surface tension setting of 0.025. The Blender particle mesh uses radius 1.10, 2× upscale and zero positive/negative smoothing. The deflectors break up a connected emission without inserting artificial holes, tapering the mesh or removing primary markers from the playback. The renderer uses the solved mesh and the solved secondary spray.

At comparable game scale, the candidate is thinner late in the burst and yields more medium fragments than the prior FLIP version. At 195 ms its median thickness is about 22.9 mm versus 28.1 mm, with two medium components versus one. At 350 ms it has eight medium components versus four. These gains are insufficient for the target. In DW3R the attached fine spray looks grainy, and a trailing lobe stays near the deflector origin. The broad sheet reads as a single moving body at gameplay distance. The biggest component still contains 98.45% of its closed volume at 350 ms. The prior procedural version retains the clearest early holes and branching, and loses much of its readable mass earlier.

| Candidate age | Closed components | Largest closed-volume share | Medium components | Median thickness |
| ---: | ---: | ---: | ---: | ---: |
| 40 ms | 1 | 100% | 0 | 52.5 mm |
| 70 ms | 1 | 100% | 0 | 42.1 mm |
| 105 ms | 2 | 99.99% | 0 | 33.0 mm |
| 145 ms | 11 | 99.88% | 1 | 29.2 mm |
| 195 ms | 11 | 99.85% | 2 | 22.9 mm |
| 260 ms | 27 | 99.34% | 4 | 19.6 mm |
| 350 ms | 33 | 98.45% | 8 | 17.8 mm |

For the matched render, the previous FLIP retains its previous comparison scale of 0.72 and the deflector candidate uses 0.90. The comparison prioritizes direction, reach, placement and lighting. At 105 ms the previous FLIP render encloses about 13.8 L and the candidate about 20.7 L. Their ejection volume and travel cannot both be matched with a uniform scale. The procedural checkpoint has an authored sheet and separate fragment meshes, so its volume is not a comparable fluid metric.

The next solver experiment I would prioritize is a single continuously seeded lamella with a pointwise directional velocity field and explicit reseeding controls. Houdini's FLIP solver exposes per-particle velocity, reseeding, particle separation and droplet controls. Replaying its mesh and raw particle evidence through the same comparison would help test whether separating the physics and surface reconstruction controls lets the 130–200 ms breakup meet the target. [SideFX FLIP Solver](https://www.sidefx.com/docs/houdini/nodes/dop/flipsolver.html)

## Reproduce the study

Use the Blender 4.5.17 portable executable from the previous prototype. The game comparison uses the same dark stock material and ProceduralMeshComponent path. Run the following from the repository root. Choose an empty output directory for each simulation.

```powershell
$blender = Get-Content 'build/ChargeBloodFluid/tools/blender-path.txt'
$source = 'Prototypes/ChargeBlood/FlipStudy'
$run = 'build/ChargeBloodFlipStudy/Deflector-reproduction'
& $blender -b --python-exit-code 2 --python "$source/solve.py" -- $run --resolution 224 --deflector --stretch 1.5 --particle-radius 0.85 --tension 0.025
& $blender -b --python-exit-code 2 --python "$source/solve.py" -- $run --resolution 224 --mesh thin
& $blender -b --python-exit-code 2 --python "$source/measure.py" -- "$run/thin" "$run/measure-thin.json" --state $run --scale .90
```

The sandbox scripts use Playtest.lua as main.lua, with Frame.lua, Render.lua and GoreGeometry.lua from the preserved snapshot. The procedural Preview.lua and Surface.lua are in the Scripts directory's checkpoint subfolder. DataPath.lua returns previous and study tables each containing frames and scale. Frame paths are absolute and end in a slash. The review path uses a copied save profile and UE4SS. A native integration through the existing combat hook remains pending because the matched result still misses the target for fragmentation.

### Completed comparisons

At 260 ms, the four Blender reconstructions below use the same byte-for-byte primary cache. Their shared cache hash and all sample distributions are in the generated Study metrics.json and Study metrics.csv files.

| Single change from the 256 baseline | Closed components | 3–12 cm components | Median thickness |
| --- | ---: | ---: | ---: |
| Baseline radius 1.30, 2× upscale, smoothing 1/1 | 5 | 0 | 24.8 mm |
| Radius 0.95 | 27 | 3 | 18.7 mm |
| Upscale 3× | 43 | 3 | 18.6 mm |
| Smoothing 0/0 | 5 | 0 | 25.3 mm |

The side-by-side studio volume control matches both FLIP versions' initial enclosed mesh volume of approximately 8.8 L at the expense of matching their flight reach. It displays the primary surfaces only. The full DW3R review includes both versions' solved secondary spray and the procedural checkpoint's authored droplets.

DW3R 1.1.0.0 with UE4SS 3.0.1 Beta #0 captured 123 staged images, ending with the pause state and camera restored. The gameplay-distance and close-up groups have eight timestamps each. The secondary angle shows 70, 130 and 195 ms. The videos sequence 22 timed samples per version at 60 fps and 15 fps to show normal and quarter speed. These are staged render comparisons. Continuous playback during an actual damaging Charge Attack remains unverified. The source checkpoints and Morale Matters 2.0.0 release archive passed the checksum checks.
