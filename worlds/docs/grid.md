# The four lands, square by square

Measured on 29 December 2026 from the lands as they were last built. Every small square is in [grid.csv](grid.csv);
[grid.py](../qa/grid.py) counts them again after each build: `python -m worlds.qa.grid --write`.

**No square is finished.** Finished means that somebody walked it at the controls and found it good. Nobody has done that anywhere yet: tests
took pictures of Vault 13, its cave and Florida, and that is all. Counting can only find faults, so the best a square can be here is *rough*.

| Land | Small squares | Finished | Rough | Empty | Missing | Where it starts |
|---|---|---|---|---|---|---|
| Fallout | 6761 | 0 | 3623 | 3093 | 45 | Rough. The cave of Vault 13 stands and opens, but its 20 rats have human bodies |
| Fallout 2 | 6817 | 0 | 4642 | 2079 | 96 | Rough, and shut: the temple of Arroyo has no working door to the outside |
| Florida | 248 | 0 | 59 | 185 | 4 | Rough. The boat lies in a square with ten pieces of scenery and nothing to do |
| Tactics | 116 | 0 | 0 | 0 | 116 | Missing. Brahmin Wood is read, and was not built when this was counted |

## How to read it

- A **large square** is one of the plan's country map: B1, G10 and so on. A **small square** is one of the game's own, 58.5 metres wide, or one
  floor under the ground. For Tactics, which has no land yet, it is one mission; for a large square with nothing in it, that square.
- **Original** squares hold a piece of the old games' maps. They count as given: only what we did to them is judged. **Ours** is all the rest,
  the land between and the joins. Florida is all ours.
- **Rough** has something in it. **Empty** has two pieces or fewer and nobody. **Missing** has no ground, or is a floor of the original that is not built.
- The plan gives each land its large squares but draws no borders between them. Here Fallout is cut in half and Fallout 2 in thirds, north to south.
- "Can be walked to" looks at the slope of the ground only. A fence or a wall in the way is not noticed.

What is sound: no holes in the ground, no steps where two squares meet, no square used twice, one model missing in all three lands and no picture.

## Fallout

| Large square | Kind | Small squares | Rough | Empty | Missing | With somebody, a find or a door |
|---|---|---|---|---|---|---|
| D1, Vault 13 to the Hub | original | 129 | 129 | 0 | | 57 |
| D1 | ours | 2835 | 2247 | 588 | | 85 |
| E1, the Boneyard to the Glow | original | 61 | 61 | 0 | | 32 |
| E1 | ours | 2899 | 1126 | 1773, of them 1487 open sea | | 30 |
| Floors not built | original | 45 | | | 45 | |
| Interstate 15 | ours | 792 | 60 | 732 | | 19 |

Ten fixes, in the order a player meets them:

1. **The rats of the first cave are people.** All 20 stand there with human bodies, 47 animals in the whole land. `worlds/classic/people.py`, the list
   `BEASTS`: it has no entry for the rat and the pig rat (`masrat`, `mamrat`), and whatever is not in the list becomes a person.
2. **Nobody in Vault 13 has a word to say**, not even the Overseer, who should send you off: 41 people. `worlds/classic/rooms.py` puts people into
   rooms without telling them which town's talk is theirs. Outdoors `build.py` does.
3. **One steps out of the cave into nothing.** Three pieces in the first square, none and one in the next two. `worlds/classic/wild.py`.
4. **The walk to Shady Sands is dull.** Of 18 squares of ours, one has people, two have animals, one more has something to find. `worlds/classic/wild.py`.
5. **Nobody can follow you.** 213 of 5734 squares between the towns tell people and animals where they can walk, and none of the road's 792.
   Companions stay behind and enemies give up. `worlds/classic/build.py` asks `paths.py` for paths round the towns and camps only.
6. **Vault 15 has no inside**, so the first errand ends at its door: three floors. `worlds/classic/ways.py`, `OPENED` lists Vault 13 alone.
7. **Vault 12, where the water chip is, is not there**, nor the way down from the Necropolis. The same list, and the maps must be read first.
8. **33 people of the Necropolis have no words.** Their talk was not carried over; why was not traced. `worlds/classic/towns.py`, `speech.py`.
9. **The end cannot be reached:** the Brotherhood's four floors, the Glow's six, the base's four, the Cathedral's tower and the Master's vault. As 7.
10. **3259 squares of ours are scenery only**, more than half of the land between. Fewer and better: draw the towns closer together, or fill
    the squares along the roads and leave the rest as a view. `worlds/classic/california.py`, `wild.py`.

Small: a milk crate in Junktown (square 11,15) names a model that no file has.

## Fallout 2

| Large square | Kind | Small squares | Rough | Empty | Missing | With somebody, a find or a door |
|---|---|---|---|---|---|---|
| B1, Arroyo to Gecko | original | 119 | 118 | 1 | | 57 |
| B1 | ours | 1888 | 1597 | 291 | | 50 |
| C1, Redding to New Reno | original | 57 | 57 | 0 | | 27 |
| C1 | ours | 1941 | 1597 | 344, of them 155 open sea | | 50 |
| D1, San Francisco to Vault 15 | original | 39 | 39 | 0 | | 22 |
| D1 | ours | 1885 | 1170 | 715, of them 473 open sea | | 41 |
| Floors not built | original | 96 | | | 96 | |
| The Republic Road | ours | 792 | 64 | 728 | | 18 |

Ten fixes, in the order a player meets them:

1. **The temple is shut from both sides.** Its three doors to the outside lead to doors that were never placed, and outside there is none to go in by.
   `worlds/classic/rooms.py`: `leave` makes the doors of a map that lies on the land, but `cells` writes down only those of rooms.
2. **The temple's ants and scorpions are people**, 21 of them; 97 animals and machines in the land, all in B1. `worlds/classic/people.py`,
   `BEASTS`: no entry for `masrat`, `mamrat`, `mascp2`, `maantt`, `magko2`, `maplnt`, `mahand`, `mabran`, `marobt`.
3. **Cameron, the last trial, has nothing to say.** People in rooms get no talk. `worlds/classic/rooms.py`, as in Fallout.
4. **The road from Arroyo to Klamath has nobody on it.** Twelve squares of ours before the caves, no person and no animal in any, three of them bare.
   `worlds/classic/wild.py`.
5. **Two of Klamath's rat caves have no lamp at all.** `worlds/classic/lamps.py` hangs only the lamps of the old map, and these have none.
6. **Nobody can follow you:** 282 of 5714 squares between the towns have paths, none of the road's 792. `worlds/classic/build.py`, `paths.py`.
7. **Most towns have one of their parts.** The Den lacks two, then Modoc, Vault City, Gecko, New Reno, NCR, Redding and San Francisco. `worlds/classic/build.py`
   lays only the first map of each place; the others are not read either.
8. **Vault 13 is a mark on the map with one piece at it.** `worlds/classic/ways.py`, `OPENED`, and `california.py`.
9. **Nobody at the Sierra Army Base has a word:** 17 people, and 27 more in the towns. `worlds/classic/towns.py`, `speech.py`; not traced.
10. **The Enclave cannot be reached.** Its dock stands in the sea, and the tanker that goes there is not built. The end of the story hangs on it.
    `worlds/classic/ways.py`, `build.py`.

4223 squares of ours are scenery only; what is said under Fallout's tenth point holds here too.

## Florida

| Large square | Small squares | Rough | Empty | Missing | With somebody, a find or a door |
|---|---|---|---|---|---|
| G10, Miami (`HWMiami`) | 144 | 22 | 122 | | 5 |
| G10, the Everglades (`HWGlades`) | 100 | 37 | 63 | | 4 |
| F9, F10, G9, H10 | none laid out | | | 4 | |

All of it is our design, so it is held against the plan's list of what a finished square has. G10, the only one built:

| It should have | Today |
|---|---|
| Whole land with edges | Ground without holes. One is stopped by an unseen hand at the edge, not by the place |
| A place worth the trip, two smaller | The hotel terrace, the camp, the gator walk |
| Somebody who holds it | The skinners hold the camp; the hotel has nobody |
| People with face, clothes and voice | Seven with a face and clothes. No talk for any of them |
| One long errand, three short | None in the game's quest list. A script plays the story once |
| Something strange | Yes: the two-headed mother, the birds, the sign |
| Fights, goods, weather | Gators, pelicans, things on the roofs, fog. Nobody buys or sells |
| No stutter, and it survives saving | Not measured here |
| Pictures somebody judged | Taken by a test, not judged by the owner |

Ten fixes, in the order a player meets them:

1. **Nothing happens where the boat lies.** Scenery only, and the ride to the hotel can be told in one square. `mods/high-water/land.py`.
2. **The squad cannot be spoken to.** The land holds not one line of talk. `mods/high-water/company.py` makes the people and no words.
3. **There is no quest**, so the player never sees what to do next. The story runs in `HighWater/Story.txt` alone.
4. **No door opens in Miami.** Fourteen hotels and not one room, no lobby, no Room 1101. `mods/high-water/land.py`.
5. **Only two squares of Miami can be walked by the squad.** Animals in three others have no paths. `mods/high-water/land.py`.
6. **The skinners have no words either**, so the camp can only be a fight. `mods/high-water/company.py`.
7. **No door joins Miami and the Everglades.** Neither does one lead in by road. `land.py`, `swampland.py`.
8. **The land ends at an unseen wall.** Give the edge a reason: fog that turns the boat, a current, the state's boom. `HighWater/Edge.txt`.
9. **1084 plants and trees of the Everglades are kept in one square**, 100 things of Miami in another. It holds while the lands are this small; the
   first one that grows loses them from sight. Last lines of `build` in `mods/high-water/swampland.py`, and `land.py`.
10. **F9, F10, G9 and H10 are not begun.** H10, the Keys, comes next by [the design](florida.md).

A new station and carpentry for G10 are being made today. They are not in the build that was counted.

## Tactics

The original gives 116 maps that can be read, so all of them are "original" and none is ours yet. The large square of each mission is worked out from
where it lies on the original's own world map.

| Large square | Missions | People in them |
|---|---|---|
| C8, Chicago: Brahmin Wood is here | 5 | 399 |
| C7 | 1 | 34 |
| D8, St. Louis | 2 | 182 |
| D7 | 7 | 655 |
| D6 | 5 | 448 |
| D5 | 3 | 271 |
| D4 | 4 | 373 |
| Meetings on the road, no fixed place | 68 | 181 |
| Training, maps for several players and trials | 21 | 50 |

Ten fixes, in the order a player meets them:

1. **Brahmin Wood has no ground in New Vegas**, about 4 by 4 small squares with 70 people. `worlds/tactics` is building it now.
2. **The start has no truck and no way in.** The land needs its arrival beside that map.
3. **The first bunker is missing**, the home one comes back to: 3 by 3 squares, 46 people. `worlds/tactics`, `bunker01`.
4. **Between wood and bunker lies nothing.** That stretch is ours to fill, and the first join to judge.
5. **The briefing and the talk are read but not carried over.** Nobody could tell the player what to do.
6. **The first mission needs its goals as a quest.** The old map's own triggers say what counts.
7. **The other three of C8** (`mission02`, `03`, `05`), 283 people, so that the first large square is whole.
8. **The plan says St. Louis first, the original starts at Chicago.** The first four fixes follow the original; the plan should say so too.
9. **D8 to D4 and C7, 22 maps**, in the order of the campaign.
10. **The 68 meetings need places** on the roads between, or a rule for when they happen.
