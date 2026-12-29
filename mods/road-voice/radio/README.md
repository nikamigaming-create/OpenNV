# Across America radio

OpenNVRadio is an x86 xNVSE plugin for the original story. It uses JIP player
AuxVars, so a story script can request a line in any cell. No cue or device
opens at startup. Each line and effect is a one-shot. Replacing a request on
one channel leaves the other two playing.

| Player AuxVar | Meaning |
| --- | --- |
| `*FCWrenSay` | Write an integer cue from 1 to 21 once. The radio reads and clears it. |
| `*FCWrenVoice` | Read the active cue. Zero means idle or complete. Negative values indicate failure. |
| `*FCDeskFX` | Write an effect number from 1 to 6 once. The radio reads and clears it. |
| `*FCRoadLoop` | Set to 1 for the engine. Set to 0 to stop it. A missing engine file requires a new 0 to 1 transition. |
| `*FCRoadPitch` | Positive frequency ratio clamped to 0.75 through 1.4. Unset or zero gives 1. |

Wait for `*FCWrenSay` to clear before interpreting `*FCWrenVoice`. A queued
request can still have an idle status. Failures are -1 for invalid cue number,
-2 for missing or malformed data, -3 for an unavailable playback device or
source, -4 for failed configuration or submission, and -5 for incomplete or
overdue playback. Keep story progress possible if this optional plugin is absent.

Stage the following loose files in `Sound/fx/FCDispatch/` inside an isolated
mod. The reader accepts RIFF PCM16 at 44,100 Hz, mono only except for the engine
loop, which may also be stereo. The maximum file size is 32 MiB. Script values
select fixed names and cannot supply a path.

| Number | Wren WAV stems in order |
| --- | --- |
| 1–3 | WrenDispatch, WrenPocket, WrenLate |
| 4–8 | WrenDesk, WrenLens, WrenDials, WrenLever, WrenMap |
| 9–13 | WrenGoods, WrenSlip, WrenLamp, WrenWhite, WrenGone |
| 14–18 | WrenCapital, WrenBridge, WrenCold, WrenMercy, WrenReturn |
| 19–21 | WrenGhoul, WrenMutant, WrenRobot |

Effects 1–6 use DeskSwitch, DeskShutter, DeskPrint, DeskTake, RoadHorn and
RoadImpact in that order. The loop uses RoadEngine at quarter gain. The radio
queries the game's master and voice or effect INI volumes when a source starts.
It never changes mixer settings. Loading a game or leaving play stops all voices.

## Build

From the worktree root, run the synthetic PCM and private mute tests and build
the plugin through the local compiler lane. With `--test` the compiler output
is discarded. Run again without `--test` to create the mod in the ignored
`tmp/road-voice/radio/` slot. The builder refuses to replace an existing DLL.

```powershell
$bench = 'D:/code/OpenNV/local/bench'
& 'C:/Program Files/Git/bin/bash.exe' "$bench/lane2.sh" 7 5 bash "$bench/alone.sh" python -B mods/road-voice/radio/build.py --test
```

## Private check

Use the project's private desktop preflight and the independent flat game
copy. Run the priority-12 check with the baseline hall, the built plugin and
the original three pilot WAVs. The trial supplies its own temporary switch
and engine noises and stages no music. Its wire log contains only timings,
cue names, counts and status values. No recording is made.

```powershell
$local = 'D:/code/OpenNV/local'
$env:FC_FLAT_GAME = "$local/cast-runtime/local/flat-capture/game"
$env:FC_FLAT_STUDIO = "$local/route-2077"
$trials = (Resolve-Path mods/road-voice/radio/trials).Path.Replace('\','/')
python -B "$local/cast-runtime/tools/OpenNV.FlatCapture/headless.py" doctor
if ($LASTEXITCODE -eq 0) {
    & 'C:/Program Files/Git/bin/bash.exe' "$local/bench/lane.sh" 12 5 python -B -u "$local/game-wire/private_run.py" license_wire --trials $trials --hall "$local/map-world/hall"
}
```

Private workers keep the XAudio2 master voice muted. Only a renderer worker
with both `FC_PRIVATE_RENDERER=1` and `FC_DISPATCH_RECORD=1` opts into audible
process output. Use that combination only with the separate private capture
setup. A silent diagnostic cannot establish recorded sound quality or sync.
