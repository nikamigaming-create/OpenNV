# Springvale approach parcel revision

This local Blender variant covers the Springvale and Capital skyline shots in
the Crossing Revision. It imports the accepted revision builder and overrides
the Springvale parcel layout, grading and entry construction. It uses the
existing extracted local inputs. The accepted trailer source and movie stay in
their original slots.

The twelve Springvale instances use
`meshes/architecture/suburban/suburbanhouse01.nif`. Their native foundation
skirt sits below the graded soil and the visible upper foundation stays below
the porch. Each house faces the local road tangent with a vertical up vector.
The path reaches the native porch between the two recessed doors. A low step
reaches the porch and six equal risers reach the door frames. The generator
samples the evaluated terrain at 25 points across each support footprint.

The two collapse meshes are
`meshes/architecture/urban/rubblepiles/rubbldchunk01.nif` and
`meshes/architecture/urban/rubblepiles/rubblepile01b.nif`. The copied stage
removes their six intersecting placements. They are `.001` and `.005` at parcel
09, `.023` at 12, `.034` at 07, `.037` at 06, and `.041` at 11. The verifier
checks triangle overlap for every remaining Capital rubble placement against
every house.

The original visibility switch is tied to the cut at frame 530. House
visibility stays on from there through frame 762, including across the
camera cut at 660. The verifier checks the camera and Roadster transforms at
all 243 frames and checks both asphalt and shoulder mesh hashes.

## Build and inspect

Run from the feature worktree root on DAD4070 with the installed Blender and
the existing `build/wastes-cinematic/crossing_inputs` from the Crossing build.

```powershell
$blender = 'D:\SteamLibrary\steamapps\common\Blender\blender.exe'
$env:WASTES_CINEMATIC_INPUTS = (Resolve-Path 'build/wastes-cinematic/crossing_inputs').Path
$env:WASTES_CINEMATIC_OUTPUT = Join-Path $PWD 'work/west-pass-scene-qa/blender-baseline'
& $blender -b --factory-startup -t 8 --python-exit-code 1 --python wastes/cinematic/revision/build_crossing.py
$baseline = Join-Path $env:WASTES_CINEMATIC_OUTPUT 'Shattered_America_Crossing_Revision.blend'

$env:WASTES_CINEMATIC_OUTPUT = Join-Path $PWD 'build/wastes-cinematic/capital-approach'
& $blender -b --factory-startup -t 8 --python-exit-code 1 --python wastes/cinematic/capital_approach/build_capital_approach.py
$variant = Join-Path $env:WASTES_CINEMATIC_OUTPUT 'Shattered_America_Crossing_Revision.blend'
& $blender -b -t 8 --python-exit-code 1 --python wastes/cinematic/capital_approach/verify_capital_approach.py -- $baseline $variant "$env:WASTES_CINEMATIC_OUTPUT/qa" --close-stills

& $blender -b "$variant" -t 8 --python-expr "import bpy; bpy.context.scene.eevee.taa_render_samples=22" -o "$PWD/work/west-pass-scene-qa/render/f_" -s 520 -e 762 -a
```

The motion preview covers source frames 520–762 at 30 fps, corresponding to
17.300–25.400 seconds of the full trailer. Render the entire range in order
using the original shot cameras and effects. The close inspection uses fixed
matched cameras at parcels 07 and 09 with Capital dust and motion blur
disabled, so the graded soil, foundations and doors can be inspected.

The build writes an editable local `.blend` and the numerical receipts
`crossing_foundations.json` and `crossing_shot_motion.json`. The verifier
writes `camera-and-visibility.json`. This variant has no MO2 plugin or game
assets to publish.

