# Charge Attack particle-fluid benchmark

The particle solve gives the strike a folded front at 40–70 ms and a visible network of liquid rims at 147 ms. The revised procedural version has a cleaner surface at 70–105 ms, then loses most of its readable mass earlier. The simulation comes closer to the cinematic still during breakup. Its early front is bulky and its late web stays connected for too long.

## Visual evidence

All six requested times are exact solver states, including 147 and 193 ms. A and B share the origin, strike basis, held camera, lighting, and game age within each pair. A uses the unchanged seed-513 checkpoint and its four opaque regions. B uses the stock core finish across the surface. The 0.90 scale puts B's leading marker 1.83 m along the strike at 105 ms. The two effects have different initial volumes. At zero age B already contains a compact release volume.

- [Matched detail at all six ages](../../../build/ChargeBloodParticle/Review/Liquid%20detail.png), [close camera](../../../build/ChargeBloodParticle/Review/Close-up.png), [gameplay distance](../../../build/ChargeBloodParticle/Review/Gameplay%20distance.png), and [second angle](../../../build/ChargeBloodParticle/Review/Secondary%20angle.png).
- [Side by side at 147 ms](../../../build/ChargeBloodParticle/Review/At%20147%20ms.png) uses the same unscaled crop of each close-camera frame. The [original 1920 × 1080 screenshots](../../../build/ChargeBloodParticle/Live/User/Saved/Screenshots/Windows/) retain the full camera view.
- [Cinematic still above the 105 and 147 ms game comparisons](../../../build/ChargeBloodParticle/Review/Cinematic%20reference.png). The upper crop uses the original composition and lighting. The four game crops beneath it share a fixed scale and camera.
- [Normal speed](../../../build/ChargeBloodParticle/Review/Normal%20speed.mp4) and [quarter speed](../../../build/ChargeBloodParticle/Review/Quarter%20speed.mp4) sequence 25 paused-world samples of each technique from 0 to 400 ms. The presentation repeats three times, holding the last frame between bursts. In the movie B samples the closest 5 ms mesh. A evaluates the requested age directly.
- [Continuous battle recording](../../../build/ChargeBloodParticle/Review/Charge%20combat.mp4) shows a damaging AI Charge at about 3.8 seconds. [Four frames from the recording](../../../build/ChargeBloodParticle/Review/Combat%20detail.png) share a crop. Their labels are movie times.
- [Game material control](../../../build/ChargeBloodParticle/Review/Game%20materials.png) and [external Cycles control](../../../build/ChargeBloodParticle/Review/Studio%20materials.png).
- [Capture index](../../../build/ChargeBloodParticle/Review/Capture%20index.csv), [per-frame measurements](../../../build/ChargeBloodParticle/Review/Breakup.csv), and [particle states and full-resolution game meshes](../../../build/ChargeBloodParticle/Charge%20Particle%20Bake.zip).

The supplied cinematic still is `D:\02_TARGET_cinematic_liquid_strands.png`. It shows long parallel streams passing through tangles of narrower, branching rims. Several depth layers contribute to the silhouette, and light picks out short sections of individual strands. This is a single image, so its timing and rate of breakup cannot be measured from the reference. The matched capture ends at 400 ms with visible liquid still in flight. The experiment establishes breakup over that interval. It does not establish a natural end to the effect.

| Phase | What the matched DW3R images show |
| --- | --- |
| 40–70 ms | A forms a triangular wedge. B has a wider round tail, an upturned lip and overlapping folds. Its silhouette reads as liquid more readily from the second angle, although its thick center can still look solid. |
| 105 ms | Background becomes visible through B's membranes and along the leading rim. A has larger clean openings and fewer grainy highlights. B has more depth across the strike. Its small pits and beads are finer and more evenly distributed than in the reference. |
| 147–193 ms | B retains connected strands while medium fragments and droplets detach. A's remaining fine fragments are hard to see against the tree. B retains a readable direction at both camera distances. Its outer rim forms a conspicuous long loop. |
| 260–400 ms | B separates progressively and drops under gravity. Several rounded strands and medium fragments remain on the last frame. Even at 400 ms the largest component contains about 22% of the reconstructed volume. The cinematic still's long, tapered streaks are stronger than those in either prototype. |

## Simulation and reconstruction

Earlier Mantaflow work isolated two causes of thick sheets. The primary liquid stayed connected as it stretched, and the meshing radius could reconnect nearby fragments. The deflector FLIP benchmark retained 98.45% of its reconstructed volume in one component at 350 ms. Those prior bakes, measurements, and the procedural diamond-pattern correction are preserved. Blender 4.5.17 and its FLIP solver were available locally. The installation search found neither a Houdini executable nor an Unreal Editor. NVIDIA Warp 1.19.0 ran on the RTX 3090 and provided GPU kernels and spatial neighbor queries for this independent solver. [Previous FLIP study](../FlipStudy/README.md) · [NVIDIA Warp](https://github.com/NVIDIA/warp)

The reversible baseline is the [November 26 source checkpoint](../checkpoints/2026-11-26-flip-study/). All 16 entries in its [SHA-256 manifest](../checkpoints/2026-11-26-flip-study/SHA256SUMS.txt) matched both their archived copies and their active sources after the experiment.

The source seeds one connected, curved liquid volume and assigns a spatially varying velocity along and across it. After release the particles interact through a poly6 density kernel, four iterative compression projections per half-millisecond step, short-range pairwise cohesion and XSPH-style velocity smoothing. Gravity and linear drag act throughout the 400 ms solve. There are no age-driven holes, separation events, strand paths, particle spawning or removal. Cohesion and velocity smoothing are artistic coefficients, with no calibration to the viscosity or surface tension of blood. [Macklin and Müller, Position Based Fluids](https://mmacklin.com/pbf_sig_preprint.pdf)

The selected strike uses 67,721 particles, nominal spacing 3.3 mm, an initial half-thickness of 36 mm, a cohesion coefficient of 650, velocity smoothing of 0.025 per substep, gravity of −9.81 m/s² and drag of 1.8/s. The initialization first relaxes overlaps. The unrelaxed, weakly cohesive pilot atomized into grain by 70 ms. At the coarser 4.5 mm spacing, raising cohesion from 650 to 1400 while holding the other inputs fixed increased the largest interacting group at 147 ms from 44% to 84%. The thicker emission and stronger longitudinal shear of the final candidate preserved broader early folds. These latter changes were evaluated together. In the paired gravity control the center of the burst at 400 ms was 0.627 m lower with gravity enabled.

Each particle contributes a smooth kernel oriented by its local neighborhood covariance. The anisotropic stretch preserves the kernel volume, and isolated markers receive a spherical kernel. Marching cubes extracts the common surface on a 2.5 mm grid. An independent droplet can therefore be a connected component of the same mesh as the sheet. The game receives every component, including the smallest ones. Some narrowly connected pieces depend on the finite kernel support. [Yu and Turk, Reconstructing Surfaces of Particle-Based Fluids](https://faculty.cc.gatech.edu/~turk/my_papers/particle_surfaces_tog.pdf)

| Age | Largest share of interacting particles | Largest share of surface volume | Medium pieces, 3–12 cm | Small pieces, 1–3 cm | Pieces under 1 cm |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 40 ms | 99.9% | 99.9% | 0 | 2 | 31 |
| 70 ms | 98.0% | 98.0% | 0 | 28 | 57 |
| 105 ms | 92.9% | 92.4% | 2 | 95 | 86 |
| 147 ms | 81.0% | 78.6% | 10 | 141 | 97 |
| 193 ms | 72.7% | 77.0% | 13 | 158 | 98 |
| 260 ms | 70.7% | 69.0% | 17 | 173 | 97 |
| 400 ms | 23.2% | 21.6% | 32 | 186 | 99 |

Sizes use volume-equivalent sphere diameter at solver scale, before the 0.90 game scale. The particle graph joins pairs within the 2.1-spacing force support. The separate surface measure uses vertex connectivity and signed enclosed volumes. Every particle persists, but reconstructed volume grows from 2.80 L to 3.93 L. The reconstruction therefore gives an approximate visual volume. The raw graph and the rendered surface both show separation.

At gameplay distance, A has more visibly red pixels at 70 ms (7,382 versus 6,024). By 147 ms that ordering reverses (536 versus 4,688), and persists at 193 ms (159 versus 4,124). This estimate counts pixels whose red excess increases against a median of the 12 same-camera exposures, inside a common crop. It misses dark or subpixel strands and depends on background contrast. [Visibility counts](../../../build/ChargeBloodParticle/Review/Visible%20red%20pixels.csv)

## DW3R playback and material

The isolated DW3R 1.1.0 run used UE4SS and the existing FLM1 reader. Each frame carries positions in centimeters, smooth normals and clockwise indices. The renderer recreates the procedural mesh section when topology changes and rotates the positions and normals into the strike basis. All 83 meshes passed size, index and normal checks. At the six requested ages plus both endpoints, every undirected triangle edge had exactly two incident faces. The stock, unmodified game renderer displayed 564,388 triangles at 105 ms. The 83 staged game screenshots include a three-way material comparison. This path needs no runtime Alembic importer.

The cooked package manifest contained **MI_Transmission_DS** and **MI_Default_Blend** under the Interchange glTF assets. Both loaded and produced valid dynamic material instances on the procedural mesh. The comparison at 105 ms uses the same frozen mesh, actor basis, camera and lighting. The stock opaque material gives dark legible rims. The transmission variant is also quite dark and much of its difference from stock is subtle. Alpha blending makes the same shape brighter red, at the cost of a more even, flatter finish. The controls change only these preview actors. The test establishes packaged material reuse. A separately authored and cooked Unreal shader was outside what the installed tools could validate.

The Cycles control compares a stock-like opaque finish with a wet opaque control and a wet transmissive finish using volume absorption. The last pair holds base color, roughness, IOR, lights and geometry fixed. Folded centers darken and thin edges admit more light. The studio's glancing highlights also reveal the grain in the particle surface. This physically thickness-dependent external shading remains distinct from the game's glTF material controls.

## Continuous battle capture

The Yellow Turban Rebellion recording shows one AI melee Charge with the simulated mesh in an unpaused battle. Event 24 had attack flags 2049. The native observer recorded the victim's HP falling from 84.919 to zero. The spectator camera already covered the exchange when the damage arrived. The effect starts near the victim's chest and points away from the attacker. This placement uses the existing victim contact proxy. The exact weapon contact point is unknown. The log records 17 distinct poses during this hit, from initial release through 373 ms. The combat player clears the remaining mesh when elapsed time exceeds 400 ms. [Native event and displayed pose times](../../../build/ChargeBloodParticle/Review/Combat%20events.log)

At 3.82 seconds the sheet is visible beside the victim and at 4.03 seconds it stretches across the soldiers to screen left. The bright stock hit flash, nameplate and mounted controls obscure some of the finer breakup. The staged close camera is better for judging perforations. Three earlier attempts using the player camera yielded no verified example of a player-originated Charge with the effect visible. The spectator test left the participants' health, attack values and combat decisions to the game.

## Reproduction

Run from the Morale Matters repository in PowerShell. Use an empty run directory. The captured bake is also available in the linked ZIP, with per-frame SHA-256 values.

```powershell
$python = 'build/ChargeBloodParticle/env/Scripts/python'
$source = 'Prototypes/ChargeBlood/ParticleStudy'
$run = 'build/ChargeBloodParticle/Strike-reproduction'
& $python "$source/solve.py" $run --strike --spacing .0033 --thickness .036 --cohesion 650 --viscosity .025
& $python "$source/surface.py" $run --cell .0025
$blender = Get-Content build/ChargeBloodFluid/tools/blender-path.txt
& $blender -b --python-exit-code 2 --python "$source/studio.py" -- $run "$run/Studio"
```

The recorded Python environment uses Python 3.14, warp-lang 1.19.0, NumPy 2.5.5, SciPy 1.18.1, scikit-image 0.26.0, Pillow 13.0.0 and imageio-ffmpeg 0.8.2. Blender uses its own Python. Exact archived samples at 147 and 193 ms occupy FLM1 slots 82 and 83. All other slots are the 200 Hz sequence from 0 to 400 ms.

The prepared game copy lives in `build/ChargeBloodParticle/Live`. Its GoreProbe Scripts folder uses this directory's Playtest.lua as main.lua and Render.lua, the preserved Fluid/Frame.lua, GoreGeometry.lua, and the checkpoint Preview.lua and Surface.lua under `checkpoint`. DataPath.lua supplies an absolute trailing-slash frames directory and scale 0.90. Launch with the sandbox's private User directory and advance Continue, Next and Start. The sequence restores the camera and unpauses the battlefield. Rebuild the plates and videos with `review.py build/ChargeBloodParticle --reference D:\02_TARGET_cinematic_liquid_strands.png`.

The separate `build/ChargeBloodParticle/Combat` sandbox uses the BloodStreamsReview native damage observer and its original INI. It also loads GoreCombat.lua and this study's Combat.lua. Its DataPath.lua selects the combat trial. The script preloads 25 hidden poses before resuming the battle. It can move the player or mount into encounter range and frame an exchange with a spectator camera. It reads committed health loss, attacker and target identities, attack flags and age from the existing native observer. Only a melee Charge can start the animation. The mesh follows the game's elapsed time and switches among the solved poses. The recording utility captures the sandbox window continuously.
