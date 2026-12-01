# Native Niagara Fluids in DW3R

**Outcome A, confirmed on December 1, 2026.** Epic’s 3D FLIP liquid ran and rendered inside the DW3R Windows Shipping executable. A single emission deformed, fell, hit a horizontal static mesh, spread to the edges of a tray and left a slowly moving, visible film at 20 seconds. The strongest evidence for secondary splashing is the separate continuously fed hose control. **Use native Niagara Fluids for the next Charge Attack evaluation.** The current stock surface is visibly fragmented when thin, and collider placement materially affects how much liquid survives.

[Single-emission viewport sequence](../../../build/NiagaraFeasibility/WaterReview/water-burst.jpg) · [Hose impact and secondary splash](../../../build/NiagaraFeasibility/WaterReview/hose-impact.jpg) · [Original 1920 × 1080 screenshots](../../../build/NiagaraFeasibility/Live/User/Saved/Screenshots/Windows) · [Full native burst log](../../../build/NiagaraFeasibility/tray-trials.log) · [Both trials in machine-readable form](../../../build/NiagaraFeasibility/WaterReview/marker-samples.json)

## What ran

| Classification | Finding | Verification |
| --- | --- | --- |
| Confirmed | DW3R reports UE 5.6.1-0+UE5, UE5-CL-0, and uses a non-modular Windows Shipping executable and D3D12. | The installed and private test executables have the same SHA-256, 8A3644A0E002ECE5867C2F49720A4ED05900AF7E09D10D39F8404B6086382849. The authoring editor reports 5.6.1 CL 44394996, compatible CL 43139311. The game’s underlying source changelist remains unknown. |
| Confirmed | The game enables NiagaraFluids and exposes Grid3DCollection, its reader, RasterizationGrid3D, NeighborGrid3D, rigid-mesh collision, Landscape, CollisionQuery, render-target volume and SimCache interfaces. | In-process reflection, plugin manager, prior emitter audit and live GPU particle readback. Only the rigid-mesh interaction was exercised by the water trial. |
| Confirmed unavailable in inspected stock content | A ready-to-run staged 3D FLIP system. | The base IoStore had one NiagaraFluids gas data-channel asset. Inspection of 1,703 registered Niagara systems found 1,177 with a GPU emitter and zero authored simulation stages in their versioned emitters. |
| Confirmed | Content import supplies the missing liquid template and its cooked dependencies. The game can execute and render it. | UE 5.6.1 cooked Epic’s Grid3D_Flip_Hose and Grid3D_Flip_Splash for Windows D3D12 SM6. Each cook completed with zero errors and warnings. The private game loaded the project assets by soft path. Both reported Grid3D_FLIP_FluidControl_Emitter, GPU target 1, and 16 authored stages. The viewport images, moving marker population and response to the relocated collider verify operation beyond asset loading. |
| Strongly supported | The existing Shipping runtime and an independently cooked content container suffice for this template family. | The test used the installed game binary, its existing Niagara runtime, and the project’s cooked assets, with inline shader code. It required no new native runtime module or replacement global shader library. Individual compute passes were not GPU-profiled. |
| Unverified | Arbitrary battlefield terrain and moving actors, automatic collider discovery, terrain materials, vegetation retention, absorption, persistent deposition, and blood rheology or appearance. | The demonstrated environment is a privately imported lab world with explicitly bound static meshes. No Charge Attack or combat sequence was used. |

[Pre-cook runtime inventory, control asset and solver checkpoints](PreCookInventory.md) · [Editor project](../../../build/NiagaraFeasibility/WaterCook/NativeWater.uproject) · [First cook](../../../build/NiagaraFeasibility/WaterCook/cook.log) · [Burst cook](../../../build/NiagaraFeasibility/burst-cook.log)

## Single-emission measurements

The template uses an instantaneous spawn. A 45 m square slab had its top at world Z = 200 cm. Four hidden collision meshes formed a tray with an inner width of about 3.15 m. The source component stayed at Z = 150 cm. The authored spawn region has its own offset, so the component origin does not identify the height of the emitted liquid. The script explicitly supplied the slab and walls to the system’s rigid mesh collision interfaces. It left the system active through the 20 s observation. Times below are nominal callback delays. The game took viewport screenshots and read its Niagara cache around each callback. Rendering and GPU readback can sample different frames.

| Elapsed | Median marker height, cm | Median speed, cm/s | Observation |
| ---: | ---: | ---: | --- |
| 0.25 s | 252.3 | 328.08 | Compact moving emission above the floor. |
| 0.65 s | 275.5 | 167.15 | The ejected mass rose and deformed before descending. |
| 1.50 s | 202.1 | 198.88 | The bulk reached the slab, with a long asymmetric wet footprint. |
| 2.20 s | 201.6 | 101.68 | Fluid spread to the rim. The straight edges follow the test geometry. |
| 4.20 s | 201.5 | 15.75 | Most markers remained near the floor. |
| 12.00 s | 201.5 | 4.19 | Motion continued to decay. |
| 20.00 s | 201.5 | 0.95 | 11,222 of 11,690 surviving markers lay within 20 cm of the slab. The 90th-percentile speed was 1.93 cm/s. |

At 20 seconds the native renderer still showed a patchy cyan film. Its median height was 1.5 cm above the floor. The readback recorded 468 surviving markers more than 20 cm below it. Counts also varied between samples. These counts describe marker populations and do not establish volume conservation. The stock surface loses continuity across much of the tray as the liquid thins. The images are fixed crops of native viewport stills. The full frames for this run are ScreenShot00053 through ScreenShot00063.

[Trial source](BurstTrial.lua) · [Uncropped first burst sample](../../../build/NiagaraFeasibility/Live/User/Saved/Screenshots/Windows/ScreenShot00055.png) · [Uncropped settled sample](../../../build/NiagaraFeasibility/Live/User/Saved/Screenshots/Windows/ScreenShot00063.png)

## Collision controls

In the continuously fed hose run, raising the slab by 90 cm shifted the 10th-percentile marker height at 4.2 s from 201.8 to 294.3 cm. The medians moved from 227.8 to 313.8 cm. The connected incoming stream, secondary splash and spreading footprint were visible together. This is a different emission from the finite burst.

In the finite-burst control the same 90 cm lift placed the slab above much of the initial population. By 0.25 s, 10,795 markers were already more than 20 cm below the raised slab. At 20 s, only 321 of 9,677 surviving markers remained within 20 cm of it. Raising the floor through an authored spawn volume is an unreliable setup. The lower-tray trial also had escapes. These tests establish a real collision response and expose a placement limitation relevant to future terrain integration.

[Hose runtime log, including both floor heights](../../../build/NiagaraFeasibility/hose-trials.log) · [Raised-tray viewport at 20 s](../../../build/NiagaraFeasibility/Live/User/Saved/Screenshots/Windows/ScreenShot00073.png)

## Reproduce the isolated experiment

The prepared editor project retains WaterHose, WaterBurst and WaterLab. The editor scripts duplicate Epic’s two stock systems under /Game/NativeWater. The project selected Windows PCD3D_SM6, disabled shared material shader code and cooked loose package files. retoc converted the staged game and plugin content to UE5_6 IoStore with the game package root DW3CE_RE. The private Paks directory contains the NativeWaterFlip_P and NativeWaterBurst_P container triplets. The burst delta includes the burst asset and FluidEffectType. Dependency minimization was outside this test.

In the private installation, the GoreProbe mod’s main.lua is the lab bootstrap and Check.lua is the finite-burst trial. The bootstrap obtains the player controller and uses OpenLevel to travel from L_Title to /Game/NativeWater/WaterLab. It then loads the water asset with KismetSystemLibrary.LoadAsset_Blocking, and the trial uses NiagaraFunctionLibrary.SpawnSystemAtLocation. NiagaraSimCacheFunctionLibrary.CaptureNiagaraSimCacheImmediate samples the running component without explicitly advancing it. A standalone UAT executable build encountered an unavailable Win64 build platform. The actual DW3R executable completed both trials.

To replay, run the following in PowerShell from the MoraleMatters repository. The private UE4SS mod performs both trials after startup. Replaying replaces the diagnostic render-target captures in TrayEvidence. The review sheets and archived logs are separate.

```powershell
$waterLab = (Resolve-Path 'build/NiagaraFeasibility/Live').Path
& "$waterLab/DW3CE_RE/Binaries/Win64/DW3CE_RE-Win64-Shipping.exe" "-UserDir=$waterLab/User" -windowed -ResX=1280 -ResY=720
```

[Lab authoring](PrepareWater.py) · [Burst authoring](PrepareBurst.py) · [Private launch bootstrap](BootstrapWater.lua) · [Editor template graph](../../../build/NiagaraFeasibility/Grid3D_Flip_Splash.t3d) · [Staged game containers](../../../build/NiagaraFeasibility/Live/DW3CE_RE/Content/Paks) · [Epic fluid simulation overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/fluid-simulation-in-unreal-engine---overview)
