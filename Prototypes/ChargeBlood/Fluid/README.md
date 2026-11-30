# Charge Attack fluid simulation experiment

This isolated Morale Matters prototype uses an offline Blender Mantaflow FLIP bake for one Charge Attack. The previous procedural version and its diamond-pattern correction are preserved in [the checkpoint](../checkpoints/2026-11-26/SHA256SUMS.txt). The experiment is staged in Free Mode on Yellow Turban Rebellion with an isolated user directory. The staged effect does not install a combat hook.

## Solver

Blender 4.5.17 LTS produced changing liquid surfaces and detached spray. The bake uses finite initial liquid volumes, gravity, viscosity, surface tension, and a 0.97 FLIP ratio.

| Trial | Grid resolution, longest axis | What the trial showed |
| --- | ---: | --- |
| Shear | 144 | Adjacent jets merged into a continuous mass. Early rims were thick and openings were scarce. |
| Deflect | 144 | The oblique collision separated more intermediate fragments. It also left a substantial trailing mass next to the collider. |
| Lamella | 184 | Thinner diverging initial volumes produced more distinct lobes and gradual separation. This trial ran through 410 ms and was used for the matched game comparison. |

Lamella uses six irregular starting volumes with velocities biased along local +X, a 6.4 m domain along the strike, open boundaries, gravity of −9.81 m/s², viscosity of 3 × 10⁻⁶, and surface tension set to 0.08 in Blender. The surface is reconstructed at twice the simulation grid resolution. Secondary spray positions are solver output. The glyph radii are display choices. Independent pieces of the solved surface also remain in the mesh.

Houdini and Unreal Editor were unavailable in the inspected installation. Offline FLIP was available after fetching the official portable Blender archive and verifying its SHA-256. [Blender fluid domain API](https://docs.blender.org/api/4.5/bpy.types.FluidDomainSettings.html) · [Blender fluid flow API](https://docs.blender.org/api/4.5/bpy.types.FluidFlowSettings.html)

## DW3R playback

The capture used DW3R 1.1.0.0, Unreal Engine 5.6 as identified by UE4SS, and UE4SS 3.0.1 Beta #0 at Git SHA e3ba1016. Each FLM1 file carries little-endian positions in centimeters, smooth normals, zero-based triangle indices, and secondary spray positions and display radii. The game preview transforms the positions and normals into the same staged strike basis as the procedural checkpoint. A 0.72 uniform scale brings the FLIP effect into a comparable visual range. Timing is unchanged.

The playback reader uses the nearest 200 Hz mesh sample. At the requested 147 and 193 ms, those samples are 145 and 195 ms. The preview submits independent surface pieces in one procedural mesh section and secondary spray in another. The mesh has collisions and shadow casting disabled. The earlier reflection probe found Niagara and Geometry Cache classes. A game-compatible cooked Niagara Fluids system, Geometry Cache asset, and custom material were unavailable for a load test. [Epic procedural mesh API](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/ProceduralMeshComponent?application_version=5.6) · [Epic Niagara Fluids overview](https://dev.epicgames.com/documentation/unreal-engine/fluid-simulation-in-unreal-engine---overview) · [Epic Alembic importer](https://dev.epicgames.com/documentation/unreal-engine/alembic-file-importer-in-unreal-engine)

## Visual evidence

The review uses the same fixed camera, staged origin, strike direction, battlefield lighting and paused world within each pair. The 82 DW3R captures include the six requested times at gameplay distance and close range, a secondary angle at 105, 147 and 193 ms, and an opaque finish comparison at 105 ms. A second group uses 25 sample ages per version spanning 0–400 ms. The videos sequence those frames at 60 and 15 fps for normal and quarter-speed timing. They are stepped in-engine samples. Continuous playback during a damaging Charge Attack was not verified.

- **40–105 ms.** The FLIP front has believable volume, rolled contours and a directional wake. It avoids the procedural version's early triangular silhouette, but coalesces into a compact mass. At 70 and 105 ms, the procedural version has more of the reference's thin edges, openings and branching silhouette.
- **145–260 ms.** The FLIP surface keeps stretching, and some pieces visibly detach. The transition is more continuous than in the checkpoint. The main mass stays coherent too long relative to the reference, and the spray concentrates in a fine fringe. The trial has two intermediate components at 145 ms and one each at 195 and 260 ms, with extents of 2.5–20 cm at solver scale. The dark leading mass reads at gameplay distance while the fine droplets often blend into the battlefield. At close range the late front can move out of frame.
- **By 400 ms.** More mid-sized fragments appear in the solved data late relative to the target. The open domain eventually removes liquid that crosses its bounds. The largest connected surface measures about 159 cm along its longest axis at 105 ms, 208 cm at 145 ms, and 272 cm at 260 ms before the comparison scale is applied.
- **Material.** The DW3R control uses the same geometry and two opaque color and roughness settings of the stock shader. The external Cycles control compares a stock-like opaque approximation with a transmissive dielectric and volume absorption on the same bake. Some thin edges transmit light and thick folds stay dark. Gloss still looks broad and bright in the studio lighting, and shading cannot recover openings missing from the geometry.

The simulated breakup is more gradual. The thin perforated sheets and fine filaments in the supplied reference remain an unmet visual target. This experiment ends at visual review without a rendering choice or an optimization pass.

## Reproduce

From the repository root, use the verified Blender 4.5.17 portable executable and a new output directory. The trials use the same source with their respective variant and resolution.

```powershell
$blender = Get-Content 'build/ChargeBloodFluid/tools/blender-path.txt'
& $blender -b --python-exit-code 2 --python 'Prototypes/ChargeBlood/Fluid/bake.py' -- 'build/ChargeBloodFluid/Lamella' --variant lamella --resolution 184 --frames 83
python 'Prototypes/ChargeBlood/Fluid/verify.py' 'build/ChargeBloodFluid/Lamella'
& $blender -b --python-exit-code 2 --python 'Prototypes/ChargeBlood/Fluid/render.py' -- 'build/ChargeBloodFluid/Lamella/frames' 'build/ChargeBloodFluid/Lamella/External' --ages 40 70 105 147 193 260 400 --wide
```

The bake archive in the review directory includes the 83 FLM1 files and the solver manifest. To replay, use the isolated installation at **build/ChargeBloodFluid/Live**. Its UE4SS **Mods/GoreProbe/Scripts** contains Playtest.lua as main.lua, together with Frame.lua, Render.lua and GoreGeometry.lua from the repository's Scripts directory. Copy Preview.lua and Surface.lua from the preserved snapshot into **Scripts/checkpoint**. Set DataPath.lua to return a table with the absolute frames path ending in a slash and a scale of 0.72. Launch the sandbox with its own -UserDir. Advance the Continue, Next and Start prompts. The harness waits for the opening camera, stages the comparison and restores the previous camera and pause state when done. Run the assembler with Pillow and imageio-ffmpeg.

```powershell
python 'Prototypes/ChargeBlood/Fluid/assemble.py' 'build/ChargeBloodFluid/Live' 'build/ChargeBloodFluid/Review' --external 'build/ChargeBloodFluid/Lamella/External'
```

The binary validator passed 230 exported frames across the three trials, including index bounds, finite normalized normals, changing topology and finite spray data. Lua decoded the sample at 195 ms. The running game rendered changing topology and spray for the review. The checkpoint matches the prior sources byte for byte. The SHA-256 of the Morale Matters 2.0.0 release ZIP remains 830D63AFB188B91E3C7D97481C2FF4A2931DC9ABE9A2CEBEC9F5733443854F1B.
