# OpenNV plan

This is the only plan. It replaces every earlier plan, status page, audit note
and checklist; those remain in Git history before this file appeared.
Work stays local on `asterisk/next` under the owner's current handoff.

## What comes first

The owner's order for the present handoff

1. **Everything flat in New Vegas's own engine.** New Vegas, Fallout 3, Fallout, Fallout 2 and Tactics, and The Long Haul, which has to work as
   well as the real ones. Plain New Vegas or Tale of Two Wastelands. This is what people get first.
2. **The same in a headset**, through Tale of Two Wastelands in VR, at 100 percent.
3. **OpenNV's own runtime, flat.** It plays every one of them straight from the player's game folders.
4. **OpenNV in a headset.**

What each game still needs for step 1:

| Game | Flat in New Vegas today |
| --- | --- |
| New Vegas, Fallout 3 | Both arrival functions and the two-region selector compile in plain New Vegas. Verify the radio switch and childhood sequence in TTW, then check for changes to the original quests |
| Fallout, Fallout 2 | In the first game a mortal driver returned the water chip and the Pip-Boy marked it complete. The check used 31 assisted steps, including transport, armor, skills, money and scripted doors. Play the routes unaided. Fallout 2 built with compacted timers and six dry offshore links. Check the scripts in the game and play the Vortis conversation. |
| Tactics | In Brahmin Wood the walk across the gorge and back worked. The leader still took no damage. In Freeport the player talked with three people, rescued Charon and saw the squad defeat its target, then died on the walk out. Test the escape and Rock Falls |
| Florida | A mortal driver woke in Miami, took all three parts by key, repaired 77 and got home without losing the truck. The trial positioned the boat at the raft, shortened the road and skipped story beats. Play those sections and check the squad on the whole route |
| The Long Haul | The current travel prototype runs inside New Vegas. A 21.59 km road, rail and flight corridor feeds an 8.66 km skiff channel by a pier walk. The Night Mail reloaded in motion and retained speed and cargo. The skiff connected to High Water in a signed TTW test. The first exterior car view lost the driver. Reconcile the near and distant scenery, use the owned vehicles, and add playable junctions, dead ends, ambushes and recovery. The existing TTW stations and their power and travel quests remain separate. Check all of this in motion before claiming support. |

One rule holds for every game: our tool reads the player's own copy and builds on the player's PC. We share the tool and
what we made ourselves, free of charge, and nothing taken from a game or built out of one.

The public name is "OpenNV by Filthy Casuals". Names of games only say which games a player has to own. The land between
the games is ours and is called "The Long Haul".

## Current test order

The owner wants a measured path to continuous travel in flat and VR. Run the same route in New Vegas, TTW and OpenNV, check which parts of the land actually arrive and make the worst stalls smaller. Test walking, mounts, cars, buses, trains and planes separately. Carry one driver's position, belongings, passengers, elapsed time and save through a stop, a reversal and a landing before treating a crossing as playable.

The bound hands appear at the last hill. The sleeve and parcel still separate during the transfer. Resolve that, play the missing Miami scenes, walk the Tactics missions and play the first two classic games in order. One squad serves both Florida and Tactics. One driver continues from the first classic story to the second.

**One trip.** Skip or watch the map introduction, sign a license, pick a destination and face its first setback. Wake at its own beginning, recover the gear, find the parts for 77 and drive home. A known place gets fresh road hazards. Check weapons, death, saves and revisits before the second quests for New Vegas and Fallout 3. Keep scripted setups separate from ordinary play.

**One folder for what is finished.** Films, pictures and packages go to `outputs/`, one folder a project, with a gallery on top. It holds the newest version only and never goes to GitHub.

**Everybody cleans up.** Test pictures, clips, logs, builds and saves go as soon as they were looked at, after a failed run too.

| Work | Current evidence | Next |
| --- | --- | --- |
| The vault, the story map, the stop, the accidents on the way, the backpack | Vault, stop, the player's own room, road, driver and backpack run flat in New Vegas. On the map the Mojave's and the Capital's stories rise and fall in the right order. Of *House Rules* the movements are staged, the game has not shown them | The ten seconds of *House Rules* in the game, then the first hour, as in `worlds/docs/story.md` |
| The fighting ring | Four fighters, six endings, bets, announcer and voices run in the game. The last 32 lines and louder voices were not heard there yet. No person has played it | The last build in the game, then real keys and the door from the vault |
| Pinball and the arcade | Two pinball tables and two boxing robots play flat; five more machines are designed | The Funhouse's room, then its broken machines |
| Filthy Casuals' own features | Races, bottles, recipes, Easy Pete and passengers pass flat in both games. In the simulated headset most pass on an older package | One package from today's source, then its whole test sheet |
| High Water | The seat now carries the driver without fatal damage in the six second run. The three companions stayed behind and rejoined in the staged raft test | Verify the full boat story, the Glades transition and the return road |
| The lands of Fallout and Fallout 2 in New Vegas | Vault 13's floors, doors and ways out were seen; its lift asks nothing. Arroyo and Klamath are built, not seen | The walk to Shady Sands, then town by town |
| The people, talk and quests of the same lands | Thirteen places load; in the few that were asked, people answer with the original's words. Quest lists and deaths are written, not seen | Everybody's words in the built land, then the quests |
| Tactics in New Vegas | The first three missions and recruits have 171 checked human faces, unique within each group. Freeport registered objectives 10, 20, 40 and 50 from staged approaches, dialogue and combat with mortality on | Clear the sight line to Charon, keep the squad together on the exit walk, finish the other two missions and check the return |
| The inspector | Its rays work and found faults at the stop, in the vault, the own room and Miami. Its pictures were never taken | The first pictures, then the faults |
| Fallout 3 and New Vegas in OpenNV | Played on by ordinary input, not through yet | Rests at a clean end until step 3 |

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

The builder for the last two lives in the T4WVR repository. It reads what
`runtime/tools/ClassicLandExport` or the shared export writes out here. Built
worlds hold the original games' words, voices and maps, so they stay on the
player's PC. Fallout and Fallout 2 are built for Tale of Two Wastelands only so
far; the builder for plain New Vegas is being tested. Tactics still has separate
missions.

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

## Checked through 27 December 2026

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

## Games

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

The owner asked for landmarks and small stories placed by hand across both
lands. That overrides the usual rule against placing props by hand, for these
lands only. People and creatures still come from records and encounters.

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

First work of all since 26 December 2026, by the owner's order. The original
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

The owner's rules of 28 December 2026. **New Vegas is the only must-have.** Every other game is optional, and nobody has to own Fallout 3 to take part.
Each combination has to work flat and in the headset, and each gets its own check in the headset before we say that it does.

| The player owns | How it runs | In the headset |
| --- | --- | --- |
| New Vegas | The vault, The Long Haul, High Water and the features, on the base game | To be proven: our headset tests so far all ran on Tale of Two Wastelands |
| New Vegas and Fallout 1, 2 or Tactics | Those lands are built on the player's own PC and run in New Vegas | To be proven, each by itself |
| New Vegas and Fallout 3 | Through Tale of Two Wastelands, for now | Works in our tests |
| Fallout 3 alone | Later. Fallout 3 is a close relative of New Vegas but another program, so the hooks of the headset mod have to be found and tested there again | First a small test: do the picture and the hands work there at all? |

People ask for Fallout 3 alone in VR, so the last row is meant seriously. It comes after the others. The headset mod is Kupo's: what we change or
pass on of it needs his consent.

## One setup to test in, flat or VR

The owner tests everything in one profile of Mod Organizer 2, named OpenNV: Tale of Two Wastelands, all worlds, The Long Haul and
Filthy Casuals. Ticking Kupo's newest VR mod is the only step into the headset, unticking it the only step back.

- His mod brings no plugin file of its own, so the load order stays the same and one set of saves can serve both. Its
  distant land is a mod of its own and stays on in both.
- Our worlds come straight from the current build, so the profile always has the newest one.
- One character goes everywhere: Mojave, Capital, both old worlds and The Long Haul, there and back, without a new game.

| Check | State on 27 December 2026 |
| --- | --- |
| Profile made beside the older ones; every file and what it needs is there, in order | Checked |
| It starts flat | Open |
| Save flat, tick VR, load, save, untick, load flat again: same place, things, quests and health | Open. This is the test that counts |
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

**The story is in `worlds/docs/story.md`,** first draft of 28 December 2026: why the player wakes in each land, the way there, the missions, the scenes on
the road, the stop with its four roads, and how the pool sharks begin. Where this section says something else, the story page is the newer one: it picks one
way in for each land out of the ideas below.

The owner's decision of 27 December 2026. A new game first asks for an **origin story**. It decides where the character
comes from, and nothing else begins until it is chosen.

| Origin | Beginning | Offered when |
| --- | --- | --- |
| The Mojave | New Vegas's own: shot, buried, woken in Goodsprings | Always |
| The Capital Wasteland | Fallout 3's own: born and raised in Vault 101 | Tale of Two Wastelands is installed |
| Vault 13 | Fallout's own: sent out for a water chip | That world is installed |
| Arroyo | Fallout 2's own: the Temple of Trials | That world is installed |
| The Brotherhood of the Midwest | Tactics' own first missions | That world is installed |

**Who starts with the Brotherhood of the Midwest has a squad in every land.** The owner's decision of 27 December 2026. The same soldiers
come along over The Long Haul, into the Mojave, the Capital Wasteland and the lands of Fallout and Fallout 2, under the same orders, with
their gear, health and state kept in the one save. To be proven for each land: crossing with all six, doors and small rooms, fast
travel, waiting outside where a story wants the player alone, and companions of that land beside them.

**A new game starts in a place: our own vault under a roadside stop.** It is the first thing seen after New, and then it is lost: it has to be reached
again on the road. Above
lies a small worn stop on The Long Haul, made by hand down to the last bolt: a tall rusted pole with THE LONG HAUL in failing neon, seen from far
down the road, a truck out front, a counter, junk with stories behind it. Below it, behind a way down that has to be found, lies the big vault. It needs the
base game alone, so it works in New Vegas with or without Tale of Two Wastelands, flat and in the headset.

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
| Tactics as one land | Expected; not yet built for it. Played in person like the other lands, with the squad under orders through the Troop command page that Filthy Casuals already adapted to VR for the mod Enclave Commander (J3X, New Vegas version by RickerHK; needed, never shipped). It has follow, wait, guard, go to a marker and orders for one soldier, and Brotherhood soldiers. To add: attack that, hold fire, crouch, our own soldiers, and a flat check | A squad walks the first of it |
| America as many lands with the road between | Shown small: gates and a first road work | Expected |
| Origin stories | Expected; the start itself is unproven | Expected, without limits |
| Map that picks the origin | The vault with the living map, first thing after New: being built. A picture with places to pick is the fallback | Living map |
| Races, people, voices, quests | Shown in part | Expected; the original quests run in part |
| One truck with crew, dog and load | Cars and passengers shown in the headset, not flat | Expected |
| Trailer, shooting from a moving truck, enemies that drive | Doubtful until each is tried | Expected, all to be made |
| Hundreds of people at once, a whole country in view | No: the old program runs out of memory | Expected, to be measured |

## America, square by square

The optional New Vegas through road joins eight surveys on one continuous grade,
then follows the Atlantic to the Keys. At the south apron press Use for departures,
elapsed times to each waypoint and the expected time on the driver's clock.
Distances measure the travel axis. Steering adds lateral travel.

| Service | Route | Axis | At full power | At 30x | Private flat evidence |
| --- | --- | ---: | ---: | ---: | --- |
| Fleet 77 | Sandy Valley to Capital Terminal | 21.59 km | 13m 39s | 6h 50m | Reached the end in 819.8s. The full return after the clock fix is open. |
| Jackrabbit | Sandy Valley to Capital Terminal | 21.59 km | 9m 28s | 4h 44m | Crossed the Colorado line in 65.35s. Full trip pending. |
| Pioneer coach | Sandy Valley to Capital Terminal | 21.59 km | 17m 40s | 8h 50m | Timetable estimate. Play check pending. |
| Night Mail | Sandy Valley to Capital Terminal | 21.59 km | 7m 14s | 3h 37m | All eight regions in 433.8s. Observed 332 distinct cells and a return with gear. |
| Kestrel | Sandy Valley to Capital Terminal | 21.59 km | 4m 10s | 2h 05m | Landed in 249.8s, all eight regions and the same gear. |
| On foot | Capital Terminal to Capital Pier | 0.14 km | 30s observed | — | Reached the berth by walking the physical ramp and boarded. |
| Atlantic skiff | Capital Pier to Keys Landing | 8.66 km | 8m 16s | 4h 08m | Reached the Keys in 496.2s, all eight regions. A signed TTW driver continued to High Water and got home. |

The flat diagnostic supplies a key and gear at the apron, selects the departure
in the menu and holds the game's movement controls. The aircraft and skiff assist
with altitude and channel following. One flight took 250.0 seconds followed by
a 29.62 second walk to the berth. A separate TTW crossing kept the boat and rider's floor
loaded to the Keys. The Miami trial staged the raft and shortened the road home. The full story and stereo still need play checks.

One America that feels whole and is not one map. It is made of big places, each finished by hand or by its own game, and The Long Haul
runs between them. Nobody fills every mile: the road, its stops and its dangers stand for the rest. This is the goal, not the
state. The connected road and sea legs total 30.26 km on their travel axes, with a walk between them. The separate game lands still need working connections.

**Size.** 1 to 180. The country is then 25.5 km wide and 15.8 km deep, with 246 square kilometres of land: about 72,000 of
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
| Fallout Tactics | 2197 | C8 to D4 | Separate missions. One land is being laid out, St. Louis first |
| New Vegas | 2281 | D2, with Zion in D3 | Finished by its makers. Used as it is |
| Fallout 3 | 2277 | D10, with C10 and D11 | Finished by its makers. Used through Tale of Two Wastelands |
| None: ours, High Water | after 2281 | F9, F10, G10, H10 | All of Florida, not only the beach: Miami, the Everglades and the coasts in G10, the Keys in H10, the north in F9 and F10. One street of Miami is begun. The whole peninsula is kept free for this story. The Keys are still missing on the map in the vault |
| None: ours | after 2281 | The East Coast (B11, B12 and its neighbours), D9 and the rest | The East Coast beyond the Capital Wasteland, the mountain country around D9 and every square not named here. Our own names, places, people and stories, nothing taken from a game |

Two facts shape the joining:

- The Mojave and the Capital Wasteland are drawn far larger than 1 to 180. As lands of their own they may be: only the road
  keeps to the grid.
- Fallout 4 and Fallout 76 are not part of this, in any form. The owner's decision of 27 December 2026. We keep to what
  New Vegas's engine and we know: Fallout 4 would be another level of work altogether. Tactics fits right in.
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

1. **The opening:** how The Long Haul began, told grandly and the same for everybody.
2. **The map in the vault:** the character picks where the load goes.
3. **The departure:** the drive out, and what goes wrong. Every origin has its own, and its own way of arriving at the screen where
   that game lets one make the character: the doctor's question in the Mojave, the birth in the Capital Wasteland.
4. **That game's own beginning,** unchanged.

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

- **Nobody arrives alive.** Whatever happens on the way kills the character. The vault under the stop keeps the pattern of
  everyone who ever slept there, and makes them again. The road puts that new body where a life is just beginning.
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

To be proven, one by one: giving a grown character Vault 101's birth and childhood in Tale of Two Wastelands without harm to its quests; taking
goods and skills away and giving them back whole; starting the Mojave's own beginning in a running game; a clock for each land. Where a
beginning cannot be entered from a running game, the character wakes just after it.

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

What there is: the vehicle add-on of T4WVR has cars and a truck that drive in the headset, on top of a separate driving mod that players
install themselves. Whether they drive flat with it is still to be checked. **Open:** a rig with a trailer, people shooting from a moving truck, and enemies that drive.
None of the three has been shown in New Vegas. If driving enemies fail there, chases become blockades, beasts, riders and
flyers, which the game can already move.

First haul: water from the Mojave to St. Louis along the main road, with one gang, one blockade, one way round and two endings.

| Way | Squares | Ground in the games' own words |
| --- | --- | --- |
| Main road | D2, E4, E5, E6, D8, D9, D10 | First version exists |
| North | D2, D3, C3, B4, B6, C8, C10, D10 | New Canaan and its caravans, Montana, the lost Brotherhood of Chicago, the Pitt |
| Mexico | D2, E3, south from E3 | Raul's home, the rangers from Baja, the Legion's Arizona |
| Bayou | F6, F8, E8, D8 | Nothing found in the text of Fallout 3 and New Vegas: our own story |

**Order.** D8, St. Louis, comes first and is finished completely: main road, Tactics and the kennel meet there with a
Brotherhood bunker. It sets the standard and tells how long a square takes. Then D7 to D4 with Tactics, the rest of
the main road, the north, the bayou, Mexico. Which further squares become places is decided one by one.

## One map without cells

**Through road.** The optional local `FCHighway.esp` and its horizon share the same surveys as the generated `Path` and `Grade` functions. Fleet 77 requires its key and a working engine. Movement or the left stick sets throttle, brake and line. Use while moving gives the time left at the present speed. Use at rest gives the exit, with a pedestrian transfer to the Atlantic at the Capital terminus. The existing towns and scenario drives still run in their own spaces. The road across the original story scenes moves around a stationary seat.

The owner's idea, 29 December 2026: use the planes and cars to go all across the map at speed, in one piece, "almost like an LOD switch out", and "replace their map
with ours in runtime". Measure the near ground separately from distant scenery, simulation, stereo submission and the time between pictures.

**Measured in flight.** The private test moves the player above the Mojave in New Vegas and TTW. OpenNV moves its own camera over the same coordinates with the player at takeoff. At 411 km/h the worst New Vegas main-loop interval was 103 ms on the straight and 20 ms on a small loop. TTW flat measured 178 and 20 ms respectively. Reaching new ground adds work. Different scenes and native clocks leave the share due to drawing, physics, streaming and scripts open. These are scripted runs with no vehicle or ground contact.

OpenNV at 1920 by 1080 measured 29.5 ms median and 119.9 ms worst on that straight. After retaining covered grids and staggering cleanup the same run measured 24.8 and 78.7 ms. A ground ray found a surface below every time at this speed, with ten misses one cell ahead. At the 823 km/h setting it missed below 119 times in 223 checks. This build cannot guarantee a landing. Neither engine hands a running trip to the other today.

**First choice: our land inside New Vegas's picture.** Above a certain speed New Vegas's own world stays parked and our streamed land is drawn in its place, by a plugin
in the same picture. Near the end New Vegas loads only the spot where the player slows down or lands, and our land gives way to it. One program, one save, one headset
session.

**Second choice: hand over to OpenNV.** New Vegas hides behind a cloud bank or a tunnel, OpenNV flies the long stretch, and New Vegas takes the player back. Two programs
then share one graphics card and one headset, and only one of them can own its picture at a time.

New Vegas stays the place where everything is decided and saved in both. Nothing is built before these have answered, in this order. Each is run three times: New Vegas
flat, Tale of Two Wastelands flat, and Tale of Two Wastelands in the headset. The headset decides, by its worst pictures and not by its average.

| Test | What is measured | What it decides |
| --- | --- | --- |
| Where New Vegas breaks | The same straight flight at rising speed, flat and in VR: every picture's time, the worst first, and how far ahead the ground is there | The speed at which another land has to take over |
| Loading or drawing | The same flight a second time over ground that is already loaded, then with the people and scripts left out | Whether replacing the land helps at all. If drawing is the limit, it does not |
| How fast ours streams | The same stretch in OpenNV: picture times, memory, what pops in | Whether our streaming is worth carrying over |
| The change | Our land for theirs and back, twenty times, at speed | Good if nobody sees a jump, hits something that is not drawn, or loses state |

## High Water

Our story in Florida, played like Tactics: a squad in a flooded Miami. The name, the place, the squad and
everything under "Decided" are the owner's words of 27 and 28 December 2026. The city, the swamp, the boat and the
three animals stand in the game; a test script plays the opening from the dark water to the title; no person has yet. It is ours from the story to the animals. Nothing comes from the
later games, from a cancelled sequel or from another mod about Miami. It works with New Vegas alone, flat and in VR.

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

**The opening, which is the first piece to build**

1. Night, black water, no lights. The squad comes in low. The engine runs and the radio dies.
2. POOL OPEN flickers on, pink on the water.
3. Something huge swims through that light: Old Glory, the giant gator. No fight yet.
4. Landing on the hotel's roof. One plastic flamingo looks the wrong way.
5. A pelican steals the player's gear and flaps to the next roof. The player wants it back.
6. On the walkway gators attack: the first real fight of the squad.
7. Pink lights in the fog: one, five, thirty flamingos. The title: HIGH WATER.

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
clothes, gear and health, which looks the same from inside. `mods/high-water/trials/switch.py` counts it.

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
`mods/high-water/trials/grid.py`, and people who have never seen them write down what is wrong. Both run at 80 pictures a second and more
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
flamingos keep away from places marked with plastic ones. On the map in the vault the peninsula says FLORIDA, and HIGH WATER goes up when
there is something to play.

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
