# OpenNV flat DXVK

This is a local x86 D3D9 build for the New Vegas mod. It uses [DXVK 3.2.1](https://github.com/doitsujin/dxvk/tree/83247ae03db742faee609d31619a86dcdbfe0a3e) under its own license. The build checks the pinned commit and submodule revisions, applies the OpenNV changes in an isolated clone and marks the result as modified. Only the recipe, original changes and test sources belong in Git.

## Build

Use the x86 Visual C++ tools, Windows SDK, Git, Python 3.11 or newer, Meson, Ninja and the Vulkan SDK's glslang on PATH. The tested tool versions include Meson 1.9.2, Ninja 1.13.0 and glslang 16.6.0. From the repository root run

```powershell
.\worlds\vault\flat-dxvk\build.cmd
```

The first build fetches the pinned public sources. Later builds reuse the checkout and refuse unknown edits. Use `--work D:\path\to\dedicated-build` to change the ignored `local\dxvk` working directory. `current` holds the checked PE32 library, notices and the two portable MO2 folders. The build also compiles and tests [Smooth Land](../smooth-land/README.md).

## One profile

1. With the game and MO2 closed, add `current\plugins\OpenNVGraphics.py` to the portable organizer's `plugins` directory. The organizer needs its standard [plugin interface](https://www.modorganizer.org/python-plugins-doc/autoapi/mobase/index.html).
2. Install `current\mods\OpenNV Smooth Land` as one mod. Keep only one winning copy of `OpenNVSmoothLand.dll`. Keep your chosen LOD pack enabled. Preserve any existing custom settings when upgrading.
3. Use the same profile, plugin order, local saves and game entry. Launch `nvse_loader.exe` or the xNVSE-enabled `FalloutNV.exe` from MO2. Exit the game before changing modes. Enable TTWVR for stereo and disable it for flat.

The selector looks for the winning `NVSE\Plugins\TTWVR.dll` in virtual Data. In stereo it leaves the game root alone. In flat it makes one exclusive hard link to the packaged renderer in the game directory for the duration of the run. This requires a writable game directory on the same volume as the mod and a filesystem supporting hard links. The selector checks file identity before removing its own link at exit. It refuses to replace existing files. If MO2 is interrupted, check for a leftover link before launching again. Keep any unrelated D3D9 wrapper, ENB or ReShade installation separate. Launching outside the managed entry does not invoke the selector.

Both modes use the same Gamebryo hooks, public xNVSE FormHeap calls, load notifications and settings. The selector supplies no ESM or ESP. DXVK never allocates or owns game objects. The flat build defaults to 60 FPS because the terrain clock does not adjust [Havok for higher rates](https://performance.moddinglinked.com/falloutnv.html). Explicit `d3d9.maxFrameRate` settings override this limit. The private diagnostic uses 90 FPS unless overridden. TTWVR keeps its own pacing.

### Profiles with older headset plugins

The earlier six headset plugins in FC Headset Test 1.3 can stop flat startup. An xNVSE plugin can pass its query and refuse the load when TTWVR is absent. In the affected [plugin manager](https://github.com/xNVSE/NVSE/blob/175bb2891c517d42ad5c206086f654960fa2e9b9/nvse/nvse/PluginManager.cpp#L645-L670) this can leave gaps in later handles. [Serialization callbacks](https://github.com/xNVSE/NVSE/blob/175bb2891c517d42ad5c206086f654960fa2e9b9/nvse/nvse/Serialization.cpp#L123-L155) check those handles against the loaded count. The visible failure can appear in JohnnyGuitar.

Only for a profile that already contains these six libraries, use the matching local builds from the [companion project's headset test](https://github.com/nikamigaming-create/filthy-casual-ttr/blob/55d6b9f1d8a77153002ce6faa0e3d771cf49abe8/tests/check-headset-parts-flat.py). The fixed plugins load quietly when the headset is absent. The following commands build and check them without launching a game, then stage just those six DLLs in a new MO2 mod. Keep the original mod enabled for its assets and settings. Give **OpenNV Headset Compatibility** higher priority in both modes. Leave the original files untouched.

```powershell
python -B D:\code\ttwvr-seated-controls\tests\check-headset-parts-flat.py
python -B worlds/vault/game-wire/headset_parts.py D:\code\ttwvr-seated-controls\build\headset-parts local\dxvk\current\mods
$parts = (Resolve-Path 'local\dxvk\current\mods\OpenNV Headset Compatibility').Path
python -B worlds/vault/flat-dxvk/measure.py switch --profile OpenNV --headset-parts $parts --look quality --walk
```

For a flight using the same profile, supply `--profile OpenNV --headset-parts $parts` to `measure.py` or `compare.py`. The check requires all six originals in the profile, rejects an overwrite conflict and verifies the actual loaded files. The build slot never includes the simulated headset host.

## Flat playtest

Use the separate local slot with the installed TTW content, the OpenNV profile and matching companion plugins. Start Steam, then run `Play TTW 4K.cmd` in the installed playtest directory. Keep its console open. This foreground launch has no game timer or recording. Edit `Flat.ini` with the game closed. The default Quality preset uses HDR, 16× filtering, 2048 shadow maps, water reflections and a 60 FPS cap. The HUD shows live frame times. Saves stay under `playtest/profile/saves`. The original organizer profile and retail files stay separate.

From the project checkout, with the game closed, use `python -B worlds/vault/flat-dxvk/playtest.py --check` to check an existing installation. Use `--install` only for a fresh slot. The installer refuses an existing destination. The standard build is independent of the experimental lighting pair.

To play with ray-traced light, run `Play TTW 4K - Ray tracing.cmd` in the same directory. `Light` in `Flat.ini` does the same for the ordinary launcher, from 0 to 150 percent. `build.cmd --rays` builds the x86 renderer and a 64-bit Vulkan helper for hardware ray queries on the same card. `--install-lighting <folder> --mod <folder>` puts a checked build and the matching mod into the playtest, and leaves settings and saves alone. Stereo keeps its own renderer.

`d3d9.openNvRayView` chooses what it does:

| View | What it does |
| --- | --- |
| 0 | Contact shade from the depth buffer alone. Nothing off the screen counts. |
| 2 | Shadows from the sun or moon and the lamps of the room, traced through a copy of the game's own meshes. |
| 3 | The share of light that view 2 leaves, without the picture. |
| 4 | A check: green where a ray finds the surface that the game drew, blue where it meets something nearer, yellow farther, red nothing. |
| 5 | View 2 with bounced light: the even light of a place is traced too, so corners darken and bright surfaces lend their colour to their neighbours. |
| 6 | The share of light that view 5 leaves or adds, without the picture. |

For views 2 to 6 the flat library reads the game's scene while the game draws it (`rays/game.hpp`). It only reads, and only in the 1.4.0.525 executable. The class layouts and the three singletons are the ones published with JIP LN NVSE and xNVSE. Each mesh is sent to the helper once (`rays/mirror.hpp`) and built once (`rays/world.hpp`). Places of doors and objects are sent every frame, and people are bent to their bones on the card. A fence or a leaf carries its picture along, still compressed, and a ray asks it whether it met wire or air (`rays/holes.glsl`). Grass, glass, effects and distant land are not in the copy and cast no traced shadow.

The game lights a place around the player when the Pip-Boy light is on. With views 2 to 6 that glow becomes the Filthy flashlight of our headset version, with its numbers: a bright core of 9 degrees, stray light out to 32, 35 metres of reach and a warm bulb (`rays/beam.glsl`). `d3d9.openNvRayHeadMount` chooses its place: 0 the knuckles of the left hand, 1 the brow. In flat it always points where the player looks. The lamp model and its cable are not in flat yet, and without rays the game keeps its own glow.

Views 5 and 6 also light the air: haze in the beam and around lamps, and a few drifting bits of dust that glint only inside the beam (`rays/haze.comp`, `rays/dust.comp`). `d3d9.openNvRayAir` says how much, 0 to 300 percent.

Out of doors the air is mist, in the colours of the game's own sun and sky. It lies low, is thickest while the sun is low, glows around the sun and takes some light from what lies behind it. It reaches about 200 metres, because the sky and the fog of the game already hold the air beyond. Each of its eight depths asks whether the sun reaches it, so buildings and rocks cut beams into it. A glow has a ceiling and turns paler near the sun, so a low sun does not paint the whole picture yellow (`outside` in `rays/haze.comp`). At night the moon and the sky hardly light the mist, or it would lay a grey sheet over the black sky. The night itself is dark: of its even light two fifths are left, of its moonlight a bit over half, and the land beyond the traced shadows, the game's own fog and the sky darken with it (`NightFill` and its neighbours in `rays/light.glsl`). Lamps and fires shine nearly twice as strong then. Their glow hangs thick around the bulb and ends soon, and the big lamps that only fill a street get next to none (`inAir`). The beam of the flashlight is thicker as well. The moon throws its shadows from higher up than the game's own, which stands just above the hills (`night` and `skyward` in `rays/light.glsl`). People and things with that sun behind them get a bright edge (`edge` in `rays/shadow.comp`).

The game floods every room with even light from nowhere. In views 5 and 6 about two thirds of that goes, and its own lamps shine as real ones do: strong close by, soft further out, and on past the edge where the game cuts them off. Small lamps make bright pools, big ones stay calm, and glowing plants reach furthest (`lampGives` in `rays/light.glsl`). Plants are known by their small, deep green or blue lamps, at least three of a kind close together (`findBeds` in `rays/game.hpp`), so a jukebox or a bunker's cold lamps do not pass for them. Each tile of the screen picks the lamps that reach it. The game's fog is taken out of the picture before the light is laid on and put back after, so no lamp lights the fog itself. Whatever is brighter than the light that falls on it glows by itself and is never dimmed (`rays/shade.frag`). The closest 192 lamps of a place take part. Where no lamp comes near, and in rooms that the game itself leaves dim, close to half of the even light stays, so a side room does not turn black.

The light goes over the finished world and under the hands, menus and glow. In first person the game clears the depth before it draws the hands, and that is the moment. In third person no such clear comes. There the moment is when the game first reads its finished picture, to make it smaller for the glow or to show it. If the light stays away for more than a second while the world is drawn, `FalloutNV_d3d9.log` says so and why, and says when it is back.

Leaves, grass and wires are thinner than a pixel, and the flat profile runs without multisampling, so they used to flicker. In views 5 and 6 the world is now drawn a fraction of a pixel aside each time, and the last pictures are laid on top of each other where they show the same spot of the world (`rays/steady.hpp`, `rays/steady.frag`). The depth and the movement of the camera say where that is. People, doors and cars move by themselves. For them a ray asks what stands at the pixel, and the place of the same spot of skin, cloth or metal in the last picture is worked out from its old bones or its old place (`moved` in `rays/shadow.comp`, `arrange` in `rays/world.hpp`). Ground that somebody has just left starts anew, so nobody leaves a trail. Everywhere the older pictures may only stay as far from the new one as its nearest pixels allow. A last pass brings the crispness back (`rays/crisp.frag`), and textures come from a slightly finer level. The hands, the menus and the bits of dust are left alone. `d3d9.openNvRaySteady = False` turns it off.

Grass is not in the copy. Its blades are thinner than a pixel, so a side guessed from the pixels around made them darker than the game draws them, and another one each time. Outdoors, whatever is drawn before all that the rays know gets the light of level ground at its place, and so does what stands before the open sea or the sky, where the rays meet nothing (`grass` in `rays/light.glsl`).

Outdoors the traced shadows fade out between 6,000 and 8,192 units. Two cells away the game puts the real land in the place of the far one, and shadows beyond that would jump with it.

`measure.py flat ... --light <empty folder> --light-modes 5 --grass` films the grass near Goodsprings at full size, in both views, standing, running and turning, with the light off and on. It counts the spots that are brighter or darker than both the picture before and the one after. Finer textures are only used while the steadying runs, because without it they sparkle.

With `GRASS_POP=1` the same command looks for grass that pops in (`game-wire/grass_pop.py`): a level flight past the border of a cell, with and without grass. It also marks anything else that is suddenly there and stays (`Scenery pop`). `GRASS_REACH=1` besides looks for places where much grass shows far away. Five of the routes lie in the Capital Wasteland. Each was flown once on 1 January 2027 with the light on, at a run's pace twice over and one at almost four times: no grass and no thing popped in, and one distant rock changed its shading on the fastest way. A flight with a message box before it does not count and is flown again.

`SPEED_TABLE=1` with `--rate 0` turns the same command into a table of speeds (`game-wire/speed_table.py`): five places, one look all round, the light off and on, with the average and the slowest hundredth and thousandth of the pictures.

Glass is in the copy but stops no light. The game keeps the depth of what is behind it, so where that is nearly dark and a pane stands in front, the pane is lit.

The game draws soft shadows of its own under people. Beside the traced ones everybody had two, so the player's ray light entry turns `bDrawShadows` off and the plain entry turns it back on (`flat_options.py`).

A cloaked creature is not in the copy, but the game still writes its depth. Inside the ball around each such creature a ray asks for the surface behind it, and that surface's light is used, because that is what shows through.

Rays go where they can be seen. A lamp gets four, two, one or none by its share of all the light at a point. For bounced light each point asks the strongest lamp and one other, picked by chance with the right weight, so weaker lamps bounce too. Bounced light is worked out once and kept in cells that stand in the world, sixteen game units wide near the player, and each frame one point in sixteen asks again (`rays/bounce.comp`). What a cell shows changes only between two pictures (`rays/settle.comp`). Read while others were adding to it, its red, green and blue did not belong together, and the ground was full of coloured spots. The flashlight's own bounce moves with the hand, so it comes fresh each frame from sixteen lit spots (`rays/spots.comp`).

`measure.py flat --uhd --look quality --profile OpenNV --totals --rate 60 --ray-queries 100 --light <empty folder> --light-modes 5 --light-steps` plays through what changes the camera: both views, the real doors of Doc Mitchell's house and the saloon, the Pip-Boy, a chair, a talk, aiming, VATS and a save loaded in the running game. It counts the lit pictures of each step and compares the picture with the light off. Run it after every change to where the light goes.

The same command with `--player-copy <installed playtest>` in place of `--light-steps` looks at what the player has (`game-wire/land_look.py`): the mods and load order of that folder, and a copy of its newest save, in a private game. It goes out of Doc Mitchell's door in third person and then to the road, Fallout 1, Fallout 2 and the shore, and takes four pictures in each. `LANDS_ONLY` names some of them. Nothing is written to the playtest.

Run `ray_check.py` with the lighting DLL for view 0 on a made-up scene. The build itself runs `test_world.cpp`, which checks the scene reader on made-up objects. In the private game, `measure.py flat --ray-queries 100 --light <empty folder> --uhd --totals` visits the places in `light_views.json`, takes a picture with rays off and on, and notes the longest frame, the cost on the graphics card and how still the shade stays during a slow turn.

For films, give the plan's places a `film` (seconds, swing, nod) and put `--light-films` in place of `--uhd`. With `hours` in it the sun moves on that far during the film. With `ride` the camera glides ahead over the ground at that many game units a second, for one film per place. `cast` sends people of the game's own on a walk through the picture: who, from where and to where, counted to the right of the camera and ahead of it. `door` names a door by plugin and number; it is closed before the film and opens as the camera runs. Leave `cast` out for now: runs with added people have closed the game. `--cast-trial` with `markers`, `still` or `away` runs such a plan with only the invisible markers, with people who stand still, or with everybody switched off before the next place, to find out why. The same plan with `measure.py stereo --light <empty folder> --light-plan <plan> --light-films --totals` films those places in the simulated headset, from the right eye, with the same lens and the same swing, so both films can lie over each other. That half shows the ray tracing of TTWVR; ours does not load there. The run stops if TTWVR's own log says that it lost its rays. Its files come from `local/ttwvr-1.3.1`, outside Git, and are checked before every run.

## Graphics changes

- Match the upstream New Vegas compatibility profile by executable name in a portable game slot.
- Pack x86 managed texture files in New Vegas. Set `d3d9.openNvTexturePacking = False` to compare the original allocation policy. Both settings recognize allocation index zero and roll back failed maps.
- Keep the second copy of every managed model (vertices and indices) in the same kind of file, in a pool of its own (`buffer_files.py`). It is mapped while the game holds a lock and while it is uploaded. A buffer locked sixteen times keeps its view. Buffers of other pools stay as they are. Set `d3d9.openNvBufferFiles = False`, or start `measure.py` with `--stock-buffers`, to compare.
- The ordinary build keeps DXVK's original locking order. Set `d3d9.openNvWaitOutsideLock = True` to test an alternative. Finish submission and rotation of the back buffers under the device lock. Keep the frame fence and target alive and wait after releasing the lock. A second Present observes the preceding wait before submitting another frame. The limiter and maximum latency still apply.
- The private camera calls ordinary Direct3D 9 for explicit comparison backends. This preserves managed textures and buffers. The private Windows system backend still uses 9Ex.
- Correlated timing is dormant unless both private-wire and trace flags are enabled. Each producer has a bounded timeline. Overflow, missing presents and mismatched clocks fail the trial. The worker lock total is in thread-milliseconds and can count more than one simultaneous waiter. CPU time covers the game process. Read bytes are process I/O counters, including cached reads. Video memory is machine-wide.

### Memory layout

[DXVK](https://github.com/doitsujin/dxvk/blob/83247ae03db742faee609d31619a86dcdbfe0a3e/src/d3d9/d3d9_common_texture.h) adds a guard byte and aligns the size. A 1024 by 1024 BGRA image needs 4 MiB plus 64 bytes, or 65 [allocator pages](https://github.com/doitsujin/dxvk/blob/83247ae03db742faee609d31619a86dcdbfe0a3e/src/dxvk/dxvk_allocator.h). Three fit into a 16 MiB file. Smaller allocations can use the remaining space. Another image of the same size cannot.

Only the private texture file pool changes units. One allocator page represents 4 KiB of storage. Allocation and release scale sizes in 64 bits. The chunk index stays intact. Only the offset within a chunk converts back to bytes. Each [Windows view](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-mapviewoffile) starts on a 64 KiB boundary, includes its prefix and ends within the file. Single-page views share a reference count. Files hold whole regions up to 16 MiB. Larger textures use the dedicated file path. Other mapping granularities retain the original policy.

Eviction accounts for the requested views and skips locked textures. `TextureAllocated` measures backing, `TextureUsed` measures allocations including padding, `TextureMapped` measures the logical mapped subset and `TextureViews` measures requests for live Windows views. Peaks are sampled independently every 16 presents. Process address space and free graphics memory are separate measurements.

The build tests the linked allocator objects with the first allocation, moved ownership, a failed mapping and retry, simultaneous disjoint contents, reuse and final release. Only this test process reserves address space to force a failure. The graphics test respects [each level's pitch](https://learn.microsoft.com/en-us/windows/win32/direct3d9/d3dlocked-rect), including compressed block rows. Gamebryo pointers keep their engine layout. The private trace places each little-endian record on a separate 64-byte line.

## Why the work is split here

[JohnnyGuitar's I/O interface](https://github.com/carxt/JohnnyGuitarNVSE/blob/de79e2fc33d3b16ac128194784266f92258baa7b/JG/internal/Game/Bethesda/IOManager.cpp) separates loading one priority from draining the entire queue. Its [priority definitions](https://github.com/carxt/JohnnyGuitarNVSE/blob/de79e2fc33d3b16ac128194784266f92258baa7b/JG/internal/Game/Bethesda/BSEnums.hpp) identify zero as critical. Preserve that distinction when checking the player crossing. Never return early because a poll budget elapsed. Keep terrain lifetime on [xNVSE's game loop](https://github.com/xNVSE/NVSE/blob/master/nvse/nvse/PluginAPI.h). A clock call can arrive from a helper thread.

[Geometry Clipmaps, section 5](https://hhoppe.com/geomclipmap.pdf) describes bounding the work of updating distant detail while preserving coarser coverage. The [SIGGRAPH 2021 Nanite course, streaming section](https://advances.realtimerendering.com/s2021/Karis_Nanite_SIGGRAPH_Advances_2021_final.pdf#page=127) prioritizes requests and accounts for dependencies. Both are useful for optional visible detail. Neither licenses dropping an engine reference, collision dependency or save event. Smooth Land limits far block attachments and keeps the previous land during a handoff. The game retains control of cell readiness.

The [Gamebryo Floodgate presentation](https://www.nvidia.com/content/nvision2008/tech_presentations/game_developer_track/nvision08-stream_proc_with_cuda_with_gamebryo.pdf) discusses the cost of copying work and synchronizing workers. [New Vegas Tick Fix](https://github.com/carxt/New-Vegas-Tick-Fix/blob/f442e43d5b82cd229d5ea84ff181142e8a233ec6/nvtf/internal/GeometryPrecacheQueue.cpp) separates geometry preparation from drawing. Check both worker contention and the actual main-loop intervals before enabling an alternate synchronization order. [Direct3D 9 pool rules](https://learn.microsoft.com/en-us/windows/win32/direct3d9/d3dpool) also make a 9Ex wrapper with rewritten resource flags a different workload from a direct game launch.

## Local checks

Use the private integration checkout, the project's signed-in Steam session, the verified TTWVR bundle and the simulated headset. The observer uses the Win32 Ghidrust MCP in observe mode and Capstone for the public allocator entries. The private launcher needs its normal local display and audio prerequisites.

```powershell
.\worlds\vault\flat-dxvk\test.cmd
python -B -m unittest discover -s worlds/vault/flat-dxvk
python -B -m unittest discover -s worlds/vault/game-wire
python -B worlds/vault/flat-dxvk/measure.py present
python -B worlds/vault/flat-dxvk/measure.py adapter
python -B worlds/vault/flat-dxvk/measure.py present --large
python -B worlds/vault/flat-dxvk/measure.py flat --trace --storage --stock-chunks
python -B worlds/vault/flat-dxvk/measure.py flat --trace --storage
python -B worlds/vault/flat-dxvk/measure.py flat --trace --wait-outside-lock
python -B worlds/vault/flat-dxvk/measure.py flat --trace
python -B worlds/vault/flat-dxvk/measure.py stereo --trace
python -B worlds/vault/flat-dxvk/measure.py flat --trace --profile OpenNV --ground --flights 2
python -B worlds/vault/flat-dxvk/measure.py stereo --trace --profile OpenNV --ground --flights 2
python -B worlds/vault/flat-dxvk/measure.py switch
python -B worlds/vault/flat-dxvk/measure.py switch --profile OpenNV
python -B worlds/vault/flat-dxvk/compare.py --reference 'D:\path\to\stock\x32\d3d9.dll' --rate 60
python -B worlds/vault/flat-dxvk/compare.py --stereo
python -B worlds/vault/flat-dxvk/compare.py --windows
python -B worlds/vault/flat-dxvk/compare.py --no-dxvk --ground --flights 1
.\worlds\vault\game-wire\build.cmd turns
python -B worlds/vault/flat-dxvk/measure.py flat --turns --flights 1 --rate 60 --trace --storage
python -B worlds/vault/flat-dxvk/compare.py --no-dxvk --turns
```

Each comparison starts four separate game processes in control, modified, modified, control order. It checks the load order, renderer, binary fingerprints, route and pass count. All controls retain the TTW files, xNVSE and the same private controller. The count above 50 ms and the total milliseconds beyond 50 ms include every pass.

| Option | Control | Modified |
| --- | --- | --- |
| `--no-dxvk` | Windows D3D9Ex on the private display, no DXVK or Smooth Land | Direct OpenNV DXVK and Smooth Land |
| `--reference` | Stock DXVK without Smooth Land | Direct OpenNV DXVK and Smooth Land |
| `--windows` | Private Windows D3D9Ex without Smooth Land | Same Windows renderer with Smooth Land |
| `--stereo` | TTWVR without Smooth Land | TTWVR with Smooth Land |

The private desktop refused the ordinary system D3D9 launch. `--no-dxvk` verifies the system DLL, a successful windowed 9Ex device and the absence of Vulkan, DXVK and Smooth Land on the control. The private display converts managed resources for 9Ex and targets 60 frames per second. The direct modified side uses DXVK's own limiter at 60. This measures the combined change on this test display. An ordinary foreground Windows run can behave differently.

For `--totals` and `--trace`, the controller passes elapsed microseconds from its own counter to the private pilot through [xNVSE's script interface](https://github.com/xNVSE/NVSE/blob/master/nvse/nvse/PluginAPI.h). Each frame advances the same route at a specified speed. The original simulation clock still runs and its reported seconds are recorded separately. Timing includes the last move and the next main-loop boundary. It excludes any later time waiting for the controller to poll the endpoint. The comparison rejects a missing interval, changed pilot or disagreement between accumulated script time and measured time.

Only `--trace` samples the five longest intervals for [thread CPU time](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getthreadtimes), process CPU time, process reads and [thread cycles](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-querythreadcycletime). The CPU time counters can be coarse. Cycles stay in their original units. A small CPU delta alone cannot identify what the thread waited for.

The device test writes and verifies 160 MiB. The large test checks system memory, commit and NVIDIA device headroom before each 4,224 MiB run. Both also write, draw, read back and rewrite 1,200 models and count what they take of the address space, with and without files. They use synthetic textures, two resets, 270 presents, 30 clear-color checks, nine draws sampling known texels and a concurrent upload thread. The optional `--storage` flight flag brackets the route and each player wait with aggregate [Windows disk and memory samples](https://learn.microsoft.com/en-us/windows/win32/api/pdh/nf-pdh-pdhgetrawcountervalue). Check the reported time margins. Device reads include other processes. A first pass can start with a warm file cache.

`measure.py` checks launcher status and readiness and uses the project queue. Give it `--mod` with the built mod folder if you changed the work directory. Use `--wrapped` for the private camera, `--ground` for terrain following, and `--rate 0` for an uncapped flat run. `reference --reference <absolute-path>` takes a separate stock DXVK build. Simulator view checks use two temporary endpoint images after timing. Normal frame recording stays off.

The flight is scripted movement with collision disabled. Measurements are main-loop intervals. A save check uses three fresh game processes and temporary save/cosave pairs. It checks plugin order, shared binary and settings, world, cell, position, health, level, one quest stage and base-form inventory counts. A different persistent [JIP auxiliary variable](https://github.com/jazzisparis/JIP-LN-NVSE/blob/5a30ac4356ea0e93b9ff357b5031b1e420240a4d/internal/jip_core.h) value must survive each renderer change. The profile option reads the OpenNV mod list and settings without reading player saves. Physical headset behavior, all scripts, every inventory instance attribute and final pixels require separate evidence.

Build the private `turns` wire before using `switch --walk` for a separate short control check after each checkpoint. The disposable character starts from the diagnostic exterior save. Flat uses [JIP LN controls](https://github.com/jazzisparis/JIP-LN-NVSE/blob/5a30ac4356ea0e93b9ff357b5031b1e420240a4d/functions_jip/jip_fn_input.h#L60-L86) with neutral test devices. Stereo uses the simulated headset's left stick. Each leg requests forward and backward motion, then releases each control. The check requires grounded samples, matching actor movement flags, displacement in both directions and a stop after each release. It uses no desktop input, position commands or collision changes during the measurement. It does not test a physical controller or general collision coverage.

## Walking and turning

Build the separate `turns` wire for this test only. Keep it out of the regular profile. It accepts one [fixed course](../game-wire/turns.inc) in an isolated flat worker with a private input adapter. The test loads its own exterior save, enables controls and checks first person, time and weather. During the course it requests relative mouse movement and the game's actual movement bindings. It never writes a camera angle or player position. Collision stays enabled. There is no input from or to the user's desktop.

The 22 seconds include forward movement, a turn in each direction while moving, sidesteps, a stop, a stationary look back, backing up and a return to the initial heading. A run must show the expected heading changes, movement flags, travel in the requested direction, ground support and stops. Distances may differ because the game owns the movement. The test records both. It does not demonstrate manual play, headset tracking or all collision responses.

`compare.py --no-dxvk --turns` starts four fresh processes with frame capture off. It checks that starting position, heading, course, controller and load order match. Each interval counts under the last requested action. `turning` covers segments with a changing heading target. `steady` includes the remaining movement, stops and two clock boundaries. The output also includes the complete route. For stock DXVK on the left, replace `--no-dxvk` with `--reference` and the DLL path.

To test a different exterior, add `--turn-cell X Y` to an on-foot measurement or comparison. The game chooses the starting point in that cell. The test counts cell changes observed through the game heartbeat and reports a return to the starting cell separately. Terrain can obstruct a fixed course. The test rejects blocked movement.

## Private side-by-side video

Run this only for a requested visual check. The command needs Pillow, NumPy, the Windows Segoe UI and Consolas fonts, FFmpeg with h264_nvenc and ffprobe. Choose a new MP4 in the ignored local directory. Add `--ground` for the lower route.

```powershell
python -B worlds/vault/flat-dxvk/video.py --reference 'D:\path\to\stock\x32\d3d9.dll' --output 'D:\code\OpenNV\local\dxvk\TTW-Flat-Comparison.mp4'
python -B worlds/vault/flat-dxvk/video.py --no-dxvk --ground --output 'D:\code\OpenNV\local\dxvk\TTW-Windows-vs-OpenNV.mp4'
python -B worlds/vault/flat-dxvk/video.py --no-dxvk --turns --output 'D:\code\OpenNV\local\dxvk\TTW-Windows-Turns-vs-OpenNV.mp4'
```

The recorder reads the game's own 1280 × 720 backbuffers with a 60 FPS target on both sides. It captures no desktop pixels or audio. It checks the two renderer fingerprints, input hashes, weather, interval boundaries, picture times and encoded stream counts. Both panels follow the same elapsed clock. The first pass runs at normal speed. The replay shows the longest interval on either side at one quarter speed. The temporary takes are removed on exit. Keep the video private.

Reading back each picture costs time. Use `compare.py` with recording off for performance results. Its 1920 × 1080 passes measure the entire process and report every full run, including slower repeats.
