# The campaign of Fallout Tactics, and what each mission would take

Counted from the player's own game with the `missions` export: 20 missions with a briefing, five bunkers of the
Brotherhood, and one closing place without a briefing (mission26). Numbers 13, 14, 18 and 20 do not exist. The first three missions are
built. **Nothing further is begun until the owner's side has chosen.**

People and lines are the original's, spoken lines and their voices included; ours are written anew and are fewer. The first
three had 423 lines there and have 59 here. "New looks" are pictures that `LOOKS` in `people.py` cannot yet match with
somebody of New Vegas. "In New Vegas" means that a body of that kind is in the game and only has to be named there.

| Mission | Place | What it is about | People | Lines | New looks |
|---|---|---|---|---|---|
| 01 | Brahmin Wood | Free a village from raiders | 70 | 191 | built |
| 02 | Freeport | Find the Brotherhood's man in the raiders' town | 49 | 88 | built |
| 03 | Rock Falls | End the raiders' camp | 66 | 144 | built |
| 04 | Macomb | Bring a supply wagon through a hungry town | 79 | 172 | **none** |
| 05 | Peoria | Batteries under a tribal village | 168 | 138 | beasts and turrets, in New Vegas |
| 06 | Quincy | Hostages of the Beastlords, the mayor first | 110 | 488 | deathclaws, ghouls, wolves, in New Vegas |
| 07 | Mardin | The Beastlords' caves | 163 | 246 | the same and wasps |
| 08 | Springfield | Save a mayor from a plot | 145 | 86 | ghouls and dogs, in New Vegas |
| 09 | St. Louis | Get a beaten force out from under the super mutants | 83 | 65 | super mutants, in New Vegas |
| 10 | Jefferson | The mutants' arms works | 66 | 205 | super mutants, test subjects |
| 11 | Kansas City | Hold the ghouls' town | 99 | 117 | mutants and ghouls, in New Vegas |
| 12 | Osceola | The mutants' leader | 55 | 91 | super mutants, in New Vegas |
| 15 | Junction City | What brought a robot down | 120 | 198 | Reavers (clothes), giant rats |
| 16 | Great Bend | A robot works in ruins | 69 | 64 | Humanoid, LoadLifter, Security: **bodies** |
| 17 | Coldwater | Stolen power armour | 128 | 367 | a scribe and dogs, in New Vegas |
| 19 | Newton | The Reavers' last camp | 100 | 65 | Reavers and five kinds of robot: **bodies** |
| 21 | Canyon City | The first of the robots' strongholds | 61 | 9 | robots and robot turrets: **bodies** |
| 22 | Buena Vista | The reactor | 96 | 35 | robots, one Behemoth: **bodies** |
| 23 | Scott City | Get the merchant back | 181 | 95 | robots, six Behemoths: **bodies** |
| 24 | Cheyenne Mountain | The warhead and the door | 100 | 11 | robots: **bodies** |
| 25 | Vault 0 | The Calculator | 132 | 39 | robots and vault people: **bodies**; under a roof |

## Which of them our story needs

`worlds/docs/story.md` sends the player to the Midwest for nine cold boxes for Vault 0 and for a crew that was left behind.

1. **St. Louis (09).** The Long Haul has a site there, the quartermaster is there, and "Roll Call" is this mission: a force pulls
   out and one stays behind. On top of the three: the super mutants' looks, and orders to hold and to fall back.
2. **Vault 0 (25), with Cheyenne Mountain (24) as its door.** "Keep Cold" ends there. On top: seven kinds of robot that move in New Vegas, and rooms. The
   builder makes land only and refuses places under a roof.
3. **Macomb (04).** Not named in the story, but it is the only one that needs no new look at all, and it is a wagon on a road,
   which is what the player does for a living. On top: something that drives or walks a given way and can be lost.

The bunkers (five, three of them under a roof) are where the original gives out its missions. The story needs one at the most, the one
behind St. Louis.

## The seven kinds of robot

All seven are already modelled by us for OpenNV, in `art/tactics/robots`. None of them has a New Vegas skeleton, moves or weapons
yet. That is what remains, not the shapes. The counts are of missions 16 to 25 and are lower bounds: they come
from the eight commonest looks of each mission.

| The original calls it | Our model | Placed | Missions | What it is there |
|---|---|---|---|---|
| Humanoid Bot | `humanoid_robot` | 221 | 16, 19, 21 to 25 | Walks on two legs, carries weapons. The common soldier; can borrow a person's moves |
| Scurry Bot | `scurry_robot` | 141 | 19, 21 to 25 | Low, knee high, comes in numbers |
| Security Bot | `security_robot` | 108 | 16, 19, 21 to 25 | As tall as a person, guards rooms, some with a camera |
| Hover Bot | `hover_robot` | 71 | 19, 21 to 25 | Floats, half a person's height |
| Load Lifter | `load_lifter` | 23 | 16, 19, 21 to 23 | As tall as a person, a working machine |
| Behemoth | `behemoth_robot` | 7 | 22, 23 | The largest, with a minigun |
| Pacification Bot | `pacifier_robot` | 2 | 21, 24 | Waist to chest high, works with electricity |

Turrets that stand still are modelled too: `robot_turret`, `popup_turret`, `sentry_turret`, `tribal_turret`; and the one tank, `tank_robot`.

## What every further mission takes

- Data: a `Tale` in `tales.py` (briefing, goals, who speaks), a sky and a tone in `build.py`.
- The land's scenery exported from the player's game, which needs Godot, and one build.
- Recording: every line of ours, a few seconds each, and a hearing check.
- One run in the game per goal path, and what that run finds.
