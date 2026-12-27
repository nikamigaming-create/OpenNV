---
name: fnv-headless
description: Run a private flat Fallout New Vegas or Tale of Two Wastelands session on Windows for OpenNV. Use for one-load batches, live camera requests, passive gameplay observation, location checks, or timed in-game captures without borrowing the user's display, mouse, keyboard, or normal saves.
---

# Private New Vegas session

Work in the checkout with `tools/OpenNV.FlatCapture/headless.py`. In OpenNV, read `docs/plan.md` and `docs/architecture.md` first. The local integration checkout on the current machine is `D:\code\OpenNV\local\cast-runtime`. Keep project changes there unless the user chooses a different target.

## Check the session

Run PowerShell 7 from the checkout. The game needs a signed-in Steam session, a dedicated portable Flat TTW test profile and a GPU. The launcher uses a separate non-input Windows desktop. Preserve the player's desktop, other game instances, saves, volume and retail installation. Do not switch desktops, inject keyboard or mouse events, or fall back to desktop recording.

```powershell
$tool = (Resolve-Path 'tools/OpenNV.FlatCapture/headless.py').Path
python -B $tool status
python -B $tool doctor
```

If a session is active, read its status first. Only send requests to the private live session you own. If a build is missing or the native sources have changed, run `python -B $tool build` when idle, then repeat the doctor check. See the adjacent project README for prerequisites. Use the regular interactive Windows user session for game work. A sandbox with another Windows station cannot verify the private display. Never run the game on the user's screen to work around this. All game launches run display and silent audio calibration first.

## Choose the smallest suitable operation

- Observe the main menu for five seconds without recording using `python -B $tool observe --seconds 5`. Add `--cell` with a verified editor ID to visit a cell first.
- Validate a batch with `python -B $tool check tools/OpenNV.FlatCapture/visit.json`. Use `python -B $tool run tools/OpenNV.FlatCapture/visit.json` to run it once. The example visits two worlds without filming.
- For unscripted directions, start `python -B $tool serve --seconds 240` in one process. Wait for `python -B $tool status` to include a live session. From another PowerShell 7 process in the same checkout, use the following commands with the same tool path. Check each acknowledgement and PID before the next request.

```powershell
python -B $tool send '{"action":"world","id":"WastelandNV","x":-17,"y":-2}'
python -B $tool send '{"action":"look","yaw":106,"pitch":1.5}'
python -B $tool send '{"action":"watch","seconds":3}'
python -B $tool finish
```

For an explicit shot, send `{"action":"film","seconds":5,"name":"mojave"}` before finishing. The generic film mode is video only. Save only requested clips or active diagnostics. For an approved dialogue list use `python -B $tool readings --era fallout-1 decker_hubdwntn killian_junkkill` with the separate local campaign adapter. Keep each run in one game process and verify each voice, actor, timing and frame count separately.

## Close and report

Wait for the owning worker to finish and verify profile restoration. Check `status` returns idle and `doctor` is ready. Never force-close a different game or remove an unrecognised backup. Use the README recovery steps after interruption. Report exactly which actions ran in which session, any rejected takes, and where the local media is. Distinguish diagnostic travel from ordinary gameplay. A command acknowledgement cannot establish visual quality or campaign parity.
