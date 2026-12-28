# Worlds

Builds lands for New Vegas and Tale of Two Wastelands, on the player's own PC: Fallout 1's as Southern California,
Fallout 2's as New California, and The Long Haul between the Mojave and the Capital. By OpenNV by Filthy Casuals.

It is made of Python scripts and makes mods. It is no part of OpenNV's own program, and nothing outside this folder needs it.

| Folder | What it holds |
| --- | --- |
| `classic` | Fallout 1 and 2 as lands, and the tool players build them with |
| `crosscountry` | The Long Haul |
| `cinematic`, `art`, `qa`, `Data`, `build_loop.py` | The first road prototype and its film, kept for reference |
| `tools`, `tests`, `docs` | Packing, checks and guides |

**Nothing built here may be shared.** Finished lands hold words, maps and voices from the player's own games. They stay in
`local/worlds`, which Git ignores, or in the folder that `OPENNV_WORLDS` names. Finished ones always lie in `built` there.

The games are found through their shops. Everything else is written down once in `local/worlds/places.json`:

```json
{"organizer": "D:/Mod Organizer 2", "steam": "C:/Program Files (x86)/Steam", "blender": "D:/Blender/blender.exe"}
```

Run commands from the folder above this one:

```powershell
python -m worlds.classic.worlds --output "D:/Mod Organizer 2/mods"
```

```powershell
python -m worlds.crosscountry.build
```

```powershell
python worlds/tests/check-stands-alone.py
```

[How the tool is used](docs/OLD-WORLDS.md), [how the old worlds are made](docs/T4WVR.md) and [the first road plan](docs/README.md).
