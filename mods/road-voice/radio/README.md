# Across America radio

OpenNVRadio is an x86 xNVSE plugin for the original story. It uses JIP player
AuxVars, so a story script can request a line in any cell. No cue or device
opens at startup. Each line and effect is a one-shot. Replacing a request on
one channel leaves the others playing.

| Player AuxVar | Meaning |
| --- | --- |
| `*FCWrenSay` | Write an integer cue from 1 to 21 or 101 to 119 once. The radio reads and clears it. |
| `*FCWrenVoice` | Read the active cue. Zero means idle or complete. Negative values indicate failure. |
| `*FCDeskFX` | Write an effect number from 1 to 7 once. The radio reads and clears it. |
| `*FCRoadLoop` | Set to 1 for the engine. Set to 0 to stop it. A missing engine file requires a new 0 to 1 transition. |
| `*FCRoadPitch` | Positive frequency ratio clamped to 0.75 through 1.4. Unset or zero gives 1. |
| `*FCScoreCue` | Request a cut from 1 to 5 or the continuous score with 6. Use -1 for a short fade or -2 to cut. The radio reads and clears it. |
| `*FCScoreVoice` | Read the active cue after the request clears. Zero means idle or complete. Negative values indicate failure. |
| `*FCScoreLevel` | Linear gain from 0 to 1 before master volume and dialogue ducking. Defaults to 0.35. |
| `*FCScoreFrames` | Read stereo frames played during cue 1 or 6. The counter clears on a cue change, completion or reset. |

Wait for `*FCWrenSay` to clear before interpreting `*FCWrenVoice`. A queued
request can still have an idle status. Failures are -1 for invalid cue number,
-2 for missing or malformed data, -3 for an unavailable playback device or
source, -4 for failed configuration or submission, and -5 for incomplete or
overdue playback. Values -10 through -16 mean a missing or unsupported
source recording or decoder. Keep story progress possible when this plugin is absent.

Stage the original `Linehaul.wav` alongside the voices as 110 seconds of
48,000 Hz stereo PCM16. The five intervals start at 0, 24, 44, 70 and 90 seconds.
First Light requests cue 1 after about two seconds on the moving road. The
impact starts at the first observed sample count at or above 964,800 (20.10 s).
Cue 6 plays all 5,280,000 stereo frames once in a single buffer. The clock
continues across all five cuts. Menus pause cues 1 and 6. The private title
request `*FCTitleCue` still accepts only 1 and plays the closing motif, cue 5.
If the clock fails, the drive continues on game time. A stopped or missing
score must never gate the move to the desk.

Stage the following loose files in `Sound/fx/FCDispatch/` inside an isolated
mod. The voice and effects reader accepts RIFF PCM16 at 44,100 Hz, mono only except for the engine
loop, which may also be stereo. The maximum file size is 32 MiB. Script values
select fixed names and cannot supply a path.

| Number | Voice WAV stems in order |
| --- | --- |
| 1–3 | WrenDispatch, WrenPocket, WrenLate |
| 4–8 | WrenDesk, WrenLens, WrenDials, WrenLever, WrenMap |
| 9–13 | WrenGoods, WrenSlip, WrenLamp, WrenWhite, WrenGone |
| 14–18 | WrenCapital, WrenBridge, WrenCold, WrenMercy, WrenReturn |
| 19–21 | WrenGhoul, WrenMutant, WrenRobot |

The second range selects a fixed set of whole responses in `lines.hpp`.
The plugin reads the active game's own uncompressed v104 Voices1 archive
on demand, decodes in memory with the game's loaded Vorbis reader and
releases the samples when playback stops. It cannot accept user paths or
extract files. The marker is a local INFO number and response number.
The game handles ordinary dialogue itself. The radio only plays audio.
It cannot execute an INFO script, select a different response or trigger
lip movement. Keep the speaker off camera during these lines and use the
native actor for in-person dialogue. Missing archives or an unsupported
audio layout leave the paper and normal buttons available.

Effects 1–7 use DeskSwitch, DeskShutter, DeskPrint, DeskTake, RoadHorn,
RoadImpact and RoadTow in that order. The loop uses RoadEngine at quarter gain. The radio
queries the game's master and voice or effect INI volumes when a source starts.
It never changes mixer settings. Loading a game or leaving play stops all voices.

## Auditions

Use the project's existing offline voice environment. Run `booth.py <studio>`
for original speakers, then `booth.py <studio> --take N --model Vox` for
takes 2, 3 and 4. The director can select specific lines with `--names`.
The first take is a retired warm-up. Use `selects.py` for the 21 auditioned
reads. It verifies the dry take, script, level, silence and edit locations
before staging the current selection under `tmp/road-voice/dispatch`.
A changed read needs another listen before moving any timing marks.
Keep the original Wren design separate from all game recordings.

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
