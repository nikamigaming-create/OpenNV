# Miniature flights

Open [Explore.cmd](Explore.cmd) and choose a game. [Balmora.cmd](Balmora.cmd)
goes straight to Morrowind. The launcher builds the shared OpenNV runtime and
viewer with the repository's pinned SDK, then starts Godot .NET. The game
installations are read-only. Frame recording is off unless you supply `-Film`.

| Number | Installation | First stop |
| --- | --- | --- |
| 1 | Morrowind | Balmora |
| 2 | Oblivion | Imperial City Waterfront |
| 3 | Skyrim Special Edition | Whiterun |
| 4 | Fallout 3 | Megaton |
| 5 | Fallout New Vegas | Goodsprings |
| 6 | Fallout 4 VR | Boston Common |
| 7 | Southern California | Shady Sands |
| 8 | Fallout 2 | Arroyo Village |
| 9 | Tactics | Brahmin Wood |
| 10 | High Water | Miami |
| 11 | The Long Haul | Freight Yard |

Use `-Steam` to select the common installation folder. Entries 7–11 also need the
corresponding local campaign build under `-Local` or `OPENNV_LOCAL`. The Long Haul
uses `OPENNV_TTW_DATA` or the content folder specified with `-Content`. To select a
different master, use [Fly.ps1](Fly.ps1) directly with `-Master` and `-Place`.

## Controls

| Control | Action |
| --- | --- |
| M | Search places and worldspaces. Enter flies to the first match. Double-click another result to choose it. |
| O | Watch a resident with the OpenNV wildlife camera, or survey the destination. |
| N | Follow a resident. Press again to cycle. Esc returns to orbit. |
| T | Advance one game hour in supported simulations. |
| F | Enter free flight or return to orbit. |
| Mouse, WASD, Q/E | Look, fly and descend/ascend. Hold Shift to go faster. |
| Wheel | Change flight speed or orbit distance. |
| Space, R, End | Pause the orbit, replay the descent or jump to town. |
| H, Esc | Toggle the title or leave the current mode. Esc in orbit exits. |

## Observe and record

Run these commands from this directory in PowerShell. Select a world with
`-World` when place names repeat. A substring selects the shortest match.
Route stops use exact names in a single worldspace. The catalogue includes
editor IDs, wilderness locations and test spaces.

```powershell
.\Explore.ps1 -Game 3 -List
.\Explore.ps1 -Game 1 -Place 'Seyda Neen' -Stops @('Balmora')
.\Explore.ps1 -Game 1 -Itinerary .\Islands.json
.\Explore.ps1 -Game 2 -Hour 9 -Speaker 00009c5b -Rise 2.8 -Observe
.\Explore.ps1 -Game 5 -Place Goodsprings -Observe
.\Explore.ps1 -Game 9 -Interview '*'
.\Explore.ps1 -Game 10 -Interview '02' -Check
.\Explore.ps1 -Game 11 -Interview 'Kit Vela'
```

Use `-Track -Speaker <reference>` for a continuous exterior view of a placed
resident. Morrowind accepts a unique loaded NPC ID as the speaker. The
lens follows at a fixed world bearing so foot contact can be
checked against the road. Adjust `-Heading` and `-Span` for the surroundings.
The camera does not avoid walls or change the resident's route.

Use `-Glide` for a single destination to keep a steady orbit during the descent.
It implies `-Survey` and accepts `-Heading`, `-Establish` and `-Span`.
Use `-Survey` for the continuous town approach, `-Establish` for the initial
vertical span in cells, `-Span` for the final framing multiplier and `-Heading`
for a rotation in degrees. `-Detail` sets the detailed object radius in cells.
Morrowind defaults to two around each stop. Later worlds use three around
the active destination and keep an extra cell when leaving a region. Four
can improve the view over large cities at considerable GPU and memory cost.
`-Hour` selects the starting hour in Oblivion, Fallout 3 and New Vegas.

An interview needs a local performance card, matching dialogue, a placed
speaker, audio and mouth animation under `out/Field-Journal/Interviews`.
The card identifies the reference. The camera uses the posed skeleton and
checks the line of sight while the speaker delivers the reading. These
staged conversations do not run quests.

For a local 1080p export, supply a new MP4 path, for example
`.\Explore.ps1 -Game 5 -Observe -Seconds 18 -Rate 60 -Film "$env:TEMP\Goodsprings.mp4"`.
FFmpeg and FFprobe must be on PATH. Interview exports include the recording.
Itineraries include a subtitle track. A plain camera export has no soundtrack.
Use `-Close` to hold on an identified speaker and `-Angle` to adjust the view
in degrees. `-Overlay` accepts local loose-file roots for diagnostic comparisons.

For fast pans and dives, `-Samples 2` renders two distinct times for each
output frame. Keep the product of `-Rate` and `-Samples` at or below 120.
`-Supersample` increases spatial resolution per axis up to twice the output
size. These options apply only when recording.

```powershell
.\Explore.ps1 -Game 6 -Survey -Detail 4 -Heading 9 -Span 0.43 -Establish 4.5 -Seconds 9 -Samples 2 -Film "$env:TEMP\Boston.mp4"
```

Keep local media, data and performances out of source control.

## Diagnostics and limits

`-Check` runs without a visible window. `-Schedule` samples a day by advancing
one hour between short simulations. It cannot establish continuous activity.
After building, Godot .NET accepts `--headless --path . -- audit <master>` for
synthetic checks and a record inventory. Fallout 4's strict check also requires
all palette pairs. Add `--inventory` to report missing pairs. With a master
and place, `--residents` samples five seconds. In Oblivion add
`--watch-time=120` to observe two minutes without skipping hours.
The Oblivion resident check reports horizontal toe drift divided by horizontal
actor travel during low, nearly level parts of each stride. Missing bones
and zero samples provide no evidence. The measure checks the pose against
the route. Stairs and uneven ground need separate collision checks.

```powershell
& $Godot --headless --fixed-fps 60 --path . -- $OblivionMaster 'Imperial City Waterfront' --residents --hour=10 --watch-time=18
```

The viewer runs without a player or save authority. The Fallout 3 and New
Vegas adapters use native NPC appearance, movement and package owners in a
fresh level-one simulation. Morrowind supports a subset of body parts, clothing,
skeleton tracks and pathgrid wandering. Oblivion uses placed humanoids, race
parts, armor, animation root motion, directed pathgrids and selected travel
and wander packages. Quest conditions, leveled outfits, doors, furniture,
obstacle avoidance and unsupported rigs can leave residents absent or still.
Skyrim and Fallout 4 do not yet have live residents in the viewer.

The camera can pass through objects in free flight. Detailed terrain and
objects are paged near destinations. Worldspace coverage, water, effects,
shaders, fine geometry and transitions remain incomplete. The console reports
unresolved models, materials, enable chains and actor procedures. Use the
[plan](../../docs/plan.md) for the current verified scope.
