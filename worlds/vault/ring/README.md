# The fighting ring

Two people on one line, seen from the side. What it is meant to be stands in `docs/plan.md`, "A fighting ring with two games".

| File | |
|---|---|
| `fight.hpp` | the rules: line, keys, moves, rounds, endings, and the rival at the other side; knows nothing of the game |
| `try.cpp` | tries the rules without the game: every move by hand, then 400 fights |
| `moves.py` | prints when each of the game's own fist moves lands and ends |
| `build.cmd`, `plugin.def` | build, try, and then build the plugin `FCRing.dll` once there is a `plugin.cpp` |

## Where it stands

The rules run. In 400 fights nobody left the line, turned the back or walked through the other; a fight takes 109 seconds on average. Open:

- `try.cpp` says "Cross does not land": after the jab the second punch does not hit. Not looked into yet; the jab pushes the other one back, and the
  second key may come before the first punch lets another one follow.
- The first of the two rivals won 340 of 400 fights. Their tempers differ, but whether that alone explains it is not known.
- The movements named in `everybodysMoves()` were picked by their timing only. How each one looks has not been seen in the game, and whether every name works for `PlayGroup` is not known.

Nothing of the ring has been in the game yet.

## How it is meant to work in the game (not tried)

- **Camera:** the player's own body, unseen in first person, is carried to the side of the line and looks at the middle. The films of the vault do exactly this
  and it works: `class Film` in `map-world/stage/plugin.cpp` (`calls.sit`, `calls.look`, `calls.stand`). It also gives back place, look and width of view.
- **Fighters:** both are people of the game that the plugin places and moves, never the player's body. In a story fight the player's side is a double of the player
  (`CopyFaceGenFrom` and the clothes worn). They get no will of their own (`SetRestrained 1`), stand in the fist stance (`SetWeaponOut 1`), and are put on the line in every frame.
- **Movements:** `PlayGroup <name> 1`. The rules own health and hits; the game's own damage stays out of it.
- First experiment, without a plugin: `bash try.sh 12 live FCStop` holds a game open, and `wire.py` gives it single lines.
- The game's idle camera circles after a while: `SetNumericINISetting "bDisableAutoVanityMode:General" 1`.
