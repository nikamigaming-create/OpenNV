# OpenNV plan

This is the only plan. It replaces every earlier plan, status page, audit note
and checklist; those remain in Git history before this file appeared.
Everything is on `main`. Work goes on a short `codex/` branch and returns
through a checked pull request.

## The Long Haul scope

**30 December 2026.** One licensed driver goes out from the stop, loses a ride, wakes in the chosen story, gets their gear back, fixes Fleet 77 and comes home. The second trip is a fresh gamble. The driver remembers the place. The place remembers its own story.

**The target.** Fallout, Fallout 2 and Tactics play from beginning to end, and Florida plays on the Tactics squad system. The Long Haul is the middle that holds them together: one license, one truck, one road home. A story counts as done only when it starts and ends on that road. Flat New Vegas comes first, then the headset. The separate OpenNV runtime is worked on elsewhere and follows the same rules.

**One package.** The owner's direction of 31 December 2026: the whole Long Haul is one thing to install, and it has to be complete in the flat game first and then in TTWVR, with or without the usual optional mods beside it.

| Part | Needs | Rule |
| --- | --- | --- |
| The road, the stop, the worlds' gates, the fleet | New Vegas and Fallout 3, joined by Tale of Two Wastelands | Required. TTWVR needs it too, and the road is built on its files |
| Florida | Nothing more | Always included. It is ours, and it carries our own squad game on the Tactics system |
| Fallout, Fallout 2, Tactics | The player's own copy of each | Optional. Whoever lacks one sees that road closed, and nothing else changes |
| Boston, later | The player's own Fallout 4 | Optional add-on, wanted by the owner. One downtown block runs in the engine, see [the Fallout 4 proof](#two-lines-one-branch) |
| Vehicles | New Vegas Drivables, installed by the player | Relied on, never shipped |

The installer works on the player's own PC, as Tale of Two Wastelands does: it reads the games they own and bakes our plugins and archives there. No game file is passed on. What it bakes follows the same rules that OpenNV applies while it runs, so a rule is written once and serves both. There is no such installer yet. The road also names `YUPTTW.esm` as a master, a separate patch mod; that has to go before a release.

**Crossings, checked on 31 December 2026.** The road has 36 gates, and each has its partner on the other side: two in the Mojave (West Pass above Goodsprings, and Jean), two in the Capital (Springvale and Fairfax), and four in each of the eight districts between them. What the check found:

- **A Drivables vehicle comes along.** All 36 gates were driven through at the wheel of a flatbed on the real W key: seated, on the mark, with its fuel and its damage. Those runs were on the land as it was before its mountains and craters, so a sample gets driven again. On the new land seven more went through gate 0 and back, seated and with their fuel and hull: Highwayman, buggy, army truck, Corvega, fire engine, hovercraft and Hummer. The motorcycle came through but left the road on the way back, twice. The small plane needs its throttle, which the test does not work yet. Passengers, and a save and reload on each side, are not tried. The outside camera often stands sideways after an arrival.
- That same session crashed (C0000005), and so did later ones while places were being filmed. The last record names the spot: the game updates who has noticed whom on a helper thread, and one person's list was already gone or damaged while the land was changing. That is the game's own code. What makes the list go away is not known. Filming now runs with noticing switched off and had no crash in one session of about twenty moves. Ordinary crossings keep it on, so drive them many times in a fresh game before calling them safe.
- **A second crash has a known cause: a script that jumps the clock.** When `GameHour` is set, the game makes everybody near catch up with their day inside one frame, and writes each step into a store of 8 MB, room for about 175,000 steps. Measured in the home yard: 7 hours forward queued 986, 15 hours queued 190,650 and ended the game (C0000005). Six filming runs ended this way, each right after the hour was set back, which seems to count as most of a day. Walking in and out of the vault twelve times queued nothing worth counting. **Our own scripts jump the clock too**: a trip sets 20.5 and puts the old hour back among the people of the new place, a drive adds 3 or 9 hours, and a night in Junktown's cell adds 12. Steps of half an hour, one hour and two hours forward, a frame each, never queued more than 1,800 over a whole day. Half an hour back was harmless once and ended the game the second time. So `FCVault/ClockTo.txt` now takes every clock change forward in half-hour steps, past midnight for an earlier hour, and a test refuses any other script that sets the hour. Played in the home yard on 31 December: to dusk, past midnight, twelve hours on, and asked at every frame, never more than 1,465 waiting. The classic lands use the same script; their part is not played. The test harnesses under `worlds/vault/game-wire` still set the hour directly. **Small steps are not safe everywhere.** On 1 January 2027 this crash was recorded twice in tests of the new road: once after a jump from 12:04 to 11:00, and once in Goodsprings with half-hour steps, a tenth of a second apart. A third run with the same jump stopped answering and left no note. Both notes hold the same person, a White Glove of a New Vegas quest (`0011B1AB`). So `ClockTo` has to be played in Goodsprings, with that person in mind, before a trip that changes the hour counts as proven.
- **Grass of the last land can hang in the sky of the next, but not through our doors.** When another land is entered at nearly the same coordinates, the game keeps the small plants of the first at their old heights. Seen on 1 January 2027 after `cow FCWR1 0 -21` and then `cow FCWR2 0 -22`; switching the grass off and on puts them right. `test_countries.Built` keeps every door of the road 20,000 units away from such a place, so it is a matter of test jumps. Last in the order of the grass work.
- **Cars that sank after a load: seen in three of three trials early on 31 December, and not again since.** A flatbed stood, drove out, was saved, left, loaded and mounted again on the new land, once in the home yard and once on the road, and stayed on the ground both times. The cause of the first three is not known. Repeat it with truck 77 and after a long drive before a release.

Every crossing should be a drive worth taking: a reason to go, a sight, a threat that can be seen in time, a choice, and a place at the other end that belongs there.

**Every entrance has its own look.** The owner's direction of 31 December 2026. Nobody should need a sign to know which land comes next. The road, the ground, the wrecks, the plants, the light and the people change toward it well before the gate, and the gate itself belongs to that land and to no other. The home stop, with its vault home, yard and garage, and Florida are our own main places and come first. Judge each entrance by pictures from the road, going in and coming out.

**Every start and every crossing gets tested.** The owner's direction of 31 December 2026. None of this grid has been run yet. It starts once the crossings themselves are solid.

- **From each world, a new character.** Begin there, play its opening, sign for the road, then visit every other world and come back.
- **Into each world, a character from another one.** Bring a driver with a history, a crew, a vehicle, gear and damage. Nothing may be lost, doubled or reset, on the way there or back.
- **A second character** in a world where another one has already been, each with their own save.
- **With and without each optional game**, and with none of them. A missing game shows as a closed way on the map, never as an error.
- **By each vehicle and on foot**, with a save and a reload on both sides of the crossing.
- Flat first, then the same grid in the headset. Record each square as passed, failed or not tried. A move by script does not count as a drive.

**The showcase comes last.** Also the owner's direction. One full, slow film of everything in the Long Haul that also shows how it works: the home and its vault, truck 77, the salvage garage and its parts, the gyro, the gangs, the war train and every way between the worlds. It shows only what works in play.

**First milestone.** Finish one complete Mojave round trip with ordinary controls, including a save, a failure, a recovery and a different return visit. All six destinations remain in scope. The proposed sequence concentrates on this loop before expanding the fleet or the map. The air, rail and sea tests are useful prototypes. They do not make a complete trip.

[Where it works](#what-works-today) · [Both lines](#two-lines-one-branch) · [Build order](#delivery-order) · [Where the road begins](#campaign-boundaries) · [Travel and time](#america-square-by-square) · [Release tests](#acceptance) · [Decisions](#decisions-still-open)

### What works today

A file check identifies a route that could work. An assisted run shows only the interactions it actually exercised. A complete quest needs an ordinary playthrough with its dialogue, consequences and reload. The first Mojave job made the round trip on 30 December with five helped steps. No destination has passed without help yet.

| Destination or system | Evidence in hand | Missing proof |
| --- | --- | --- |
| Opening and stop | The miniature, blast, surviving truck and a working license machine appeared in a private TTW session. The face screen, seven dials and lever produced a signed card. | Skip anywhere, continue after a cold reload and choose a run with that same character. No shortcut around the license. |
| New Vegas | On 30 December one private TTW run in the flat game went from New to the end of the first job in 14 minutes: license, road, hill, Doc, bag, the note read in the Pip-Boy, truck repair, the drive home, the yard, pay, save and reload with the same driver, belongings and job. Five steps were helped: the start from the map, standing at the bag and door, one use of the door, the walk to it, and standing at each part of the truck. | The cliffs behind the yard show one texture stretched from top to bottom. The pictures at the truck hardly show the truck, so the repair is not judged by eye. The same run without those five. The free drive over the whole road, a lost load, a reload on the way and a second departure from that save. The same in VR. |
| Fallout 3 via TTW | The arrival and selection scripts compile in plain New Vegas. | Verify the real TTW radio, childhood, Vault 101 exit, Megaton and return. Preserve Union Station power, ticket and train conditions. |
| Fallout | The build has 40 objectives. Of 31 journal entries, 19 have possible start and finish paths. Twelve lack a complete original path. Junktown adds nine separate steps. The Water Chip reached the Overseer and the Pip-Boy marked it complete with 31 assists and mortality on. | Repeat unaided. The separate signed journey to Vault 13 crashed collecting parts. Prove the other entries, the Junktown branches and the endings individually. |
| Fallout 2 | The build has 110 objectives on 118 floors. The file check found 77 possible starts, 67 possible finishes and 60 with both. Four gaps correspond to entries without a source finish. Another 46 need investigation. Native compilation accepted 4,682 of 4,697 functions. | Fix all 15 failures, including timed events and map entry. Verify Vortis in conversation, Temple to Arroyo and Klamath, and each quest. No full quest credited. |
| Tactics | Three separate New Vegas missions have 17 goals. In Brahmin Wood the squad crossed the gorge and returned. Freeport showed goals 10, 20, 40 and 50 after staged approaches. The player died on the exit walk. Earlier Rock Falls checks included assistance. On 1 January 2027, with the rooms as interiors, Rock Falls showed goals 10 to 13 in three runs, and its rooms have floors, walls and lamps. Diesoon did not answer although the cross was on him, and Nanuk walked away, so goals 20 and 40 are open. | Finish Horus and get out, bring Charon to safety, rescue Diesoon and leave Rock Falls. All three debriefings, later missions and the home drive remain open. |
| King Tide | A signed TTW test reached the Keys, continued to Miami, collected three parts by key and got 77 home. The test moved the boat to the raft, skipped scenes and shortened the return. | Play the storm, Glades and Miami with the squad, drive the boat by hand, recover the parts, take the whole road back and reload at the yard. |
| Travel | The guided road has controls and a clock. A train reloaded with gear. The Kestrel landed and the driver walked to a boat. A separate boat reached the Keys. In a private test the optional Drivables controller ran a flatbed, pickup and two cut-down cars on the regraded road. | Connect departures to free driving and staged travel, then prove a full journey, attacks, damage, branching and returns. The cab needs input and sight-line checks. Boat spray, bridges, distant transitions and long flight remain open. |
| OpenNV and VR | OpenNV is a separate C# and Godot runtime. It reads owned worlds, runs movement and camera tests and supplies survey data to the builders. The vehicle movies run in New Vegas. TTW stereo simulator checks are separate. | No live OpenNV handoff or verified campaign completion. No physical headset acceptance for these trips. The ordinary release inventory still rejects 732 project models. A local supplemental inventory passed an earlier gate only. |

The current build counts are scoped to the selected private plugins. Test setups do not clear a quest, campaign, headset or visual review. The older feature tables below supply detail. This section governs conflicting status and sequencing.

### Where the road stands, 1 January 2027

On the work branch, not merged. All eight stretches stand in the game with their own lands, cliffs, scenes, people, skies and far land, and were driven end to end once. The middle picture rates were 53 to 58 a second, the worst moments 25 to 48. The slowest single picture took 96 ms.

The owner watched stretches 1 to 4 and named six faults. What was done about each:

| Fault | Cause | Now |
| --- | --- | --- |
| Empty hulls along the road | 1,886 cars were the game's burnt-out shells | `whole.py` puts a whole vehicle in the place of each. Half a bus is refused |
| Too famous | A dinosaur, casino signs, statues | Plain things of the road stand there. An army field dish replaced the crashed saucer |
| Hollow rock | Many rocks have no underside, cliffs have no back, black rock reads as a hole | Openings go into the ground, backless cliffs stay only against a hill, black became dark red |
| Empty last parts | 52 to 100 things round the driver in stretches 7 and 8, 120 to 230 in 4 to 6 | 21 lands have more growth |
| Colours | Each sky was chosen for itself | The tint goes from the Mojave's to the Capital's in eight steps |
| Pop-in in the middle distance | Far plants got three times the sunlight of the real ones and had no gaps, so they changed when they loaded | Same light, same gaps |

After the whole film the owner named more. These are built and pass the road check of all eight stretches. None of them is proven in the game yet:

| Fault | Cause | Now |
| --- | --- | --- |
| Entrances that run into a wall | An arch stood before solid ground | A lit tunnel that one drives into. The land has a trench behind the arch, a lid of the same land closes over the tube (`lids.py`), and the land changes in the dark (`tunnels.py`). Cutting the ground out with the game's own switch was tried first: what it hides still stops people and trucks |
| Things that lean, hang or stick out | Scenes were tipped by hand, and wrecks lay at any angle | What was built stands straight on its feet, wheels follow the slope, wrecks lie on a side or the roof (`whole.py`) |
| Signs that change as one comes near | All 184 road signs and the billboards are one model each with a picture of their own, and the far copies wore the model's first picture | Far copies read the swapped pictures (`survey.dressed`) |
| Signs that pop in | Things that a trip switches had no far copy | Where the same sign stands either way, one far copy shows |
| Smeared dirt walls | Slopes steeper than the ground's picture can bear | Mountains, canyons and crater sides slide down to what it can bear. Gorges keep their walls |
| Backs and fronts that are missing | Many models are open behind | Our own lined copies, made on the player's PC (`lining.py`) |
| The same order every time | The eight lands were chained for good | Neighbours 2 and 3, 4 and 5, 6 and 7 change places by the trip's own dice: eight orders (`gates.py`) |
| Green fire in the barrel heaps | The lining gave their glow a second side too, which made it twice as bright | Glows keep one side |
| Billboards of the Mojave in the east | Four posters for the whole way | The Capital's nine come in from stretch 3 on and have the last two to themselves |
| Signs with an empty front | The lining gave the plates a second back, which lay over the letters | What has a back already gets no second one (`lining.backed`) |
| Bright strips and grass inside the tunnels | The ground kept the soil and the light of the mountain | The ground in there is bare mud, as dark as the tube (`tunnels.floor`) |
| Felled trees that stick out over steep ground | Those that only lean took a share of more than level | At most a share of level |
| A flat pyramid over each tunnel, with a stripe up its side | One slope rose behind the arch, and the road's soil ran up it | A rounded ridge (`passes.drive_in`), and the soil ends at the mouths. Seen in drawings only, the drive is next |
| Two neighbouring lands in the same colour | Eight pairs were hard to tell apart | Their tints moved apart, and a test measures every pair |
| Drives drawn with an old renderer | Each test run chose its own | Every build and flat run takes the newest of our graphics work (`newest.py`) |
| Too much in one place | Filling the empty parts went over the number of things that the game had been measured with, by up to 15 in 100 | The planter counts as it sows and leaves out the brush furthest from the road (`verges.py`) |
| Hard patches of soil above each tunnel | The soils of the lid fade into each other, but our model writer set that mark among the wrong flags, so the game drew every layer solid | The game does not fade a model by its corners: twelve settings tried on the hills themselves on 1 January 2027, and each layer was drawn whole or not at all. The soils of a lid are now mixed into one picture while building (`lids.mixed`). Not seen in the game yet |
| An empty shell of rock standing on its edge | The blasts tipped over heaps of rubble, which the games leave open below | What has almost no underside always lies on its foot (`strewn.heap`). Gone from the place where it was seen |
| Great roadside scenes that pop in | The far land cannot follow what each trip switches on | The game's own mark for full detail at any distance does nothing beyond the 25 loaded squares, tried for permanent and for ordinary pieces on 1 January 2027. Now every stretch has two landmarks that stand there on each trip and have a far model, and the dice deal only low scenes on its two other sites (`sights.py`). Not seen in the game yet |

The next steps, in order:

1. **See all of this in the game** in a few stills. One film comes at the very end.
2. **Three rounds of grading** from north, south, east, west and all round on the ground.
3. **Ease the heavy towns**, as the owner asked on 1 January 2027: Fallout and Fallout 2 first, then Miami, and Tactics never without it. In the game, places that reach 11 ms draw 3,000 to 5,000 pieces, so **5,000 pieces in the 25 loaded squares is the limit for every land of ours**. `worlds/qa/weight.py` counts them from the files in seconds; Freeside has 4,630. Over it on 1 January 2027: the third Tactics land 12,735 and the second 7,593, both by tufts of grass; built again with the lighter crowds they have 3,696 and 2,449, and the farm at `FCF2 13 25` 5,660, by one plant that stands there 2,943 times. Joined again with the lighter crowds, Fallout 2 has 3,194 at most, at `FCF2 -16 33`, and 3.3 million triangles instead of 9.8; counted from the files. The farm with its field and the third Tactics land were looked at in the game on 1 January 2027: everything is there. Florida, with the files of TTW: Miami 1,004 at most and the Glades 2,899, but those with 7.7 million triangles, from trees drawn in full detail; their speed has not been measured. The Hub, `FCF1 10 -1`, has 3,849. Its 121 lamps were suspected, and the game cleared them on 1 January 2027: standing in the middle of that square at 13:00, flat, 1920 x 1080, no cap, looking the slowest of eight ways, the middle frame took 10.0 to 10.5 ms with them and without them, three times by turns. So no lamp is taken away for speed by day; the night has not been measured. New Reno is slow by its people: in the slowest of eight directions, flat, 1920 x 1080, no cap, the middle frame took 17.5 to 19.7 ms with all 130 of them around the player and 5.3 to 5.5 ms without, twice by turns. Its 63 lamps and the traced light cost nothing to speak of, and neither does what the people see or think: with that switched off it stays at 16.5 to 17.6 ms. What costs is drawing and moving their bodies. Leaving out the mouths, teeth, tongues and eyes of people far away was tried the same evening with a plugin of our own, written by GPT-6.3 Astra: 556 pieces of 114 people were hidden, and the middle frame went from 18.2 to 17.7 ms and from 18.0 to 17.5; a third pair was too unsteady to count. Half a millisecond is not worth another plugin, so it is left out. **What comes next, as the owner decided that evening: the towns are built like the Mojave.** In the old maps 84 of the 117 people of one quarter of New Reno stand under a roof, and about 1,070 in all towns of both games, yet our builder leaves them in the open land. Streets and the shells of buildings stay outside; rooms and whoever is in them become interiors behind ordinary doors. **Built the same day for both games:** 224 houses, 59 in Fallout and 165 in Fallout 2, at most 12 on one of the old maps. Each has a pair of load doors, whole walls in the style of its town, a ceiling, lamps and a name. In Fallout 277 people are now indoors and 302 outdoors. The file check finds a light, a name and a way out in every house of Fallout, and no form number twice. In the game one save and reload inside a house of New Reno worked, with an earlier build. Still to see in the game: the lamps, the walls of the towns, third person indoors, the lock of The Stables from the inside and the speed of the streets.
4. **Finish the trips.** All 36 pairs of lands are proven for one driver, the last five on 1 January 2027, and a trip leaves nothing behind in the lands. Open: a crash on coming home, seen three times. The last one happened while the game saved a reference that it had already freed. The cause is not known. The road's people were deleted four seconds before that save, so that was suspected. But on 1 January 2027 twenty homecomings in a row with the old scripts, in the running game, brought no crash. The people are now kept and used again on the next drive, which is safer and is not proven to be the cure. **Before a public release:** the numbers of the road's pieces follow the order in which they are placed, so an updated road can mix them up in an older save.
5. **The new film** without the car, its name or the plot. Then all tests, the pull request and `main`.
6. **One whole game from Vault 101** with one character and one face through every land, as the owner asked on 31 December 2026.

### Two lines, one branch

**31 December 2026.** The Long Haul and the graphics layer are one piece of work with one plan, this page. The Long Haul session leads and owns the branch that goes to `main`. The graphics line works in its own checkout, `local/flat-dxvk`, on `codex/flat-dxvk-shared-land`. It starts from the lead branch, touches only its own folders and this section, and is merged back whenever a step passes.

| Line | Owns | Now | Next |
| --- | --- | --- | --- |
| The Long Haul | `worlds/crosscountry`, `worlds/vault/map-world`, `worlds/classic`, `worlds/tactics` | All 36 gates crossed at the wheel of a Drivables flatbed, on the land as it was before 31 December. Since then: real mountains over the tunnels, bomb craters with a story for each stretch, pieces of the towns strewn along the way, road signs made of the game's own signs. All eight stretches photographed in the running game on 31 December, all the way round at eight places each: 46 to 59 pictures a second, nothing missing. Those pictures showed what the files could not, and these are mended and seen mended: the land ended in haze two squares away, storms were black at noon, and coarse far ground came through the near hills. The cause of the last one: where one of four far tiles is missing, the game keeps drawing the coarse tile above all four. Far bridges, trees and wrecks stood in the distance as drawn boxes; now the far tiles are made from the same models that stand there. Seen in the game on stretches 1, 5, 7 and 8: broken bridges read as bridges in the haze, at about 59 pictures a second. | The montage with nine reviewers, a sample of gates driven again, every start and crossing. What we made ourselves, and why, is in `worlds/docs/assets.md`. |
| Graphics | `worlds/vault/flat-dxvk`, `worlds/vault/smooth-land` | Our DXVK build for flat with tighter texture packing. Land streaming through the game's own memory calls. The flat, VR, flat save round trip passed with the build of 1 January 2027, with the traced light's build and the faster page search, which is on in flat and off in VR. The same build is in the local playable copy. One look each at Goodsprings, near Novac and the Strip at night with traced light at 4K: 11.1 ms in the middle, 16.5 ms at the worst. | The list below, in order. |
| Fallout, Fallout 2 and Tactics | `worlds/classic`, `worlds/tactics` | Since 1 January 2027 the houses are interiors behind load doors, in both Fallouts and in the first three Tactics missions, where 13 houses have 36 doors. The rest of their state is in the tables below. | Order steps 3 and 4: three Tactics missions in sequence, then each classic story from its own beginning. |
| Florida | `mods/king-tide`, `mods/squad` | Nobody works on it today. One staged run reached Miami and got 77 home. | Order step 2: the full loop without staged steps. |
| Boston proof | [`worlds/boston`](../worlds/boston/README.md) | One downtown block of four cells is converted, walked and measured. One small quest is translated. | The table and the verdict below. |

**The Fallout 4 proof.** Wanted by the owner on 31 December 2026, and it decides whether Boston becomes a line of its own. It converts on the player's PC from the player's own Fallout 4, like Tale of Two Wastelands does. Two parts, in order:

1. One downtown block in New Vegas, walkable, with its own collision. Pieces are merged and simplified once during the conversion, with distant versions, never while playing. Measure the same walk with the untouched pieces and with the merged ones: frame time, worst frame, draw calls and memory. That says how much simplifying is needed.
2. One small quest from start to finish. Fallout 4's scripts are Papyrus, which New Vegas cannot run. Our own reader takes the compiled scripts out of the player's archives, so the Creation Kit is not needed. Translate doors, triggers and quest steps by tool, and count what a tool cannot do: waits inside a script, scripts running side by side, dialogue scenes, settlements. Bethesda's script source and anything translated from it stays on the player's PC.

**The answer of 1 January 2027: yes, if three things are done.** Fallout 4's land, people and a small quest run in New Vegas.

| Question | Answer |
| --- | --- |
| Can its city run well? | Yes, once it is melded. The block with the city round it and 30 people had no frame over 25 ms in flat, and at most 1,592 draws without the people. The Strip has 1,583 and Goodsprings 1,536 in the same trial. Untouched, the block alone runs at nearly the same speed on a calm PC, but takes 9,695 draws and leaves 636 MB, so nothing fits round it |
| How much simplifying is needed? | For four cells alone, none for speed. For a city: small pictures on shared sheets, what nobody can see left out, and far houses coarse. Near the player a surface moves by at most 1 cm |
| Can its people live there? | Yes. They convert by tool, and Piper's face holds up close in flat and in the headset. About 30 people at once stay smooth in flat. With 50 there were 8 and 4 long frames |
| Can its quests be played? | A small one, yes, from start to finish. A story quest not yet |
| Is the whole game proven? | No. One walk leads through two melded blocks, no interior was converted, and no conversation was played |

The three conditions: (1) blocks that follow each other while one walks, each with its own view of the city, without a stop or a pop: two stand side by side since 1 January, no house came in late at three borders, and frames of up to 290 ms remain; (2) conversations with Fallout 4's own voices, which most story quests need; (3) more of the 32-bit game's memory in flat, or smaller shapes. The shapes of the block and city take 368 MB on disk, as much as their shared sheets of pictures (358 MB). How much of each stays in the game's own memory was not measured.

Measured on the same path, 60 pictures a second in flat, 90 in the simulated headset with ray tracing on. Memory is the 32-bit game's own space:

| Version | Triangles, shapes | Load | Worst frame | Most draw calls | Memory free before, there, after |
| --- | --- | --- | --- | --- | --- |
| 4 cells, untouched pieces, flat | 2,694,430, 11,747 | 7.2 s | 39.8 ms, 6 and 5 frames over 25 ms on the two laps | 9,695 | 2,205, 636, 675 MB |
| 4 cells, merged once, flat | 2,694,430, 2,708 | 7.6 s | 27.4 ms, 1 and 0 over 25 ms | 2,458 | 2,244, 462, 475 MB |
| 4 cells, merged, simplified, pictures at half size, flat | 1,336,453, 2,691 | 6.4 s | 24.4 ms, none over 25 ms | 1,944 | 2,172, 1,708, 1,708 MB |
| 4 cells, melded, flat | 1,423,593, 1,016 | 3.7 s | 22.8 ms, none over 25 ms | 1,042 | 2,217, 1,562, 1,699 MB |
| 4 cells, melded and sharper, VR | 1,730,021, 966 | 4.1 s | not measured: 63 to 90 pictures a second in eight directions, 75 walking | not measured | 1,340, 1,257, 1,256 MB |
| 25 cells, melded, VR | 9,350,051, 6,219 | 4.4 to 6.3 s | not measured: 51 to 90 in eight directions, 77 to 83 walking | not measured | 1,396, 558 to 570, 377 to 380 MB |
| 4 cells, melded, with the city round them, flat | 3,145,604, 2,421 | 6.6 s | 29.1 ms, 1 and 2 over 25 ms | 1,592 | 2,201, 1,001, 899 MB |
| The same with 50 people, flat | 3,145,604, 2,421 | 8.6 s | 38.9 ms, 8 and 4 over 25 ms | 3,055 | 2,189, 775, 584 MB |
| The same with 30 people, flat | 3,145,604, 2,421 | the same run | 24.9 ms, none over 25 ms | 2,441 | not measured |
| The same with 20, then 10 people, flat | 3,145,604, 2,421 | the same run | 27.9 and 23.0 ms, one over 25 ms in four laps | 1,831 and 1,800 | not measured |
| 8 cells, two blocks with far houses by cell, flat, no people | 4,049,543, 2,361 | 9.8 s | 256 and 130 ms, 116 and 8 over 25 ms, a road build beside it | 1,439 | 2,184, 881, 450 MB |
| The same over our own graphics layer, flat | 4,049,543, 2,361 | 18.8 s | 290 and 199 ms, 57 and 21 over 25 ms | 1,439 | 2,396, 2,176, 2,165 MB |
| The two blocks with one shape for each distant file, over our layer, flat | not counted again | 33.6 s, other work beside it | 28 and 83 ms, 2 and 2 over 25 ms | 1,488 | not measured, 2,341, 2,391 MB |
| 4 cells with the city round them and 50 people, VR | 3,145,604, 2,421 | 6.9 s | not measured: 64 to 82 in eight directions, 69 walking | not measured | 1,353, 883, 889 MB |

**Our own graphics layer is what makes room for Boston in flat.** It keeps the second copy of shapes and pictures outside the 32-bit game. After the same 380 m walk there and back, 2,165 MB were free instead of 450 MB, in one run each on 1 January 2027. The pictures of both runs look alike. The load took twice as long, and the long frames are not explained yet. Duplicate corners are now welded: the shapes of the same four cells went from 227 to 196 MB. The harbour's water is there now, and far houses keep only what shows from where the game draws them.

**Both blocks can be walked without houses coming in late.** On 1 January 2027 three borders between cells were walked both ways, with pictures for six seconds after each. Only the clouds had moved. New Vegas draws a single shape of each distant file, so every distant block of four by four cells is now one shape of at most 65,535 corners. The heaviest had to go from 275,578 to 42,925 triangles for that. Its towers still look right from a roof. This was Tale of Two Wastelands with its core mods at 1080p, in first person and without people. It has not been tried with a player's whole mod list, at 4K, or with saves. Surfaces near the player in the cells round the blocks were plain. That is repaired in code and not baked yet.

A busy PC spoils these numbers. The flat rows were walked with the processor at 11 to 22%, except the melded block alone, where it was not written down. With other work running (40 to 47%) the untouched pieces had 41 and 99 long frames and took 21 s to load. How busy the PC was during the headset runs was not written down. New Vegas asks the same of a PC at Goodsprings and on the Strip: 1,536 and 1,583 draws at most, measured standing still.

The 25 cells at full size are not stable: one of three longer VR runs ended in a crash, with 66 MB of address space left and 5 MB in the largest piece. The four cells kept 940 MB free through the same kind of run.

Drawn and solid shapes differ in 11 places in the melded block, and in 67 among the untouched pieces. The whole outdoor Commonwealth holds about 669,000 placed things, 17 times what these 25 cells hold, and the 1,186 indoor cells about 527,000 more.

The owner's decisions of 31 December 2026: the goal is the whole of Fallout 4, not one district, and this proof comes first. Settlements become fixed places, baked with their houses and props like everything else. Fallout 4's building system is not rebuilt, so its scripts are left out instead of translated. Land and quests are what counts, kept simple: settlement steps are taken out of the quests where the story works without them, and where a quest has the player build something, a script puts it there finished. What players would have built themselves becomes auto-settlements: each is designed by hand from real game pieces with a reason to stand there, and it appears finished as the story moves on. They are melded and baked ahead like the city, only what a player uses stays separate, and they pass the same checks for speed, memory and drawn against solid shape. None is designed yet. The counter `worlds.boston.settled` counts 36 of the 222 quests with a name and goals that touch settlements in their stages, 128 of 3,843 stages. Everything runs on the systems of New Vegas and Tale of Two Wastelands. Our own mod for bases may build on top later, which nobody has tried in Boston yet.

People and the city, decided the same day: every Fallout 4 character becomes a real New Vegas and TTW character, with its own face, body and clothes on New Vegas's skeleton, and with its animations, AI and factions. `character.py` converts one by name in about 15 seconds, and seven very different ones came out right in a drawing: Piper, Nick Valentine, Hancock, Deacon, MacCready, Preston Garvey and Mama Murphy. Only Piper has stood in the game. Her face was right from four metres away and gone from two, in both editions, until her head's own place was written into its skin. Since then she holds from four metres to 70 centimetres (`face.cmd`). She does not talk. Where she stands on a slope a leg comes through her coat. Fallout 4 has 491 named people with a finished face. A random 60 of them convert without an error: 48 at the first try, the other 12 after three faults were found and repaired. Those 60 were not looked at one by one. Boston has 49 New Vegas people on Fallout 4's own walking paths who walk, sit, talk, work and stand guard. The city does not end at the block: `bake.py --around` adds the city round it as it looks from the block, without what no place in it can see. Four rings of cells make the block 3,145,604 triangles. Its small pictures share five sheets. That took the city from 4,462 shapes to 1,455, and the headset from 35 to 79 pictures a second up to 64 to 82. Boston is not split into districts with loading doors unless this fails to fit in memory.

One character for every land, decided the same day: there is one Reflectron, at the license desk of the vault where every start begins. Boston gets none of its own. `self.cmd` made an Asian woman there page by page, went to Boston, saved and loaded: sex, race, hair, hair length and eyes were the same each time. The shape of the face was not compared. She is seen from behind in the pictures. On 1 January 2027 the same trial ran without any Boston file, over a journey that a small file lists: the vault, a house in Megaton, a house in Goodsprings, then a save and a load there. Nothing about her changed. A place counts only when the game itself reports another cell.

The quest, played on 31 December 2026: Fallout 4's treasure hunt "RETreasureHuntSC03" runs in the melded block from start to finish in flat New Vegas. In one private run he walked to the dead mercenary, took the note, read it in the Pip-Boy, got the goal and the map marker, walked to the suitcase, took the rifle, and the quest ended. Keys walked, used and closed. The trial did by order what a player does with the mouse: turn the head, point at a line, click on a button. No stage was set by the trial.

| Part of the quest | Done by |
| --- | --- |
| 22 files of script for its steps, and 5 that lay down what the editor had set | The translator |
| Six small scripts: when the hunt begins, four that pass on an event, one that passes on a stage | Written by hand, the same kind for every quest |
| The body, its place, the suitcase, the rifle, the marker and the name of the place | Chosen by hand, because Fallout 4 picks them while playing |
| Stages 10 and 1000, the shared script for chance meetings, two ghouls at the suitcase | Left out |

The counter `worlds.boston.count` reads all 9,571 scripts of Fallout 4 and its add-ons. The translator takes 12,720 of 27,538 functions, 46%, and 5,062 scripts whole. The largest reasons for the rest: orders that New Vegas does not have (3,538), dialogue scenes (1,575), listening to other things (990), settlements, which are left out on purpose (890), Fallout 4's own values (635), and waits (596). Another 5,491 only need one of those. New Vegas's own compiler accepted all of a random 4,000 translated files on 1 January 2027 (`compile.cmd`). The first trial refused 161 of them, and the causes were repaired. Compiling is not playing: only the files of the one quest have run. So a small quest works now, and a story quest does not until dialogue scenes are converted.

**How they stay together.** One private New Vegas at a time, through `local/bench/lane.sh`, the two lines taking turns. Building and checking files goes on beside a running game. A change to shared harness files under `worlds/vault/game-wire` runs both lines' tests before it is committed. Films for the Long Haul use the flat graphics layer once it has passed its own checks, so each film also tests it.

**TTWVR stays in charge in VR. This is a hard rule.**

1. With `TTWVR.dll` in the profile, our Direct3D library and ray tracing are never placed beside the game. The selector returns before it touches anything.
2. Ours asks for memory only through the game's two public calls and gives it back the same way. TTWVR redirects those calls to its own heap, so ours lands there by itself. We never patch an allocator, never look behind the call and never mix heaps.
3. Every hook compares the game's code with what it expects first. If another mod was there before, ours stays out.
4. No reading, patching, wrapping or shipping of TTWVR's files. No layer of ours draws over its picture.
5. Every graphics change repeats the flat, VR, flat save round trip before it reaches a player's profile. It passed in private with TTWVR 1.3.1 and a simulated headset, last on 1 January 2027 with Smooth Land's loading pictures, with every item, the quest stage and a walk of about 6 to 8 metres each way in all three parts. A physical headset is unproven.

**What the graphics layer is and is not.** It is a renderer build and a streaming plugin with proven alignment rules: 64 KiB views, 4 KiB texture pages, and records laid out the way the 32-bit game expects. It is not a replacement heap and gives no general control over Gamebryo. The game still decides when a cell is ready.

The order is G1, G5, G6, then G2. G3 and G4 follow.

| Step | Goal | Evidence in hand | Pass condition |
| --- | --- | --- | --- |
| G1 | Finish what exists | Five Strip doors, native 3840 x 2160 Quality, recording off, the full load order, 31 December 2026. One uncounted run first, then plain Windows, ours, ours, plain. **Worst frame of each run: 1,443, 892, 965 and 1,914 ms.** By door (plain, ours, ours, plain): Vault 21 gift shop 1,443, 252, 350, 1,410; NCR embassy 1,090, 547, 711, 1,914; its second door 791, 259, 285, 759; the Boulevard 674, 393, 494, 714; Ultra-Luxe 1,353, 892, 965, 1,407. The way back out was 69 to 88 ms with ours and 86 to 161 ms with plain. The last plain run came after a restart of the desktop app, behind a second uncounted run of ours. That run had 1,684 ms at the Ultra-Luxe while Windows read 1,425 MiB from the disk, so files in memory matter as much as the renderer. The plain side goes through our private display layer. The short walk at 4K has one uncounted run of ours (longest frame 22.5 ms over 60 m) and one counted run of plain Windows (30.8 ms). The next start was refused because the screen was locked. The four runs must be done again together, about 15 minutes with nothing else running, and are the next thing to do. | Native 4K Quality, one uncounted run first, then plain, ours, ours, plain without recording. Judge by the worst frame. |
| G5 | Ray-traced contact shade | Ran in the game for the first time on 31 December 2026, at 3840 x 2160 with recording off: 3.0 ms on the graphics card outside in Goodsprings, 3.6 ms in Doc Mitchell's house and 3.2 ms in the Prospector Saloon. The longest frame of each four-second look was 17 to 21 ms, with and without it. So it misses the 3 ms goal in both rooms. Hands and menus have not been checked. G6 costs about the same and knows the real walls, so it may replace this pass. Off by default. | In the game, with recording off, under 3 ms, no shimmer, first-person hands and menus untouched. |
| G6 | Ray-traced sun, moon and lamp shadows, then bounced light | First version runs in the game, off by default. It reads the game's own scene, keeps a copy of its meshes on the graphics card (565 meshes and 857,000 triangles in Goodsprings), and traces one ray to the sun and one to each real lamp. At 3840 x 2160 with recording off it took 4.2 ms outside at 13 o'clock, 2.0 ms in Doc Mitchell's house and 2.8 ms in the saloon. The longest frames were 17 to 18 ms with rays off and on. A built-in check asks whether a ray finds the surface that the game drew: 99.9 % of the sampled points in the house, 88 % in the saloon, 63 % outside. The rest are cut-out textures (fences, leaves, power poles, the jukebox) and far hills, which are not in the copy yet and cast no traced shadow. During a slow turn the shade moved less than the plain picture. People cast shadows: in Cannibal Johnson's cave the man's own shadow stands on the wall behind him. Since then fences and leaves let light through, shadows are soft, light bounces, air is lit, and the Pip-Boy light became the Filthy flashlight, on the hand or the head. Filmed in the game at 1920 x 1080 and 60 pictures a second in Vault 22, the saloon and Goodsprings at 23 o'clock: the longest step was 18 to 25 ms with everything on and 18 to 27 ms with rays off. Bounced light is now kept in the world and lamps get rays by their share of the light. On 31 December seven places were filmed by their own lamps at 1920 x 1080: three standing places in the glowing mushroom cave of Jacobstown, once more with the flashlight, the saloon, a Gomorrah hall and Goodsprings at 17.5 o'clock. Each ran once with rays on; the longest step was 18 to 28 ms, and with rays off 21 to 35 ms. Two faults came out and are mended: water in view used to switch the rays off, and a place with more than 64 lamps kept the first ones instead of the closest (now the closest 192). Cloaked creatures used to show as dark shapes; rays now ask for the surface behind them. It passes its test and the shapes are gone from the cave pictures, but no picture was made for it alone. The same seven places were filmed in the simulated headset with the ray tracing of TTWVR and laid side by side with flat. TTWVR lit the cave floor more widely, so small cold lamps now reach further, and in one run each the cave is about as bright as there. In the saloon and the casino flat shows more lamp light and shadow. At 3840 x 2160 with recording off, one run a few steps before the last change of light, the card needed 11 to 12 ms in the cave, 6.5 ms in the saloon, 9.6 ms in the casino and 5.5 ms outside at 17.5 o'clock, so the cave is too dear. **Open fault: in some runs single frames took 0.5 to 1.5 seconds.** In the films this happened with rays off as well. Other programs shared the card; the cause is not proven. The twelve fixed views then ran once with the final light, rays off and on, at 3840 x 2160 with recording off. Card time outside in Goodsprings: 6.1 ms at 9, 5.6 at 13, 5.5 at 18.5 and 6.2 at 23 o'clock. The Strip at 23 o'clock 8.2, Vault 22 with the flashlight 9.4, a Gomorrah hall 10.0, Doc Mitchell's house 6.3, the saloon 6.8, the general store 6.8, Hidden Valley bunker 9.9, Cannibal Johnson's cave with the flashlight 7.8. The longest frame of any place was 24 ms with rays on and 37 ms with rays off. All of this stands in the game, not on a test scene. The home garage followed on 1 January 2027: 7.3 to 9.3 ms, longest frame 19 ms in three views and 43 ms once in the first. Dirty windows turned black there, because the game keeps the depth behind the glass; where a place comes out nearly dark, the pane in front is now lit instead. With the final light and a quieter computer the mushroom cave took 7.9 to 8.3 ms (single samples up to 14) and the saloon 5.0 ms, longest frame 18.5 ms. In a slow turn, a fifth of a degree a step, the light alone changed by a small visible step on 5.7 to 7.5 % of the cave's points, against 1.7 to 2.2 % for the plain picture; large jumps were about as rare as there. In the saloon both were 4 %. So the cave still flickers a little. **The speckle is gone, and the morning has mist** (1 January 2027). Coloured spots covered the ground wherever the player stood still: the red, green and blue of a kept light were read while others were still adding to them. What a cell shows now changes only between two pictures, and the same patch of road is clean. Out of doors the air is mist in the colours of the game's own sun and sky, low and thickest at sunrise and sunset. The sun cuts beams into it, and people with the sun behind them get a bright edge. One run each at 3840 x 2160 in Goodsprings, at dawn, at 8:30 with a person in front, at night and in the saloon: 11.1 ms middle, 12.9 ms at worst, 4.1 to 4.5 ms on the graphics card. An earlier build of the same mist had a 22 and a 23 ms picture in two of four views; why is not known. Other weathers, other towns, a whole play session and VR (which keeps the light of TTWVR) have not been looked at. The user saw two shadows under a rolling robot: the game's own, and ours. The ray light entry now turns the game's off. Below 2048 lines the game shares one larger depth picture with its shadow maps, and there the light had switched itself off; at 1920 x 1080 it now runs. The plain game, ours and the ray tracing of TTWVR were then filmed along the same seven camera paths and laid side by side, one run each (1 January 2027). After the headset's picture was moved by the 3 to 21 pixels that its eye stands higher, samples of flat against flat were at most 3 pixels apart and flat against headset mostly under 3, at most 6. Ours was too yellow and too bright straight into a low sun; its glow now has a ceiling. All three were filmed again with that build, one run each, except that both flat sunrise takes had to be repeated because the PC was busy. The plain sunrise still lost 60 of 600 pictures and drifts up to 17 pixels; the other six places stay within about 5, the cave within 10. A shadow map 2048 wide had been mistaken for the world, so at 1920 x 1080 the light stayed off in places like the 188 Trading Post and Moriarty's Saloon; only the picture with the wide colour range counts now. Then 27 rooms and 15 views outdoors, from dawn to night, were filmed plain and with our light at 1920 x 1080, one run each, and judged by eye. Mended from that: a jukebox and a bunker that were lit like a mushroom cave, rooms without a lamp that turned black, and a grey, flat night. Two shadows that the plain game does not have, in Novac and Red Rock Canyon, were checked by looking at the sun: the dinosaur and the cliff really stand in its way. The light took 3.2 ms in the middle on the graphics card over 18 of those rooms, 5.2 ms at the 95th percentile and 11 ms at most. Rain, storms and other towns are not looked at yet. TTWVR can lose its rays in the middle of a run and go on without them; the first try did, and such a run is now refused. Plants, wires and far ground shimmered, in the plain game as well, because the flat profile runs without edge smoothing. Since 1 January 2027 the last pictures are laid on top of each other, with the movement of people, doors and cars taken from the traced scene. With the movement of the camera taken out, pixels that jumped strongly went from 6.3 % in the plain game and 5.6 % with our light to 0.0 % in Jacobstown at noon, and from at most 0.2 % to 0.0 % in three other places, one run each. At 1920 x 1080 laying on the light and steadying together take 0.5 ms in the middle; the light alone took 0.25 ms. The first version left trails behind people; with their movement known none are seen in Jacobstown and at the Mojave Outpost. At 3840 x 2160 the two take 2.0 ms and all of the light 7.8 to 9.4 ms in the Ultra-Luxe, Jacobstown and at the Mojave Outpost, one run each beside a heavy build. Jacobstown at noon then made 68 pictures a second, with 7 of 271 over 25 ms; the other two stayed under 19 ms. Not tried: rain and storms. The hands are not smoothed. The quality look also sows the game's own grass thicker (`iMinGrassSize` 50, the game has 80). Gliding at 1,100 units a second over Novac and Goodsprings, two runs each in turns at 1920 x 1080: 11 late pictures with thick grass and 15 with the old, worst 60 and 62 ms. At 3840 x 2160, one run each, the middle picture took the same with both: 11.7 ms in Jacobstown at noon and 11.1 ms in Goodsprings. The flat, VR, flat save trip passed with the quality look on in both flat parts, one run (`switch --look quality`; the headset part never gets our picture settings). An earlier look had grass appearing where new land arrives. Counted against the same flight without grass (`GRASS_POP=1` with `--grass`), none was found: four places in the Mojave, past one border each, land coming in for the first time, three at 600 and one at 1,100 units a second, one run. What the count did show at its worst moments was animals and a flag. Shorter and longer fades gave the same, so the fade stays as it is. Bushes, rocks and land, six such flights: one thing sprang, a far shadow over about 0.1 % of the screen at 1,100 units a second, at the same picture in every run and not with the light off. At that picture the game brought in the next row of real land, 8,200 units ahead, in place of the far one. The traced shadows now end at 8,192 units instead of 12,000, and the jump is gone (one run each at three places). Ground just uncovered by a big rock that slides past close by shows faint stripes for a few pictures; seen at 600 units a second, not cured. Not tried: the Capital Wasteland and other times of day. **Grass before the sea or the sky** was black with the light on, above a hard line, because the rays met nothing behind it. It now gets the light of level ground too; looked at on the shore of Fallout 2, one run. **New lands in the player's copy** (1 January 2027): the road, Fallout 1 and Fallout 2 of this day. A private game with the copy's own mods, its load order and a copy of its newest save loaded that save, went out of Doc Mitchell's door in third person, and showed the road, both worlds and the shore, lit in every counted picture, one run (`--player-copy`). The launcher itself was not started. The same evening the cure for the sea and the far shadows went into that copy, after 33 of 34 light steps, the repeated VATS step that had not opened in the first run, and the save trip flat, VR, flat. The launcher now gets in within two seconds while a test runs (once against a real private game), and five flights over the Capital Wasteland showed no grass or thing popping in; one distant rock changed its shading at almost four times a run. Speed at 4K without a limit, one run of each on 1 January 2027, averages of Point Lookout, Vault 101, the Capital Wasteland, Rivet City Market and Moriarty's: 203 pictures a second with the light off and 110 with it on, the slowest hundredth 77 and 58. Outdoors single pictures take 45 to 55 ms with the light off and on alike, so that is the game's own work and the next owner. **Light in every view** (1 January 2027): the light waited for the depth clear before the hands and for 24 things drawn. So it was missing in third person. The player also saw it go off on the way to an exit door; that was not reproduced before the repair, and the count of 24 is the likely reason. It now also starts when the game first reads its finished picture, and one drawn thing is enough. 32 of 32 steps were lit at 3840 x 2160, one run (`--light-steps`): both views in Doc Mitchell's house, outside and in the saloon through the real doors, right before the exit, bare walls, Pip-Boy, chair, talk, aiming, VATS, a loaded save, river, lake and sky. If the light stops for over a second the log says why. **Grass** flickered because the steadying went missing with the light. Part of the picture that blinks in third person while turning, two fields at Goodsprings, one film each (`--grass`): 4.5 and 5.9 % before, 0.27 and 0.23 % after. Running through thick bushes still counts 2.3 and 3.2 %, against 3.7 and 4.5 % with the light off. With no grass at all it is 2.2 and 2.6 %, so most of it is branches sweeping over the ground close by, which the count takes for blinking; the same picture moved by hand counts 0.1 %. The game's own thinner grass gives 2.3 and 2.7 %, so the thick grass stays. Changing the view eight times on the grass and going in and out of the house in third person kept the light in every counted picture, and the brightness moved by less than 1 of 255, one run. With the light off nothing steadies the picture and it blinks as before; whether the game's own anti-aliasing would help there is not tried. The camera went by script; a hand on the mouse is not tried. **Open fault:** runs with people added for a film closed the game several times, with rays on, with rays off and in the headset. One run of 20 changes of place without them came through, which could be luck. The added people are the main suspect, not proven. | A copy of the game's own meshes on the graphics card, kept as they load and leave, including walls behind the camera, with moving people and doors updated. Rays go to the sun or moon where the game clock puts it and to the room's real lamps. Shadows first, then bounced light. Flat only: with TTWVR enabled none of it loads. Shown with the same fixed views, rays off and on: outside at about 9, 13, 18.5 and 23 o'clock, and in a vault room, a casino, a small house, a cave or bunker, a shop and the home garage. Each has its cost in ms, its worst frame without recording, and a slow camera move without shimmer. |
| G2 | Doors and cell changes without a stall | Strip doors at 4K, looked at with every thread's notes, one run each (1 January 2027). The longest picture was 430 to 1,580 ms with ours and 900 to 2,430 ms in Windows Direct3D. Three causes are named. **1. Memory pages.** For small things the game looks for a free page of memory from the start of its list, one page after the other, each time. That is 45 to 390 ms of a door, mostly in the thread that copies people and things, while the main thread has nothing left to do but wait for it. Mended in Smooth Land, flat only, **off unless `bFastPages=1`** since 1 January 2027, because nobody has compared how often the game crashes with it on and off: the search reads 32 numbers at a time and finds the same page, 12 to 22 times faster without the game. At the five Strip doors the longest pictures of nine crossings together were 3,181 and 2,778 ms with the old search and 2,037 ms with ours. That is one run of ours on a quiet PC, and the PC was a little busier in the other two. These sums depend on what else the PC does more than on any of our changes: 7,369 ms with the old search while another project used every core. Runs that were not equally quiet say nothing. Right after a restart of the PC the first room took 3,235 ms, because its files came from the disk. **2. Loading pictures.** Their unused smaller sizes were made again at every door. That is mended in Smooth Land: two runs each way, the five longest pictures together went from 2,762 to 2,599 ms, the Ultra-Luxe from 1,029 to 948 ms, and the start of the game is 1.5 seconds shorter. Flat only. **3. Files.** 130 to 430 ms of waiting while the other threads read and make textures. Shorter naps there gained nothing that two runs could show, so they are not in. **Tried and taken out:** loading a room's models while the player walks up to its door gave 1,806 and 1,859 ms, a gain of a tenth on a quiet PC, and the game closed once with it on, in its own code for who notices whom. What closed it is not known. | Load ahead along the direction of travel, never skip a critical load, and stay under 50 ms at the worst. Not met. |
| G3 | Our own memory in flat | Flat uses the game's ordinary heap. In VR TTWVR's stays. **The second copy of every model is out of the game's crowded 4 GB** (1 January 2027, flat picture layer only). It lives in files, as pictures already did, and is there only while the game locks the model and while it is uploaded (`buffer_files.py`; `d3d9.openNvBufferFiles`, on for New Vegas). Without the game: 1,200 models of 121 MB took 210 MB of the address space before and 34 MB now; every one was written, drawn and read back, some rewritten 24 times, across two resets, and every byte and colour matched. In the game, one run each way, 3840 x 2160, traced light on, recording off, a five-by-five grid of cells. Private memory in Goodsprings 1,068 MB before and 802 now, a second visit 1,154 and 906; in New Reno (`FCF2 46704,-30000`, looking 200) 1,060 and 885. The largest free piece was 1,671 MB before, now 1,959 to 2,044. Speed did not suffer: Goodsprings 90 pictures a second both times, longest 19.7 and 20.5 ms; New Reno 23.2 and 21.0 ms for the middle picture, longest 51 and 38 ms. The New Reno of these runs is the one in the OpenNV profile on that morning; it took about 2,020 MB of the 4 GB there before, not the 2,890 MB the lead session had seen, so the two were not measured alike. The ray tracing now reads the card's own copy of a model. The game's own memory code is untouched. | An own pool outside the game's crowded space for what our code owns, with a measured gain before anything of the game's moves into it. |
| G4 | Far land | Nothing built. | One far ridge that joins the real scene with matching light and fog. |
| G7 | The heavy places of every game | Places that players report and the places with the most things in the files of all 48 plugins, one run each on 1 January 2027: 3840 x 2160, traced light on, the slowest of eight directions, middle picture in ms. **At the limit of about 11 ms:** Primm, south of Goodsprings, Novac, Westside, North Vegas, Nellis, Hoover Dam, north Freeside, Freeside, the Strip, Megaton, downtown D.C. and the shore at Rivet City. **Above it:** The Pitt 12.2, McCarran 13.9, Big MT 15.0, Springvale 15.3, Point Lookout 16.7, Super Duper Mart 17.8 (13.1 on the card), Zion 17.2 (15.5 of it on the graphics card), Fallout 2 `FCF2 13 25` 19.4, the steel mill of The Pitt 22.9 (20.3 on the card), New Reno 23.2, Dead Money's villa 27.7 and 13.4 in a second run, Fallout 1 `FCF1 10 -1` 56.8 and then 45.2. Where the processor is the limit, the time goes with the number of separate pieces that the game draws one by one: `FCF1 10 -1` 16,073, New Reno 10,781, Dead Money 10,646, `FCF2 13 25` 9,023, against 3,000 to 5,000 in the places at the limit. Our own share there was the reader of the traced light. What stands still is now taken over whole, and it went from 4 to 7 ms to about 2.5 ms in New Reno. Whoever is too far off to throw a shadow is now opened once in eight frames; that is in the second number of `FCF1 10 -1`. Four places had a quest's box open in the first run and were measured again. The bridge of Rivet City itself was not looked at. | Our own Fallout 1 and 2 towns joined into fewer pieces, under 11 ms. |

### Delivery order

Work in the order below. Close the listed failure cases before claiming each milestone. An isolated test may unblock another destination without declaring either complete.

| Order | Deliverable | Exit test and primary owner |
| --- | --- | --- |
| 1 | The complete Mojave loop | `worlds/vault/map-world` owns New, skip, license, dispatch, the last hill, wake-up, bag, parts, repair, return and revisit. Fix sleeve contact first. Drive the full road, fire a real weapon, lose a load, reload during travel and reload after parking. Prove another departure from that save. |
| 2 | A full Florida loop with the same driver | `mods/king-tide` owns water, boat, storm, hotel and landings. `mods/squad` owns orders, combat, takeover, injuries and reunion. Walk, board, steer, disembark, die and recover. Check passenger and inventory counts before and after every transition. |
| 3 | Three Tactics missions in sequence | `worlds/tactics` uses the same squad. Complete all 17 goals across the appropriate branches. Save before the exits, earn the next briefing, take the crew home and return. Keep optional goals optional. |
| 4 | Classic stories | `worlds/classic` owns records, quest translation and dialogue. Close the Fallout journal and Junktown tests, then the Fallout 2 compiler failures and play checks. Start each story independently. Keep a separate ledger for source entries with no original solution. |
| 5 | Capital Wasteland and all six returns | Test the TTW start and original station round trip on a clean save. Check every destination from New and again as a known place. Log an ordinary return, failure, recovery and working reload for each. No dependency on an unowned optional game. |
| 6 | First complete freight route | `worlds/crosscountry` owns the Mojave to St. Louis water delivery. Build one gang, one blockade, a costly bypass, two delivery outcomes and a lost load. D8 is the first full country square. Prove the remaining travel modes one at a time on the same save. |
| 7 | Campaign coverage | Complete the remaining Tactics missions, five Florida districts, classic towns, quests, cast, voices, in-world scenes and grid reviews. Preserve local endings. After all six return loops work, add optional classic inheritance and separately chosen post-ending stories for New Vegas and Fallout 3. |
| 8 | Flat and headset acceptance | Prove each supported combination in TTW flat, then the same content and save in VR. Design both inputs together. Repeat the critical path on a physical headset. |
| 9 | OpenNV runtime | Resume the independent native campaign work in [the runtime backlog](#opennv-runtime-backlog) after the mod goals. Compare owned records, gameplay, saves, visuals and performance in flat and OpenXR separately. |

### Campaign boundaries

**Open integration risks.** The first test is a clean comparison of original play with the add-on ignored. Then trace the intended start and each fallback. The current `worlds/vault/map-world/begin` scripts can advance native quests. `Clinic.txt` and `ArrivalWest.txt` write Doc's stages. `ArrivalEast.txt` writes birth 80 and childhood 50. `LandArrive.txt` can move a later first visit past an opening and set a quest stage. `TripRescue.txt` can advance an opening after failure. `Gifts.txt` controls the starter pack quests. A source inspection establishes reach into the original stories. It cannot say that a particular save was changed. Compare the actual sequence with a clean baseline and keep any bypass out of ordinary play. Verify the existing Goodsprings roadside setup separately from these starts.

**The danger lives on the road.** The campaign and the road have different jobs. A map overlap grants no permission to alter a mission.

| Where the driver stands | What belongs there | What stays out |
| --- | --- | --- |
| Original campaign, including original Tactics objectives | Its own opening, actors, AI, dialogue, rewards, clocks, allies, combat, quest flags and endings. A first visit starts the original story. | Our ambushes, chase AI, cargo timers, pursuit damage, road deaths, forced companions and new prerequisites. |
| Outer edge | An optional turnoff, distant lights, dust, a dispatch signal or a siding. A deliberate action hands the player to the road. Declining leaves the original way through intact. | Forced travel, hidden costs, station overrides, a pursuit crossing a mission line or changing the quest on approach. |
| Our new Tactics countryside and Florida | New side jobs, crews, docks, farms and supply routes can share the road. Reserve quiet mission entrances. A custom encounter may touch the objective only where the new story explicitly calls for it. | Changing a source briefing, rescuing its target automatically or changing a source faction to make an ambush work. |
| The Long Haul | Armed convoys, boarders, weather, wrong turns, bad ground, scarce fuel and repairs. The driver can run, fight, bargain, retreat or abandon the load. | An unavoidable random loss without a readable warning, an invisible rescue or an automatic win by holding forward. |

Let the player finish the pursuit, escape it or give up the load on our approach. Resolve road actors, projectiles, pursuers, timers and route effects there. Returning across the line must never drag a firefight into town. Persist the outcome once. A retreat before accepting a job has no penalty. On load, resume the same threat, damage and switch settings without a second payment or another forced beginning.

The same driver keeps the license, unlocked destinations, home, relationships, repairs and recorded consequences. The run owns the manifest, cargo condition, fuel, crew state, route choices and damage. Keep campaign quest state, local clocks and saved gear separate from road losses. A first arrival may temporarily hold the driver's gear for the original opening. Restore the correct bag once. A lost rig returns crew and recovery to the last safe hub and loses the delivery. A known destination skips the origin and rolls a new road. A true campaign failure follows its own rules.

**Proposed implementation.** Keep the original way to play available. The license and opening below belong to New in The Long Haul. A road encounter needs both an accepted departure and a position inside an authored road area. A quest site, its approach and its exits take precedence where borders overlap. A place without a classification cannot start a road encounter. New authored countryside may explicitly allow a crossover. Proximity to a briefing, map marker or station never activates one.

**Boundary tests before sign-off**

| Test | Pass condition |
| --- | --- |
| Decline the trip | On separate copies of the same starting save, compare the original game with our add-on installed and ignored. Repeat the first visit, an active quest, ordinary TTW travel, a return and the ending. No unexplained change in actors, factions, dialogue, rewards, time, health, inventory or objectives. |
| Bring a chase home | Drive, reverse, walk, dock and land at the edge while enemies pursue. Include a shot already in the air and a crew member still outside. The road resolves each threat on its side. The mission stays usable and no pursuit, hit, companion order, bounty or cargo timer crosses the line. |
| Take the wrong route | Try a siding, a dead-end pool and an emergency landing. Retreat, abandon cargo or recover on foot. No paid passage bypass, soft lock, ruined mission, free delivery or stolen quest vehicle. |
| Cross a Tactics boundary | Approach a protected mission with and without freight, including from a new shared outpost. Verify the same briefing, enemy alert state, hostages, goals, exits and debrief. No road loot or casualty counts as a mission outcome. |
| Interrupt the transition | Save before commitment, during pursuit, after a loss, on both sides of the boundary and on return. Test fast travel, death, a missed connection and cold reload. Preserve the accepted job and its outcome exactly once. Never replay an opening or charge twice. |

These are required checks. The private vehicle tests have not passed them. If a connection fails, the player must still be able to decline and use the original route.

### Acceptance

- **A trip** needs ordinary controls from New to the next departure. Test skip and full intro, first arrival and revisit, one successful delivery and one costly failure. Check a cold reload while moving, while switching, after arrival, after a death and back in the yard. Record expected versus actual gear, cargo, crew, quests and elapsed time. No moved actors, shortened road, supplied parts, invincibility or direct stage edits in an acceptance run.
- **A quest** needs its source identity, giver, dialogue, conditions, choices, failure and recovery where applicable, reward, journal, changed world and reload. Play mutually exclusive endings on different saves. Every expected line must be audible. Use the owner's original audio where supplied and the approved local studio for missing voices. Verify faces, clothing, animation and voices at conversation distance. Stage major scenes in the running world.
- **A location** needs a stable country, district and smaller square identifier, adjacent exits, one distinctive story and physical checks at the seams. Review on paper and in play. Nine independent reviews cover identity, story, navigation, movement, craft, lighting, distance, immersion and the overall player experience. Include overhead, street, reverse travel, night, vehicle interior, chase, side and first-person views where applicable. Fix findings and repeat. Screen tiles alone cannot sign off world squares. Apply the same two passes to the map intro, Doc and Vault 101.
- **A ride** needs reliable collision and braking, a dressed driver and crew, grounded wheels or hull, believable sound, weather and damage, and close and distant silhouettes that agree. Check inside and outside on the same run. Record cold and warm frame times, p95, p99, worst stall, missing ground below and ahead, late scenery and memory. Measure flat at 1080p and headset frames at the device's actual refresh separately. A run with missing ground, a visible pop, a crash or a broken save stays open regardless of average speed.
- **A release** needs the unchanged project gate and selected owned-data audits, clean installation without bundling game assets, ordinary play in the supported combinations and matched evidence for every parity claim. No headset credit for simulation. A public release needs the owner's word.

### Decisions still open

1. Keep source journal behavior by default. The optional list for deeds the original never ticks needs the owner's decision.
2. Keep the four proposed King Tide endings in design until the owner settles Full Service, Last Number, Open Port and King Tide. The story was called High Water until 31 December 2026; the owner dropped that name because a DLC uses it. King Tide is also the name of the car in "Valet Parking".
3. Hold mass recording for the owner's verdict on the twelve local samples. No alternative voice service.
4. The exact Florida orientation, regional distribution and vehicle examples below are working proposals. Equal squad play area, dangerous crossings and protected campaigns are requirements. Fallout 4 and 76 stay outside scope. The Fallout 4 VR measurement is a scale reference only.
5. Boston in New Vegas's engine is wanted as a later optional add-on (31 December 2026). [The Fallout 4 proof](#two-lines-one-branch) says what one downtown block costs. After the four stories hold, decide from its numbers how much of Boston is promised. It would reach the player the way TTW does: an installer that reads their own copy and builds the files on their PC. Fallout 4's meshes, materials, archives and scripts are in newer formats, so they need translating, not only copying. Land and buildings come before any quest. Fallout 4's quest scripts are translated on the player's PC, never shipped.
6. **Far land and fast travel.** Owned by [the graphics line](#two-lines-one-branch). The goal is a continuous view of distant terrain and cities at New Vegas Drivables speeds. The game must keep the ground, collision, actors and saves authoritative. Judge the worst frames, popping, lighting, fog and safe landings. A replacement far-land renderer needs a ridge that joins the original scene cleanly, first in stereo, then in flat.

   [OpenNV flat DXVK](../worlds/vault/flat-dxvk/README.md) builds the x86 D3D9 layer from pinned public source. The MO2 selector leaves TTWVR's own DXVK in charge in stereo. Both modes use [Smooth Land](../worlds/vault/smooth-land/README.md), the same settings and the same FormHeap calls for terrain transitions. In the private TTWVR 1.3.1 run, the game forwarded allocation and release to TTWVR. Flat used the game's ordinary entry points. Neither mode stores terrain pointers in saves.

   Smooth Land can fill vacant master-file cell tables at startup using the game's reader and heap. The independent C# audit checks each installed offset and each empty slot against the active source records. The game retains control of loading, attachment and critical references. Keep unsupported groups on the native search path.

   The [flat playtest](../worlds/vault/flat-dxvk/README.md#flat-playtest) uses the full 48-file TTW order, isolated local saves, native 3840 × 2160 Quality and a 60 FPS limit. A player launch on the RTX 4070 SUPER and a private two-way Vault 21 transition ran with this preset. Door loading can still exceed the frame budget. The game can accept movement before the picture returns. Measure both. The next checks are matched uncaptured Windows and Quality routes, the full-profile flat to simulated stereo save round trip and the cell-table audits. Keep ray-traced ambient occlusion opt-in and outside the player install until the separate worker passes private in-game timing and image checks. A synthetic HDR pass alone cannot establish gameplay support.

   One private TTW flight spent 1,497 ms of a 1,509 ms frame in the critical cell wait. The longest Present in that run was 12 ms. Other long frames occurred outside that wait. Compare full 1,543 m flights under the same elapsed-time pilot and TTWVR LOD Medium. Separate game-thread work, process reads and host disk traffic. The close-up road and fence changes, ray tracing, vehicle physics and physical headset remain open. Scripted flight and a simulated headset leave gameplay and visual parity unverified.

### Other systems

Keep the ring, arcade, collector features and optional packages separate. They cannot delay the first playable trip. Keep current deliverables in the private local gallery and clean temporary captures after inspection.

The player needs Tale of Two Wastelands for the first release. The classics and Tactics use the player's own copies. Keep public tools and original work separate from private files. The public project name is **OpenNV by Filthy Casuals**. The land between games is **The Long Haul**.

| Work | Current evidence | Next |
| --- | --- | --- |
| The vault, the story map, the stop and the backpack | The map, license, driver, room, road and bag have appeared in private flat runs. The full opening and House Rules still need play checks. | Check the license-to-departure sequence with and without the intro |
| The fighting ring | Four fighters, six endings, bets, announcer and voices run in the game. The last 32 lines and louder voices were not heard there yet. No person has played it | The last build in the game, then real keys and the door from the vault |
| Pinball and the arcade | Two pinball tables and two boxing robots play flat; five more machines are designed | The Funhouse's room, then its broken machines |
| Filthy Casuals' own features | Races, bottles, recipes, Easy Pete and passengers pass flat in both games. In the simulated headset most pass on an older package | One package from today's source, then its whole test sheet |
| King Tide | The seat now carries the driver without fatal damage in the six second run. The three companions stayed behind and rejoined in the staged raft test | Verify the full boat story, the Glades transition and the return road |
| The lands of Fallout and Fallout 2 in New Vegas | Vault 13's floors, doors and ways out were seen; its lift asks nothing. Arroyo and Klamath are built, not seen | The walk to Shady Sands, then town by town |
| Classic characters, dialogue and quests | The Water Chip advanced through the Overseer with assistance. Other quests remain open. | Check faces and voice at conversation distance during the quest playthroughs |
| Tactics in New Vegas | The first three missions and recruits have 171 checked human faces, unique within each group. | Finish the rescue and extraction using ordinary input |
| The inspector | Its rays work and found faults at the stop, in the vault, the own room and Miami. Its pictures were never taken | The first pictures, then the faults |
| Fallout 3 and New Vegas in OpenNV | Some ordinary play and controlled traversal. No complete campaign. | Keep the engine independent while the mod takes priority |

Whoever needs New Vegas waits in one line for it; everything else heavy has a line of its own.

## What done means

Fallout, Fallout 2, Fallout Tactics, Fallout 3, New Vegas and Tale of Two
Wastelands play from New Game to every ending, with official add-ons, through
ordinary controls and reloadable saves. Each game offers the hex view and an
eye-level view. Fallout Tactics gets what the first two games have: a real body
for every person, creature, vehicle and thing, and one land that can be crossed. Fallout 3
and New Vegas also play in a headset. One runtime owns all of it.

Fallout, Fallout 2 and Tactics each become one continuous world, and each has to
hold up in three places:

| Place | How the world gets there |
| --- | --- |
| OpenNV, flat and in a headset | Read straight from the player's own game folders. Never a conversion |
| New Vegas or Tale of Two Wastelands, flat | Mods for Mod Organizer 2, built on the player's PC from their own games |
| Tale of Two Wastelands in VR | The same mods |

The current New Vegas builders live under `worlds/` and `mods/`. They read locally exported worlds and the player's game data. Built worlds contain private content and stay on that PC. TTW is always required, so TTW gets the checks. Tactics currently loads separate missions in New Vegas.

The work ends with a film: one montage of real play showing the start, the
middle and the ending of every game, in every view that game offers, including
the headset. Each clip is recorded from ordinary play on a save that got there
by playing. Nothing in it is staged, and no clip exists until its game reaches
that point.

An item is **checked** only when a named check passed on the current source.
**Partial** means some of it runs and the rest is stated. **Open** means nobody
has shown it working. Earlier notes describe longer play sessions; they are
leads to reproduce, not proof, because their captures are gone and the source
has moved.

## Earlier component evidence through 27 December 2026

| Check | Result |
| --- | --- |
| Isolated local branch | Release and Debug builds, formatting, contract probes including the shared export and Tactics, launcher tests, native Godot load and git diff check all passed on 26 December. The small export uses Ian, Katja and one Gizmo sculpt shared by two modules. |
| Every Fallout and Fallout 2 floor built and counted | Every person and creature has a posed 3D body. Every prop has a 3D model except two animated casino pieces in San Francisco. 94 painted floor markers in one map and 51 tables with goods over the edge remain |
| Fallout and Fallout 2 weapons as our own models | 94 models cover 98 weapons, with their own worn metal, wood and cloth, shaded after the installed game's own picture. 77 were looked at in the hand beside the original. The other 17, worn on the fist or thrown, now show in the hand too, gloves on both. Barrels the old pictures show coming towards you are straight again, and the wear was judged beside New Vegas's own weapons. The 57 that take ammunition and are held as guns have a magazine, slide, bolt, cylinder or hatch that moves, and the barrels of the miniguns turn. About 10 creature and turret weapons still use other models |
| Hand loading in VR, every gun with ammunition in all four games | 57 guns of Fallout and Fallout 2, 109 of New Vegas and 39 of Fallout 3 with their add-ons, passed by a scripted pair of controllers without a headset: from empty, shot dry, with fumbles, a magazine picked up again and other ammunition chosen; no round lost. How it feels in a headset is unknown. The Tesla Cannon is loaded by the button with the original's own movement, because its cell sits behind the shoulder. Ripper, prods and power fists take cells by the button only. What a wrist cannot turn, the gun turns in the fist, so it always points where the controller does. Launchers lie on the shoulder with the hand on their own handle. A few steps still ask the left wrist for more than a person has, and that hand then stops short |
| Every weapon drawn, loaded and used by ordinary keys, Fallout 3 and New Vegas | 245 of 245 in New Vegas and 99 of 99 in Fallout 3 with their add-ons, one of each model and movement. Charges are laid by the game itself; how each lands and goes off in a real place was not watched |
| Tracked arms held to a person's joints, every game | 8,000 random hand poses: forearm turn within 85 degrees, wrist within 72, no bone stretched, no elbow or hand jump while moving |
| Every floor and roof tile given a surface | All floor and roof art families but the plain black void now have a real material over their own colours; about 60,000 floor and 29,000 roof squares had only the raw picture before. Viewed in some 20 maps, not in all |
| Every model named by the Fallout 3 and New Vegas records | 37,705 of 37,705 build. A few leave out a small part they name badly; the part is reported, not hidden |
| Every map square of both later games, with add-ons | All lands and rooms gone over: the Mojave has 16,396 squares with 143,757 placed things, the Capital Wasteland 38,463 with 308,274, and there are 1,090 rooms with 487,937. In both main lands every placed model is there and reads. Seven squares name a ground picture that neither game ships, and get the usual ground. What is absent elsewhere is absent from the installed files too, mostly in test areas. This says nothing about how a square looks; that is for the street visits |
| Exterior land and water of both later games | 88,366 cells read; 5,739 of them have no land of their own and borrow or stay bare as recorded. The look of water is not matched to the original |
| Routines of people and creatures, both later games | 9,573 of 9,573 records are accepted and bound to a rule. People out of sight now keep their hours too: Megaton has 12 people out at noon where it had 3. They arrive at once instead of walking the way, and those who sat get up and go; anyone last seen talking or fighting stays put. Nights are not checked in a running game yet |
| Fly over Fallout 3 and New Vegas from the running game | One route each at 1920x1080 on 25 December, and one over the Mojave at night. One ground reaches from the feet to the horizon and the way ends on solid ground. The middle picture took 10 to 12 ms, the slowest hundredth 39 to 50 and the longest 75 to 154. So stutter is not gone. The sky of Fallout 3 burns out to white at street level, and the windows of the Ultra-Luxe blaze at night |
| Random crashes on long ways | Two causes found, both in how the engine's C# layer counts what native code still uses: resources shared by many threads, and parts left out of a call that the layer fills in itself. A stress run brought the engine down or damaged its counts four times out of five the old way, and not once in five the new way. One night flight had crashed before the second cause was closed; how often it still does is not yet known |
| Things popping in, both later games | Better, not solved. In picture pairs taken on 25 December most ways are clean, walking still changes something in up to 7 of 120 and flying in up to 9 of 81, each a few patches of a picture. Full things hand over to copies made from them at about 90 m without a change that can be seen; what is still seen as a radius is where grass, small things and their shadows end |
| Things popping in, Fallout and Fallout 2, same three speeds | None on the way to Shady Sands and Klamath |
| Street visits in Fallout and Fallout 2 | Fifteen towns pass: Shady Sands, Junktown, the Hub, Necropolis, Boneyard, Klamath, the Den, Modoc, Vault City, Gecko, New Reno, Redding, N.C.R., San Francisco and Broken Hills, and the Navarro base. Mostly near 60 frames per second, 24 to 40 for moments in the fullest. Shimmer 0.1 to 1.9 % of a picture, the worst being thin plank lines. No face is shared by more than two people in a town |
| Arrive at every place the Fallout 3 and New Vegas maps name | Pass: 188 of 188 and 158 of 158. Five more Fallout 3 markers are switched off by the game itself and are no longer shown |
| Script lines run one by one against the real records, New Vegas | 71,016 lines, 61 refused; a refused line stops that script. This shows a command is understood, not that a quest plays |
| Same, Fallout 3 | 69,046 lines, 61 refused |
| Same, Tale of Two Wastelands, with the helper commands of the script extenders | 285 refused in twelve parts, most of them because the check has no running game. 335 scripts are still unreadable. Nothing of this has been tried in a running game |
| Every chem, food, drink, poison, spell, illness, worn effect, perk and challenge of both later games | 1,428 and 862 taken, worn, learned or finished, none refused. Conditions are stand-ins, and the lines of effect scripts are covered by the check above. All 105 New Vegas challenges can be finished and pay once. Chems, whiskey, addiction and stealth also tried in both running games, a poisoned blade in New Vegas. Withdrawal, hardcore needs over days and poison striking somebody are not yet tried in play. Heavy blows, blocking, the taught unarmed moves and the three senses of companions are built; only the hammer in hand has been seen in play |
| Every item of both later games used, worn, sold, dropped and read | 3,475 and 2,763 items, 35,368 and 28,317 deeds; 33 and 45 refused, all because the check has no placed owner for them |
| Every placed object of both later games touched, opened, read, sat on or unlocked | 57,820 objects in New Vegas and the same check in Fallout 3: 168,726 and 283,372 deeds, 3 and 0 refused. The three are pieces of furniture without a movement for the player |
| Every weapon drawn, fired, reloaded, aimed, swung hard and held up to block, by its rules and movements | 187 and 216 weapons, 3 and 1 refused: the binoculars' trigger, which does nothing in the original either, and a test weapon |
| Every placed person and creature armed with what they carry, struck and killed, by the same rules | 6,385 and 7,635, none refused. Before, 27 kinds of them could freeze in the middle of a fight |
| Every quest stage and ending of both later games, asked whether anything in the game can ever bring it about | Fallout 3: all 48 quests of the journal have an ending that can come about. New Vegas: 77 of 83; the other six look like things that were left out of the finished game. This assumes that the player can win every fight and reach every place, so it finds what is impossible and does not prove that a quest plays |
| Places that come back to life after three days away | People and boxes that carry the game's own mark return and refill, merchants restock on two days of the week, scripts hear of it. By test only, not yet in play |
| The casino tables in the running New Vegas | Roulette, blackjack and slot machines open at The Tops, take a bet, play it out, pay or keep it, and close; seen in pictures. Losing no longer shuts the player out. Caravan has its own table, bids and deck builder, by test only |
| V.A.T.S. in both running games | Opens, names the target, queues shots, plays them through its own cameras and comes back. The target's friends then fight back. Special unarmed moves, objects and weapon parts as targets are by test only |
| Levelling up in the running New Vegas | The skill and perk pages open, fit the screen and take the choice; the experience meter shows a kill |
| How people of Fallout and Fallout 2 talk, from their files | All 1,601 and 1,029 mouth movement files read. People in Fallout can be asked about what the player has heard of: 497 of 500 recorded answers can be reached, and no name leads to the other three. Moods open and change as the scripts say. Gestures by mood, creatures that turn and open their jaws, and the look of all of it have not been seen in a running game yet |
| Fallout and Fallout 2 written out for other engines (`docs/shared-content.md`) | People, things, creatures, conversations and scripts as steps, without Godot, for both games. The numbers, faces and 1.2 million script commands were compared with what the running game's classes say and agree. The land, rooms and films are written by the running program itself: Junktown's three maps in 75 seconds with 8 rows named as unsupported, and one dream with its scene, camera and light. The other maps and films are next. No other engine has read any of it yet |
| Films of Fallout and Fallout 2, the originals | All 26 decode to their end. Every picture is the same as in a second decoder, and so is the sound of 23 of the 24 that have any; the last starts its sound twice, and we keep it with the pictures. They are hooked up at the start, before a new game, to scripts, to the water running out, to the village's dreams, to death and to the endings; which film comes on which day was counted without the game. Six were seen in the running program, outside a campaign; none has been seen coming up in play. The campaign clock now holds more than thirteen years, and counted without the game the film for them comes on day 4,748. The credits roll after the last film, read from the installed game |
| The same films as 3D scenes | Every film but the three with the publishers' marks has a scene: 23 of 26. All are held against the original second by second. The Cathedral, the three water films and the tanker stand up to it in most shots; the dreams, the desert walk, the Elder, the vats, both openings and the credits are still being worked on. None has been seen coming up in play |
| Music and surrounding noises of Fallout and Fallout 2 | Every map's song and noises are read from the owned games, for all 72 and 155 maps, and play. Not yet heard in the running game. The pause between two noises is our own rule, and four maps stay silent because the game's own list misspells their songs |
| Everybody of note in Fallout and Fallout 2, photographed | The local rig audit instantiated 177 and 303 mapped identities. It exercised expression and speech controls on 166 and 281 respectively. The 32 supplied portrait sets have close views of three moods and a full-body view. Visual likeness remains open, as do the unmapped identities. |
| The large talking face in the view from above | The Godot conversation view has been inspected on the 32 supplied portraits with their equipment and side light. Check the animation and lip timing through ordinary dialogue in both views and in OpenXR. |
| Fallout Tactics, read from its own install | All 116 missions, 29,957 tiles, 2.26 million placed pieces and 29,060 people and things read without a gap, and with them 1,331 triggers, 1,248 speeches, 1,537 entity files, the rules, texts, world map, sounds and films. What nobody understands yet is named by `FalloutTacticsProbe`. The world map was laid out in the wrong order until 26 December 2026; its squares now fit their neighbours. The shared export has all of it as `missions` |
| Fallout Tactics, played by the rules without a screen | The first mission reached debriefing in three of three Continuous trials with 47 restores in total. With restores off, Continuous and Squad each won three of three and Individual won two of three. The second mission brought the Elder home and returned six soldiers to the map after 58 restores. Saving and resuming Mission 01 agreed in all three modes. Check more missions and human play. |
| Everybody in Fallout Tactics as a 3D body | The local asset set passes the skin and clip checks for 17 rigs and 77 required clips. Sixteen mission bodies have been inspected in Godot beside their original sprites. The tribal turret has no matching placed actor in that check. The owned mission survey still reports 42 missing sprites used 78 times. The entity files separately report 55 missing sprites used 73 times. Test actors in ordinary play as well as on the comparison stage |
| Hex view panels of both later games | One plain worn bar each, laid out like the panels of Fallout and Fallout 2 and faced with sheet metal read from the installed game. Every key was clicked in both running games and does its work, except Use and V.A.T.S., which were clicked with nobody to use them on |
| Every dialogue line of both later games, asked whether the engine would let it be said | 23,247 and 28,515, none refused; about 2,000 were. This does not show that somebody is there to say it |
| Crime, karma and rewards, tried in both running games | Pass: stealing, picking pockets, being caught, experience for a kill, tallies. Karma for murder seen in New Vegas. Not yet tried: losing reputation when seen, a planted grenade, a challenge's reward in play. Warnings before an alarm and some amounts are our own |
| People speaking up by themselves | Heard: shouts in fights in both games, greetings in Megaton and in the Silver Rush. Talking Megaton's sheriff into a better price was won once and lost once in a running game, with the right words and reward |
| Aiming in V.A.T.S. with fists, shotguns and grenades | Fists landed in Fallout 3 and were rightly stopped by a fence in New Vegas; all seven pellets of a shotgun landed. A grenade killed in Primm and a hammer killed or hit in both games. Thrown spears are not yet tried. How the chance of a blow or a throw is worked out is our own |
| Walking from the open land into a building | Five New Vegas rooms and one in Megaton are drawn whole after a fault that left the first one empty. Every other room in both games is still to be visited, and no door has been walked through in this check |
| Sleeping, waiting and paid repair | The games' own screens open and pass the hours in a running New Vegas. Not yet tried: a repair paid for, the well rested bonus, hours with companions, and any of it in Fallout 3 |
| Things put into the world by a script in play | Pass in both later games for every kind of record tried; what was placed is saved |
| Difficulty, and level caps by add-on | Five settings scale blows both ways and experience for kills, by the games' own numbers; New Vegas allows level 30 and five more for each story add-on. By test only |
| Followers, pursuit through doors, noises, giving up a search, worn armor, lost limbs, trade, breath, drinking, theft | Written to the games' records and settings and covered by contract probes. Almost none of it has been seen in play yet |
| Meetings on the road in Fallout 3 and New Vegas | Pass: an option, on in the hex view and off elsewhere. Chance and kinds are our own |
| Signs, posters, graffiti, doors, windows and vents | 126 modelled and hung on the wall behind them; spray paint and stains lie on the surface. Looked at in about 30 places. Doors opening during play and the rest of the maps are not checked |
| Ray scan of every reachable hex on 338 floors | Findings left: surfaces that shimmer into each other 599 and 1,216 (were 1,267 and 2,927), hollow backs 97 and 241, no ground 1,802 and 3,839, things in a wall 484 and 1,519. Sampled in pictures, most of the last two are floor edges and things that sit right; the rule is stricter than the eye. One later change to how walls make room for each other was rescanned on 14 floors only |
| Prop outlines against their pictures | 680 measured alone; 83 that were too big or misplaced are corrected. Whole assemblies are not covered by this measure |

Checked on 19 to 21 December, on source that has since moved, and due again:

| Check | Result then |
| --- | --- |
| Fallout 2 quests driven to an end by script | 107 of 111, 3 cannot be finished as shipped, 1 left: guarding Salvatore's deal in the desert, played six of ten steps in. This does not show that people can be walked to |
| Fallout quests, same method | 21, and 13 that cannot be finished as shipped; the run prints the reason for each |
| Overland trips by script, both games | 480 each, 831 meetings on the way, no faults |
| Open towns whose road comes in through a gate or gap to a street, by plan | 11 of 11 and 20 of 20; not yet looked at up close |
| Floors of both games scanned | 338, 4.26 million hexes; every person on them now has a body |
| Walking to people and things from each entrance | Fallout 1,399 reached and 88 not; Fallout 2 3,573 reached and 137 not |
| Walk from one town to the next across the connected land, both games | Pass. Up to three towns within a kilometre stand on the horizon, built on another thread in 4 to 47 seconds each; putting one in place stops the game for at most a tenth of a second |
| Fly over the connected land with the free camera (F8), both games | Pass from the first map to six other towns, once round each, and the player is still where they were left. |
| Hand-made sites in the connected land | The local recipes include 105 sites in Fallout and 142 in Fallout 2. Los Angeles has 54 additional buildings around the street network. The cinema, market, apartments and two broken highway sites have had a camera review. Test walking, support on slopes, upper floors and settlement approaches in ordinary play and in a headset. |
| Animals of the connected land | Packs graze, roam, hunt, flee, bite, die and feed. The simulation has a contract probe. The private 68-second wildlife film uses in-engine footage, original narration and selectable English subtitles. Test encounters during ordinary travel and in a headset. |
| Every kind of body in both later games | All 44 skeletons of New Vegas and 39 of Fallout 3 are built and fall apart or fall over when killed, in a sweep without a screen. Turrets can be destroyed, and the Anchorage tank and the Zeta battle drone, which could never appear before, were seen standing in the game. Their smoke is not shown |
| The sound of the later games' world | Sounds of the country, the hum of rooms and the music of places, fights and deaths play from the games' own lists. Heard by day and night in Goodsprings, in Doc Mitchell's house, at the Gomorrah, in Springvale and in Megaton, by reading what was playing and not by ear. How often a passing sound comes is our own rule. Echo of rooms and the few bars now and then in the open country have not been heard yet |
| Levels in Fallout 3 | The level-up screen opens, gives 10 points plus Intelligence and a perk every level, and works with the keys. Played from level 2 to 5 |
| A quest player in the running game | Works backwards from what a quest waits for, walks there with the player's keys, goes through doors, talks, takes, reads and shoots. Ten quests have ended this way, five in each game, among them Sunny's lesson, They Went That-A-Way and Megaton's bomb; most others stop part of the way. It starts after the opening scene with a pistol and full skills, opens every lock it touches, cannot be killed, kills by the game's rule for killing rather than by fighting, and still jumps where a walk is too long or fails, and says so. A run can stop, save and go on later from its own save It now also waits for the hour a deed needs, brings in whoever has to be there first, and carries one playthrough of New Vegas on from its own save; the tutorial hunt with Sunny is six steps of ten into it, the fight for Goodsprings one. |
| Speed of the game code | Starting New Vegas takes about 18 seconds, from 41 to 47, by looking straight into the records on all processors. Values of the player, menu numbers, names and folders of sounds are no longer worked out anew every time they are asked for, and smoke nobody looks at lives in coarser steps. The full checks took 461 seconds, from 738, once the game run from source was compiled for speed. Frame time in a window with pictures has not been measured again since. |
| The same questions put to the original New Vegas and to ours, side by side | Every condition on every spoken line, 58,973 of them, gets the same answer in 99.7 %. Quest stages set one after another in both leave the same quests, goals, variables and things switched on, apart from differences that are looked into one by one. The rules for goals, for asking about nobody, for bare hands, for people's skills and levels, for whole numbers, for stages that end a quest, for lines spoken out of sight and for the hourly turn that everybody far away takes were corrected from it. Only the base game without its add-ons is compared, and it says what a stage does, not that a player can get there |
| Fallout 3 and New Vegas title menu and New Game | Pass with 5 and 9 add-ons |
| Live OpenXR rig, no headset | Bindings and poses resolve |

None of this shows that a campaign can be finished by playing it.

## OpenNV runtime coverage

| Area | Fallout | Fallout 2 | Tactics | Fallout 3 | New Vegas | TTW |
| --- | --- | --- | --- | --- | --- | --- |
| Starts from owned files | Partial | Partial | Partial | Checked | Checked | Partial |
| Opening playable end to end | Open | Open | Open | Partial | Partial | Open |
| Main quest to an ending | Open | Open | Open | Open | Open | Open |
| Side quests and add-ons | Open | Open | Open | Open | Open | Open |
| Hex view | Partial | Partial | Partial | Partial | Partial | Open |
| Eye-level view | Partial | Partial | Partial | Partial | Partial | Open |
| Headset | Preview | Preview | Open | Open | Open | Open |
| Combat | Open | Open | Partial | Partial | Partial | Open |
| Voice and dialogue | Partial | Partial | Partial | Partial | Partial | Open |
| Save and reload | Partial | Partial | Partial | Partial | Partial | Open |

## The connected land

Fallout and Fallout 2 each get one shrunk continuous land with every town in its
real place, crossed on foot or by car in real time. It is on by default, and the
old travel map stays as an option. The look follows Fallout 3 and New Vegas.
Nothing moves when the view changes.

Design original landmarks and small stories for the connected land through authored content records. Keep the runtime free of manually inserted actors and props. Resolve people, creatures and scenery from records and encounters.

- Travel must stay smooth beside towns, and saving afield must be proven.
- Every town needs the street tour that Shady Sands and Klamath had: roofs from
  above and from inside, flicker, brush on real ground, signs, road ends, people.
- Caves and vaults get a passage where a way out used to end at a bare edge.
  They are built for the ways out marked on the map and not yet all looked at.
- Flyovers of all four games from the running game, once they pass that tour.

## Private flat-game recordings

The [private session guide](../tools/OpenNV.FlatCapture/README.md) and
[project skill](../skills/fnv-headless/SKILL.md) cover the Win32 tool.
A real flat TTW session accepted live travel, view and observation requests
in the Mojave and Capital Wasteland under one process ID. Both passive
intervals recorded zero frames. The requested tests yielded 150 and 120
distinct renders. The portable profile and saves matched after shutdown.

The selected full-frame film contains eight verified readings out of 34.
The final batch accepted six of eleven attempted conversations. Loading
the Overseer then failed to allocate a vertex buffer with 115 MiB of
address space free. The earlier accepted Decker and Harold readings remain
in the film. The next work is to bound retained geometry, verify sustained
dialogue frame rates and record the remaining 26 performances. The
34-entry offline exercise covers command order and failure handling only.

## The flight viewer

[Explore.cmd](../tools/Miniatures/Explore.cmd) opens the [local flight viewer](../tools/Miniatures/README.md).
It reads installed games and flies the wildlife camera over them, from Morrowind
to Fallout 4. It has no player and no saves, so it proves nothing about a campaign.
All eleven starting regions have been surveyed locally. The exterior grid
counts source placements and shared terrain edges. A marker can be in water,
inside a cliff or on a floor absent from the viewer. Six camera poses cannot
sign off any of the nine location reviews.
For multi-sample exports a whole number of simulation ticks now spans
each camera sample. At 24 fps with two samples both the Balmora and
Boston Common flights produced 240 frames. Inspect motion after encoding.
Single-stop flights can hold a steady bearing relative to the orbit. A tracking
camera follows an exterior resident without steering the actor. Check the
entire route for obstructions before using a shot.

The Imperial Watch now follows the direction of the authored walk cycle.
The skeleton's bind rotation was turning its stride across the path. In an
18-second waterfront check, median horizontal toe drift during estimated
contact was 1.2% of actor travel on the left and 3.5% on the right. Some
individual steps still slip. Check turns, stairs and uneven surfaces
separately. Four of nine residents in that schedule sample reported
unsupported behaviour.

The static Oblivion reader now separates the texture coordinate count from
collision material flags and follows rigid bodies through hinges. At Anvil
Bay at 11 with a three-cell radius, 1,954 of 2,261 nearby references were
drawn. Of the rest, 306 were unselected and one particle fire was unsupported.
The two ships, masts and decks are visible. Scenery controllers still use
their resting pose. In Balmora, short casts against street faces and terrain
reduced the median measured low boot height for Llandras Belaal from 42.48
to 0.31 game units. A rigid boot cannot measure every foot or contact phase.

The viewer has drawn residents in Riften and Diamond City from initially
enabled actor records, their own face and equipped parts and the installed
animation skeleton. At a two-cell radius six assembled near Riften Origin
and nine near the Diamond City market. Thirty and nine enabled candidates
respectively remained unsupported. The camera follows an idle pose, with
no schedule or dialogue. Verify appearance, cloth, template groups and
ground contact over time. Eight source clips decoded through the last
frame. Walk clips have no gameplay motion owner in this viewer yet.

At Boston Common a 240-frame 1080p flight took about 60 ms per frame at
the median. Measure rendering cost again with a populated district. Two
of 282 material and palette pairs were incomplete in the installed Fallout 4
archives. The strict material check still fails. The local films are
camera studies and do not verify gameplay or rendering parity.

### Script ownership at runtime

Resolve the winning source and its owner on the player's installation.
Save the owner's state, event order, locals, pending calls and clock. Check
re-entry and a save across the same event in flat and XR. A camera never
executes quest logic to make a shot look populated.

| Source | What reads it now | Next evidence |
| --- | --- | --- |
| Fallout and Fallout 2 | The Classic runtime reads owned INT programs, map bindings, spatial triggers and supported procedures. The New Vegas builder translates selected behaviour. | Compare a map entry, dialogue branch, timed event and reload in both paths. Account for unsupported calls individually. |
| Tactics | Its mission conditions and actions belong to the squad simulation. | Trace an objective through activation, squad changes, exit and reload. |
| New Vegas, Fallout 3 and TTW | The winning plugin stack feeds the supported quest and reference script handlers. | Compare dispatch, effects and persistence of the same event on both engines. |
| King Tide | The local plugin and its NVSE files supply authored behaviour to New Vegas. | Inventory external calls and bind their supported effects to runtime owners. |
| Morrowind and Oblivion | The viewer can read compiled script containers. Oblivion schedule evaluation uses initial quest state. | Decode and run supported event blocks with explicit unresolved operations. |
| Skyrim SE and Fallout 4 VR | The source reader follows primary VMAD attachments to matching PEX headers and string tables. | Decode remaining fragments, bind objects, check event stacks and reloads. There is no Papyrus execution claim. |

The installed base masters supplied 632 Morrowind and 2,393 Oblivion
compiled programs. All 8,797 distinct classes on primary Skyrim attachments
and 1,245 in Fallout 4 resolved to readable headers. 6,988 and 3,529
attachment sections respectively had trailing data to investigate. These
counts exclude runtime-created bindings and do not establish script execution.

### Classic conversion checks

The export also writes where every plant and rock of the country stands. The builder
of the New Vegas lands does not read that yet. A version that does, and that checks a
receipt of all inputs before it resumes, is in the history of pull request 370. It was
written before the houses became interiors. It needs both games converted afresh, so it
waits until the finished towns have been played.
Tactics mission borders and the authored Florida plugin are separate sources.

The viewer uses the native tree generator with each winning Fallout
tree record, its placement seed and its own textures. At Shady Sands this
restored 322 shrubs across three shapes in the three-cell survey.

## The cast and the films of Fallout and Fallout 2

**Partial.** The private OpenNV portrait reel contains 34 readings covering
32 characters and two appearances in other scenes. Its 4,169 frames share
the same dialogue clock as the 34 source portraits. The audio check samples
the beginning, middle and end of each line. Editable Blender rigs and the
original archive frames are separate camera sources. Check the live flat
TTW footage for each reading against the same sound and actor reference.
The private diagnostic topic requests a line without advancing a quest.
Reaching each scene through ordinary gameplay remains open.

The local flat Fallout build reads back 1,095 mapped residents including
364 creatures. All 21 portrait placements have an approach candidate. The
Overseer needs a seated idle because the console blocks chair entry. The
casino desk has one clear chair entrance. Verify these poses in play.
The private flat profile now mounts both populated campaigns. The Fallout 2
plugin readback found 1,672 human and 779 creature
references. All 2,451 placements have navigation beneath them. The placement
check found four possible visitor positions per portrait for 13 readings.
Check lines of sight, conversation startup, appearance and speech in the
flat game. The native health floor changes 302 Fallout and five Fallout 2
starting health values. Test the affected combat rules separately.
The native expression check found no reversed or collapsed faces among
5,942 morph targets across 245 mesh files. It does not check likeness.

**Partial.** The 32 supplied portrait sets have skinned Blender studies,
five-angle views and a private viewer with facial controls, source comparisons and an in-engine wardrobe review.
These models are our own and go out with the others. The Master attaches at the fixed
root. A rooted plant exercises idle and attack in the rig check. Compare each
revised speaker in motion with the equipped outfit, original line and lighting.
Facial proportions, hair, some collars and expression timing remain open.
The owned speech audit distinguishes recorded lip tracks, missing tracks,
narration and orphan tracks. Playback selects a recording or the sound
envelope per line.

Everybody with recorded lines, every companion and everybody who trades is a
person of their own: one look and one voice on every map, under their real name.
Where the later games have nothing that fits, a new model is made. A recording
of the original always plays where there is one. Other lines get a voice of our
own that suits the character and imitates no actor.

Every film of both games is to be staged again in 3D, as an own staging of the same moments, with its
original voices and sound. The option to watch the original film stays, and the
original plays wherever no finished 3D one exists. Each is shown beside the
original, second by second, and light, camera, faces and body language are
worked on until somebody who does not know which is which would pick ours. **Open.**

What is placed by hand in the connected land has to tell a story that can be
read by looking: who was there and what went wrong. No scene comes twice. Each
square of both lands is photographed from above and four sides, scanned, and
judged by somebody who did not build it.

## The worlds of the three older games

The original
decides layout, places, colours and mood. The finish is that of Fallout 3 and New
Vegas. For Fallout, Fallout 2 and Tactics alike:

1. Real ground. No square of the original floor can be told from its neighbours,
   kinds of ground run into each other, and paving alone keeps its edges.
2. Layout. Each building, road and wreck stands where the original has it.
3. Known buildings are modelled one by one, beside the original drawn with its roof.
4. A second round by hand in every square: ruins, stories told by things, light, dust.
5. The land seen from 3 km up and the street seen from eye height are one place,
   with nothing that changes on the way down.

The surveys covered all 110 squares of each of the first two games, with five
directions per square. Each Tactics sector spans 24 metres. The builder reviewed
the contact sheets. Independent acceptance remains open for every square in all
three games. The preliminary checks flagged 69 and 279 possible wall gaps, 35
and 12 abrupt steps, and 8 and 17 possible unsupported objects respectively.
Resolve these against the actual meshes. Repeat affected squares after changes
to the land and buildings. Full-country unload checks now report zero leaked
nodes in both games.

### Every town, wall by wall

Counted on 28 December 2026 from the map files of both games. "Ours" is wall
that we build in the round, with doors and windows cut through. "Picture" is
wall that still is the drawing given thickness. Caves and the unlit backs of
walls are left out. Built is not the same as looked at: only the places named
under the tables have been compared with the original in the running game.

| Fallout | What it is built of | Ours | Picture | What is left |
|---|---|---|---|---|
| Shady Sands | Plastered mud brick, roof of the same plaster; hide screens | 1213 | 0 | |
| Khans, Vipers | Hide tents, a brick ruin | 190 | 178 | The hanging hides |
| Junktown | Sheet iron, boards, junk | 3114 | 4 | |
| The Hub | Brick and plaster town, sheds, rail fences | 4014 | 31 | Tents, four carved pieces, a sewer wall |
| Necropolis | Dark stone and tile, sewers | 3253 | 13 | Eight carved pieces, a sewer wall |
| Boneyard | Brick and plaster town, wire fences | 3571 | 104 | Tents, two carved pieces |
| Brotherhood | Steel bunker | 2654 | 0 | |
| Mariposa | Pressed steel panels | 3208 | 0 | |
| The Glow | Pressed steel panels | 2901 | 8 | Lift doors |
| Cathedral | Dark carved stone, vault below | 2992 | 2 | A sewer wall |
| Vaults 13 and 15 | Vault panels | 2159 | 0 | |

| Fallout 2 | What it is built of | Ours | Picture | What is left |
|---|---|---|---|---|
| Arroyo | Hide tents, stone temple | 1679 | 375 | The hanging hides |
| Klamath | Brick and plaster town, sheds | 2563 | 6 | Mine props |
| The Den | Brick and plaster town, junk | 2146 | 0 | |
| Modoc | Sheet iron, boards, rail fences | 1849 | 0 | |
| Vault City | Plastered mud brick, wire, a vault | 3752 | 125 | Tents, the broken vault wall |
| Gecko | Pressed steel panels, sheds | 3000 | 2 | The oil door |
| Redding | Brick and plaster town, mines, mud brick | 2400 | 110 | Tents, mine props |
| Broken Hills | Brick and plaster town | 2591 | 2 | The mine mouth |
| New Reno | Brick and plaster town | 8076 | 0 | |
| NCR | Plastered mud brick, yard walls with gates | 4226 | 34 | Tents, two columns |
| Vaults 13 and 15 | Vault panels, a tent camp | 4944 | 205 | The hanging hides |
| San Francisco | Riveted ship, railings, old town | 6827 | 51 | The shuttle, tents, columns |
| Navarro | Vault panels, wire, hangar | 2243 | 3 | One door |
| Military base | Pressed steel panels, wire | 4782 | 160 | Tents, the collapsed level |
| Enclave rig | Riveted grey plate, lifted doors, bays | 4043 | 4 | The president's door |
| Road encounters | All of these | 5675 | 914 | Mostly tents |

The hides of the tents already hang as cloth from their roof with their torn
edges, from the original picture. They count as picture here.

Tactics builds its houses from solid blocks, so its doors and windows are really
open. The things between the houses are now our own models, made by the scripts
in `art/tactics` and bound in `runtime/config/tactics-scenery-v1.json`. Counted
over all 116 missions, 199,785 pieces show a model of our own, none borrows one
from New Vegas any more, and 414 pieces of 179 kinds have none. Those are carved
roughly from their picture, or not shown. "Seen" means compared with the original
picture in the running game.

| Thing | Was | Now | Seen |
|---|---|---|---|
| Railway | Brown slabs beside red cactus | Track with rails and sleepers | Missions 01, 04, 07 |
| Walls of stacked sandbags | Low hedges of boulders | Bags in courses, some with wire and posts | Missions 07, 09, 19 |
| Broken asphalt and paving | Grey smears | Hard ragged edges, read from the original floor | Missions 01, 04 |
| The raiders' fence | A garden fence of bars | Rusted plates between pipes, with signs | Missions 01, 07, 16, 19 |
| Thin dead trees | Dark blobs | Bare saplings and dead trees | Missions 01, 07, 19 |
| Truck cab, garden seats, gravel pit | Nothing | Models of our own | Mission 07 |
| Stone fire lamp | Nothing | A bowl of skulls with a fire in it | Missions 01, 07 |
| Wrecked cars, burnt army car, barricades | Nothing | Models of our own | Missions 04, 09, 16 |
| Cellars | Sky and floating trees above | Earth above | Mission 07 |
| Handrails, rubble, tyres, snow trees, street lights | New Vegas models | Models of our own | Missions 04, 16, 19, 22 |
| Junk walls, pumps, power machines, laboratory | Carved from pictures, or nothing | Models of our own | Missions 06, 08, 15, 16, 21, 22, 23 |
| Tanker, bulldozer, caravan, news stand, logs | Carved from pictures, or nothing | Models of our own | Missions 03, 16, 21, Z01 |
| Straight pipes | Strings of beads | Straight pipes | Mission 22 |
| Pavements and halls | Large slabs with joints | Poured concrete with fine cracks | Missions 04, 06, Z01 |
| Plaza paving | Plain squares | Herringbone | Missions 04, 06, Z01 |
| Factory floor panels | Vault plates | The painted panels with their yellow stripes | Mission 16 |
| Trains and wagons | Carved from pictures, or nothing | Models of our own, whole and fallen over | Missions 04, 10, 12, 15, 16, 23, Z11 |
| Helicopters, cola lorries, logging trailer | Carved from pictures, or nothing | Models of our own | Missions 11, 12, 16, 21, 24 |
| Chimneys, blast furnace, cooling towers, brewing vats | Carved from pictures, or nothing | Models of our own | Missions 08, 16, 21 |
| Crashed space station, airship and bombers | Carved from pictures, or nothing | Models of our own | Missions 12, Z17 |
| Collapsed flats, memorial, subway, gun bunkers, clock gable | Carved from pictures, or nothing | Models of our own | Missions 04, 11, 12, Z01 |
| Crashed fighters and airliner, the robots' flyer | Carved from pictures, or nothing | Models of our own | Missions 11, 12, 22, Z08, Z21 |
| Oil pump, presses, purifier, coal pit | Carved from pictures, or nothing | Models of our own | Missions 12, 16, 19, Z11 |
| Log and plank piles, burnt trees, roots of the great old tree | Carved from pictures, or nothing | Models of our own | Missions 03, 06, 08, 21, Z15 |
| The fallen steel pylon, the sparking pole | Short wooden poles from New Vegas | Models of our own | Missions 06, 16, 21, Z07 |
| Storage tanks, fuel tanks, water barrels | One small tank stretched to every size | Five models of our own | Missions 01, 06, Z01, bunker 04 |
| White goods, bathtubs, freezers, sinks | Fallout 1's fridge, tub and counter | Models of our own, open, broken and stacked | Missions 04, 05, 17, 23, Junkyard |
| Control desks, terminals, great computers, tape banks | Fallout 1's consoles | Models of our own, with lit screens | Missions 21, 25, bunkers 01, 02, 04 |
| Bars, shop counters, shelves, cupboards, bookcases, desks | Fallout 1's counter, shelf and dresser | Models of our own, tidy, spilt and fallen | Missions 04, 06, 08, 17, 19 |
| Chairs, benches, beds, bedrolls, boxes, crates, baskets | Fallout 1's furniture | Models of our own | Missions 05, 06, 07, 19, 23 |
| Wooden fences, stumps, totems, wells, graves, street signs | Fallout 1's fence, stump and headstone | Models of our own | Missions 05, 06, 07, 08, 17, 22 |
| Rugs | Solid blocks 25 cm high | Woven rugs that lie flat | Missions 08, 19 |
| Panels with something on their corners | Black all over | Lit like the rest | Missions 23, 25 |
| Ground of the robots' halls | Green hills straight through the building | Halls with nothing round them | Mission 25 |
| Columns before the library | Floating lumps of steel | Fluted columns with scrolls | Mission 04 |
| Land beside a ragged mission edge | A hole one could look through | Closed | Mission 04 |
| Snow and earth on roofs | Fell through the building to the ground | Ends at the roof | Mission 22 |

Left: the 179 kinds without a model are bottling machines, billboards, a statue,
a great door, and about 160 small things such as signs, chests, sofas and
musical instruments. Only cacti, boulders, grass and crops are still shared
with Fallout 1. Wires between corner power poles are not drawn. The walls of
the robots' bunkers are flat where the original has reliefs and machinery. In
mission 22 a strip of snow from the mountain hangs down through a gap into the
robots' hall. Two notes here were wrong: the tree planters of mission 04 are
low mesh fences in the original too, and the tanks of mission 16 do have round
tops. Nobody has compared the lockers, medical beds, saloon cars and drinks
machines close up, and about 100 missions have not been photographed since
these changes.

The Tactics actor audit covers 2,593 mission placements. It found body
bindings for 2,546. The 47 unresolved placements request the same missing
mission Z27 entity. In the separate template inventory the Brain sprite is
missing. The gameplay sound check resolved 2,164 hit and 2,470 death cues.
Orders and combat in the owned probes exercise speech, reactions and jaw
release. Check visible mouth motion against the running audio clock, and
trace the unobserved actions of initially inactive robots to their triggers.

The installed Tactics play probe checked 38 fixture conditions in ten maps
and preserved all four scripted destruction targets after a reload. One
waypoint condition remains unsupported. All nine combat tutorial trials
passed. In three trials the squad completed mission one, traded at the
bunker and entered mission two with six people. These runs used 47 reloads
across the three trials. The game reported an absent `smokeGrenade.ent`.
Verify the rest of mission two and trace the rejected routes in tutorial 2c.

The Tactics grid audit checks whether its eye view starts on a floor where a
soldier can stand. Review each warning alongside the owned placement. Of 2,063
living soldiers and creatures checked at mission start, one turret in Mission
21 still intersects a solid invisible ceiling. Do not lower that ceiling or
shrink the turret without resolving the original collision rule. The scenery
table identifies 245 wall markings. In the first three missions, 21 of 22 found an
actual wall surface. Investigate missing supports and incomplete coverage.

## Two homes

The owner's decision of 27 December 2026:

| GitHub | What lives there |
| --- | --- |
| `filthy-casual-ttr` | Filthy Casuals: everything the player does or carries, flat and in the headset. Shipped in modules, each when it is proven |
| `OpenNV` | Building worlds and building the engine: the old worlds, Tactics, The Long Haul, America, all our own models, OpenNV's own runtime |

- The builder of the old worlds and The Long Haul still sits in the other project, in its `wastes` folder. It moves here with its
  history, into `worlds`, at that thread's next resting point. The old place is emptied only once the new one builds the same files.
- That builder is made of scripts our gate forbids in the product. The gate will allow them in `worlds` alone: they make mods for New
  Vegas and are never part of OpenNV's own program.
- Neither side needs the other to start. What both use is copied by a named version, never by reaching into the other folder.
- Both are public. What goes up is looked through first; nothing built from game files goes to either.

## Everything fits the lore, and whoever wants can bend it

The owner's rule of 28 December 2026: one complete pass over everything of ours, Filthy Casuals included. The pass is not there to take things
out. It gives each thing a reason to be in this world:

1. **What can make sense, does.** Each thing gets a short answer to three questions: who made it, how it came here, and how the player finds or earns it.
   Kupo's book, the pool tables, the pinball machines, Buttercup and the mutated animals all stay and all get theirs.
2. **What never can is optional,** and says so in the menu.
3. **Everything can be had without earning it.** A cheat menu gives any thing of ours straight away, also when there is a proper way to it.

**What the pass looks at,** in every feature, place, person, line, note, thing and picture: names, years, who was where, what can exist
and how it works, the tone, and whether it takes something away from a quest or a person of the game. Each finding is fits, needs a
reason, or never fits. Nothing new is released without this check.

**What counts as true.** What the player's own games say, in this order: New Vegas, then Fallout, Fallout 2 and Fallout 3, then Tactics
where the others do not say otherwise. We take nothing from Fallout 4 or 76. Where the games say nothing, as about Florida, we are free, but not against them.

**Decided so far:**

| Ours | Against the lore | How it fits |
| --- | --- | --- |
| Trucks that run on scarce gas | Oil had run out before the war, and the later cars ran on fusion cells | People on the road still say gas, out of habit. What goes in the tank is cells, the ones the game has already. They are scarce, and every shot of an energy weapon is a mile less |
| One driver in lands decades apart | Vault 13 opens in 2161, the Mojave's story is in 2281 | The Long Haul has no year. Its people notice it and do not explain it. No land's own history is changed by it |
| Coming back after death | Nobody comes back in Fallout | A machine in the vault does it, a relative of the copying of people that the game's own vaults tried. Wren says no more than that |
| The opening shows armies landing on both coasts | The war was fought in Alaska and overseas; bombs ended it on 23 October 2077 | **To be changed:** soldiers leave, the front is in the north, and then the bombs fall |
| Astr0's Funhouse | Fits: amusement halls, robots and machines of before the war | Tables show this world, no game or company of ours |
| The fighting ring | Fits: a vault that made its people settle quarrels by fist, and watched, is what Vault-Tec did for a living | The youth serum is one more of its trials. Two boxing robots are a fairground machine |
| Crazy food | Fits: the game cooks ants and geckos itself | Names stay in the world's tone |
| Mutated animals of Florida | Fits, with radiation and what the war spilled | As wild as they are |
| Stations in the towns | Goodsprings has its own people and its own quest | Only the place by the pumps is ours |

**What the pass over Filthy Casuals found,** 28 December 2026, read from its files and not checked in the game. Almost nothing says yet who made it or why it is here.
The reasons are first drafts for the owner to change.

| Ours | What is missing or wrong | Reason and way to earn it, first draft |
| --- | --- | --- |
| Kupo's Controls book | Its pages name headsets and programs of our time | The handbook of a training simulator from before the war, copied out by a wastelander called Kupo. The pages on headsets become an operator's appendix |
| Astr0's pinball table | It plays the Courier's shooting and Lanius at the Dam before they happen | Astr0 is a tinkerer in Goodsprings who builds from news on the radio. Those scenes light up only after the player lived them |
| Night Haul, the second table | Fits: built from three dead trucks by the drivers of this stop | It stands in the Funhouse |
| Pool | Tables fit. Cues that shoot light, sparks and fire have no maker | A maker's mark on each, and beating the named players as now |
| Buttercup | Parts lie in ten shops and nothing tells of them | A life-size model from a toy shop window. A flyer names the sellers. That she fits into a pocket is optional |
| Bows and crossbows | No maker | A bowyer at Coyote Run, with a note at the range |
| Tack for bighorners | "Power armor" for an animal | Plates salvaged from power armor, by a saddler in Goodsprings |
| Riding deathclaws and the like | No reason | A control collar, as the Enclave used on them. The collar is what one has to find |
| Cars and the Vertibird | No story of ours | A rebuilt wreck, for parts and Repair skill |
| Playable races | No origin | One line at the doctor's for each. A mutant or a robot born in Vault 101 can never fit: optional |
| Enclave Commander | The Mojave has only a few old remnants left | The radio is earned after their own quest |
| Robot Easy Pete | Speaks lines of a robot from a television series | Can never fit as written: optional, or new lines of our own |
| Towns of The Long Haul | Kingman and Albuquerque lie in the Legion's land, and nobody mentions the Legion. Petrol is sold | The Legion lets haulers pass for a toll. Petrol becomes cells |
| Eyebot camera | "Save colour MP4" | "Save holotape" |

**The cheat menu starts from what exists:** the sandbox rows in the headset's menu give the four parts of Buttercup, scrap and every bow. Cues, tack, armor, the
book, dishes and the tables are missing. The menu has no room left, so those rows become one that opens a page of its own. Two faults to check in the
game first: a restock of a shop may remove Buttercup's parts for good, and parts taken from the sandbox may never be used up.

**The first cheat menu runs** in the flat game (28 December 2026). A slip of paper, the "Lost and Found Slip", lies in the driver's bag and on the shelf of the
garage. Reading it opens the list: driver clothes, what the others wear, food of the house, caps, things of our other mods (Buttercup's four parts,
bows and arrows, Kupo's book, saddle and tack) and three places to be taken to. A mod that is not switched on is named as missing. Tested are the clothes, a
missing mod and the way to the vault. Still to come: vehicles, tables, dogs, Buttercup finished, the headset, and the page in the mod menu.

**The cheat menu.** A page of its own in the mod menu, and the same list inside the game for whoever has no menu mod:

- One line for each thing of ours: the pinball table, the pool table, Kupo's book, clothes, vehicles, dishes, dogs. "Give it to me" puts it into the bag
  or, when it is too big for that, on the ground in front of the player.
- **Whole or in parts.** Buttercup is the example: all her parts at once without hunting for them, or Buttercup herself, finished.
- Places too: go to the stop, open the vault's doors, all rides free.
- Taking something this way ends no quest and breaks none. Whoever later finds the proper way still gets its story, and its reward in caps in place
  of a second one of the same.
- Nothing is given unasked, and the menu never nags about cheating.

**A bonus for whoever has Kupo's headset mod: his backpack, in the flat game too.** The owner's wish of 28 December 2026: it may lead more people to that mod.
Our mod sees that it is there and then offers the backpack. Whoever does not have it uses the game's own inventory and misses nothing. How it works sits inside
the headset program; only the look of the pack is a file of its own. So the flat game needs controls of ours, and shows the pack from the player's own
copy. We pass on none of those files. The owner decided on 28 December 2026 that Kupo need not be asked for that.

**No room for a pool table: a hatch nobody noticed before.** The owner's wish of 28 December 2026. Where a bar already has a table, that one is played on. Where
there is room for one, it gets one. Everywhere else nothing is squeezed in: a hidden hatch leads down to a room of its own, made for that place.

- A room behind a hatch is a place of its own to the game, so it fits under any house, also one that stands flat on the ground.
- Each has a reason to be there and to be hidden. Under Moriarty's, a rusty back room hangs in the scaffolding below the saloon, where he runs the games
  the sheriff is not to see. No two rooms are alike in walls, lamps, cloth on the table, people or house rules.
- The hatch gives itself away to whoever looks: a draught under a rug, light between boards, a guest who goes to the back with money and comes back without.
- **Every room is made by hand and has regulars**: people with names, faces, habits and grudges, and house rules found nowhere else.
- **The tournaments are played down there.** A seat is earned by beating the regulars, the stakes fit the place, and word of a win opens the next door. The
  ladder is complete with New Vegas alone; the Capital Wasteland adds its own.

The game files say where a table already stands: 20 indoor places in New Vegas (the Prospector Saloon, Gomorrah, Vault 21, the Kings, Jacobstown and more) and
18 in the Capital Wasteland (among them the Muddy Rudder, Dukov's Place, Tenpenny Tower, Evergreen Mills and Paradise Falls). Those are played on as they are. The
Tops, the Ultra-Luxe and the Vikki and Vance look big enough for a table on the floor; still to be seen on the spot. **Five are left for a hatch.** First ideas:

| Bar | The room below |
| --- | --- |
| Moriarty's, Megaton | Rusty plates hung in the scaffolding, with the town's bomb in view through the gaps. He writes down who owes him, and plays for that |
| The Ninth Circle, Underworld | A walled-up piece of subway. Two ghouls have been at the same game since before the war, and nobody may touch their balls |
| The clubhouse, Big Town | A den the kids dug, the table made of doors, the balls painted stones. Who loses stands guard tonight |
| The Atomic Wrangler, Freeside | The Garrets' counting cellar, lit by bulbs off the old sign. Debts are played for here, other people's too |
| The Big Horn, Boulder City | A cellar the battle buried and somebody dug free. The cues belonged to soldiers who fell there. Whoever plays with one says the name first |

- Moriarty's and the rest of the Capital Wasteland need Tale of Two Wastelands. The cheat menu opens every hatch.
- **Still missing: pool without a headset.** The game of pool is played in the headset today, and has no earned seats or house rules yet. The rooms wait for that.
- **What a room needs for it:** 435 by 315 units of level floor around the table, at least 345 by 235, a way to walk all around, and headroom for a cue. The regulars are
  grown people or ghouls of ordinary size.

**Optional is only what can never fit.** It is listed after the pass, each piece with its own switch, and each says whether it can be switched at any time or
only for a new game. Switching off takes nothing out of a save that is already there: things in the bag stay, and quests begun can
be finished.

## A proper New Vegas mod

What players expect of any good mod, checked before each release:

| Point | Rule | On 27 December 2026 |
| --- | --- | --- |
| Mod Organizer 2 | One folder for each mod, switched on and off with a tick. Nothing is ever written into the game's folder | The builder does this. Final builds not yet tried in the owner's organizer |
| MCM, the menu of settings | Our settings stand there when MCM is installed. Without it everything runs with sensible values | Missing. No mod of ours has such a menu |
| Requirements | xNVSE and JIP LN NVSE, named on the page and checked at start with a plain message | In the guide; a check at start is open |
| Load order | Works where the usual sorting puts it. No changes to records of the game that other mods also change, or a small patch | Open: list every such change |
| Master flag | Large lands with people and paths are safer as master files (`.esm`): paths and faces are known to fail otherwise | All three are plain `.esp`. Try both and compare |
| Archives | Models, pictures and sounds packed in `.bsa`, for speed and to keep the folder clean | Fallout has them; the last Fallout 2 build had loose files |
| Saves | Can be added to a running game. The page says plainly whether it can be taken out again | Adding is untested |
| Other mods | Runs with the common base of fixes most players use | Untested |
| Errors | Loads in xEdit with no errors and no accidental edits | Untested |
| The page | What it is, requirements, install steps, known faults, credits, pictures of real play | Nothing written |

First settings for the menu: how hard the haul is hunted, how fast loads spoil, fuel on or off, subtitles for the old voices, and a
button that brings a stuck player back to the last hub.

## Which games a player needs

The owner's rule of 30 December 2026. **Tale of Two Wastelands is always required for our mods.** That means New Vegas and Fallout 3 with their add-ons.
It replaces the earlier rule that plain New Vegas was enough. Fallout 1, 2 and Tactics stay optional and use the player's own copies.
Each combination has to work flat and in the headset, and each gets its own check before we say that it does.

| The player owns | How it runs | In the headset |
| --- | --- | --- |
| New Vegas and Fallout 3, joined by Tale of Two Wastelands | Everything of ours | Selected private flat and stereo simulator tests only. Full journeys and headset acceptance remain open |
| The same, and Fallout 1, 2 or Tactics | Those lands are built on the player's own PC and run in the same game | To be proven, each by itself |

A run in plain New Vegas is a diagnostic now. It counts for nothing until TTW repeats it. The headset mod is Kupo's: what we change or
pass on of it needs his consent.

## One setup to test in, flat or VR

The owner tests everything in one profile of Mod Organizer 2, named OpenNV: Tale of Two Wastelands, all worlds, The Long Haul and
Filthy Casuals. Ticking Kupo's newest VR mod is the only step into the headset, unticking it the only step back.

- His mod brings no plugin file of its own, so the load order stays the same and one set of saves can serve both. Its
  distant land is a mod of its own and stays on in both.
- Our worlds come straight from the current build, so the profile always has the newest one.
- One character goes everywhere: Mojave, Capital, both old worlds and The Long Haul, there and back, without a new game.

| Check | Current evidence |
| --- | --- |
| Profile made beside the older ones; every file and what it needs is there, in order | Checked |
| It starts flat | The isolated TTW test starts with the combined mod. Verify the full profile separately. |
| Save flat, enable VR, load and save, then disable VR and load flat again | A private TTW diagnostic passed in three fresh processes with TTWVR 1.3.1 and a simulated headset. It checked plugin order, the save and cosave pair, location, health, level, one quest stage and base inventory counts. Ordinary play and a physical headset remain open. |
| The same from each world | Open |
| The newest VR version taken in without touching ours | Open |

Saves hold only while the plugin files keep their names and order. The new name of The Long Haul breaks older test saves once,
so real play starts after it.

## The Filthy Casuals features

The owner's decision of 27 December 2026: what is made for the headset stays there, fitted to Kupo's VR work. Whatever is not about
hands or headset works flat too. This sort covers every choice of the 1.3.1 installer and was made from its list and the
source. **Nothing of it has been tried flat.** Our program parts stay off without the VR program, so whatever leans on one
needs that part to start flat as well.

**Flat first.** Not about hands at all:

| What | What flat still needs |
| --- | --- |
| Playable races: ghouls, super mutants, robots, 18 looks | Chosen once, at the start of a game, on the Reflectron or Fallout 3's Gene Projector, and never changed after. The change on the wrist menu goes, in the headset too. Our looks in the game's own menu, mutant kit and loot and robot repair hang on our program part, which has to start flat. First-person arms and armour have to be seen flat |
| Empty bottles, glass and its breaking | The program part started flat |
| Saloon recipes | Nothing known: a plugin file alone |
| Easy Pete the robot | His program part started flat |
| Friends and dogs as passengers in cars | The program part started flat. The cars themselves are a flat mod already |
| The Long Haul, old worlds, cutscenes, the old Pip-Boy | Made for both from the start |

**Flat later.** The idea works flat, the controls have to be made: riding creatures, settlements with city plans, recruits and troop
orders, pool guests and nine-ball, the eyebot camera, bows, the head lamp, Dead Ringers.

**Headset only.** Both wheels, mouth use, holster previews, fingers, seated height, grip pressure, walking stick response,
controller profiles, panels beside the speaker, reload switch and reload lessons, the physical cockpit and steering wheel.

- Settings that live on the wrist menu get a second home in MCM, so flat players reach them.
- Races, the mechanical horse and the motorcycle are reshaped from the game's own models. They are never shared as files; the
  builder has to make them on the player's PC, and that part of it does not exist yet.
- No feature may depend on a named land, so that it works in each new world.

## Where a character comes from

[The story](../worlds/docs/story.md) describes the stop, roads and first arrivals. Follow the campaign boundaries and the first-hour decisions for the playable sequence.

The driver can skip the opening and must sign a license before picking a first destination. The [first-hour decisions](../worlds/docs/first-hour.md#the-order-of-it-as-the-owner-wants-it) govern the sequence. The origin determines the first arrival only.

| Origin | Beginning | Offered when |
| --- | --- | --- |
| The Mojave | New Vegas's own: shot, buried, woken in Goodsprings | Always |
| The Capital Wasteland | Fallout 3's own: born and raised in Vault 101 | Tale of Two Wastelands is installed |
| Vault 13 | Fallout's own: sent out for a water chip | That world is installed |
| Arroyo | Fallout 2's own: the Temple of Trials | That world is installed |
| The Brotherhood of the Midwest | Tactics' own first missions | That world is installed |
| King Tide | A storm takes the truck and the driver wakes with a squad in Florida | New Vegas and King Tide |

The same squad travels through Tactics, King Tide and our roads. Keep its equipment, health and state in the save. In solo campaigns the crew waits outside the protected story. Any later cross-campaign companion option requires separate checks for six people, doorways, small rooms, fast travel and local companions.

**New in The Long Haul** starts with the skippable map intro at the vault under a roadside stop. The license machine comes next. Once the driver sets out, the way back has to be earned. The stop has a rusted pole with THE LONG HAUL in failing neon, a truck out front, a counter and junk with stories behind it. The vault is below. The design needs the base game alone and must work with and without Tale of Two Wastelands, flat and in the headset.

- **The map room.** In the middle our map of America as real land in miniature, and it lives: trucks crawl along the ways, lamps burn
  where people hold out. Over it burns the sign "OpenNV by Filthy Casuals". The great gear
  door leads out.
- **The map shows how far each story has come, and how it ended.** The owner's wish of 28 December 2026, after the opening of Game of Thrones: whoever
  comes in sees at a glance what is done.
  - A land nobody has been to lies low and plain. **Each beat of its story winds one more piece up out of the table.** In the Mojave: Goodsprings, Primm,
    Novac, the Strip, then the Dam. A town that was lost sinks and goes dark.
  - Whoever comes back sees **what changed since the last visit** play through once. Then the map stands still where the story is now.
    So one can stop in the middle, play another land and find the first one as it was.
  - **At its end the land keeps the ending it got.** The Mojave has four: the NCR, Mr. House, the Legion, and a free Vegas with Yes Man. Its towns and tribes show
    what became of them. Fallout and Fallout 2 end town by town, Tactics by what was done about its last enemy, Fallout 3 by the purifier and what follows it.
  - The beats are the steps of the game's own quests, so there is nothing to keep twice. An ending is the exception: New Vegas stops at its film and goes
    back to before the last battle. So we write the ending down for that character when it comes, and bring the player back to the vault.
- **The first way to a land goes wrong, and that is how its story begins.** The owner's wish of 28 December 2026. Whoever drives to a land for the first time
  has an accident on the way, a different one for each, and wakes where that game begins. After that the road is open both ways.
  There are many ways to be taken off the road, never the same twice in a row, and **each leads into how that game really begins**. The plain ones can
  happen to anybody. The strange ones are rare, and the rule for whoever took Wild Wasteland. First ideas:

  | Land | Its own beginning | Ways to get there |
  | --- | --- | --- |
  | The Mojave | Shot and buried at Goodsprings | A saucer lets go over the graveyard in the middle of Benny's deal; the hitchhiker works for him; the Boomers hit the rig, and he finds what is left |
  | The Capital Wasteland | Born in Vault 101 | Death on the road: the white light, the saucer's or the last one, turns into the lamp over the birth |
  | Vault 13 | Sent out for a water chip | Tunnelers pull the road down, and one wakes in the vault's sick bay; a blast ridden out in a fridge, which opens inside the mountain |
  | Arroyo | The Temple of Trials | A pelican as big as a bus drops its catch in a nest on the temple; the tribe takes it for a sign, and wants proof |
  | The Brotherhood of the Midwest | A recruit under fire | An airship hooks the truck in a storm; the damage is worked off |
  | Florida | The flooded city | A hurricane carries the rig out to sea; a gator pulls somebody off the bridge |

  **The factions take people too.** A Brotherhood patrol wants the rig for its technology and marches the driver to its bunker, a natural way to the Midwest. A
  Vertibird drops out of the clouds, hooks the truck and flies off with the driver in the cab, until the cable snaps or somebody shoots it down; the
  emblem on its side hints at the land it goes to. Legion slavers block the road, super mutants want somebody for the vats, the NCR
  drafts at a checkpoint. Each of them remembers it when the player meets them again.

  **Being taken is played, not watched.** The model is the pelican: its chicks take the driver for one of their own. One wears feathers, squawks when
  it is time, swallows what the mother brings, and gets away by "learning to fly", which ends in Arroyo.

  **Few, good and never the same twice.** The owner's rule of 28 December 2026: nothing boring, nothing padded, nothing that smells of a machine. Each accident is
  written by hand, with its own joke, people and way out. What changes from life to life is which one comes, who is in it and how it goes; the
  same one never comes twice running. Six are made first, one for each land above. Everything else here is an idea and is only built if it is as good as those. A
  line that could stand in any game is cut.

  On any road: a town that is gone in the morning, and the truck with it; a station that says in one's own voice where to turn off; one's own truck coming the
  other way; a two-headed bear that drives off with the player in the trailer; three days lost after Skillet's Dare; red gas at a rest stop and a collar
  on waking; a satellite of Big MT that beams one away in the middle of a sentence; a town full of Garys that votes on who stays. Robbers, slavers, a
  patrol, a sandstorm and a washed-out bridge are the plain ones. What needs an add-on's own creatures happens only to whoever has that add-on.
- **Built from the game's own vault pieces.** The owner's decision of 27 December 2026. Walls, doors, pipes, lamps and furniture are the
  ones New Vegas already has on the player's PC. The mod only names them and holds none of their files. We make what
  has to be ours: the living map and its table, the two signs, and what later rooms need and the game lacks.
- **The opening.** One grand opening, the same for everybody: how The Long Haul began. The section "How it starts" has it. It ends on
  the map in this room, can be skipped, and can be seen again here. In the headset the scene moves and the player does not.
- **Picking.** A new game picks its origin on the map. The ways can be seen and not picked. Continue, Load, Settings and
  Quit are the game's own. Lands that are not installed are there but dark.
- **The way back is earned once, then it is fast travel.** The owner's rules of 27 December 2026. Continue and Load go to where the
  character was, never through the vault. The first time one has to drive there and walk in. From then on THE LONG HAUL stands on
  the map of every land and can be travelled to from everywhere, under the game's own rules for fast travel. The map in the vault shows the
  life so far: lands visited are lit, hauls made are drawn, and from there one picks the next way.
- **The stop is a quaint little gas station.** The owner's wish of 28 December 2026. Above ground it looks small, old and cared for, and
  nothing about it says what lies below. The way back to it is tenuous: found from hints, notes and the road itself, not from a marker
  that was there all along.
- **It is a place to hang out.** Whoever found the way back can sit down at the map and play the game from the game box, or go over to
  the Funhouse. In multiplayer, everybody who has found The Long Haul in their own game can meet here and play together.
- **Astr0's Funhouse has its own room here:** a good number of pinball tables and arcade machines, all of them playable, all of them
  machines that somebody in this world could have built, found or kept running. It begins with the pinball table that exists already.
- **A fighting ring with two games.** The owner's wish of 28 December 2026. Everything in it has names of our own: no name, look, call or
  sound comes from the fighting games, the toy or the film-like game that gave the idea. All names here are first drafts.
  - *Conflict Resolution* is the one-on-one fight. The vault below the stop had a room where its people had to settle quarrels by fist
    while a committee watched through a long window. The room is hardly wider than one person, so the two can only go left and right,
    jump and duck, and the picture comes from the side, through that window. Hits are counted. Moves are short runs of keys: the ones the game
    teaches already (Ranger Takedown, Khan Trick, Legion Assault, Scribe Counter), and a few of our own.
  - *How a fight ends.* The loser sways on the spot, and the vault's polite loudspeaker asks the winner to conclude the matter. Whoever enters the
    right keys in time gets an ending; everybody else just knocks the loser over. There are three kinds. A brutal one, close
    up, which no two fighters share. *Second Childhood*: the winner pulls a lever, a spray of the vault's youth serum comes down, and a baby in much too big
    clothes sits there and cries. Nothing else ever happens to the baby, and the serum wears off. And *the Apology*: the
    committee's favourite, in which the two make up in a way that is worse than the beating.
  - *Comic words.* A really big hit throws its word into the room, BAM, as letters that stand in the air, crack and fall down. Only big hits do,
    or it gets old within a minute.
  - *Tin Tempers* is the game for a quick round: two old boxing robots on a small stand, one lever for each fist, until one head
    pops off its spring. It stands in the Funhouse.
  - *Few and good.* Four fighters first, each with a head, clothes, a way of fighting, a temper and endings of their own, written by hand. One
    fights for a place at the table, caps and moves; losing costs caps and pride, never the one life. The cheat menu gives every fighter, move and ending.
  - *To be proven first, one after the other:* two people held on one line with the picture from the side, in plain New Vegas; runs of keys that
    set off the game's own moves; one ending of each kind.
  - *Flat and in the headset, both games whole.* The flat screen comes first: every move, ending and comic word works with keyboard, mouse and
    gamepad and is tested that way in the game. In the headset one stands in the narrow room oneself and uses one's own fists.
    Two players against each other come with multiplayer.
- **A diner serves crazy food.** It has a cook, a counter and a menu of dishes made from what this world has to eat, strange ones too. They
  are real food of the game, with real effects.
- **People live here.** Companions can be sent to the stop from anywhere, as the game sends them to the Lucky 38. They live here, sleep here
  and can be fetched again. There are large rooms for it below: homes, barracks, a mess and enough beds for everyone, also for the six of a
  squad from the Brotherhood of the Midwest.
- **The player has a room of their own, and it looks like where they came from.** It is one room with one door, furnished by the origin that
  was picked: Vault 101, the Mojave, Vault 13, Arroyo, the Brotherhood. Another origin gives another look in the same place. The bed, the
  chests and what the player puts there work the same in all of them. Behind the crew's door it stands in the flat game for the Mojave and for
  Vault 101, and the cheat menu changes the look. The other three follow with their beginnings. Not yet there: a floor that companions can
  walk on, and the game's own check in the headset.
- **Whoever acts has a face and clothes of their own.** The owner's rule of 28 December 2026, for all our lands and mods: everybody with a part or a
  voice gets a new head and an outfit made for them, and nobody looks like somebody known from the games. No placeholders. People in the background may be ordinary people of
  the game. First in line: the cook, the shopkeeper, the two drivers and the two guests of the stop.
- **What runs at the stop,** tested in the flat game with New Vegas alone on 28 December 2026: the station, the diner and the yard; the hatch and ladder to the
  vault; the player's own room; six people and a dog who walk, sit and answer in voices of their own, each with a face and clothes made for them; the diner's and the garage's shop,
  which open when somebody asks; lamps after dark; the truck and our sign by the pumps in Goodsprings, where Dot waits and drives the player to the
  stop; Tully, who drives back; and the cheat menu below. Still open: whether Ringo's quest stays undisturbed, and all of it in the headset.
- **It is a living place.** Guests come and go, eat, play, quarrel and sleep by the hour of the day. All kinds of incidents happen in it and on
  the road around it, some to join, some only to watch, and they do not wait for the player.
- **The way out of every land is a truck stop.** The owner's rule of 28 December 2026. Every town with a way out has a station: one that
  stands there already, or a new small one put together from the same pieces. The same thing looks the same everywhere: the sign by the road, the
  pumps, somebody who knows the way. The people and quests of the game keep their houses. In Goodsprings Ringo hides in the station, so ours
  is only the place outside by the pumps, and if that gets in the way of his quest, a small stop of its own goes up down the road. Then one for
  each beginning: near Springvale for Vault 101, and one each for Vault 13, Arroyo and the Brotherhood.
- **First the station, then the road.** The player finds the way to the station on foot, through the land as the game made it. Hitching and renting
  are only possible there, at the road. Picking up hitchhikers begins once the player drives on The Long Haul.
- **There are three ways to leave from a station, and one from anywhere.**
  - **Ride with a driver.** It costs caps or a favour, or nothing but nerve.
  - **Rent a car.** It costs a deposit and fuel, and it has to be brought back to some station.
  - **Take a car of one's own,** for whoever has one. It is where it was left.
  - **Walk.** It needs no station and nobody's leave: one just takes off on foot. Whoever wants to can walk the whole Long Haul. It is free, slow, the
    hardest and the most dangerous way, and it has its own encounters, camps and finds that nobody sees from a car.
- **Hitching a ride is a gamble, both ways.** A driver who stops may be good company, with stories, a tip or work. Another robs the player, or
  drives to somewhere nobody asked for. A player at the wheel can pick up people by the road and does not know either whom they let in. There are signs for
  those who look: what somebody says, wears and has on the seat. What happened is remembered, and the same people can be met again.
- **There are more truck stops along The Long Haul.** The owner's wish of 28 December 2026. Ours over the vault is the first. Others lie along the
  ways between the lands, each with its own look, its own people and its own trouble. Drivers, traders, families and drifters travel
  from one to the next, so a face met at one stop turns up at another.
- **The stops are where the work comes from.** People who come in bring news, letters, loads to haul, somebody to take along or somebody to look
  for. What was done for them is remembered at the next stop. These are real quests of the game, with notes and markers.
- **Our stop has a shop.** Somebody behind the counter buys and sells: fuel, parts, food, ammunition and what the drivers bring in. What is on
  the shelf changes with who came by.
- **Going home is free, going out is not** (first draft). A land never reached costs fuel and the dangers of the road. One already
  reached can be travelled to straight from the vault.
- **It grows with what is brought home.** Sealed doors open one by one: the truck needs a garage, the dogs a kennel, the crew a
  room, and each brings something to do: mend the rig, train the dogs, take a load, play, sleep. What was brought stays there.

- **Everybody plays the beginning.** We make no beginnings of our own and skip none: each is the one its game has.
- **Then they can go anywhere.** Each land has a way onto The Long Haul that can be found soon after its beginning.
- **The Long Haul is never an origin.** It is what lies between the lands, met only by travelling. It does not wait until a
  character is ready: somebody fresh can try it and will feel it.
- Race is chosen in that same beginning, once. The main story of another land starts when the character gets there.

**How a new game gets there.** On New the game runs the quest that its setting `SCharGenQuest` names. In New Vegas its first stage plays
the film and moves the player to Doc Mitchell's house. Our quest takes that place and leads to the vault. When the Mojave is picked,
the quest that stood there before is started as if nothing had happened. So no quest of the game is changed, and other mods that
change them keep working. Shown in New Vegas so far: walking into our room straight from the start menu, at 60 frames a second and without
a fault. Not yet shown: the same through New, and with Tale of Two Wastelands.

Still to be shown: the vault as the first thing after New, before a beginning is chosen; reaching it again by road, as an ordinary
place that the save remembers; fast travel to it from another land, which the game's own map does not offer between lands; that it holds only what is installed; starting Tale of Two Wastelands in the Mojave from it; making a character in
the beginnings of the three older games; and one save that holds several main stories.

## What New Vegas can carry, and what waits for OpenNV

Everything is made for New Vegas first. Only what a trial shows to be impossible there waits for OpenNV's own program. Expectations
are marked as such; a trial replaces them.

| Part | In New Vegas | In OpenNV's own program |
| --- | --- | --- |
| Lands of Fallout and Fallout 2 | Seen loading with Tale of Two Wastelands; plain New Vegas under test | Play in part |
| Tactics as one land | Three separate New Vegas missions use the shared squad. The continuous country remains open. | Two districts have surveyed ground and roads. Campaign traversal remains open. |
| America as many lands with the road between | Shown small: gates and a first road work | Expected |
| Origin stories | Expected; the start itself is unproven | Expected, without limits |
| Map that picks the origin | The vault with the living map, first thing after New: being built. A picture with places to pick is the fallback | Living map |
| Races, people, voices, quests | Shown in part | Expected; the original quests run in part |
| One truck with crew, dog and load | Cars and passengers shown in the headset, not flat | Expected |
| Trailer, shooting from a moving truck, enemies that drive | Doubtful until each is tried | Expected, all to be made |
| Hundreds of people at once, a whole country in view | No: the old program runs out of memory | Expected, to be measured |

## America, square by square

### Dangerous crossings

**Player promise.** The road is an original wasteland survival game. A driver takes a job with a visible risk, sees danger early enough to act and has to live with the cost of the way home. No vehicle buys safe passage. Only the origin and its first wake-up are fixed. A trip can go wrong without taking away control or rewriting a campaign.

**Proposed first job.** Carry drinking water from the Mojave toward the stop outside St. Louis. At dispatch choose a heavy full tank or space for spares. A lookout's abandoned vehicle faces the wrong way. Farther on, the water tower is lit but the approach has no queue. A crew has closed the straight road and is following the tanker. The driver can force the gate at the risk of a leak, give up part of the water for passage or turn into a wash and find the service road on foot. A return to the fork costs fuel and gives the crew time to catch up. Measure the surviving water at the hub. A full load restores the pump. A short load keeps the clinic open for the night. Losing the tanker fails the contract and leaves the next departure possible. These outcomes affect our hub only.

| Crossing | What warns the player | What can go wrong | Recovery and lasting cost |
| --- | --- | --- | --- |
| Truck, car, bus | An idle tow rig, cut guardrail, fresh tracks leaving the road, a second set of lights in the mirror | A pursuing vehicle overtakes, a crew tries to board, a bridge deck fails or a misleading detour ends in a quarry. A loaded bus needs more room to brake. | Lose weight, brake, reverse, put an ally at the wheel, defend from cover or walk a bypass. Keep the fuel used, cargo lost, puncture, injuries and elapsed time. |
| Rail | The points face the wrong way, a lamp signal disagrees with the board, another engine sounds beyond the cut | A competing consist takes the main line, a boarding crew uncouples a car, a siding runs to a buffer or the track is out. | Stop short, throw the switch by hand, defend the cab, reverse clear of the junction or leave a wagon. Reconnect only to stock physically present. Save switch, block occupancy and consist order. |
| Water | A missing channel mark, wake behind the reeds, a slack patch in the current, a drawbridge left down | A fast skiff herds the driver toward a net while a larger boat blocks the deep draft route. An inviting fork ends in a pond. A shoal or submerged car can strand the hull. | Read depth, swing wide, back down the channel, beach and scout, take a dock route or surrender the tow. Water depth, draft, motor damage and pursuers govern the escape. |
| Air | A fuel gauge falls too fast, the wind shifts, smoke covers a strip, another patched aircraft climbs out of the valley | A lightly loaded salvage aircraft can barely clear a ridge. A hit causes a power loss. An occupied strip, cable or interception can close the direct route. | Choose fuel versus payload, turn back, divert, drop the load or glide to a rough landing. Continue on foot or arrange recovery. Test takeoff, low-speed loss of lift, damage, controllable descent, touchdown, dismount and reload. |
| Foot and mount | Spoor, distant gunfire, waterlines, scavenger signs | A gully cuts off a shortcut. Armed scouts patrol the verge. Deep water or a steep bank blocks an animal. | Scout from cover, retreat, lead the animal, use another crossing or wait. Keep fatigue, supplies, injuries and time. No walking on water. |

Build a physical fork, a wrong way with a visible end and an exit under player control before adding another stretch. Keep the route, the crew's intent, the warning, the pursuit and the outcome in the save. Use the same incident when reloading a fork. Vary the next contract by region, time, load and earlier choices. A warning is not a compulsory firefight. A visible alternative can be risky. There must always be a way to retreat, abandon the job or return with less.

**Test every crossing twice.** On one run take the warning and get through. On another miss it, get trapped, save, reload, back out and return at a real cost. Holding forward alone must fail at a closed crossing. Require an actual opponent with position, a vehicle or a place to stand, sight, damage and an escape path. Test a successful hijack and a thwarted one. A parked blockade cannot count as an oncoming train or a moving pursuit.

### What to drive

**Project-wide art direction.** For every common object, building, piece of equipment and vehicle, look first in the player's New Vegas and Fallout 3 files. Match the original gameplay function, scale, silhouette, surface, detail, wear, collision, sound and distant view. Use a complete suitable record when available. Otherwise reuse identifiable parts with their native UVs, textures and materials. Keep optional packs optional, with provenance and a base-game alternative. No extracted game or mod assets go into source control, public packages or a required cache.

**Where the original is 2D.** Preserve the identity, layout and silhouette of Fallout, Fallout 2 and Tactics locations, cast and story objects. A unique object with no faithful 3D equivalent is a reconstruction. Compare it with the original reference and look for appropriate New Vegas or Fallout 3 components within it. A familiar utility prop beside it still goes through the normal reuse check. Do not replace a distinctive classic scene with a convenient generic substitute.

**Before making a new part.** Record the missing function or the visual mismatch, the closest owned alternatives and why they fail. Use Blender last, for the missing geometry only, with appropriate native materials. Recheck the result in the game beside its sources at arm's length and across the road, at noon and night, close and distant, flat and in the headset. Generated studies communicate an idea. The installed world decides whether it belongs.

**The parts catalog.** Keep a searchable inventory of archive paths, record identities, material paths and measured part bounds. The recipe names each component, its owner, coordinate system, scale, anchor and moving joint. Build private assemblies from the installed data. The engine places the finished assembly at its reference and animates its named joints. A visual join cannot stand in for weight, suspension travel, clearance, camera, collision, steering or seat tests. A stock wreck is evidence for how the vehicle looks. It still needs every working component.


| Family | First comparison | Before the driver can take it |
| --- | --- | --- |
| Road | The installed Uhmatt Drivable Cars 8b pack includes a Corvega, pickup, Roadster, van and trucks. Compare native New Vegas vehicles, the complete project Fleet 77 and the pack. | Confirm actual rig, controls and license to use locally. The pack is outside this driving test profile. Fit the complete body, suspension and seated driver. Compare contact at all four wheels, slopes, turns and braking. Test a second distinct vehicle and a working bus. |
| Rail | New Vegas has locomotive and boxcar records. TTW has Union A&P Station, the Capital terminal, engines, passenger cars and power and travel quests. | Keep the original train working. Offer a clearly separate optional freight departure at the perimeter when eligible. No free unlock, replaced train or bypass of an unpaid fare. Verify ordinary TTW travel before and after. Test visible trailing cars on curves, coupling, reversing and switching. |
| Sea | Keep the working King Tide airboat as the hull reference. Inspect the owned small boat, larger boat and barge records. | Distinguish a fast shallow skiff, a hauler and pursuing craft. Match the waterline, crew stance, fan and rudder. Anchor foam to the water, fade it with distance and speed and compare turns and stopping against native water. |
| Air | Inspect the small prop plane, B-29 parts, wrecks, motorcycle chassis and working engine parts. Keep quest aircraft, including Vertibirds, intact. | Start with an original open-frame gyroplane. Exposed seat, a rear propeller, unpowered overhead rotor and landing wheels. Needs forward travel and clear ground. Trade range for a second seat or cargo. The complete Kestrel measures the old route only. |

### Matching the squad campaigns

Use two independent measurements. The campaign frame sets the room for travel. The connected ground, water routes, elevations and objectives determine what a squad can actually do. Match the amount of usable play as well as the outer extent. Counting ocean, background terrain, repeated trips or a second camera angle cannot close the gap.

| Level | Tactics | King Tide |
| --- | --- | --- |
| Country | The war room locates the Midwest and the road to D8. The arch is an oversized marker. | F9 Panhandle, F10 Jacksonville and the launch pads, G9 Tampa and the Gulf, G10 Glades and Miami, H10 Keys. The Keys on the through route and their own story district are separate deliverables. |
| Campaign | The exported province spans 4,875 × 2,550 chart units at 3 m each. Its 14.625 × 7.650 km bounds contain 111.88125 km². A chart is not continuous playable ground. | Proposed 7.650 × 14.625 km, the same frame turned north to south. The inland fork, Atlantic route, docks and Keys must link without requiring a single loaded world. |
| District | St. Louis and Brahmin Wood each have a 1.536 km square OpenNV survey. Mission 09 measures about 196 × 261 m inside the St. Louis district. The truck stop has a reserved 117 m lot on the fringe. | Use one comparably detailed district as the first target. Keep the Glades and Miami. Expand dry routes through the pump works, waterfront and connected hotel interiors with flooded ways around them. Count the wet and dry routes separately. |
| Measured floor | The three New Vegas maps contain about 34,314 m², 39,527 m² and 66,228 m² of projected navigation floor. Combined 140,069 m². | The Glades have 51,773 m² and Miami has 788 m². Combined 52,561 m², about 37.5% of the current Tactics sample. Add about 87,508 m² to match that sample, then recalculate as both grow. |

Run the module `worlds.tests.compare_squad_maps` with `<FCTactics.esp> <KingTide.esp> <world/province.json>` on the selected private builds. The measure counts stacked floors separately and verifies reciprocal navigation links. Record the largest connected area, routes from entry to objectives and extraction, time on foot and by boat, optional spaces, retreats and squad path failures. Play both directions with the same squad and comparable equipment. Only traversed, useful ground earns approval. Keep new Tactics content outside original mission triggers even where the national map overlaps.

### Route times and evidence

**Driving the salvage fleet.** New Vegas Drivables 1.1.1 is the only vehicle controller in the optional car add-on. The departure board checks for the add-on before calling its scripts. The private flat test disables provider traffic and world placements and supplies a key, caps and a weapon. The player selected the Jackrabbit, walked to the door, boarded with an NVSE Activate tap, changed to the cab and drove three cells on the provider's controls. A roadside save and reload restored the same parked pickup, inventory, fuel, condition and trip clock. Saving while mounted, physical controls and headset play still need proof.

At the board, the paid medicine trip reduced the driver's balance from 117 to 77 caps, loaded three doses, kept the interceptor disabled and stopped beyond the gate. This is a separate private test with a supplied key, weapon and funds. The unpaid run stopped at a telemetry compile error before moving. Verify the live pursuit and the single 80-cap payment at the tire stop before treating this as a working delivery. The same driver must still be able to decline the job.

The Needleback operator stages the start, then follows the road with steering, throttle and brake input. It crossed Rustwater on a run through eight cells in 34.38 seconds at up to 20.48 m/s and stopped at full condition. The test averaged 58.4 fps with recording off and 52.6 fps while filming. All wheels passed a separate bridge test across 1,219 ticks. Static mount and tire sweeps cover 384 stripped recipes and 18,900 pickup recipes. The revised camera positions clear the static sweep. Check the wheel in motion after pulling the seat back and setting the private flat near plane to 12. Some command-spawned cold vehicles can still lose their parked pose.

**Terrain and water.** Use the isolated `road-stage` road and matching horizon with `FC_ROAD_STAGE=1`. The 3,174 cells include 936 wet exteriors and 11,356 fixed references. Shared edges match. All 1,842 water-bearing terrain meshes among 4,074 tiles matched the generated geometry at levels 4, 8 and 16. The road clears 6,688,190 sampled pavement points. Fixed cameras still show soft terrain bands, and the moving shoulder shows brightness reversals. Do not sign off foliage, road surfaces or all draw distances.

The highway water uses a Fresnel value of 0.95 with native depth and displacement enabled. On the same 738 × 218 Hatteras crop, the submitted dashed line supported 226 of 738 columns at a six-level bright threshold. The rebuilt capture has zero bright or dark hits there. A private launch at Canaveral turned and braked after 249.5 m across five cells with damage enabled and visible wake. After the southern seabed change, four stationary views show water past the Keys pier. The landing gap, mirror-like surface and angular distant trees need work. Recheck the whole trip in motion, including the south end. No headset claim.

**Film coverage.** The local 67-second film labels 19 shots across builds, including diagnostic Tactics flyovers and separate OpenNV views. The eight-plugin inspection has 22,032 LAND records, 128 rooms and four other exterior overrides with 42,467 shared edges. Those counts include earlier regional builds and omit most retail cells. The offline guide shows 51 fixed views across 33 camera cells, a local reel index and eight motion overlays. Its two sheets precede the last seabed and cab adjustments. The independent Hatteras and south-facing Keys images are from the rebuilt coast. No reel census or static grid is a playthrough. The timetable below measures guided travel only.


The optional New Vegas through road joins eight surveys on one continuous grade,
then follows the Atlantic to the Keys. At the south apron press Use for departures,
elapsed times to each waypoint and the expected time on the driver's clock.
Distances measure the travel axis. Steering adds lateral travel.

| Service | Route | Axis | At full power | At 30x | Private flat evidence |
| --- | --- | ---: | ---: | ---: | --- |
| Fleet 77 | Sandy Valley to Capital Terminal | 21.59 km | 13m 39s | 6h 50m | Reached the end in 819.8s. The full return after the clock fix is open. |
| Jackrabbit | Sandy Valley to Capital Terminal | 21.59 km | 9m 28s | 4h 44m | Crossed the Colorado line in 65.35s. The exterior view lost the driver. Full trip pending. |
| Pioneer coach | Sandy Valley to Capital Terminal | 21.59 km | 17m 40s | 8h 50m | A short drive crossed 15 sampled cells and braked. Full time is an estimate. |
| Night Mail | Sandy Valley to Capital Terminal | 21.59 km | 7m 14s | 3h 37m | All eight regions in 433.8s. Observed 332 distinct cells and a return with gear. |
| Kestrel | Sandy Valley to Capital Terminal | 21.59 km | 4m 10s | 2h 05m | Landed in 249.8s, all eight regions and the same gear. |
| On foot | Capital Terminal to Capital Pier | 0.14 km | 30s observed | — | Reached the berth by walking the physical ramp and boarded. |
| Atlantic skiff | Capital Pier to Keys Landing | 8.66 km | 8m 16s | 4h 08m | Reached the Keys in 496.2s, all eight regions. A signed TTW driver continued to King Tide and got home. |

The flat diagnostic supplies a key and gear at the apron, selects the departure
in the menu and holds the game's movement controls. The aircraft and skiff assist
with altitude and channel following. One flight took 250.0 seconds followed by
a 29.62 second walk to the berth. A separate TTW crossing kept the boat and rider's floor
loaded to the Keys. The Miami trial staged the raft and shortened the road home. The full story and stereo still need play checks.

One America that feels whole and is not one map. It is made of big places, each finished by hand or by its own game, and The Long Haul
runs between them. Nobody fills every mile: the road, its stops and its dangers stand for the rest. This is the goal, not the
state. The connected road and sea legs total 30.26 km on their travel axes, with a walk between them. The separate game lands still need working connections.

**Scale.** The war room uses a national design scale of 1 to 180. The named waypoints on the current 21.59 km west-to-east drive total about 3,550 real km, an average near 1 to 164. The corridor is about 351 m wide including its terrain. Only the Amarillo crossing represents the Texas Panhandle. There is no Texas campaign. At the design scale the lower 48 span roughly 25.5 km by 16 km, with about 246 square kilometres of land, or
New Vegas's own map cells. Towns keep nearly their real size; the empty miles shrink. A square of the grid is 400 real
km, 2.2 km here, or 38 by 38 cells. Rows run A to H from north to south, columns 1 to 12 from west to east. 57 squares are at
least a quarter land.

**Many lands, not one.** The owner's decision of 27 December 2026. Each big place is a land of its own, left and entered by
the road, so no single map has to hold the country and the test of a full-sized land is no longer needed. The grid stays as
the map: it says where a place lies, who its neighbours are, how far the road is. A square is built when it is a
place worth going to; all others belong to the road.

| Game | Year | Squares | What there is |
| --- | --- | --- | --- |
| Fallout | 2161 | D1, E1 | One land of 4.2 by 4.5 km. Needs its square-by-square review |
| Fallout 2 | 2241 | B1 to D1 | The same. It shares ground with Fallout, 80 years later |
| Fallout Tactics | 2197 | C8 to D4 | The New Vegas build has three missions. The separate OpenNV district survey includes St. Louis and Mardin. |
| New Vegas | 2281 | D2, with Zion in D3 | Finished by its makers. Used as it is |
| Fallout 3 | 2277 | D10, with C10 and D11 | Finished by its makers. Used through Tale of Two Wastelands |
| Our King Tide story | after 2281 | F9, F10, G9, G10, H10 | Miami and the Glades have local builds. The Gulf, northern districts and Keys campaign still need playable connections. |
| None: ours | after 2281 | The East Coast (B11, B12 and its neighbours), D9 and the rest | The East Coast beyond the Capital Wasteland, the mountain country around D9 and every square not named here. Our own names, places, people and stories, nothing taken from a game |

Two facts shape the joining:

- The Mojave and the Capital Wasteland are drawn far larger than 1 to 180. As lands of their own they may be: only the road
  keeps to the grid.
- Fallout 4 and Fallout 76 are not part of the Long Haul. Boston may follow later as an optional add-on, by the owner's
  decision of 31 December 2026. Tactics fits right in.
- The games lie up to 126 years apart. America itself is set after New Vegas. Fallout, Fallout 2 and Tactics keep their
  own years behind their gates, and their squares outside show what became of them.

**What a finished square has.** Each line is checked by itself:

1. Whole land up to its edges, with the road leaving on each side it has a neighbour, seen from the air and from the street.
2. One place worth the trip, built from our own models, and at least two smaller ones on the way.
3. Whoever holds it, with a reason to be there and a stance towards the neighbours.
4. People of our own, made in Blender, each with a face, clothes and a voice.
5. One long quest with more than one ending and three short ones, all spoken, playable from start to end.
6. Something strange that exists in this square only.
7. Fights, goods and weather of its own for the runs that come through.
8. No stutter, nothing popping in, and a save that reloads.
9. Pictures judged by somebody who did not build it, as in the grids of the older games.

**Where the stop is.** Just outside St. Louis on old Route 66 in Missouri, square D8, unless the owner chooses another place. The main road, the
north and the bayou meet there, so every land is a real drive away. It is the first square to be built, with the kennel
and the Brotherhood of Tactics close by. The vault below is one more reason to finish this square before any other.

A level lot of 117 by 117 m is kept free for it beside the west road, about 520 m from the edge of St. Louis. It is the entry
"The Long Haul" in the Sites of `st_louis.json`, on the branch `claude/tactics-one-land-61c5c6`. The country probe finds it level,
dry and reachable from the road. It has not been seen in a game yet.

**One person, one save, and the road decides.** The owner's rules of 27 December 2026:

- There is one character in one save, through every land. The origin starts on foot with nothing.
- The stop always has a car waiting. Fuel is scarce: found, traded for or taken, and it runs out on the way.
- The map in the vault offers a land to try for, or **no aim at all**: then the road decides alone.
- Something happens on every trip: an ambush, a wreck, a storm, a bridge that is gone. The character comes to wherever that leaves
  them, near the land they wanted or far from it. No two trips go the same.
- What is lost on the way is lost. The vault, those who live there and what was unlocked stay.

To be proven: driving flat, a tank that empties, and one save that carries the stories of all lands.

**How it starts, and what one wants.** The owner's idea of 27 December 2026.

- The character is a trucker. The stop is their place, and a long haul is about to begin. The origin is picked on the map as the run's
  destination.
- Something goes wrong on the way, and the origin decides what: robbed and shot on the road to the Mojave, for one. The character
  wakes in that land's own beginning with nothing.
- From then on they want to get home. That is the thread through every land: find a way onto the road, find a car, find fuel,
  get closer, be thrown somewhere else.
- Reaching the stop again is the first big win. It opens the vault, and from there the character chooses where to go.
- So the vault is seen once, when a life starts, and has to be earned as a place to come back to. Once earned, it stays a fast travel away.

**One opening for all, then a departure of its own for each.** The owner's rule of 28 December 2026. A new life always runs in this order:

1. Start the table introduction and allow an immediate skip.
2. Sign the license and return control at the map.
3. Choose an available scenario. A known destination has a dangerous drive without another origin.
4. A new destination has its own setback and its own beginning. Follow the destination's original rules.

**The map tells the story.** The owner's rule of 28 December 2026: the opening is played on the handmade map in the vault, in miniature
from beginning to end, like a tabletop war set beside a model railway. Nothing in it is full size. Later the same map goes on
telling: the lands reached, the hauls made and the player's own run.

First draft of the opening, told by Wren over the radio, three minutes at most:

- The map under one lamp, a last evening in peace. Every town has its lights, and tiny trucks and trains run between them.
- The armies: New Vegas's own soldiers and people, shrunk to the map and moving with their own animations, at the coasts and in the
  north. The mod only names them in the player's own game. Tanks, ships and small planes on wires are made by us where the game has none.
  To be proven first: how people that small look and walk on the map.
- The bombs. Little handmade bombs come down on the cities, one, then many. A flash, a cloud of cotton wool on a wire, a ring of dust, and
  the lamps of that town are out. It goes from coast to coast until the map is dark. The voices of the drivers on the radio stop
  one after another.
- Ash like sifted flour, then years: snow, sand, and a little green at the edges.
- One light, moving. A single truck did not turn round, because somebody at the other end is waiting for the load. Then a second one.
- Where the ways cross, a sign the size of a match catches light: THE LONG HAUL. Lamps come on along the roads that lead to it.
- The lamp over the table comes up, and the player is standing at the map. Wren: "Where to?"

It tells how the road began. It does not tell what the place really is.

**Stories and wars on the map.** The owner's wish of 28 December 2026: "we want stories told and wars made", all of it cinematic. The small
people are not living characters of the game. They are hung together from New Vegas's own clothes, heads and guns, as on the pinball
table, and moved limb by limb, so a text file can tell any story: who marches where, who fights, where the bombs fall, and where the
camera is. It is written and rehearsed outside the game; in the running game it is being tried now.

**The opening shows how it all went down.** The owner's wish of 28 December 2026: as Fallout 4 does it, first the clean world, then the way
from there to The Long Haul, told our own way on our map. Four parts, one film, the same for everybody:

1. **Before.** Everything is new: shining trucks, tidy roads, lit towns, people about.
2. **The war.** The armies meet at both coasts, the bombs fall from coast to coast, the lights go out.
3. **After.** Everything is Mad Max: rust, welded plates, spikes, burnt towns, broken roads. Who holds which land, and how each place
   comes to the point where the player's story starts there.
4. **The Long Haul.** One patched-up truck that did not turn round, and the first light at the stop.

A first draft runs in the game at 60 frames a second, with the armies, the bombs and one truck. The clean "before", the "after" and better
places for the camera are missing.

**The driver is never naked, and the gear is real.** The owner's wish of 28 December 2026.

- The whole trucker's kit, cap to boots, is on the driver from the first moment in the vault, before anything is saved, flat and in the headset.
- The pieces are ordinary things of the game: worn, mended, sold, dropped or thrown away. What is thrown away does not come back.
- A beginning takes the kit away, as beginnings do, and gives its own clothes. On the way out the driver finds everything again, in a bag at
  the door: out of Doc Mitchell's, Vault 101, Vault 13, Arroyo and the Brotherhood's start. In every combination of games.
- With it lie a note from Wren and the first quest. They say how to get to the road, with a mark on the map.

**It is built like a real add-on:** its own line of quests, notes, voices, gear and places, with a beginning and an end.

**The game box.** Later the same map becomes a game about lands and armies, with our own name and rules. The player takes the pieces out of a
box, places them, watches the battle play out and begins again. It is played at the map in the vault, once the way back has been found.
Alone at first, against the game, flat and in the headset. More people at one table come after that. New Vegas has no multiplayer of its
own, so how they connect is open. The battles already come out the same for the same orders, which such a game needs: only the moves
have to travel between the players.

**The drive** is played from inside the cab, flat and in the headset, with the base game alone. The truck stands still and the night
road runs past it, so nothing has to load on the way and nobody is carried through the world. The player steers and brakes.
To be proven in the running game first.

**The death is acted, and the character knows.** The owner's wish of 27 December 2026: it has to be truly tragic. It is a played scene of
two to four minutes, not a message, seen through the character's own eyes, with voices, faces and hands.

- **Somebody to lose.** One voice rides along from the first minute: Wren, who runs the stop, on the radio, and the dog on the seat. Both are plain
  and warm before anything goes wrong. No line says that it will be sad.
- **It could have gone otherwise.** The player does something small and decent, and that is what kills them. They are never tricked or mocked.
- **They know.** There is a moment, after it is too late, when the character understands. It is quiet. The hands stop working, the
  radio still talks. Wren asks for an answer and the player can press the key, or not.
- **Then the beginning.** The last sound of the scene turns into the first sound of the land.

| Origin | What happens | Last sound, first sound |
| --- | --- | --- |
| The Mojave | Stops for a stranded man with a child. The child was hired. Shot beside the open truck, watching the dog refuse to leave | A shovel; Goodsprings |
| The Capital Wasteland | Carries a woman in labour to a doctor through the ash. The truck goes off a bridge; she lives, the driver does not | A heartbeat; the birth |
| Vault 13 | Brings water to a door that never opens. Gives the last of it to somebody worse off and sits down against the steel | Knocking; the vault door |
| Arroyo | Fever on the north road. Burns the load, so that nobody catches it from the truck, and stays with the fire | Fire; the temple's torches |
| The Brotherhood | Turns back for a crew that everybody else left behind. Gets them out, all but one | Engines; the recruits' roll call |

First draft; the owner decides on names and stories. The scenes are written, cast and acted with our own people and voices, one first and finished
before the next. Shown to somebody who was told nothing: if they feel nothing, it is written again.

**Why one person can begin again and again.** First draft of 27 December 2026, for the owner to change. The Long Haul is not quite real.
It lies on no other map, it has no year, and nobody at the stop will say how long they have been there. What is known:

- **A first arrival starts with a loss.** A robbery, knockout or death fits the destination. The vault under the stop keeps the pattern of everyone who ever slept there. A drive to a known place never forces another origin.
- **Every game's own beginning is that waking.** In the Mojave one is dug out of a grave. In the Capital Wasteland one is born. At Vault 13 a
  door shuts behind one, beside the bones of whoever was sent before. Arroyo and the Brotherhood take in somebody who has to prove
  they are fit. No beginning is changed for this; only what comes before it is ours.
- **The pattern stays, the body is new.** Race, name and face are the same everywhere. Goods stay in the vault's locker or lie
  where the character fell. What was learned sleeps through the beginning and comes back on the first step outside.
- **A beginning is lived once.** Whoever returns to a land wakes near its road, in the life they have there.
- **Each land has its own year,** and its clock starts when the character first wakes there. That is how 2161 and 2281 fit into one save.
- **The dead stay where they fell.** On a later trip one can find one's own body beside the road, with the load it was carrying.
- **What it really is, nobody tells.** Signs add up instead: the same waitress at every stop, a radio with tomorrow's news, one's own name in an old
  guest book, a grave with today's date. Different finds support different answers, and none is confirmed.

Prove Vault 101's birth and childhood in Tale of Two Wastelands, returning goods and skills, entering the Mojave's own beginning and keeping a clock for each land. If a running game cannot enter its beginning safely, report the gap. Starting later is a diagnostic shortcut and cannot pass the first visit.

**The Long Haul, a new way each time.** Hubs, kennel, dogs, friends and what was unlocked stay. The road between them is dealt anew on
each run: which squares, which stops, who is on them, what lies there, what weather.

**The haul.** A run is a job: take a load across America in one big rig and get it there. This is what the land is
named for. The mood is a chase across dead country, told straight and not as a joke. Rigs, gangs, names and words are our
own; nothing is copied from any film or game.

- **The board.** A hub offers a few loads, each with its giver, pay, deadline, and somebody who wants it stopped. The
  player takes one, or walks the road without any.
- **The load matters.** Each kind changes how the run is played: clean water that leaks when hit, medicine that spoils in the heat,
  seed and breeding stock that must live, people who talk and have to eat, fuel that burns, a sealed box nobody explains.
  Some loads can be opened, kept, sold elsewhere or set free, and the hubs remember it.
- **The rig.** One truck of our own that stays with the player: plating, ram, tank, lamps, gun mounts, a bunk and a place for
  the dog. It is mended with what the road gives, and its scars stay.
- **The crew.** Friends and dogs from the hubs ride along: one drives while another shoots, one mends, one knows the way.
- **The chase.** Each faction hunts in its own manner: some block the road, some board, some follow for a whole square. Slowing
  down, leaving the road or giving up part of the load are fair answers.
- **The choice of way.** Main road, north, Mexico or bayou: short and hunted, or long and hungry.
- **The end of a run.** Whatever arrives is paid and changes the hub it was for. A lost rig ends the run, not the game: rig and
  crew are brought back to the last hub, the load is gone.

The local vehicle pack has a separate history in the T4WVR work. Its use on this road, moving opponents, a trailer and combat from a moving truck remain unverified. A blockade is a useful encounter on its own. The moving pursuit still needs its own proof.

First haul: water from the Mojave to St. Louis along the main road, with one gang, one blockade, one way round and two endings.

| Way | Squares | Ground in the games' own words |
| --- | --- | --- |
| Main road | D2, E4, E5, E6, D8, D9, D10 | First version exists |
| North | D2, D3, C3, B4, B6, C8, C10, D10 | New Canaan and its caravans, Montana, the lost Brotherhood of Chicago, the Pitt |
| Mexico | D2, E3, south from E3 | Raul's home, the rangers from Baja, the Legion's Arizona |
| Bayou | F6, F8, E8, D8 | Nothing found in the text of Fallout 3 and New Vegas: our own story |

**Country production order.** Once the first trips work, D8 sets the standard. Its new roads connect the stop, kennel and the approach to the Brotherhood bunker. Keep the Tactics mission boundary intact. Measure the time to finish that square before scheduling D7 through D4, the rest of the main road, the north, bayou and Mexico.

## Streaming and engine ownership

**Through road.** The optional local `FCHighway.esp` and its horizon share the same surveys as the generated `Path` and `Grade` functions. Fleet 77 requires its key and a working engine. Movement or the left stick sets throttle, brake and line. Use while moving gives the time left at the present speed. Use at rest gives the exit, with a pedestrian transfer to the Atlantic at the Capital terminus. The existing towns and scenario drives still run in their own spaces. The road across the original story scenes moves around a stationary seat.

The owner's idea, 29 December 2026: use the planes and cars to go all across the map at speed, in one piece, "almost like an LOD switch out", and "replace their map
with ours in runtime". Measure the near ground separately from distant scenery, simulation, stereo submission and the time between pictures.

**Measured in flight.** The private test moves the player above the Mojave in New Vegas and TTW. OpenNV moves its own camera over the same coordinates with the player at takeoff. At 411 km/h the worst New Vegas main-loop interval was 103 ms on the straight and 20 ms on a small loop. TTW flat measured 178 and 20 ms respectively. Reaching new ground adds work. Different scenes and native clocks leave the share due to drawing, physics, streaming and scripts open. These are scripted runs with no vehicle or ground contact.

**OpenNV camera, 1920 × 1080.** At the 411.5 km/h setting the latest nine-second straight measured 25.82 ms median, 48.97 ms p95, 65.91 ms p99 and 110.37 ms worst. The surface check missed 0 of 324 times below and 21 times one cell ahead. At 823 km/h it missed 145 of 194 below and 169 ahead. The longest gap below was 1.97 seconds. The earlier experimental run missed 11 ahead at 411.5 and 119 of 223 below at 823. These runs vary. They do not establish a speed gain, safe landing, working flight controls or a handoff to New Vegas.

**Current architecture.** New Vegas owns the mod's gameplay, collision and saves. Flat uses a local x86 DXVK build. Stereo uses TTWVR's own rendering and memory provider. Both run the same Smooth Land code. The C# and Godot runtime stays separate. A replacement distant world and live handoff between engines remain outside this release.

Use the same route at the same settings in New Vegas flat, TTW flat and on a physical headset. Repeat on cold and warm terrain. Match the OpenNV diagnostic separately. Compare the worst stalls and landing safety alongside the average.

| Test | What is measured | What it decides |
| --- | --- | --- |
| Where New Vegas breaks | The same straight flight at rising speed, flat and in VR: every picture's time, the worst first, and how far ahead the ground is there | The speed at which another land has to take over |
| Loading or drawing | The same flight a second time over ground that is already loaded, then with the people and scripts left out | Whether replacing the land helps at all. If drawing is the limit, it does not |
| How fast ours streams | The same stretch in OpenNV: picture times, memory, what pops in | Whether our streaming is worth carrying over |
| The change | Our land for theirs and back, twenty times, at speed | Good if nobody sees a jump, hits something that is not drawn, or loses state |

## King Tide

Our story in Florida, played like Tactics: a squad in a flooded Miami. The name, the place, the squad and
everything under "Decided" are the owner's words of 27 and 28 December 2026. The city, the swamp, the boat and the
three animals stand in the game; a test script plays the opening from the dark water to the title; no person has yet. It is ours from the story to the animals. Nothing comes from the
later games, from a cancelled sequel or from another mod about Miami. The target is New Vegas alone, flat and in VR. Headset acceptance is open.

**Decided**

- First person, in real time, with the squad beside the player, and every quest plays out in the open land. No turns and no separate mode.
- A squad under orders, as in Tactics, through the Troop command page of the Pip-Boy.
- It sticks to Tactics: the player can take over any trooper of the squad, and gives the others orders. A trial says that New Vegas can do
  this; see below.
- Miami stands deep in the ocean. The first thing that lights up in the dark city is a hotel's sign: POOL OPEN.
- Animals, most important first: gators, crazy pelicans, mutated flamingos. Then giant crabs and mutated sea cows. No crab wears a
  vehicle or a house.
- The animals are mutants, "WAY mutated": nobody takes one for a real animal, not even as an outline at twenty metres in bad light. Changed
  bodies, not only changed skin. How they move, and how their growths and second heads move, has to be top quality.
- All of Florida, not only the beach. Swamp is part of it.
- Airboats.
- A whole story, as complex as those of the other games: several endings, side quests, really well written, every area fleshed out.
- A genesis story, "something about an RV". Whether it begins only Florida or the whole linked America is still open.
- No placeholders. An animal goes in with its finished model, movement, sounds and behaviour, or not at all. No borrowed animal stands
  in for a missing one, and no room is empty.

- The prize at the bottom of it, the owner's idea of 31 December 2026: the King Tide, the only supercar left, with the only supercharger. The
  stop at 77 keeps an empty bay booked for "K. T." from the first day, and nobody says what for. Once the car is home, the bay opens as its
  own workshop, and it can be built up without an end. The blower is a part that comes off and fits other vehicles.

**The car so far.** Built from the show car, the recycler, the motorcycle and the sign letters of the player's own games, in
`worlds/crosscountry/king_tide.py`, and registered with New Vegas Drivables. Every sheet on it is one the games ship. In the
running game it stands on its wheels and reached 66 mph on its own gauge in 7 seconds of a straight pull; it has not been steered yet. The
bay stands.

**Her own garage.** Written and built, not yet seen in the running game. The first time she is driven into bay 2, its lamps go out and come back with
more: current for the machines along the south wall, a locker that opens, and on the bare board the sheet from the hotel's speed shop. The sheet is the
list of upgrades: a bigger blower, tractor tyres, doors of plate, a ram, two miniguns, a second blower on top of the first, and two of the
rockets of REPCONN. Each costs things from the road and skill in Repair, shows on the car, and is a form of its own for New Vegas Drivables
(`worlds/crosscountry/king_tide_works.py`, `drivable_king_tide.py`, `worlds/vault/map-world/bay.py`). The belts for the guns and the launchers between
the rockets are fitted in the garage of Drivables, like the parts of any other car. Whoever comes home without her finds her towed home.

To be proven in the running game: that she keeps her form, her fuel and her fitted parts through a job, a save and a change of land, that guns and
launchers fire, that she drives into the bay at all (the stop is an inside place to the game), and how she handles at the speed of the last builds.

**The opening, which is the first piece to build**

1. Night, black water, no lights. The squad comes in low. The engine runs and the radio dies.
2. POOL OPEN flickers on, pink on the water.
3. Something huge swims through that light: Old Glory, the giant gator. No fight yet.
4. Landing on the hotel's roof. One plastic flamingo looks the wrong way.
5. A pelican steals the player's gear and flaps to the next roof. The player wants it back.
6. On the walkway gators attack: the first real fight of the squad.
7. Pink lights in the fog: one, five, thirty flamingos. The title: KING TIDE.

It needs one flooded street, two roofs, a gator, a pelican, a flamingo, Old Glory swimming past, the plastic flamingo, the sign and an
airboat.

**Four questions to try before anything is modelled in full**

| Question | How it is settled | If it fails |
| --- | --- | --- |
| Does the squad do what it is told, every time? | Each order given twenty times in the real game, results counted | Our own orders in place of the borrowed ones |
| Can the player drive an airboat? Water is flat, so it may be easier than a car | A test boat on New Vegas's own lake, flat and VR | Fixed rides |
| Can a pelican hop and glide from roof to roof? New Vegas has its own low flyers | Three roofs, twenty crossings | It flies only in set scenes |
| Do a flamingo's thin legs stand and walk without sliding? | Our own bones and walk, looked at from one metre | Other proportions |

**One more question: taking over a trooper.** The player looks at somebody of the squad, presses a key and is that person: their place, eyes,
gun, health and what they carry; the one left behind goes on under orders. The game knows only one player, so the two trade places, faces,
clothes, gear and health, which looks the same from inside. `mods/king-tide/trials/switch.py` counts it.

Test pieces for these questions stay in the test world and never ship.

**Measured in New Vegas, 28 December 2026, flat**

| Question | Result |
| --- | --- |
| Squad orders | 228 of 234 done as told; the six misses stopped 3 to 6 units too far away |
| Airboat | A script drives it from the open sea to the hotel. Not tried by hand, and not in VR |
| Pelican | 20 of 20 crossings landed where they should |
| Taking over a trooper | 20 trades of 20 right in place, face, clothes and gun, 19 of 20 in health, at 84 pictures a second. The Pip-Boy has to stay with the player, or the game closes. In a fight with gators 12 of 12. Not tried with a key or in VR |
| The opening | A test script plays all seven beats to the title in 3 minutes 8 seconds; the squad kills the four gators |
| Flamingo | Stands, walks and fights on its own legs in the game. Whether its feet slide is not judged from one metre yet |

Miami has fourteen hotels of its own, a broken causeway, a drowned bus and the hotel with the pool. The Everglades have nineteen shapes of
tree, an airboat stand, a gator's nest, a camp and a visitors' walk. Both are photographed square by square with
`mods/king-tide/trials/grid.py`, and people who have never seen them write down what is wrong. Both run at 80 pictures a second and more
on this PC. Still open: the opening played by a person, everything in VR, the ray-traced pictures, and an ear for the sounds.

**After the opening: the rest of Florida.** The order and the places are suggested, not decided. Each is built like the street, one finished
piece at a time.

1. The Everglades: sawgrass and black water west of Miami, cypress domes, mangroves, a drowned airboat stand on stilts. The airboat is the
   way in, and the gators and flamingos breed here.
2. The Keys: broken bridges between islands, giant crabs and sea cows.
3. The lake and the sugar fields in the middle, then the Atlantic coast up to the launch pads.
4. The Gulf coast, and the pine woods of the north, where the roads of the other lands arrive.

**After the opening: the story on paper first.** One document for the owner to tear apart: how it all began, the main plot, the choices and
what each one costs, the endings, who lives in each area and why, and the side quests. Fewer quests, each written by hand and none like
another. An area is built only when its part of the story is written.

**Suggested, not decided:** the squad belongs to the Brotherhood of the Midwest and looks for a lost airship crew; its base is the top of
the hotel; hotel robots, ghoul retirees and smugglers are the groups; the pumps can keep one tower standing and the player chooses whose;
flamingos keep away from places marked with plastic ones. On the map in the vault the peninsula says FLORIDA, and KING TIDE goes up when
there is something to play.

## OpenNV runtime backlog

This order applies to the standalone runtime only. The mod follows [the delivery order](#delivery-order). For each failure, fix the general behavior at its owner, add a check that fails without the fix, then update this file.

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
- Combat. No fight has been played through on the current source.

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
- The mod's scripts lean on about 370 commands that script extenders added. They
  have meanings now; a real start of the mod in play comes next.
- The TTWVR plugin faults during PostLoad. Native extensions stay disabled in
  play until their interfaces are bound to the C# owners.

### 6. Headset play for Fallout 3 and New Vegas

- A person in a physical headset must complete the same opening, fight, menus
  and save as on a monitor. Simulators cannot close this.
- Sustained frame time at the headset's refresh rate.

### 7. Everything the campaigns share

- **Quests:** each stage, branch, failure and ending in the winning records.
- **Combat:** weapon, creature and perk coverage; criticals, sneak attacks, VATS.
- **World:** crime, factions, respawns; walking instead of arriving at once for people off screen.
- **Models:** missing trees and plants, ragdoll joints, unread shaders, and the
  Fallout and Fallout 2 objects that still draw as flat sprites.
- **Voice:** owned recordings with lip sync and correct cut-off; the original
  cast in `art/voices` for lines that shipped without a recording. Radio
  stations broadcast in both later games, on the Pip-Boy and from sets in the
  room; subtitles for broadcasts are missing, and a station picked up again
  after loading starts its round over. In Fallout and Fallout 2 the mouths,
  gestures and moods have to be watched in play. Frank Horrigan, Goris, the Mr.
  Handy and the brain robot have no jaw and only move the head or eye.
- **People of Fallout and Fallout 2** use `runtime/config/classic-cast-v1.json`.
  `ClassicCastProbe` checks identity, wardrobe and speech against the owned
  games. Verify the local head and body sculpts in motion, including headgear,
  neck seams and expression timing. The 24 voices in `art/voices` have five
  pitch settings. Distinct original performances and missing recordings still
  need separate review.
- **Rooms:** a headless tour (`tools/FlightAudit`, `OPENNV_ROOMS`) enters the
  interiors of Fallout 3 and New Vegas and lists what fails in each. It has not
  yet finished for every room, and it judges no picture.
- **Routines from scripts:** a script can hand anybody a routine of its own. It
  goes before all others until it is done, replaced or taken away. Joe Cobb in
  Goodsprings and Lucas Simms in Megaton took theirs in a running game; the
  other uses, about 1,100 in both games, have only been read.
- **Interface:** Pip-Boy item actions, local map, fast travel, hotkeys, repair.
  The display now has an enemy's health, the stealth state, radiation taken in,
  crippled limbs, the side a blow came from, a warning of live grenades and, in
  New Vegas, armor shields, the ammunition kind and the hardcore needs. No
  picture of them has been checked yet, and their places are our own.
- **Casinos (New Vegas):** blackjack, roulette and slot machines are played at
  the game's own tables with its cards, chips, sounds and house rules; winnings
  are kept per casino, saved, and lead to the casino's own quest and to a ban.
  The rules are checked for every bet, every reel stop and thousands of rounds.
  The return of the slot machines and the weight of Luck are our own; the wait
  after loading is missing.
- **Mods:** unmodified plugins, then script extender behavior. JAM modules have
  no runtime support today.
- **Speed:** 3840x2160 at a sustained 60 frames per second.

### 8. Match and release

- Compare against the original games on data, events, timing, audio, interface
  and pixels separately. One lane passing says nothing about another.
- Package without game files, install on a clean machine, and play it there.
- Record the montage: start, middle and ending for each game and view. Tale of
  Two Wastelands shows both campaigns. Raw captures go once the film is cut.

## How to check

```powershell
.\scripts\Test-GodotRuntime.ps1 -Godot <console executable>
dotnet run --project tools/OpenNV.DevelopmentLab -c Release -- classic-script-survey <install> fallout-2 runtime/config/classic-retail-random-fo2-1.02-v1.json 60
dotnet run --project tools/OpenNV.DevelopmentLab -c Release -- classic-speech <install> fallout-1
dotnet run --project tools/OpenNV.SharedContent -c Release -- export fallout-1 --install <install> --stage <New Vegas Data> --to <folder>
dotnet run --project tools/OpenNV.SharedContent -c Release -- check <folder>
dotnet run --project contract-tests/SharedContentProbe -c Release -- <folder>/fallout-1 <install> <New Vegas Data>
dotnet run --project tools/OpenNV.DevelopmentLab -c Release -- classic-films <install> fallout-2
dotnet run --project tools/OpenNV.DevelopmentLab -c Release -- classic-film-days <install> fallout-2 runtime/config/classic-retail-random-fo2-1.02-v1.json
<console> --path runtime res://tools/ClassicFilmAudit/ClassicFilmAudit.tscn -- <install> fallout-2 - vsuit elder
.\scripts\Test-StartMenu.ps1 -Godot <console> -DataRoot <Data> -Campaign fallout-3 -ExpectedAddons 5
.\scripts\Test-ClassicInteriors.ps1 -Godot <console> -FalloutRoot <dir> -Fallout2Root <dir> -NewVegasRoot <Data> -Fallout3Root <Data>
.\scripts\Measure-ClassicWorlds.ps1 -Godot <console> -Campaign fallout-1 -Install <dir> -NewVegasRoot <Data> -Fallout3Root <Data>
```

Play checks use ordinary input on a fresh save. Never force a stage, move an
actor by hand or skip an unsupported command to get past a blocker.
