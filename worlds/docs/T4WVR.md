# T4WVR, Tale of Four Wastelands (work in progress)

The Long Haul is an optional road that joins separate worlds. The Mojave and the
Capital come from Tale of Two Wastelands. Fallout 1 and Fallout 2 are optional
add-ons, each built on the player's own computer from the player's own copy.
A gate only opens when that world is installed. The worlds themselves need only
New Vegas; their way into The Long Haul is an extra on top. Players use the
[Old Worlds Builder](OLD-WORLDS.md). Nothing from Fallout 1 or 2 is
in Git or in a package; `tools/package-ttr120-gameplay.py` refuses those files.

## Build

```powershell
python -m wastes.crosscountry.build
```

```powershell
python -m wastes.crosscountry.runtime
```

```powershell
python -m wastes.classic.build fallout-1
```

```powershell
python -m wastes.classic.check fallout-1
```

```powershell
python -m wastes.classic.voices fallout-1
```

The first and last build commands also take `fallout-2`. `voices` is only for a
world whose people talk, so far Fallout 1's Junktown. After changing only the
conversations or the town's scripts, this puts them into the finished world in
seconds, then run `voices` again:

```powershell
python -m wastes.classic.junktown
```

Both worlds at once, as finished Mod Organizer mods, the way a player builds them:

```powershell
python -m wastes.classic.worlds --output "D:/Mods" --long-haul build/waste/Data
```

```powershell
python tools/package-old-worlds.py
```

The second command packs the builder for players into `outputs/Old-Worlds-Builder.zip`.
It holds code only and refuses anything made from a game.

For `build` alone, `--keep` reuses model files whose source did not change, and
`--near` skips the distant land. Output goes to
`build/worlds/fallout-N/Data`. The towns are read from an export made by
OpenNV (`codex/classic-land-export`), which reads the owned game files.

## One core, one extra

| | Core: `FCFallout1.esp`, `FCFallout2.esp` | Extra: `FCFallout1LongHaul.esp`, `FCFallout2LongHaul.esp` |
| --- | --- | --- |
| Masters | FalloutNV, HonestHearts, OldWorldBlues, LonesomeRoad | Tale of Two Wastelands, The Long Haul and the core |
| Runs in | New Vegas and Tale of Two Wastelands | Tale of Two Wastelands |
| Way in | A road radio at Jean and one above Goodsprings, on foot | Black Cable's fence in The Long Haul, on foot or by car |
| Made by | `build.py`, `gates.py` | `waste_link.py` |

The core carries the master flag, although its name ends in `.esp`. Both ways passed
the same load, save and gate run on 27 December 2026. As a plain plugin the game left out
the skin made for each face, so dark-skinned people came out pale, and the save was 3.0 MB
instead of 2.4 MB. The extra changes records of other plugins and stays a plain plugin.

`target.py` names the core's masters. Whatever needs more goes into an extra, never
into the core; `check.py` refuses a core that calls The Long Haul or leans on another
file. 45 Fallout 3 models and one outfit have a New Vegas stand-in (`standins.py`)
and 2 models are left out. Dead Money, Gun Runners' Arsenal and the preorder packs
are not needed. Fallout 3 alone cannot run these worlds.

The core repeats the record of the Mojave to add its gates, as every plugin with a
place there does. Tale of Two Wastelands changes one thing in that record, the look
of the water, and the core puts New Vegas's own back.

Test the finished mods in the flat games. Start this from a terminal of its own:

```powershell
python tests/check-old-worlds-load.py new-vegas build/old-worlds
```

```powershell
python tests/check-old-worlds-load.py ttw build/old-worlds
```

Add `--long-haul` to the second one to test the extras too.

Each run starts the game twice: it walks into both worlds and lets the game save, then
loads that save and goes through every gate. The plain game takes no load from a
script, so the player dies in the second start and wakes up in the save.
`tests/film-old-worlds.py` flies over both worlds and records it.
`tests/check-one-profile.py` takes a copy of a real Mod Organizer profile, saves flat,
loads in the headset simulator, saves there, and loads flat again.

## Parts

| File | What it does |
| --- | --- |
| `worlds.py`, `window.py`, `needs.py` | The player's builder: every step in order, the window, and what is missing |
| `export.py` | Runs OpenNV's exporter for whatever is not exported yet |
| `target.py`, `standins.py` | The core's masters, and what stands in for models and clothes of other games |
| `gates.py`, `waste_link.py` | The core's gates, and the extra that joins a world to The Long Haul |
| `wastes/classic/build.py`, `check.py` | Builds and checks one world |
| `town.py`, `people.py`, `faces.py`, `paths.py` | Towns, people, known faces, walk paths |
| `wild.py`, `california.py`, `far.py` | Country between towns, the California road, the horizon |
| `by_number.py`, `alive.py`, `wastes/options.py` | Scripts that find things by number, because the plain game forgets names; the check for xNVSE and JIP LN at the start; the page in the Mod Configuration Menu |
| `intcode.py`, `speech.py` | Read the old game's own scripts and turn conversations into topics, conditions and results |
| `junktown.py` | Junktown's quest, shop, raid, law and companions |
| `voices.py`, `archive.py` | The old recordings where there are any, our own made voices for everyone else, packed in one archive |
| `gates.py` | Road gates between The Long Haul and a world, on foot or by car |
| `chart.py`, `pipboy.py`, `eyebot/classic_*.hpp` | World map and the old Pip-Boy on the wrist |
| `trailer.py`, `america.py`, `opening*.py` | Trailer, map and opening film |

## One world for two games

Direction from 24 December 2026: there is one Fallout 1 world and one Fallout 2
world, and both OpenNV and T4WVR load them. The shared part is the core. It
lives in the OpenNV repository and nothing of it is copied here.

| Part | File in OpenNV | State |
| --- | --- | --- |
| Clothes for each kind of person | `runtime/config/classic-humanoids-v1.json` | Used by both |
| Named people: face, hair, clothes, voice | `runtime/config/classic-cast-v1.json` | New, used here, not committed or read by OpenNV yet |
| The 24 made voices | `art/voices` | Used by both |
| Town pieces, land, country sites | `ClassicLandExport` | Used here, tool not committed yet |
| Weapon models | `art/classic/weapons` | Still being made there; New Vegas guns here until then |
| Ruined cities, farms, freeways, plants | None yet | Still `wild.py` and `growth.py` here |

`wastes/classic/core.py` reads the core. `core.lock.json` pins the exact version,
so a build does not change until `python -m wastes.classic.core --update` is run.
`python -B tests/check-shared-people.py fallout-1` compares a finished world with
the core.

Faces: `likeness.py` shapes New Vegas's own head to an original talking portrait,
using the points in `portraits.py`. Seven people have one so far.

Voices: original recordings are used wherever they exist. For everybody else,
`python -m wastes.classic.studio fallout-1` records the line with OpenNV's voices,
and `python -m wastes.classic.voices fallout-1` packs it. Lines without a studio
recording keep a quick stand-in with the same casting.

## Not there yet

Character set-up at the start of each old game, dialogue, quests and shops
outside Junktown,
the old Pip-Boy's Status quests and holodisks, underground maps, doors, the
remaining Fallout 2 districts.

## What a new game has to deliver

The builder knows nothing of OpenNV's code. It reads one folder for each game,
`exports/<game>/`, and a new game such as Tactics fits in when it writes the same
files. All lengths are metres with Y up; `land.json` says how the scene is turned
against the map.

| File | What it holds |
| --- | --- |
| `land.json` | Schema `opennv-classic-land-export/v1`: size in map dots, metres for each dot, sea level, the axes, the towns, the roads and the roadside places |
| `heights.f32`, `road.f32`, `water.u8`, `colours.rgba8` | One value for each map dot, row by row from the north: height, how much road, water or not, colour |
| `maps/sites.json` and `.bin` | Every roadside place as shapes |
| `maps/<map>-<floor>.json` and `.bin` | Schema `opennv-classic-map-export/v1`, one for each old map: shapes, surfaces, pictures, lights, and every object with its number, place, script, contents and whether it is a door |
| `textures/` | The pictures those name, each stored once by its content |

What makes them usable:

- **Towns** (`places`): name, spot in map dots, level, whether it is underground, and
  the maps one can enter, the first of them being the one that stands in the land.
- **Pictures are whole.** The floor of a map is one picture of 100 by 100 squares. An
  exporter without a window writes it empty, and the builder then stops.
- **No Fallout 3 furniture.** The exporter is told "-" for Fallout 3's folder.
- **A land New Vegas can hold.** Fallout 1 is 6,712 cells. Around 8,000 has not been
  tried, and 90,000 cannot work. The map dot can stand for fewer metres, but towns
  keep their full size, so they must not overlap then.
- **One level under open air.** A map with several floors or no sky needs interior
  cells first, which the builder does not make yet.
- **People** come from OpenNV's shared tables: who wears what (`classic-humanoids-v1.json`),
  the named ones (`classic-cast-v1.json`) and the voices. A new game adds rows of the same
  form, with New Vegas's own faces, hair and clothes.

In this repository the new game then gets one entry in each of these places:
`WORLDS` in `worlds.py`; `BOOKS` and `GATES` in `build.py`; `MOJAVE_GATES` in
`gates.py`; `QUARTERS` in `source.py`; `OPENS` in `pipboy.py`; a road of its own in
`california.py`, which today knows only two; the country between its towns in
`wild.py`; and `CAR_ZONES` in `waste_link.py` for the extra. Reading the game's own
files (`owned.py`) covers Fallout 1 and 2 only.

## What keeps The Long Haul on Tale of Two Wastelands

Counted in `build/waste/Data/FCTheLongHaul.esp` on 27 December 2026. Nothing is changed yet.

- **Borrowed pieces:** 18 different ones, placed 250 times among 168,526 things, are
  Fallout 3's, Broken Steel's or Point Lookout's, and so is one weather sound. Each
  needs a New Vegas stand-in, as `standins.py` has them. Every model and picture it names
  itself is already in New Vegas or its own.
- **The greeting list** repeats that of Tale of Two Wastelands, with quests of all its
  add-ons. New Vegas's own list is enough, because the game adds the lists up.
- **The Capital end:** one gate in Fallout 3's `Wasteland`. That is the extra.
- **The numbers of its records** follow its 18 masters. With four masters they move,
  so saves made in the present version will not find their things.
- **The generator** reads the masters through `records.py`, in Tale of Two Wastelands'
  order. It has to use the core's `target.py` instead.
- **A trip ends at the Capital.** Without it The Long Haul needs another end: a turning
  place, or the gates to Fallout 1 and 2.

## How large one world can be

Tried in flat New Vegas on 27 December 2026 with an empty test world of 436 by 271 cells, which is
America at 1/180. It had about 3,000 cells of land: the middle, the four corners and one strip from west to east.

| Tried | Seen |
| --- | --- |
| Stand, look, hold a rifle in the north-west and south-west corners | Works, and the picture is about as steady as in the middle |
| 50 tin cans let go, 32 to 150 cells from the middle | All lie on the ground |
| One can dropped in the south-west corner by an earlier test | The game stopped answering. That test searched for the can in a loop, which may be the cause; it did not happen again |
| Save in the north-east corner, start again, load | Same place, 850,000 units from the middle |
| Jump from one end to the other inside the world | In 5 of 6 jumps the near land did not load, and things fell through, so the other two corners were only seen that way. Coming from another world it always loaded |

So distance alone does not break New Vegas. Not tried: people finding their way (the test world has no paths),
a headset, and land in all 118,000 cells. The largest world built here has 6,712, in a plugin of 78 MB.
Several lands joined by gates stay the safe way; one world with land only along the roads could work.

## What Fallout Tactics would need

Looked into on 27 December 2026. Nothing of it is built.

OpenNV already lays the campaign out as one country, although its plan still says
there is none: `TacticsProvince` (relief, snow, paving), `TacticsHighlands` and
`TacticsRoads`. Its check `TacticsPlayProbe --ground <install> <folder>` read the
installed game and wrote that country as a height grid with places and roads.

| | Fallout 1 here | Tactics in OpenNV |
| --- | --- | --- |
| Land | 4.2 by 4.5 km | 24.4 by 12.8 km |
| Places on the map | 12 | 27: 21 missions and one more place under the sky, 5 bunkers, 3 of them closed in |
| Roads | Old roads of the map | 45 links, 78 km |
| Game cells of land | 6,712 | About 91,000 at OpenNV's 5 m for each map dot |

**Scale comes first.** New Vegas cannot hold 91,000 cells of land in one world. At
1.5 m for each dot the country is about 125 by 65 cells, 8,200 in all, which is
close to what Fallout 1 already is. The places keep their full size, so at that
scale five pairs stand too close and one of each pair has to move a little: Vault 0
and the unnamed last place, St. Louis and Mardin, Bunker Gamma and St. Louis,
Vault 0 and Cheyenne Mountain, Quincy and Macomb. At 2 m only the first three pairs
do, for 14,500 cells.

What has to be made, in this order:

1. **An export.** `ClassicLandExport` only knows the first two games. Tactics needs
   the same files: land, sites and one map for each mission. The land can come from
   `TacticsProvince`; the missions need OpenNV's Tactics scenery written as shapes,
   as the towns are now. OpenNV's shared export has the missions' contents
   (`missions`) but not their shapes.
2. **More than one floor.** Tactics maps stack roofs, gantries and tunnels, and the
   three closed bunkers have no sky. `town.py` and `paths.py` expect one level under
   open air. Bunkers become interior cells, which these worlds do not have yet.
3. **People.** OpenNV has tables for people, clothes and looks of Tactics
   (`runtime/config/tactics-*.json`) in another form than the shared cast. `core.py`
   would read them beside it. Robots, beastlords' animals and the Reaver and
   Calculator bodies need their own models; New Vegas has no match for most.
4. **What happens in a mission.** Tactics has no conversations to convert. It has
   1,331 triggers and 1,248 speeches, so this is a converter of its own from triggers
   to quests and scripts, not an extension of `intcode.py`.
5. **The squad.** Six soldiers under orders, vehicles, and recruiting at bunkers.
   New Vegas's companions are the nearest thing. How much of it to keep is a decision
   for the owner before anything is built.
6. **A way in.** One more gate in the Mojave, and one in the extra for The Long Haul.

The masters stay the same.

### Cutscenes: ours, the originals, or off (decided 24 December 2026, not built)

One setting for the Fallout 1 and 2 worlds with three choices. The default is **ours**,
made from scratch. **Original** plays the old films out of the player's own copy, 13 in
each game (`art\cuts\*.mve`), and is only offered when that game is installed. **Off**
skips them. Nothing from the original films is ever shipped. Still open: how a film is
shown in VR, and which scenes get one of ours first. So far only the opening film exists.

### Sharing one PC

OpenNV and this mod are worked on at the same time on one PC. Nobody reserves the
graphics card. Each project runs one build and one heavy program at a time: one
Fallout here, one Godot there. The test runner checks for free graphics memory
before it starts the game (`python tools/room.py card`), because a crowded card
can run this 32-bit game out of memory.
