# Checking a private Wren take

This checker runs locally and never starts the game or selects an audio device.
It is for the original dispatch sequence. Limit one take to 30 seconds. The local
simulator publishes the final right eye, but it does not provide the ray tracer.
The flat recorder alone cannot provide a showcase take.

## Optional test renderer

Run `python -B mods/road-voice/private_renderer.py` for a read-only check of
the local 1.3.1 distribution and the project's 32-bit simulator. It checks
the SHA-256 of the original archive, renderer, both graphics hosts and
simulator. Only that specific distribution and simulator build qualify.
The add-on packages and the older development DLL do not contain this
renderer. Run `python -B mods/road-voice/test_renderer.py -v` to exercise
staging with synthetic, disposable inputs.

For a coordinated private worker only, call `mods, xr = private_renderer.prepare(root)`
from its trial preparation hook. Add the resulting mod entry to the
temporary organizer. Use `DISPLAY` and `WISHES` from the module with the
existing private settings and save redirection. Pass
`private_renderer.child_environment(env, xr)` only to the worker's launcher
child. The API never edits the current process environment or selects a
system runtime. Use a separate fresh trial with `tracing=False` for the
lighting comparison.

Before startup, have the launcher's isolated wire branch call
`private_renderer.seed_native(overlay)` immediately after it creates the
empty native output folder, before mapping that folder. This supplies empty
state, command and log files within the temporary mapping. Verify that the
launcher enforces private saves, settings, native output mapping and a private
desktop. Stop if any guard fails. No personal state is a test input.

The worker owns its entire temporary directory and all its children. Close
the child processes, release the organizer links and remove the disposable
directory in its existing cleanup path. Do not retain a second archive or a
runtime installation. The mounted files alone use approximately 626 MiB of
the scratch budget. Neither this gate nor the synthetic checks prove
in-game isolation, rendering or sound.

## Private speech pickup without a film

In the checkout holding the ignored pilot WAVs, run
`python -B mods/road-voice/test_bridge.py -v`. This uses synthetic samples.
For a coordinated game check, first perform the private status and doctor
checks in the capture checkout. From the main project in Git Bash, set
`VOICE` to the absolute path of that pilot checkout's `mods/road-voice`
and `HALL` to the current independent hall build. Then run

```bash
bash local/bench/lane.sh 7 5 python -B -u local/game-wire/private_run.py license_wire --trials "$VOICE/trials" --hall "$HALL"
```

The trial directory selects an optional speech check without replacing the
usual license test. The private worker stages three dry, non-spatial sounds
in its own temporary mod. After diagnostic travel to the vault, it requests
each sound once. The observer checks the specific worker, window and audio
buffers. `WREN_PRIVATE_SPEECH_PASS` requires all three submitted waveforms
in order. The printed values give offsets and lengths in 22,050 Hz samples.
No recording or save is requested. Verify the worker closed and the private
preflight is idle again. This checks the audio path only. The normal New
sequence, camera and actual output mix still require separate observations.

## Before recording

Use the private preflight, the assigned game lane, a disposable profile and the
worker's verified child PID. Keep the signed-in desktop, installed mods, headset
state, personal saves and system sound untouched. The standard filming launcher
uses a shared directory and personal state. Do not run it for this test.

Proceed only when a permitted isolated renderer is already available and it
continues drawing through New. Verify the active simulator, actual renderer
readiness and lights with a matching off/on diagnostic. A switch or log alone
cannot establish that the shot was lit correctly. Keep every camera move in real
time during the exchange. Never step the scene by freezing it between frames.

Use a new ignored folder under `tmp/road-voice/` for the take. Use these names
inside the folder, supplied by the private session.

| Name | Source |
| --- | --- |
| `lighting.txt` | Only the effective Ray Tracing and Frame Gen setting lines |
| `renderer.txt` | The current run's renderer status, including failure and fallback lines |
| `take.ready.json` and `take.json` | The right-eye recorder's unchanged sidecars |
| `take.packets` | Only when using the game-process loopback below |
| `take.mp4` | The finished movie with one right-eye and one audio track |

Keep the sidecars local. Never supply a sample log or reuse a previous run.
Select the controls project's `tests/record-eyes.py` for the verified game PID
with `--eye right --fps 24 --seconds 15 --encoder h264_nvenc --max-kbps 18000`.
The simulator's mono transport already contains the full right eye. Set the
recorder's output to the fresh take path and wait for its ready marker before
triggering the lines. Omit `--audio` because it would record the system mix.

## Choose one sound path

**Speech only.** This path excludes other sounds. In the disposable mod build use
`spoken_take.stage_cue(source, destination)` for each requested pilot WAV to stage
22,050 Hz mono speech. Keep the original 44,100 Hz references. The private
DirectSound observer only captures 22,050 Hz speech buffers. Arm
`speech.Voices(pid, hwnd)` in the verified private worker before the game loads
those sounds. Call its `read()` after the take. Inside that worker use the
private capture adapter and this module together.

```python
from check_take import CUES, check_frames
from spoken_take import select_submissions, speech_pcm, submission_start, wall_offset

before = wall_offset()
# Record the bounded take and collect the private events and eye sidecars here.
after = wall_offset()
eye_start, samples = check_frames(meta, ready, pid)
begin = submission_start(eye_start, before, after)
seconds = samples / 48000
rows = speech.playbacks(events, seconds, begin)
expected = {name: speech_pcm(pilot / f"{name}.wav") for name in CUES}
pcm, matches = select_submissions(rows, seconds, expected)
```

The observer timestamps speech in Unix ticks. The two offsets convert the
camera's performance counter to that clock and check for drift. The returned
signed mono PCM is the actual game submission, including its
placement on the eye clock. This is before output mixing. Use that PCM as the
sole audio input at 22,050 Hz and encode stereo AAC at 48 kHz with the original
H.264 stream copied. Missing, changed, duplicate or interrupted lines fail
closed. Never fill gaps with reference clips. Do not use this path for scenes
that must include effects.

**Game mix with effects.** First verify that the private session has no music,
radio broadcast or other unwanted content. Capture only the worker's game PID
with the controls project's `build/game-audio.exe`, process-local
`FC_AUDIO_FLOAT=1`, the packet path, a 35-second bound and a fresh stop file.
Wait for its ready response before the eye recorder starts. After the shot signal
stop and await both jobs. Run the packet check before the controls project's
`tests/game_sound.py` mux step, which consumes the packet file. Its timing is the
first eye publication and the packet timestamps use 100 ns ticks. A cue match
alone cannot identify or rule out unrelated background sounds.

## Verify locally

Run from the worktree with Python 3.11+, NumPy and local FFmpeg and FFprobe.
Substitute the actual scratch slot, verified PID and pilot slot. For a partial
scene use `--cues` with only the expected names in their spoken order.

```powershell
python -B mods/road-voice/test_take.py -v
python -B mods/road-voice/check_take.py $slot packets --pid $gamePid --pilot pilot
python -B mods/road-voice/check_take.py $slot movie --pid $gamePid --pilot pilot
```

Skip the packets command for the speech-only path. Compare cue timing before
and after encoding. Reject takes with missing media, unrelated sound, audible
distortion, wrong lighting or visible glitches. The checker reports supporting
measurements. A person still needs to see and hear the take. The unit tests use
noise bursts and a temporary moving test pattern with no game material.
