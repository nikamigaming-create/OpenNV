# Wren on the radio

The Across America pilot uses the local Qwen studio. Design creates a new adult
speaker from words alone. Base uses that one synthetic cue in memory for all three
lines. There is no recorded reference, music or radio static.

Run in PowerShell from the worktree root. Use the project's existing studio and
a fresh local output name. Voice generation uses lane 2. There is no compiler step.

```powershell
$main = 'D:/code/OpenNV'
$studio = (Get-Content "$main/local/worlds/places.json" -Raw | ConvertFrom-Json).voice_studio.Replace('\', '/')
$python = "$studio/python/Scripts/python.exe"
& $python -B mods/road-voice/test_voice.py -v
& 'C:/Program Files/Git/bin/bash.exe' "$main/local/bench/lane2.sh" 7 12 $python -B -u mods/road-voice/voice.py $studio --slot pilot
```

The script refuses an existing slot. Keep the three WAVs under the ignored
`tmp/road-voice/pilot/` directory until the local build stages them.

| File | Cue |
| --- | --- |
| WrenDispatch.wav | Establish contact |
| WrenPocket.wav | Direct the driver to the license |
| WrenLate.wav | Recognize the driver |

Three takes are generated per line. After rejecting clips with excessive silence,
clipping or implausible duration, the script chooses the middle duration, preferring
the shorter take in a tie. It verifies the final 44,100 Hz mono 16-bit PCM samples
by reading them back. Listen to the words and pauses in the game before accepting
the performance. Use the actual WAV durations for scene timing. A fixed seed helps
repeat a take, but studio or GPU changes can affect the result.
