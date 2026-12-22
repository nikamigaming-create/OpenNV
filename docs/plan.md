# OpenNV plan

This is the only plan. It replaces every earlier plan, status page, audit note
and checklist; those remain in Git history before this file appeared.

## What done means

Fallout, Fallout 2, Fallout 3, New Vegas and Tale of Two Wastelands play from
New Game to every ending, with official add-ons, through ordinary controls and
reloadable saves. Each game offers the hex view and an eye-level view. Fallout 3
and New Vegas also play in a headset. One runtime owns all of it.

An item is **checked** only when a named check passed on the current source.
**Partial** means some of it runs and the rest is stated. **Open** means nobody
has shown it working. Earlier notes describe longer play sessions; they are
leads to reproduce, not proof, because their captures are gone and the source
has moved.

## Checked on 21 December 2026

| Check | Result |
| --- | --- |
| Contract probes in the gate | 32 of 32 pass |
| Headless Godot audits in the gate | 12 pass |
| Live OpenXR rig, no headset | Bindings and poses resolve; an untracked rig supplies no input |
| New Vegas title menu and New Game bootstrap, owned files | Pass with 9 add-ons |
| Fallout 3 title menu and New Game bootstrap, owned files | Pass with 5 add-ons |
| Fallout and Fallout 2 interiors, owned files | Pass on the three maps tested |
| Fallout and Fallout 2 start, inventory, item systems, one door each; Fallout walking | Pass on owned files; Fallout 2 looting had no container to test |
| Fallout map scripts, each map placed and left running | 44 of 72 run a minute without a stop; 121 stops remain |
| Fallout 2 map scripts, each map placed and left running | 89 of 155 run a minute without a stop; 380 stops remain |
| Fallout and Fallout 2 world shapes | Incomplete: 103 of 117 and 200 of 221 floors have pieces with no 3D model |

These establish that the engine starts and its parts hold their contracts. They
do not establish that any campaign can be finished. The map script rows start
the player on each map directly, so they say nothing about reaching it in play.
Every surveyed map also saves and reloads to the same values.

## Games

| Area | Fallout | Fallout 2 | Fallout 3 | New Vegas | TTW |
| --- | --- | --- | --- | --- | --- |
| Starts from owned files | Partial | Partial | Checked | Checked | Partial |
| Opening playable end to end | Open | Open | Partial | Partial | Open |
| Main quest to an ending | Open | Open | Open | Open | Open |
| Side quests and add-ons | Open | Open | Open | Open | Open |
| Hex view | Partial | Partial | Partial | Partial | Open |
| Eye-level view | Partial | Partial | Partial | Partial | Open |
| Headset | Preview | Preview | Open | Open | Open |
| Combat | Open | Open | Partial | Partial | Open |
| Voice and dialogue | Partial | Partial | Partial | Partial | Open |
| Save and reload | Partial | Partial | Partial | Partial | Open |

## Work order

Take the first item that is not checked. Fix the general behavior at its owner,
add a check that fails without the fix, then update this file.

### 1. Fallout 3: Vault 101 to Megaton

- Escape saves after the atrium: an old guard state blocked the save at the
  vault exit. Repeat from the atrium with the current package binding.
- Cold load at every Escape checkpoint, including separate combat poses and the
  scripted move at the gear door.
- Walk the exterior approach and enter a populated Megaton.

### 2. New Vegas: Goodsprings to Primm and on

- A follower that starts on furniture or a counter has no floor beneath its
  start point, so it never sets off. Require real body clearance, a supported
  landing and a connected floor, then follow the leader through a door.
- Sunny's tutorials, campfire crafting, and one full Goodsprings outcome.
- The road to Novac, Boulder City and the Strip.

### 3. Fallout: Vault 13 to Shady Sands

- Play the road to Shady Sands. The timer that stopped its entry script asked
  whether an object was on screen; that now has an answer.
- Remaining script stops: character animations and resting poses, radiation,
  skill use on scenery, scripted items that carry their own script, and the
  search for a free hex when a created character's spot is taken.
- A second overland trip, clock progression and encounters.
- Combat. The first game has no fight rules bound at all.

### 4. Fallout 2: Temple to Arroyo and Klamath

- The first melee stops when a third participant has to decide whether it has
  noticed the fight and whose side it takes.
- A continuous walk from the temple to the village.
- Remaining script stops: walks by hidden characters, scenery made during play,
  drawing and putting away weapons, moving places on
  the world map, one-shot animations, using an item on a character, object
  lights, and Den gang members created by another script.
- Combat is bare fists only, against opponents who carry no weapon, armor or
  drugs. Weapons, armor, criticals and approach moves are open.

### 5. Tale of Two Wastelands

- Both campaigns under one stack, the train between them, and saves that cross.
- The TTWVR plugin faults during PostLoad. Native extensions stay disabled in
  play until their interfaces are bound to the C# owners.

### 6. Headset play for Fallout 3 and New Vegas

- A person in a physical headset must complete the same opening, fight, menus
  and save as on a monitor. Simulators cannot close this.
- Sustained frame time at the headset's refresh rate.

### 7. Everything the campaigns share

- **Quests:** each stage, branch, failure and ending in the winning records.
- **Combat:** weapon, creature and perk coverage; criticals, sneak attacks, VATS.
- **World:** schedules, crime, factions, respawns, time passing off screen.
- **Models:** missing trees and plants, ragdoll joints, unread shaders, and the
  Fallout and Fallout 2 objects that still draw as flat sprites.
- **Voice:** owned recordings with lip sync and correct cut-off; the original
  cast in `art/voices` for lines that shipped without a recording; continuous
  radio.
- **Interface:** Pip-Boy item actions, local map, fast travel, hotkeys, repair.
- **Mods:** unmodified plugins, then script extender behavior. JAM modules have
  no runtime support today.
- **Speed:** 3840x2160 at a sustained 60 frames per second.

### 8. Match and release

- Compare against the original games on data, events, timing, audio, interface
  and pixels separately. One lane passing says nothing about another.
- Package without game files, install on a clean machine, and play it there.

## How to check

```powershell
.\scripts\Test-GodotRuntime.ps1 -Godot <console executable>
dotnet run --project tools/OpenNV.DevelopmentLab -c Release -- classic-script-survey <install> fallout-2 runtime/config/classic-retail-random-fo2-1.02-v1.json 60
.\scripts\Test-StartMenu.ps1 -Godot <console> -DataRoot <Data> -Campaign fallout-3 -ExpectedAddons 5
.\scripts\Test-ClassicInteriors.ps1 -Godot <console> -FalloutRoot <dir> -Fallout2Root <dir> -NewVegasRoot <Data> -Fallout3Root <Data>
.\scripts\Measure-ClassicWorlds.ps1 -Godot <console> -Campaign fallout-1 -Install <dir> -NewVegasRoot <Data> -Fallout3Root <Data>
```

Play checks use ordinary input on a fresh save. Never force a stage, move an
actor by hand or skip an unsupported command to get past a blocker.
