# Shattered America

A proposed two-way road campaign for Fallout: New Vegas running Tale of Two Wastelands and TTR. A player can leave either wasteland in their car, explore whole regions, park overnight, and come back through a different gate.

The first playable region is Sandy Valley. The West Pass gate outside Goodsprings and the Jean Freight gate lead to opposite ends of the same highway. Cistern Wells has a water plant and a vault intake. Sandy Valley Freight has a motor court, a lower commercial street and an elevated freeway crossing with approach ramps. The working plugin keeps the filename `The Long Hauls.esp` for save compatibility.

The paved loop passed the Roadster test in the simulator with manual registration of the gate callback. The same car, passenger and seven pieces of scrap reached Sandy Valley through West Pass, survived a restart from the freight save and returned to the Mojave through Jean. Both interior entrances and exits worked. Automatic callback registration still needs a fix before release. The map below shows the planned national route. Urban ruins, regional storms and the Capital landing are future regions.

![Proposed regional roads](regional-roads.png)

## How the roads fit together

Sandy Valley uses five reusable highway sections and two frontage-road layouts
in one exterior worldspace. New Vegas divides the terrain into 4,096-unit
cells. A road section can span several cells, and its outgoing lane center
becomes the next section's incoming lane center. The town kit connects to
authored junctions, then sends traffic back to the highway at its next exit.
Buildings with interiors keep their own doors.

Use vehicle-only crossings for regional travel. The Roadster gate already
requires a working vehicle in its driving state. Design the service towns,
repair stops and cargo jobs around that requirement. Give stranded players
a recovery route to a tow or loaner car. Keep the main high-speed route sparse,
with occasional crests and bends between towns. Generate distant terrain and
landmarks and measure cell attachment and collision at driving speed before
expanding the route.

## Campaign design

Read the [regional missions and danger tiers](campaign.md), [complete road register](roads.csv), [economy and placements](economy.md), [weighted item tables](loot.csv) and [regional radio plan](radio.md). The main highway is the most dangerous route in every region. Tulsa carries equal shares of Mojave and Capital programming.

## The cross-country route

| West to east | Playable geography and entrances | Settlement, inhabitants and trade |
| --- | --- | --- |
| Goodsprings and Jean | Two Mojave approaches to West Pass and Sandy Valley. High switchbacks and a lower quarry route meet at the mill. | Sandy Valley Freight. Haulers move salvage to the yard, mechanics work at the garage and the pump supplies water to both shifts. |
| Colorado River and Kingman | A steel crossing and an old river grade lead onto historic US 66. Give both roads enough room to meet and pass a truck. | A U-shaped motor court, shop, diner and bunkrooms. The tow yard buys parts. A local toll crew controls one approach. |
| Albuquerque and the high desert | Two-lane pavement, rail sidings and a slower road through town. The far ridge stays visible as the road winds toward it. | A rail depot trades water and machine parts. Give the town a residential street behind the commercial frontage. |
| Amarillo and Tulsa | Open grass, grain elevators, freight spurs and a through road around Tulsa. Mark exits on both sides of the city. | Tulsa Exchange receives western salvage and eastern supplies. A driver can take a job from one broker and deliver to the other side of town. |
| St. Louis and Louisville | Leave historic US 66 at St. Louis and follow the I-64 corridor east. Use high bridges, levee roads and distinct river approaches. | A bridge market, machine shops and brick housing. Repairing bridge power opens a second vehicle crossing from either bank. Mix Mojave street furniture with eastern industrial kits here. |
| Charleston and Shenandoah | Wooded ridges, wet pavement, lower river roads and a higher return route. I-64 connects to I-81 in Virginia. | A rail-and-coal town has an upper residential street and a lower works. A flood changes which road is quickest. Stock, buildings and ambient sounds increasingly resemble the Capital Wasteland. |
| Northern Virginia and the Capital | Follow I-81 north to I-66 east. Survey a Fairfax approach and a separate Potomac landing against the installed Capital worldspace. These are design candidates. | An outbound motor pool offers a bed, storage and an opportunity to meet a westbound caravan. Preserve TTW's existing travel and quest routes. |

Aim for around three hours of wheel time each way at ordinary cruising speed, excluding stops. This is a design target. Time a measured loop in the actual Roadster before committing to region size or a production schedule. Use open sight lines, recurring landmarks and a gradual change in buildings, vegetation, weather and trade to convey distance. Keep named gangs geographically plausible. Cargo can travel farther than the people who made it.

## How regions expand

Build each through road with permanent entry and exit markers and a bypass. Later releases can add an authored city between two existing junctions. Players can visit from either direction or stay on the highway. Keep existing placed references and destination identities stable across updates. Cross-worldspace boundaries have a load transition. Inside each region roads are continuous.

Build terrain, roads, collision, doors, interiors, quest objectives, merchant containers, encounter zones, factions, AI schedules and local weather in the New Vegas GECK against the installed TTW masters. Start with the assets shipped in players' installations. Use original named characters and local quests. Keep optional car, gang and weather integrations in compatibility plugins where dependencies require it. The first vehicle prototype must determine which operations the driving mod exposes before choosing its implementation.

## First build and acceptance

Use the [Goodsprings site survey and first build sheet](goodsprings.md). A complete milestone has a dated result, exact plugin revision and the save/profile used in an isolated test.

| Milestone | What to deliver | What proves it |
| --- | --- | --- |
| 1. Prove the gates | Survey both Mojave approaches in the GECK. Build two signed, paired gates to Sandy Valley. | Drive the complete loop in both directions. Check that walking up to a gate leaves the player on the approach. Same car, cargo and passengers arrive once, at the correct heading, with steering and exit controls working. Park, quit, reload and return. |
| 2. Finish one outpost | Garage, pump house, bunkhouse, freight platform, storage, local crew and a merchant. | Visit at opening time, night and shift change. A companion can use every public door. The mechanic reaches the bench. Purchased goods, theft and private storage behave as intended. |
| 3. Finish one storm and outage | Local dust front, warning, workers seeking shelter, loss of yard power, shelter lighting and two ways to restore service. | Save before, during and after. Leave by both gates. Reload and revisit. Weather outside the area recovers appropriately. Repairs and rewards persist once. |
| 4. Prove the regional pattern | Add a second region and an alternate route with different driving conditions. Generate distant terrain and object LOD. | Approach each junction from each direction by day and night. Compare VR frame timing on the same hardware and settings against the base highway. Check road collision, signage and distant landmarks at speed. |
| 5. Connect east, then expand | Survey the Capital gateways, build intermediate highway regions and complete the uninterrupted itinerary with planned loading boundaries. Add city districts along the bypasses. | Drive the whole route east and west on separate saves. Resume mid-route after a restart. Recheck a save made on the highway before adding a city. |

Record simulator and headset results separately. Keep local profile names, hardware and renderer settings with performance measurements. Use the current TTR baseline for comparison. Optional integrations get an enabled and a disabled run.

## Research

Bethesda's editor tutorials demonstrate kit layout, clutter, navmesh and NPC patrols. The GECK reference documents merchant-container links, encounter zones and worldspaces. Use these alongside the specific winning records in the installed profile.

- [Bethesda GECK tutorial index](https://geckwiki.com/index.php/Video_Tutorials)
- [GECK worldspaces](https://geckwiki.com/index.php/World_Spaces), [navmesh creation and cell edges](https://geckwiki.com/index.php/Navmesh_Creation_Workflow), [ownership and encounter zones](https://geckwiki.com/index.php?title=Encounter_Zone)
- [TTW compatibility guidance](https://thebestoftimes.moddinglinked.com/faq.html)
- [National Park Service historic Route 66 itinerary](https://www.nps.gov/articles/000/find-your-park-on-route-66.htm), [West Virginia exits](https://transportation.wv.gov/list-interstate-exits), [Virginia interstate junctions](https://www.vdot.virginia.gov/about/our-system/highways/exit-numbers/)
