# Private interior inspection

This is a flat diagnostic of one hall interior on the project test copy.
The trial uses the existing private desktop and disposable profile. It does
not launch the shared inspector session. A sheet requires a visual review.
An empty geometry report alone cannot establish that a room is playable.

## Prepare a fresh slot

Run from the inspector worktree in PowerShell. The example uses the independent
baseline hall. For a newer build, set `$hall` to that project-local hall folder
before preparing the slot. Use the same setting when taking the pictures.

```powershell
$local = 'D:/code/OpenNV/local'
$bash = 'C:/Program Files/Git/bin/bash.exe'
$hall = "$local/map-world/hall"
$env:FC_FLAT_GAME = "$local/cast-runtime/local/flat-capture/game"
$env:FC_FLAT_STUDIO = "$local/route-2077"
$env:FC_INSPECT_SLOT = 'room'
$env:FC_INSPECT_SQUARES = 'A1'
& $bash "$local/bench/lane2.sh" 7 5 bash "$local/bench/alone.sh" python -B worlds/inspector/check.py --data "$env:FC_FLAT_GAME/Data" --plugin "$hall/OpenNV.esp" --view-slot $env:FC_INSPECT_SLOT own-room
```

A prepared plan with outstanding ray findings returns 1. Look for
`Prepared private view slot` and inspect the report. The trial verifies
the plugin digest and local mesh overrides again before and after the
pictures. A changed build needs a fresh slot. With another slot name use
`vault` for the hall. Choose comma-separated square names or leave
`FC_INSPECT_SQUARES` empty for the whole room. This adapter handles one
registered interior without patches or switch overrides.

## Private picture check

Coordinate the game lane first. Run the project preflight. Start only when
the private slot is idle, ready and points to the isolated test copy.

```powershell
$tool = "$local/cast-runtime/tools/OpenNV.FlatCapture/headless.py"
python -B $tool status
python -B $tool doctor
$trials = (Resolve-Path worlds/inspector/trials).Path.Replace('\','/')
& $bash "$local/bench/lane.sh" 12 12 python -B -u "$local/game-wire/private_run.py" license_wire --trials $trials --hall $hall
python -B $tool status
python -B $tool doctor
```

The worker uses diagnostic travel and camera commands. It checks the
process and the full loaded cell ID, refuses menus, and requires every
requested square. Its pictures remain temporary until the complete set has
been validated. No recording or save is requested. The private result stays
under `tmp/inspector/<slot>/`, capped at 192 MiB of pictures. The success
marker is `PRIVATE_ROOM_VIEWS` followed by the room and square names.

## Review locally

Inspect each sheet, its source images and the numbered fault details. Check
that the plan looks north at the top, the panorama looks north at its center
and no camera view has visible gaps or unexpected obstructions. The ordinary
review commands accept `--view-slot` in place of a land name. Mark a square
only after viewing it. Run `page` once after review to write a local
`inspection.html` in the same slot. The public gallery is untouched.

```powershell
python -B worlds/inspector/go.py list --view-slot $env:FC_INSPECT_SLOT
python -B worlds/inspector/go.py page --view-slot $env:FC_INSPECT_SLOT
```

Record the findings and retire only this run's diagnostic files when the
inspection ends. Never add generated plans, captures or pages to Git.
The synthetic tests run with `python -B -m unittest discover -s worlds/inspector`.
