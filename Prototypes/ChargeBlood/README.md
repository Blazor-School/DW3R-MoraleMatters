# Charge liquid-sheet prototype

The November 26 pass develops a thinner, faster-fragmenting Charge spray in a dedicated DW3R 1.1.0 capture scene. The prototype is isolated from ordinary gameplay. The previous source is saved under `checkpoints/2026-11-24` with SHA-256 checksums. Its original captures are in `build/ChargeBloodPrototype/Review`.

## What changed

- Aperiodic, advected deformation and centered surface normals replace the crossed periodic deformation of the baseline. The revised triangle lattice uses seeded jitter and irregular diagonals.
- The membrane tapers downstream and around weak regions. Sheared, irregular openings grow and join in material coordinates. Stretch pulls the thin bridges apart. Cap geometry gives the exposed edges a narrow rim.
- Filaments stay separated after pinching. Detached fragments and fine droplets start on a hole boundary or filament, inherit local motion, and continue independently under drag and gravity.
- Four stock lit material instances distinguish the denser core, thin film, rims and droplets. Diffuse color and roughness vary by region, with lighter thin sections and softer highlights. The stock shader is opaque, so the thin-film appearance comes from geometry, color and shading.

## Captures and diagnosis

The capture harness uses seed 513 and the same emission origin, strike direction, level lighting and parked camera for each pair. The normal-distance and close positions are both fixed. It pauses the battlefield during each sequence and verifies camera position at every capture. The capture point is chosen for inspection, independent of the combat hit hook.

The 70 ms control preserves the baseline material and compares changed triangle diagonals with reduced periodic displacement. The diagonal-only control retains the diamond highlights. Reducing the crossing waves largely removes them. The old normals followed those regular waves, so the material reflected their repeating slopes. The revised surface has fewer broad white highlights and no obvious repeating diamonds in the matched capture.

At 105 ms, the thickest film in the sampled geometry drops from 1.39 cm to 0.32 cm. The revised spray retains its directional reach. Openings and unsupported rim fragments are visible at 105 ms. By 147 ms the broad sheet has mostly broken, with 537 active droplets and moving fragments in the sampled geometry. At 193 ms the surface model has no broad sheet remaining. The early film still has some opaque regions compared with the cinematic reference.

The two MP4s are assembled from 43 samples rendered by DW3R at 60 sample ages per second. They show the full burst at normal time and quarter speed with a fixed camera. The run completed 69 screenshots. Mesh tests checked normals, indices, thickness reduction, retained reach, breakup and expiry. Weapon contact and continuous play at normal speed were outside the capture.

## Fluid simulation route

A FLIP bake could provide solver-driven rebound, coalescence and naturally evolving sheets. DW3R exposes the Niagara System and Geometry Cache component classes from the previous runtime probe. A compatible cooked Niagara Fluids system or Alembic Geometry Cache was not available for playback here. An offline solver can also export changing triangle meshes for playback through the verified procedural mesh interface. This iteration establishes a procedural visual comparison. A solver bake and a custom translucent material were not evaluated in the game. [Epic FLIP overview](https://dev.epicgames.com/documentation/unreal-engine/fluid-simulation-in-unreal-engine---overview) · [Epic Alembic importer](https://dev.epicgames.com/documentation/unreal-engine/alembic-file-importer-in-unreal-engine)

## Reproduce or restore

1. Use the isolated game under `build/ChargeBloodThinReview`. Copy `Playtest.lua` into its UE4SS `Mods/GoreProbe/Scripts` folder as `main.lua`, alongside `Preview.lua`, `Surface.lua` and `Scripts/GoreGeometry.lua`. Place the checkpoint's `Preview.lua` and `Surface.lua` under the harness's `Scripts/baseline` so both renderers can run side by side.
2. Launch the sandbox executable with `-UserDir` pointing at its own `User` folder. Advance the title and battle loading prompts in Free Mode. The comparison begins once the Yellow Turban Rebellion opening camera settles.
3. Run `verify.py` with Lupa. Run `assemble.py <sandbox> [first screenshot number]` with Pillow and imageio-ffmpeg to rebuild the contact sheets, controls, stills and videos.
4. To run only the previous prototype, restore the checkpoint's six files into this directory and use the original isolated game under `build/ChargeBloodPrototype`.

The capture folders and the released Morale Matters ZIP are independent. This pass stops at visual review.
