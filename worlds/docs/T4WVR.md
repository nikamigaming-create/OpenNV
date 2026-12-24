# T4WVR, Tale of Four Wastelands (work in progress)

The Waste is an optional road that joins separate worlds. The Mojave and the
Capital come from Tale of Two Wastelands. Fallout 1 and Fallout 2 are optional
add-ons, each built on the player's own computer from the player's own copy.
A gate only opens when that world is installed. Nothing from Fallout 1 or 2 is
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

 `--keep` reuses model files whose
source did not change, `--near` skips the distant land. Output goes to
`build/worlds/fallout-N/Data`. The towns are read from an export made by
OpenNV (`codex/classic-land-export`), which reads the owned game files.

## Parts

| File | What it does |
| --- | --- |
| `wastes/classic/build.py`, `check.py` | Builds and checks one world |
| `town.py`, `people.py`, `faces.py`, `paths.py` | Towns, people, known faces, walk paths |
| `wild.py`, `california.py`, `far.py` | Country between towns, the California road, the horizon |
| `intcode.py`, `speech.py` | Read the old game's own scripts and turn conversations into topics, conditions and results |
| `junktown.py` | Junktown's quest, shop, raid, law and companions |
| `voices.py`, `archive.py` | The old recordings where there are any, our own made voices for everyone else, packed in one archive |
| `gates.py` | Road gates between The Waste and a world, on foot or by car |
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
remaining Fallout 2 districts, and a builder that players can run themselves.
