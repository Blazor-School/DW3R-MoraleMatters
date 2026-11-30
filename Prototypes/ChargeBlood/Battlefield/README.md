# Battlefield impact experiment

The preserved [particle-source checkpoint](../checkpoints/2026-11-28-particles/) contains the nine original source files, their hashes and the hash of the original [particle and topology bake](../../../build/ChargeBloodParticle/Charge%20Particle%20Bake.zip). The experiment uses a private copy of the game, a private user directory for each treatment, and the existing read-only native damage observer.

## Visual review

| Evidence | Open |
| --- | --- |
| Five quantities on the same frozen DW3R hit, including blood off | [Gameplay distance](../../../build/ChargeBloodBattlefield/Review/Quantity%20-%20fixed%20hit.png) · [Contact detail](../../../build/ChargeBloodBattlefield/Review/Quantity%20-%20fixed%20hit%20detail.png) |
| Four separate damaging Charges at normal speed | [Synchronized gameplay clips](../../../build/ChargeBloodBattlefield/Review/Quantity%20-%20real%20Charges.mp4) |
| Four battles at 0, 10, 30 and 60 seconds | [One-minute gameplay comparison](../../../build/ChargeBloodBattlefield/Review/Battlefield%20-%2060%20seconds.mp4) · [Native screenshots](../../../build/ChargeBloodBattlefield/Review/Battlefield%20-%20time%20series.png) |
| Matched soil, cliff and grass exposures in the game | [Clean, projected geometry and cooked decal](../../../build/ChargeBloodBattlefield/Review/Receivers%20-%20staged%20in%20game.png) |
| Stain lifetimes on one frozen battlefield | [Gameplay distance](../../../build/ChargeBloodBattlefield/Review/Lifetime%20-%20same%20battlefield.png) · [Most visible ground crop](../../../build/ChargeBloodBattlefield/Review/Lifetime%20-%20ground%20detail.png) |
| External Cycles renders | [Emitted volume](../../../build/ChargeBloodBattlefield/Review/Quantity%20-%20studio.png) · [Optical finishes](../../../build/ChargeBloodBattlefield/Review/Material%20-%20studio.png) |

The 60-second treatments and the synchronized hit clips use continuous game-window recordings at normal speed, without audio. The five fixed-hit exposures and receiver images use a paused scene. The Cycles renders use the exported solved surfaces outside DW3R.

## Quantities and material

| Nominal quantity | Emitted markers across releases | Sum of release-surface volumes at solver scale |
| --- | ---: | ---: |
| 1× | 67,721 | 2.800 L |
| 1.5× | 101,415 | 4.288 L |
| 2× | 135,442 | 5.600 L |
| 3× | 203,163 | 8.400 L |

All quantities retain the checkpoint's 0.90 game scale. The half-volume release uses the same marker spacing, pressure projection, viscosity and cohesion, with emitter half-thickness reduced from 36 to 18 mm. It has 49.75% of the original marker count. Surface reconstruction gives a slightly higher volume ratio. Additional full releases reuse the full solved motion at distinct headings and times. The second pulse starts 9 cm to one side, 17 ms later and 23° off-axis. The third starts 9 cm to the other side, 34 ms later and 28° off-axis. The volumes sum the independent releases before overlap. Pulses do not exchange momentum when their surfaces intersect.

At 150 ms the external opaque renders cover 14,047, 19,556, 22,965 and 34,343 visibly red pixels respectively. The horizontal spans are 500, 546, 548 and 548 pixels. The extra mass mostly increases the density inside the silhouette. These counts use one fixed threshold (red minus green above 14 and red minus blue above 7) on the studio background. The game has red horses, flags, health bars and combat effects that would also pass it. [Studio measurements](../../../build/ChargeBloodBattlefield/Review/Studio%20coverage.csv)

[Matched external quantity renders](../../../build/ChargeBloodBattlefield/Review/Quantity%20-%20studio.png) show each quantity at 100, 150 and 200 ms from the same camera. At 100 ms increasing quantity mainly fills the center. By 200 ms the extra release paths remain distinguishable as overlapping webs. Three times the emitted volume yields a much smaller increase in silhouette width because much of the additional mass sits behind the first sheet.

[External material controls](../../../build/ChargeBloodBattlefield/Review/Material%20-%20studio.png) compare two complete finishes across the four quantities. Transmission, absorption, base tint and roughness differ between these finishes. The [previous Cycles controls](../../../build/ChargeBloodParticle/Review/Studio%20materials.png) isolate transmission and absorption with the other inputs fixed. The [previous DW3R controls](../../../build/ChargeBloodParticle/Review/Game%20materials.png) use the same mesh under stock opaque, cooked glTF transmission and alpha blend finishes. The alpha blend brightened the surface and flattened the apparent depth. In-game quantity and persistence comparisons hold the stock finish fixed.

## Landing and ownership

For each independent release, 24 seeded marker IDs provide paths from the actual particle states at 50 ms intervals through 400 ms. A further 900 ms of drag and gravity extrapolate the final velocity. The prototype traces each successive segment against world-static collision, interpolates the first crossing time and schedules one cluster at that point. The trace operates in the same translated and rotated frame as its airborne release. The extrapolated part is a landing approximation. Some stains can arrive after the last airborne mesh frame.

The irregular central mark and eight satellites come from the existing seeded stain geometry. Every vertex is projected onto nearby collision along the local surface normal. Unsupported triangles and triangles whose vertices land on steeply differing normals are omitted. Each cluster is a collision-disabled procedural mesh with a world actor as owner. The actor has no attachment to the soldier. Lifetimes are measured in game time from the intersection, including when the victim has died.

The private game successfully rendered a deferred decal using its cooked MI_EFF_HN_Burn000_Dcl material, two imported texture inputs and the native SpawnDecalAtLocation call. The receiver study replays the same 24 solved landing paths first with projected geometry, then with the decal. Both show irregular marks on the exposed path and on the sloping rock. The decal covers more of the rock face and looks lighter in direct sunlight. Dense grass obscures both treatments. The rock trace identified the actual instanced cliff mesh SM_RM_gen_cliff_d_01_win after excluding an invisible NoEnterVolume. The soil and grass samples hit two landscape collision components. Each receiver has a clean, mesh and decal exposure. These are staged in-engine material controls. The cumulative battles use the projected surface geometry. [Receiver comparison](../../../build/ChargeBloodBattlefield/Review/Receivers%20-%20staged%20in%20game.png)

## Battlefield evidence protocol

The table gives the percentage of each 1920 × 1080 receiver image that gained visible red relative to its own clean image. The threshold uses red minus green above 8 and an increase above 20. Each row replays the same release onto one receiver. The camera changes between receivers, so these percentages describe the staged views rather than physical areas.

| Receiver | Projected mesh | Deferred decal |
| --- | ---: | ---: |
| Sloping rock | 0.92% | 2.60% |
| Exposed soil path | 0.74% | 0.82% |
| Grass-covered terrain | 0.23% | 0.22% |

The [checkpoint recording](../../../build/ChargeBloodParticle/Review/Charge%20combat.mp4) establishes a roughly 400 ms burst on a confirmed damaging AI Charge. The HUD and bright hit flash cross the liquid. The checkpoint removes the remaining airborne geometry at the time limit and has no landing system. That establishes two independent causes of short visual persistence. The recording alone cannot quantify the contribution of corpse lifetime, material or emitted quantity to player satisfaction.

The four cumulative treatments are A (1× airborne), B (2× airborne), C (1× with stains) and D (2× with stains). The use of 2× is a middle experimental level. Additional treatments isolate 1.5× and 3× airborne, the blood-off control, and 10- or 30-second stain lifetimes. Long-lived marks are set to 65 seconds to span the 60-second comparison. Each run starts an independent Yellow Turban Rebellion battle and accepts committed, damaging melee Charge events within 10.5 m of the review center. Actor identity, attack flags, and health loss come from the game. Combatants retain their own AI and damage rules. A spectator camera places the review area in view. The initial observer or mount may be relocated to activate the encounter. Separate battles can have different opponents and hit counts.

The renderer prepares two burst instances per quantity. Extra simultaneous hits are logged as airborne omissions. Landing paths follow only displayed bursts, so a suppressed burst cannot leave an unexplained stain. The world clock drives pose selection. The normal-speed clips retain actual wall-clock stalls and dropped visual samples. Native screenshots sample near 0, 10, 30 and 60 game seconds. Each run's log records hit count, active and total deposits, and victim removal or hiding where observed.

## Confirmed combat observations

Five exposures hold a single damaging Charge, camera, soldiers and attack flash in place. The first hides the fluid and the other four show the quantities at the nominal 110 ms pose, sampled at the same 60 Hz cadence as gameplay. In the matched contact crop, the quantities add 4,085, 5,739, 6,517 and 12,279 red-threshold pixels respectively. The count requires red minus green above 8 and an increase above 20 from the blood-off frame. It is a screen-coverage estimate inside that crop. The 3× exposure shows a second red lobe beneath the first. The pale weapon arc and yellow flash still occupy more of the scene. [Full gameplay-distance exposures](../../../build/ChargeBloodBattlefield/Review/Quantity%20-%20fixed%20hit.png) · [Identical contact crops](../../../build/ChargeBloodBattlefield/Review/Quantity%20-%20fixed%20hit%20detail.png) · [Measurements](../../../build/ChargeBloodBattlefield/Review/Fixed%20hit%20coverage.csv)

In the first 65-second-lifetime terrain trials, marks remained after four individual victims disappeared in each battle. C recorded 24 surviving clusters from each of four specific victims. D recorded 48 from each of four. The native removal observations occurred roughly seven seconds after the lethal hits. A cluster contains a central patch and satellites. These counts measure independently owned surface meshes. Visibility still depends on where the hit lands, vegetation and camera distance. [C recording](../../../build/ChargeBloodBattlefield/Review/C/Battle.mp4) · [D recording](../../../build/ChargeBloodBattlefield/Review/D/Battle.mp4)

| Continuous trial | Confirmed local Charges | Displayed bursts | Active clusters at 10 s | At 30 s | At 60 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1× airborne | 3 | 3 | 0 | 0 | 0 |
| 1.5× airborne | 10 | 9 | 0 | 0 | 0 |
| 1.5× airborne, fixed-camera repeat | 4 | 4 | 0 | 0 | 0 |
| 2× airborne, fixed-camera repeat | 19 | 10 | 0 | 0 | 0 |
| 3× airborne | 10 | 7 | 0 | 0 | 0 |
| 1× with long-lived marks | 8 | 6 | 47 | 120 | 144 |
| 2× with long-lived marks | 6 | 6 | 0 | 288 | 288 |
| 2× with long-lived marks, fixed-camera repeat through 60 s | 10 | 8 | 0 | 336 | 384 |
| 2× with 10-second marks | 3 | 2 | 0 | 0 | 0 |
| 2× with 30-second marks | 10 | 10 | 144 | 480 | 0 |

The 2× run's first Charge had registered by the 10-second still. Its droplets reached the ground afterward. Equal time in these independent battles does not imply equal numbers of hits. The 0-second images precede the first local Charge. The armies are already active elsewhere on the map.

The first attempt to isolate the difference between shown and hidden ground marks coincided with a scripted camera cut. That pair and three receiver close-ups from the same kind of cutaway were set aside. The original 2× airborne recording also includes a cutaway near its last frame at about 59.5 seconds. The source recordings retain those transitions.

The staged receiver stills establish visibility on actual geometry. Native combat in the recorded arena supplies the terrain deposits and victim-removal evidence. A naturally occurring Charge depositing blood on that particular cliff was not observed.

### Persistence at gameplay distance

The repeat D battle accumulated 384 clusters by 60 seconds. The final exposure froze the scene at 60.35 seconds with an additional airborne hit visible in every image. Filtering the same deposits by age left zero clusters at a 10-second lifetime, 48 at 30 seconds and all 384 at 65 seconds. Within 30 pixels horizontally and vertically of the projected landing centers, the respective images gained 23, 363 and 686 red-threshold pixels against the hidden control. The 10-second exposure measures background variation because all its marks had expired. Even the long-lived marks cleared this threshold in only 0.033% of the full 1920 × 1080 view near the landing sites. Dark and subpixel marks can fall below the threshold. The foreground airborne burst is visible across all four exposures. [Lifetime comparison](../../../build/ChargeBloodBattlefield/Review/Lifetime%20-%20same%20battlefield.png) · [Ground measurements](../../../build/ChargeBloodBattlefield/Review/Ground%20coverage.csv)

The independent 10-second trial spawned 96 clusters, recorded the first expiry at 10.014 seconds and had cleared them all by the 30-second capture. The blood-off continuous control recorded nearby fighting but no qualifying local Charge. The fixed-hit off exposure provides a direct quantity control on a confirmed event. [10-second trial](../../../build/ChargeBloodBattlefield/Review/Short/Battle.mp4) · [Blood-off battle](../../../build/ChargeBloodBattlefield/Review/Off/Battle.mp4)

The independent 30-second trial spawned 480 clusters. They were all present at 30 seconds of battle time because they had accumulated after fighting began. The first cluster expired at an age of 30.001 seconds. All 480 had expired by the 60-second capture. [30-second trial](../../../build/ChargeBloodBattlefield/Review/Medium/Battle.mp4)

Full-resolution, normal-speed recordings for the four columns are [A, 1× airborne](../../../build/ChargeBloodBattlefield/Review/A/Battle.mp4), [B, 2× airborne](../../../build/ChargeBloodBattlefield/Review/BFixed/Battle.mp4), [C, 1× with stains](../../../build/ChargeBloodBattlefield/Review/C/Battle.mp4) and [D, 2× with stains](../../../build/ChargeBloodBattlefield/Review/DFixed/Battle.mp4).

For the quantity-only comparison, the separate [1.5×](../../../build/ChargeBloodBattlefield/Review/HalfFixed/Battle.mp4) and [3×](../../../build/ChargeBloodBattlefield/Review/Triple/Battle.mp4) recordings complete the set. Attack subtype, enemy placement and the number of simultaneous targets vary with native AI decisions. The synchronized extracts align the displayed hit nearest the review center in each battle. The fixed-hit series controls those remaining differences.

In this arena the additional fluid makes a damaging Charge easier to pick out for part of a second. Long-lived marks are visible on exposed receivers, but the grass-covered battle still looks broadly similar once the airborne burst has passed. The matched lifetime exposures show that increasing persistence alone did little for gameplay-distance visibility here. These recordings provide no player-preference measurement.

## Reproduction

The baseline and additional solver use the preserved ParticleStudy/solve.py and surface.py. For the half release use --strike --spacing .0033 --thickness .018 --cohesion 650 --viscosity .025, then reconstruct at --cell .0025. The half bake includes all 25 poses used by the battlefield renderer. Run trails.py from the repository and copy Tracks.lua and this study's Lua sources into the private GoreProbe scripts directory with Main.lua named main.lua. Use the same Frame.lua, Render.lua, DataPath.lua, GoreGeometry.lua and GoreCombat.lua as the working particle sandbox. capture.py supplies the per-round test data and records the sandbox game window. studio.py runs in Blender. review.py assembles the plates from the resulting files.

For the optional receiver comparison, run decal.py and copy StainColor.png and StainMask.png from the generated Materials directory into the private GoreProbe scripts directory. The Survey treatment freezes after its first displayed Charge, plays the five still exposures, then moves the spectator camera to each receiver. All other treatments continue combat at normal speed.
