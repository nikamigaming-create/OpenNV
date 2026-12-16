# The Crossing revision
    
This Blender concept film revises the accepted Crossing cut. The first
Crossing source and movie have their own rebuild and output paths. The
New Vegas–Capital Wasteland route remains a cinematic concept.

## Rebuild on DAD4070

From the existing feature/the-wastes worktree:

    python -B wastes/cinematic/crossing_assets.py
    & 'D:\SteamLibrary\steamapps\common\Blender\blender.exe' -b --factory-startup -t 8 --python-exit-code 1 --python wastes/cinematic/verify_crossing_wheels.py
    & 'D:\SteamLibrary\steamapps\common\Blender\blender.exe' -b --factory-startup -t 8 --python-exit-code 1 --python wastes/cinematic/revision/build_crossing.py -- --preflight
    pwsh -NoProfile -File wastes/cinematic/revision/render_crossing.ps1
    pwsh -NoProfile -File wastes/cinematic/revision/review_crossing.ps1

Required local inputs: Blender 5.3, Python 3.11 + PyFFI, Pillow,
NumPy, FFmpeg with libx264/freetype, the installed Uhmatt Drivable Cars 8b
Roadster, and installed New Vegas/Fallout 3 archive files as available in the
TTW 3.4 MO2 data folder. See crossing_assets.py for the exact mesh paths.
The original archives, default MO2 profile and personal saves are read-only
for this cinematic. Staging and editable Blender files are local-only,
must not be published, and can be regenerated from the owned local install.

The new source adds an engineered river span and route direction signs,
ascents, a flooded-out side track, weather, lighting transitions and original
music and foley. It stages only selected New Vegas and Fallout 3 landmarks,
not their true in-game alignment or official geography. Weather colors
follow the locations, from ochre Mojave sandstone to greens and cool valley
light and dusty Capital dusk. Roadster, warm parts, color, and original
seated Fallout outfit models connect the stages.

## Evidence

The revision uses the same owned inputs and stages its outputs in
`build/wastes-cinematic/revision`. The accepted first Crossing movie stays
in its original slot. The local rebuild writes
`Shattered_America_Crossing_Revision.blend`.

The Goodsprings and Capital parcels use the installed meshes' footprints.
Each foundation is checked against nine ray samples from the evaluated terrain.
Road-facing lots have paved connections to the highway. The Roadster uses
weighted driver and passenger rigs, with independent head and shoulder motion
and fixed seated foot contacts. Driver wrist targets follow the original rim
as it turns. Dust originates at the rear tires, and region-specific volumes
provide atmospheric depth beyond the road.

Private proof and preview images land under the revision's `qa` directory.
`crossing_foundations.json` records the terrain and foundation heights, and
`crossing_crew.json` records wrist reach, evaluated wrist contact and local
foot stability. The settlement preflight frames disable atmospheric effects for
grounding review.
roadster_wheel_acceptance.json independently checks 193 Blender-evaluated
samples with a metered straight pass at 60 fps. The different actual front
and rear tires are measured from all native tread vertices, not inferred
from external renders or a duplicate wheel object. The individual tread and
hub share the distance-driven axle; left and right steering respond to each
wheel's path. crossing_shot_motion.json checks all seven shots on the graded
stage and refuses to save the scene if there is a sign error or unacceptable
ground/roll error. Re-run these gates if the asset or shot motion changes.

The encoding script requires all 762 unique rendered Blender frames and a
fully decodable 1920x1080 H.264/30 fps, stereo AAC artifact. It creates
Shattered_America_The_Crossing_Revision_1080p.mp4 in the revision folder and deletes
only the produced temporary JPEG sequence and sound mix after verification.
Use only the rendered movie for any private user handoff, not the local
Blender plus extracted archive contents.

