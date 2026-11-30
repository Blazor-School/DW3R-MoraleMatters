# Charge liquid-sheet prototype

This visual benchmark runs as a one-shot review scene in an isolated DW3R 1.1.0 game copy. The preview places a burst at a controlled point in Yellow Turban Rebellion. The impact direction and camera framing are fixed for comparison. Its size is intentionally cinematic.

## Rendering

- Three independently rolling and stretching sheets share the same strike axis. Openings grow in the sheets' material coordinates, cross existing openings and change their topology. The render mesh contains both faces and the exposed cross sections of those openings.
- Thin tubes extend from the sheet, taper, pinch and separate. The finest spray mixes satellites born on the sheet and thread tips. Each inherits local motion, then travels under drag and gravity.
- The stock lit material is instantiated with separate red tints and roughness for the surface, stretched rims and droplets. The meshes occupy world space and can be inspected from different views. The review uses the game's own lighting and post-processing.

## Technique check

- **Authored 3D surfaces and ballistic particles:** Verified inside DW3R with UE4SS and the shipped Procedural Mesh Component. The preview can change the triangle connectivity as holes open. [Unreal 5.6 procedural mesh reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/ProceduralMeshComponent?application_version=5.6)
- **Fluid simulation:** Unreal Niagara Fluids offers 3D FLIP liquids. A volumetric simulation could add surface-tension effects and richer collision. DW3R exposes the NiagaraSystem class. No compatible authoring editor or cooked liquid system was located in this setup, so loading a new Niagara Fluids asset remains unverified. [Epic FLIP overview](https://dev.epicgames.com/documentation/unreal-engine/fluid-simulation-in-unreal-engine---overview)
- **Baked fluid geometry:** Alembic Geometry Cache supports changing vertex counts and imported motion vectors. DW3R exposes the GeometryCacheComponent class. This pass verified class discovery. A cooked cache playback test requires compatible content. An offline solver could also supply per-frame triangle data to the verified mesh path, preserving depth without requiring an Unreal Geometry Cache asset. [Epic Alembic importer](https://dev.epicgames.com/documentation/unreal-engine/alembic-file-importer-in-unreal-engine)
- **High-resolution flipbooks:** A baked flipbook could reproduce a specific view with detailed sub-frame shading. It would need additional views or geometry to maintain the sheet's depth and silhouette when the camera moves. The current preview builds the three-dimensional sheet and droplets together. [Epic Niagara flipbook baker](https://dev.epicgames.com/documentation/unreal-engine/niagara-flipbook-baker-quick-start-guide-in-unreal-engine)

## Reproduction

1. Use the isolated game under `build/ChargeBloodPrototype`. Its UE4SS capture folder is `DW3CE_RE/Binaries/Win64/ue4ss/Mods/GoreProbe/Scripts`. Copy `Playtest.lua` there as `main.lua`, alongside `Preview.lua`, `Surface.lua` and `Scripts/GoreGeometry.lua`.
2. Launch the sandbox executable with `-UserDir` pointing to that sandbox's `User` folder. Advance the title and battle loading prompts in Free Mode. The preview starts after the Yellow Turban Rebellion opening camera settles.
3. The capture uses seven key ages and 31 samples at 60 simulated samples per second, advancing the same burst through the game's renderer. Assembled clips play the same samples at 60 fps or at 15 fps. The source PNGs are in the sandbox's screenshot folder.
4. Run `verify.py` with Lupa for geometry checks. `assemble.py <sandbox>` uses Pillow and imageio-ffmpeg to export the review sheet and clips from a fresh screenshot sequence. Pass the first screenshot number as a second argument when the folder already contains an earlier capture.

## Review result

The revised pass completed all 38 captures in the running DW3R 1.1.0 renderer. The first pass gathered into a compact cluster of folds. The revised sheet stretches farther along the strike and opens longer gaps. At 105–147 ms it has an irregular connected edge. At 193 ms large openings separate narrow bridges and fragments. By 261 ms the finer spray takes over. The reference still has more translucent, atomized edges. The benchmark uses stock opaque, lit material instances.

`verify.py` checked finite positions, normalized normals, valid indices, increasing openings, and cleanup over eight ages. The 125 ms sample generated 52,088 triangles and 111 airborne droplets. The test model finished with empty geometry by 700 ms.

The proof scene uses a deliberately placed origin and a controlled direction. The 1× and quarter-speed videos are assembled from sequential in-engine samples. This iteration verifies the visual motion in the renderer. It does not verify weapon-contact timing or continuous gameplay playback. Only the isolated capture harness loads these scripts. The release archive and ordinary Morale Matters entry point are outside the benchmark.
