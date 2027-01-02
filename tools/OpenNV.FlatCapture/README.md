# Private flat New Vegas sessions

This Windows diagnostic tool runs one isolated TTW game on a non-input desktop. Its typed controller uses the public xNVSE interface. Windows renders through Direct3D 9Ex. For an explicit comparison backend the private projection layer preserves ordinary D3D9 resource pools. The build generates forwarding methods from the local Windows SDK. A GPU and an interactive Windows session are still required. No desktop switching, input emulation, arbitrary console text or save operations are exposed. Never use this tool as OpenNV gameplay authority.

## Prerequisites

Use PowerShell 7 on Windows 11 with Python 3.11 or later, NumPy, OpenCV, FFmpeg, FFprobe and an x86 Visual C++ environment with the Windows SDK. Use a signed-in Steam session, local xNVSE, Win32 Ghidrust in observe mode and the dedicated portable MO2 **Flat TTW** test instance. Keep mods, generated assets, binaries and recordings local. The profile must have local settings, local saves and its own TTW launch entry.

The private workspace contains additional inputs which are deliberately outside Git. These variables can override local defaults.

| Setting | Required local resource |
| --- | --- |
| `FC_FLAT_GAME` | Stock New Vegas 1.4.0.525 folder on the same NTFS volume as the checkout |
| `FC_FLAT_STUDIO` | Local route-2077 directory with player/portable.txt, player/profiles/Flat TTW and the private campaign adapter. The sibling head-studio/turn.ps1 owns the shared renderer queue |
| `FC_VCVARS32` | Path to the x86 Visual Studio environment batch file when the default toolchain is unavailable |
| `FC_GHIDRUST_WIN32` | Local Win32 Ghidrust MCP executable |

Run from the checkout root. The doctor checks files and dependencies. The test uses only a private calibration window. The visit file uses two worldspaces in one game launch with recording off.

```powershell
$tool = (Resolve-Path 'tools/OpenNV.FlatCapture/headless.py').Path
python -B $tool build
python -B $tool doctor
python -B $tool test
python -B $tool check tools/OpenNV.FlatCapture/visit.json
python -B $tool run tools/OpenNV.FlatCapture/visit.json
```

Use `--content base` for the 18 TTW masters or `--content project` for the dedicated profile's supported project plugins. The [project skill](../../skills/fnv-headless/SKILL.md) also covers the live command window, passive observation and the separately authored readings adapter. Monitor with `status` from the same Windows session. Wait for the live marker before using `send`. A foreground task must never be closed to make room.

## Itineraries

Provide a JSON array of objects with exactly the keys shown. Unrecognized keys, unsafe names, non-finite angles, duplicate names and oversized plans are rejected. A single plan allows 96 actions, 180 recorded seconds and 790 estimated seconds total. Travel and load times may consume the graphics turn sooner.

| Action | Additional fields | Verification |
| --- | --- | --- |
| status | none | Read menu and player state |
| cell | id | Check the character is in the requested interior |
| world | id, x, y | Verify worldspace and integer cell coordinates |
| look | yaw, pitch | Read back angles in degrees |
| watch | seconds, 1–180 | Sample engine activity with recording off |
| film | seconds, 1–45 and name | Write a bounded 30 fps silent MP4 and render timestamps |
| finish | none | End the private session and restore the test profile |

The dialogue adapter validates a separate campaign roster. It measures the game's submitted mono speech before desktop attenuation. It never opens a microphone or records the desktop mix. Mark a take accepted only after confirming the actor, frame cadence and audio across the line. The generic film action records no audio.

## Output and recovery

The ignored `local/flat-capture` directory holds the private game slot, build, current checks and requested media. Never edit stock hard links. The worker mounts only its own libraries, verifies the launched game, and restores its portable settings in a finally block. The observer reads module names only. Do not modify an already running profile.

After a normal exit, verify `status` is idle, `doctor` passes and the worker reports successful restoration. If a generic run was interrupted and checks/portable-state.json remains, inspect the logs and confirm there is no running game, organizer or loader. Run `python -B $tool restore` only for that intact fixture. A conflicting file is preserved for review. The campaign adapter manages its own profile changes. Do not use generic restore on a campaign job.

Keep a failed take only as long as needed to diagnose it. Verify the completed cut and retire temporary recordings. A successful capture is evidence of that visit alone.
