# The Long Haul campaign specification

Revision 1 sets the road network, difficulty and economy for authoring. All eight regions are proposed new exterior worldspaces. The installed-plugin survey covers the Mojave candidates. Worldspace construction, Capital anchor selection and playtesting are pending.

## Road atlas

The national itinerary runs Goodsprings / Jean, Kingman, Flagstaff, Albuquerque, Tucumcari, Amarillo, Oklahoma City, Tulsa, St. Louis, Louisville, Huntington, Charleston, Shenandoah and the Capital Wasteland. Intermediate towns can appear as signed junctions or as compressed landmarks. Towns promised full playable interiors and populations are detailed below.

The [road register](roads.csv) names both ends of every road. Every edge works in both directions. In each region the high road and low road connect the same two boundary junctions. The settlement is a mandatory intermediate node on its low road; its signed spur ends at the named site. The low road rejoins the main at both boundaries, so passing one exit leaves another way back. A dead-end visit requires driving back to the settlement. Provide a truck-sized turnaround and a sign indicating the road ends there. The four external feeders are part of their neighboring TTW maps; zero in their minutes column excludes those short approaches from the timed itinerary. The two Capital connections are proposed. Do not place either until its TTW site has been surveyed.

| Region | Dangerous through road | Slower bypass and settlement | Dead end and reward location | Main / bypass / spur minutes |
| --- | --- | --- | --- | --- |
| West Pass & Sandy Valley | West Pass switchbacks | Quarry haul road via Freight Yard | Black Cable pump house to Fuse locker | 14/20/4 |
| Kingman & the river | River steel bridge | Old Oatman grade via Kingman Motor Court | Tow yard culvert to Towman's dispatch box | 18/25/5 |
| High Desert depot | US 66 rail cut | Depot service road via Albuquerque Depot | Relay mesa to Signal shed | 23/31/6 |
| High Plains | Windmill straight | Grain elevator road via Amarillo Elevator | Abandoned weigh station to Weighmaster's safe | 22/29/4 |
| Tulsa & the Ozarks | Turnpike salvage lane | Exchange frontage road via Tulsa Exchange | Flooded mail depot to Sorting cage | 24/32/5 |
| Mississippi & Ohio rivers | I-64 bridge deck | Levee and low crossing via St. Louis Bridge Market and Louisville Wharf | River intake yard to Pump crew cabinet | 28/36/7 |
| Allegheny coal country | Charleston coal turnpike | Ridge maintenance road via Charleston Rail Works | Sealed tipple spur to Lamp room | 27/36/6 |
| Shenandoah & Capital fringe | I-81 to I-66 viaduct | Valley service road via Fairfax Motor Pool | County motor shed to Dispatcher's cupboard | 24/32/4 |

The eight main roads total **180 minutes**. The eight bypasses total **241 minutes**. Visiting all eight dead ends adds **82 minutes** round trip. Targets assume wheels moving at ordinary cruise, with fights, shopping, cell loads and stops timed separately. Calibrate the first segment at headset scale before choosing cell counts. Build the distant landmark early and drive toward it at actual speed. Worldspace gates need a matched lane and heading in both directions. Keep destination references stable when a later release adds city districts.

## Regional missions, people and rewards

Each hub has a public bed, food/water vendor, repair access, owned stock and marked private quarters. Each has day and night schedules, an approachable quest giver and a second way to read/start the job from a terminal or note. One-time caps and quest XP below are the same from either direction. The guaranteed mission prop is a separate, zero-value quest reference at the indicated site, recoverable even after the random container was opened. General gear and optional finds follow the [economy specification](economy.md).

### 1. Freight Yard

Two shifts share bunks; a mechanic works the pit, a water clerk runs the hand pump and a guard walks the truck lane. Local actors include yard watch, toll scouts. The two highway encounter sites are **West-fork gantry** and **Mill crest**.

Restore yard power with the breaker in the pump house, Repair 30 at the panel, or have the mechanic fit the part. Floodlights and the night shift return. Award 60 caps and 100 XP once. The named spur, Black Cable pump house, ends at Fuse locker. Its random cache uses the service table. Regional supply mix uses Western stock.

### 2. Kingman Motor Court

Motel rooms face a passing yard; tow staff buy metal, rent rooms and lead caravans over the grade. Local actors include tow crews, bridge toll gang. The two highway encounter sites are **Toll booth** and **East abutment**.

Recover the missing tow book or persuade the night clerk (Speech 35). Convoys regain access to the courtyard. Award 85 caps and 125 XP once. The named spur, Tow yard culvert, ends at Towman's dispatch box. Its random cache uses the garage table. Regional supply mix uses Western stock.

### 3. Albuquerque Depot

A freight office, canteen and bunk car surround a siding. The dispatcher trades parts with passing drivers. Local actors include dispatchers, signal thieves. The two highway encounter sites are **Rock cut** and **Signal gantry**.

Trace the failed relay from the office or high road. Fit its contact, or bypass the relay with Science 40. The yard releases freight. Award 110 caps and 150 XP once. The named spur, Relay mesa, ends at Signal shed. Its random cache uses the electrical table. Regional supply mix uses Western stock.

### 4. Amarillo Elevator

A grain store, clinic and bunkhouse surround the scale. Farmers sell food; drovers sleep by the loading ramp. Local actors include grain cooperative, highway rustlers. The two highway encounter sites are **Water tower** and **Overpass blind bend**.

Recover the weigh slip or weigh the loaded trailer at the scale. Grain deliveries resume and the canteen adds meals. Award 100 caps and 150 XP once. The named spur, Abandoned weigh station, ends at Weighmaster's safe. Its random cache uses the pantry table. Regional supply mix uses Exchange stock.

### 5. Tulsa Exchange

Two brokers work opposite sides of a brick hall; a western diner faces an eastern parts stall. Porters bring crates in through separate gates. Local actors include western haulers, eastern brokers, hijackers. The two highway encounter sites are **Toll interchange** and **Scrap barricade**.

Find the consignment seal; compare both ledgers or confront the fence (Barter 45). Choose which broker receives the cargo; their stock changes. Award 140 caps and 200 XP once. The named spur, Flooded mail depot, ends at Sorting cage. Its random cache uses the garage table. Regional supply mix uses Exchange stock.

### 6. St. Louis Bridge Market and Louisville Wharf

A brick machine shop and shacks meet under the bridge. Downriver the wharf has a crane, clinic and night ferry office. Local actors include bridge crews, toll collectors. The two highway encounter sites are **Bridge deck toll** and **Louisville viaduct**.

Restore bridge signals at the control room or hire the electrician. The high crossing stays drivable on backup lights beforehand; repairs reopen a freight lane and move the queue. Award 175 caps and 250 XP once. The named spur, River intake yard, ends at Pump crew cabinet. Its random cache uses the electrical table. Regional supply mix uses Exchange stock.

### 7. Charleston Rail Works

A lower works and upper row-house street share a bathhouse. Miners change shift, the medic buys supplies and guards shelter on high ground. Local actors include rail wardens, cut-wire gang. The two highway encounter sites are **Coal tipple ramp** and **Tunnel mouth**.

Recover the gauge float or recalibrate it (Science 45). Workers get a flood warning and use the ridge shelter; the alternate stays open through the storm. Award 125 caps and 200 XP once. The named spur, Sealed tipple spur, ends at Lamp room. Its random cache uses the clinic table. Regional supply mix uses Capital stock.

### 8. Fairfax Motor Pool

Eastern brick, concrete and wrecked suburbs dominate. A western tanker is parked at the motor pool. The duty desk outfits westbound drivers. Local actors include motor pool hands, beltway scavengers. The two highway encounter sites are **Viaduct checkpoint** and **Burned interchange**.

Recover the gate register or identify both gates on foot. The dispatcher posts road conditions and puts a westbound caravan on shift. Award 85 caps and 125 XP once. The named spur, County motor shed, ends at Dispatcher's cupboard. Its random cache uses the service table. Regional supply mix uses Capital stock.

A local job uses stages 0 (unheard), 10 (heard), 20 (evidence or part secured), 30 (choice committed) and 100 (settled). Reading the evidence first can advance directly to 20. Keep the reward flag on the quest and set it once when settling the job. Place a terminal fallback if a quest giver dies. Return trips retain the chosen outcome, repairs and vendor allegiance. Travel in either direction is available at stage 0. After all eight jobs, the first dispatcher visited records the route charter in the Pip-Boy and unlocks a personal garage bed/storage at both termini. No repeat cash or XP for the charter.

## Encounter design for every player level

A level-one departure works from either coast. The main highway is the highest-risk choice in **every** region: two exposed encounter sites, little cover, hostile traffic and an opportunity to turn back before committing. The bypass is longer, marked on approach and passable without combat. Dead ends offer discoveries, materials and local stories. Never put the strongest mandatory encounter on a dead end or roll a second highway ambush into a hub. Later bridge repairs increase civilian traffic and services; the high road retains its dangerous flank.

| Evaluated encounter level | High road at each named site | Bypass and spurs | Equipment pool |
| --- | --- | --- | --- |
| 1–5 | 2 scouts; visible warning at both approaches | 1 unarmed lookout or trader | I |
| 6–14 | 2 scouts and 1 regular | Unarmed traveler, or 1 avoidable scout at a spur | II |
| 15–29 | 2 regulars and 1 veteran | 1 avoidable regular at a spur; settlement patrols stay local | III |
| 30–50 and above | 2 regulars, 1 veteran and 1 leader | 1 avoidable regular at a spur | IV |

Place four authored encounter variants per site. For consistent bidirectional difficulty select by player level on first approach to that site, store its tier, and enable one linked group. Use native GECK placed actors, packages and enable parents. Do not rely on an encounter-zone minimum to select the exact player threshold; New Vegas can store its own zone level on first visit. Write the site state before awarding credit. After a group is cleared, leave it cleared. On later drives a replacement ambient patrol may occupy the same visible stretch after seven in-game days away, with no first-clear reward or replenished cache. Delay enabling patrols until out of sight; never spawn a vehicle or actor in the current driving lane. Each named high-road site must support retreat and passing in either direction.

Faction relationships belong to the new local faction records. Make visitors use region-appropriate loadouts and shared trading packages. Existing Powder Gangers, Khans or Talon Company require an authored reason to appear and a separate compatibility review. Use local crews in the base campaign. Good standing can buy passage at a checkpoint; weather, rough pavement and the other high-road encounter still matter. Give distant silhouettes time to read through the windshield. A parked car, roadside cover and a turn-around are visible before a hostile checkpoint.

## Who lives along the road

Besides the towns, tolls and yards, every stretch has its own people and animals, and no two stretches share a cast. `life_scenes.py` tells each meeting from west to east, `life_cast.py` says who they are, `life.py` finds them a place, and `walkable.py` gives them ground to walk on.

| Stretch | People | Animals and machines |
| --- | --- | --- |
| 1 Sandy Valley | Salvagers, gamblers who watch a dud, an NCR patrol, a Crimson Caravan, Powder Gangers, Jackals, a man with a guitar | Bighorners and the coyotes after them, geckos, scorpions |
| 2 The Colorado | A Legion patrol, a search, NCR deserters and those who hunt them, water carriers, a ferryman, Vipers, a refugee family | Lakelurks, mantises, bighorners, cazadors, golden geckos |
| 3 The High Desert | Pilgrims, a merchant with guards, stargazers, a hermit, two with a bet on a deathclaw, recruits at drill | Silo robots, a lost securitron, fire geckos, fire ants, night stalkers, coyotes, bark scorpions, mantises, the deathclaw |
| 4 The High Plains | Drovers, farmhands, a hunter, a preacher, rustlers | Two brahmin herds, wild dogs, mole rats, ants, an eyebot, what glows in the great crater |
| 5 The Ozarks | A mechanic and his driver, trappers, woodcutters, movers, worshippers of a crater, moonshiners, a turnpike gang | Ferals in the burnt wood, a yao guai with cubs, bloatflies, mongrels, mantises |
| 6 The Great Rivers | Flooded farmers, a levee gang, ghoul fishers, lurk hunters, a mail carrier, slavers with captives, river tribals | Mirelurks and their king, giant rats, roaches, dogs |
| 7 Coal Country | Coal pickers, charcoal burners, a shift on its way, a Pitt press gang, runaways, Outcasts | Trogs, ferals, mole rats, radroaches, wild dogs, a mutant on lookout with two centaurs |
| 8 Capital Fringe | Two at a bus stop, a scavenger, evacuees, a beggar, sleeping raiders, a Talon squad, a Brotherhood patrol | A mutant camp, a behemoth, ferals, radscorpions, vicious dogs, centaurs, a protectron that sweeps |

Gangs that lie in wait stand on the high road only and are away on a calm road. Wild animals keep a good way off the bypass. At most 24 live ones are loaded at one time, the town's included.

A set piece of `stages/` gets its people with `life.group(scene, name, x, y)`: `camp.who('Salvager', u, v)`, `camp.fire(u, v)`, `camp.thing(form, u, v)`, where `v` leads to the road.

## What stands along the road

Every stretch has a theme and nine to eleven scenes of its own. `stages/` has one file for each. All of it is built from the models of New Vegas, Fallout 3 and their add-ons, and no stretch repeats the landmark of another.

| Stretch | Theme | What one sees from far | What one finds |
| --- | --- | --- | --- |
| 1 Sandy Valley | People came to the dry lake to try things out | Casino signs in the sand, a second Dinky on a broken low-loader, a field of mirrors, an airliner on its belly | One rock and three cars that hit it, a phone box with a queue, dead observers at their benches |
| 2 The Colorado | Red rock, and a river that took its valley back | A stone arch over the road, a dam with its middle gone, a town on a stone needle | A rock shop, a marina standing dry, a bus that missed the bridge |
| 3 The High Desert | So much room that people brought here whatever fitted nowhere else | Eight radio dishes, a missile set up by hand, an observatory on its mesa, plaster giants | The day they went to the moon, with a chair for the President; a hitchhiker; the town of Providence and its dud; a bar that lost its house; a man who means to fly |
| 4 The High Plains | So flat that whatever stands here stands alone | Ten cars planted like trees, a line of wind pumps, a yard of aeroplanes with one place empty, a water tower that leans on purpose | The path of a storm straight across the road, the lorries still queueing at the grain elevator, a hotel built to look out over nothing |
| 5 The Ozarks | Families on hills, and what they left behind | A roller coaster over the trees, a lodge sliding down its bluff, a home-made bridge between two camps | A reunion still seated, a farm divided across the road |
| 6 The Great Rivers | What the water brought and took | Two spans of a great bridge in a lake, a ship on a hill, a drowned power station | An angler in a tree, a graveyard that floats, a town under water to its eaves |
| 7 Coal Country | What the mountain gave, and what it cost | The tipple with its belt over the road, a company town up the hillside, the great pit and its machine, the mills of the Pitt | A still, a train that came down without brakes, a slag heap that never went out, the last shift, a strike that nobody has called off |
| 8 Capital Fringe | A hundred thousand people who all left at a quarter past eight | The Monument, a train stopped over the road, the city on the sky | A mall walled with trolleys, Juniper Court, a bus stop, the gun line and the jam it stopped, the graves, a ball field full of tents |

Between its gates every stretch goes through seven or eight lands. `countries.py` has the table: where each one begins, its soils and their colours, what grows and lies there, and whether its ground is flooded or its walls stand. No two neighbours look alike, closed land follows open land, and only the laurel hollow in Coal Country is green. Where a wall stands beside a road, `cliffs.py` leans the games' own rock against it; every other slope lies down to 40 degrees (`landforms.settled`). Plants grow on the lands by the games' own grass records, and a bare twin of each texture keeps it off roads, yards and floors.

`clearway.py` stops the build when anything but a toll stands where a truck drives, on each way that a road can lie. `landforms.worn` takes down single points of the land that no weather would leave standing.

## Authoring and acceptance

Implement regional terrain, landscape, road collision, LOD, connected navmesh, interiors, ownership, merchant containers, dialogue, weather and objectives as GECK records. Expand through a bypass by adding both city gates to the existing road network, preserving old destinations. A car transfer must preserve the same reference, passengers, cargo and seat state. Recover to a clear arrival lane if a parked car occupies the destination. The optional vehicle integration owns that operation; all routes must also work on foot.

The storm outage begins with a visible front and wind. Keep shelter lamps on a separate circuit. Workers move to the bunkhouse, the mechanic stays available, and only local yard lights lose power. Leaving a storm releases its local override. In the east use rain, ridge fog and river flooding. The safe bypass stays passable throughout. Run every job with early pickup, NPC loss, repair-before-dialogue, save mid-stage and a return from the opposite gate.

For each row in the road register drive and walk both ways; verify a real turnaround at each terminus, companion pathing, road-sign visibility and encounter activation from either side. Test initial characters at levels 1, 5/6, 14/15, 29/30 and 50+, including one starting at D.C. Check the same pre-upgrade save with a new city enabled. Compare VR frame times with the base road at the same speed, time and weather. Measure the uninterrupted first trip and the repeat trip separately. Survey and terrain tests establish actual endpoints; current cell coordinates exist only for the two [Goodsprings candidates](goodsprings.md).

## Published precedents and what they establish

| Published work | Evidence used | Application and remaining test |
| --- | --- | --- |
| Salt Lake Stories | The author describes a travel map connecting 15 small worldspaces, 100 interiors and 38 quests. | Supports splitting a campaign into authored destinations. Our continuous road driving, mounted worldspace transfer and reverse arrival are separate engineering tests. [Author's description](https://www.nexusmods.com/newvegas/mods/63332) |
| The Living Desert | The author describes travelers between trading hubs, faction patrols and population changes after quests. | Use local schedules, ownership and persistent consequences. Test vehicle encounters for late pop-in and duplicate NPCs on reload. [Author's description](https://www.nexusmods.com/newvegas/mods/64623) |
| Sweet Pain NV | The author describes rebalancing A World of (Less) Pain for early and mid-level play. | Audit rewards and danger per location, including both starting directions. Our actual odds and cap budgets require TTW playtesting. [Author's description](https://www.nexusmods.com/newvegas/mods/81523?tab=description) |
| Desert Natural Sandstorms | The author describes adding storm weathers to Desert Natural Weathers, with credited third-party assets. | Compare storm readability; use the verified stock Hidden Valley assets for the first region. Test any optional weather patch independently. [Author's description](https://www.nexusmods.com/newvegas/mods/80817) |

These are design references. No listed mod was installed or launched for this review. No published example establishes this route's performance, multiplayer synchronization, exact loot balance or compatibility with the user's headset. Native baselines are the installed TTW winning records, Hidden Valley scripts and existing Uhmatt vehicle plugin. Gameplay certification requires the regional tests above.
