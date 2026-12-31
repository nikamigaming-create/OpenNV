# The small stage

Small people of New Vegas on the map in the vault: they march, fight and fall, and a text file tells the story. Nobody of them is alive to the
game. Each is hung together from the clothes, head, hat and gun in the player's own files, and we move every limb.

A script starts a story, and can see when it is over:

    player.AuxVarSetStr "*FCPlay" "first-war"
    if player.AuxVarGetFlt "*FCPlaying"

## A story

`plays/<name>.txt`. Each line is a second and what happens then. `#` begins a remark. Places are units from the middle of the map, east and north
(the land reaches from -233 to 209 and from -133 to 141), heights are over the ground, `facing` is a compass course. Somebody is 4.5 units tall.

| Words | |
|---|---|
| `seed 7` | without a second in front: another number gives another battle, the same number always the same one |
| `army <name> <side> <x> <y> <facing> <kind> <count> ...` | kinds: trooper, ranger, soldier, paladin, legionary, prime, centurion, raider, fiend, settler, ganger, citizen, suit, stroller, attendant (before the war, unarmed), driver (of the Long Haul, unarmed) |
| `march` or `run <army> <x> <y> <facing>` | around houses and water by itself |
| `attack`, `defend`, `hold`, `cheer`, `gone <army>` | who defends keeps the line |
| `flee <army> <x> <y>` | |
| `shell <x> <y> <size>` | a blast on the ground |
| `bomb` or `nuke <x> <y> <size>` | falls from above; a nuke raises a cloud of this height |
| `burn <x> <y> <width> <seconds>` | |
| `cut <x y z> <x y z> <wide>` | the camera's place, what it looks at, and its view in degrees |
| `move <x y z> <x y z> <wide> <seconds>` | from where it is to there |
| `slow <share>` | slow motion for everybody, but not for the camera |
| `room dark` or `light` | the lamps of the room; the stage's own lamp stays on |
| `music before` (or `war`, `silence`, `after`, `haul`, `room`) | which of the game's own pieces plays; `room` gives the room its own back |
| `score 1` to `6` | a cut of our own tune, as OpenNVRadio numbers them; only heard at the beginning of a new game |
| `engine on` or `off` | the big truck is heard; only at the beginning of a new game |
| `sun clean` or `ruined` | the light over the land: white before the war, rust-coloured after it |
| `out` or `lit <x> <y> <reach>` | the small lamps of the towns; a nuke puts out those around it |
| `traffic stops` or `runs` | the trucks, cars and the train of the map |
| `thing <name> <model> <size> <x> <y> <z> <facing>` | any model of the game or of ours, by its path under meshes |
| `drive <name> <x> <y> ... <seconds>` | over the land; more places than one make a road with rounded bends |
| `fly <name> <x> <y> <z> <seconds>` | through the air |
| `lose <name>` | takes the thing away |
| `end` | |

In a headset the camera stays with the player's own head.

## How far a land's story has come

`tales/<land>.txt`. Each place of the story lies in the table until it is reached, then it is wound up out of it. The next one looks out halfway: that is
where the player has to go. When the story is over, the land keeps its ending. Only what changed since the last visit moves.

| Words | |
|---|---|
| `beat <name> <x> <y> <size> <facing>` | a place, in the order of the story |
| `ending <name> <x> <y> <size> <facing> <tilt>` | what stands there in the end; one of them at most |
| `from <file>` | the game's file that the quests belong to; without it in the load order the land has no story |
| `when <question>` | `done <quest>`, `aim <quest> <objective>`, `stage <quest> <stage>`, `is <global> == <number>`; more than one with `or` between; `unless` before one: if that is true, the answer is no |
| `lost <question>` | the place sinks again, but not all the way |
| `model <path> <x> <y> <z> <turn> only <name>` | its models, placed among themselves as the game places them; the turn may be left out, and so may `only`, which keeps nothing but the shapes whose names begin like that |
| `light <strength>` | how much its own colours shine, .2 if left out; dark places need more |

What the player saw last is in the save (`*FCTale_<land>_<place>`). Endings are in `endings.txt` beside the plugin, each with the number of the character
(`*FCLife`), because New Vegas goes back to before its last battle and would forget them.

## Building

    python ground.py [look]        where the small people can walk, from the finished map
    build.cmd                      the plugin and the rehearsal
    obj/rehearse Ground.bin plays/first-war.txt obj/out.txt
    obj/tell tales/mojave.txt      tries a land's story: what rises, what sinks, which ending stands
    python sketch.py obj/out.txt obj/out.jpg 2       a rough look at a story without the game

`hall.py` puts all of it into the mod. The same orders give the same battle everywhere, so that two tables can later play one war.
