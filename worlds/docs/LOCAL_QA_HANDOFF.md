# Shattered America: current local QA handoff

Prototype scope as of 2026-11-25. Use feature/the-wastes in the existing
worktree, not the modified main checkout. Neither the active MO2 profile,
stock archives nor installed Wastes ESP was changed by this pass.

## Native mod and art
The installed QA ESP passes 184 terrain cells, 160 highway pieces, four door
pairs and two interior navmeshes. Earlier notes report one actual Roadster,
rider and cargo surviving a no-reset loop and cold reload, with manual
callback registration. The new source-only alternative boot scripts are
under `wastes/qa/gate-startup`; do not call the auto-start fix verified until
a cold Wastes QA game reports callback presence without a console
registration and crosses both gates. No public release.

In the existing Wastes QA worktree, run:

    python -B wastes/art/paint_freight_sign.py
    D:SteamLibrarysteamappscommonBlenderlender.exe -b --factory-startup --python-exit-code 1 --python wastes/art/build_freight_sign.py -- D:code	twvr-seated-controlsworkertibirdo4	ools
    python -B wastes/art/bind_freight_sign.py
    python -B wastes/build_loop.py --profile "FC Wastes Loop QA" --freight-sign --out "build/wastes-art/Data/The Wastes.esp"
    python -B -m wastes.qa.check_freight_sign "D:TTWVRMO2modsFC Wastes Loop QAThe Wastes.esp" "build/wastes-art/Data/The Wastes.esp"

Original editable sign and DDS/NIF under `build/wastes-art`. Explicit FONV
export via local Blender 5.3 / PyNifly 30.3; manually bind the 10
PP-lighting texture pairs, then reopen the NIF and verify the actual New Vegas
11/34 header and all paths. The candidate adds exactly one STAT and one REFR
without changing 1,682 existing records, including the old FormIDs and
parent groups. No GECK viewport, wheel clearance, collision or headset claim
for this visual-only sign. Next run: GECK 1.4.0.518 review of candidate in the
editor slot; xEdit winning records and optional patch check, no edits to the
master files. Use BSA/ESM data read-only and local. Only original authored
records and assets belong in the mod distribution; no stock archives.

## Capitol ingress
`python -B -m wastes.qa.survey_capital` resolves TTW master namespaces through
the actual QA profile, reads winning rough road and protected records near
Springvale and Fairfax, and prints JSON. Springvale is the first early-game
candidate: three confirmed nearby records (Fallout3.esm 01EE88, 01EE75,
01EE74) lie on the straight alignment around y=-13056. Fairfax is a later
alternate candidate; nearby road end caps alone are not a drivable gate.
Check actual terrain, nearby quest triggers, navmesh and vehicle/foot
clearance before placing anything. Geography stays authored, repeatability
comes from run-seeded encounters and caches at authored off-lane sites.
Leave both termini reachable by a starting player, with a loaner/tow option;
keep the TTW train route unchanged. No D.C. connection is built.

## Concept trailer
`wastes/cinematic/build_trailer.py` builds the animated Blender source;
`wastes/cinematic/render_trailer.ps1` renders 384 actual frames at 24 fps and
composites the titles and original synthetic stereo score, using FFmpeg.
This first 16 s concept workprint is 1920x1080, not gameplay footage. Original
Blender motion, not still-image interpolation. Polish is still due: real
detailed vehicle and road kit, populated hub, stronger roadside storytelling,
and a second route choice and consequence in the edit.

References: xEdit (https://github.com/TES5Edit/TES5Edit), GECK worldspace
(https://geckwiki.com/index.php/World_Spaces), PyNifly game and collision
settings (https://github.com/BadDogSkyrim/PyNifly/blob/main/docs/IMPORT_EXPORT_OPTIONS.md).
