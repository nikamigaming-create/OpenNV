# Economy and loot placements

[Exact loot table](loot.csv) gives one row per outcome, the absolute percentage, exact stack count, origin master and local FormID, and the winning MO2 plugin at survey time. The regional and role pools use installed game items. All 12 distributions sum independently to 100%. A container with two rolls can produce two identical outcomes. Fixed quest items, merchant stock, carried gear and mission payouts are specified separately below.

## Place these sources once per region

| Source | Quantity per region | Contents | Ownership and reset |
| --- | --- | --- | --- |
| Public highway lay-by | 1 at each of two named high-road sites | One regional supply roll each | Unowned; one-time |
| Highway crew cache | 1 at each high-road site | Two independent rolls of the site's tier | Unowned after taking the risk; one-time |
| Bypass roadside lunchbox | 1 beside the settlement turnout | One pantry roll | Unowned; one-time |
| Dead-end cache | 1 at the named spur terminus | Two independent rolls from the assigned site pool | Unowned; one-time. Quest evidence placed separately |
| Public first-aid tin | 1 at the garage door | One clinic roll | Unowned; one-time |
| Garage locker | 1 in the workshop | One garage roll | Owned by local staff; one-time |
| Electrical cabinet | 1 at the utility room | One electrical roll | Owned by local staff; one-time |
| Boarding-house pantry | 1 in the bunkhouse | Two pantry rolls | Owned; one-time |
| Staff service drawer | 1 at the counter | One service roll | Owned; one-time |
| Hired storage | 1 clearly labeled at the public garage | Empty, no generated loot | Player-owned after hire for 10 caps, persistent; unlimited visits |
| Mission evidence, reward and job board | 1 set per regional job | Guaranteed evidence at named spur, fixed caps and XP on settlement | No sale value on evidence; one payout per save, independent of combat and inventory RNG |

Use empty visually distinct containers for other decoration. The public hub bed costs 5 caps a night; once the charter is earned the two terminal garages offer a free bed and storage. Store city hubs with two named neighborhoods under one regional budget. Put common food by the road, workshop goods in the garage and medicines inside a clinic. Unique story loot stays out of merchant and leveled pools. No repeat payouts for crossing the border or killing a respawned group.

**GECK implementation.** Put each custom list under the campaign prefix. Use equal-level entries inside a roll and nest stock item forms. Use duplicate weighted entries or equal-weight nested sublists to achieve the exact unconditional odds. For example a garage roll uses 20 equal tickets: 6 scrap, 4 tape, 3 wrench, 3 glue, 1 kit and 3 empty. An empty ticket can point to a child with Chance None 100. Parent Chance None is zero in this representation. Two rolls need independent selection (calculate for each item in count or two separate roll calls). Apply the site's saved tier to choose its highway list. Keep region and role rolls independent of player level. [GECK leveled item settings](https://geckwiki.com/index.php/LeveledItem) · [Encounter zone behavior](https://geckwiki.com/index.php?title=Encounter_Zone)

## Carried gear and trade stock

| Actor | Fixed combat gear | Pockets |
| --- | --- | --- |
| Scout | WeapNV9mmPistol, Ammo9mm × 6, ArmorLeather | Caps001 × 2 |
| Regular | WeapNVCaravanShotgun, Ammo20Ga × 4, ArmorLeather | Caps001 × 4 |
| Veteran | WeapNVCowboyRepeater, Ammo357Magnum × 6, ArmorMetal | Caps001 × 6 |
| Leader | WeapNVServiceRifle, Ammo556mm × 10, ArmorCombat | Caps001 × 10 |
| Hub guard | Weap10mmPistol, Ammo10mm × 8, ArmorLeather | Caps001 × 3 |
| Worker or merchant | Region-appropriate common civilian outfit, no sale stock in pockets | One WaterPurified; ordinary workers carry 2 caps, merchant carries 5 |

These are initial loadouts, subject to the engine's ordinary ammo consumption, item condition and corpse rules. Set highway weapons to 35%, armor to 45% condition on the initial actor loadouts where supported; confirm corpse resale at low and high Barter. Keep bosses local; a named road boss never reappears with a second reward. Use the same actor gear on eligible replacement patrols and measure whether selling repeat kills overwhelms trade. Rebalance carried gear or replenishment before increasing mission rewards.

Each hub has two merchant containers. **Provisions:** 60 caps, WaterPurified × 4, Cram × 2, Stimpak × 1, RadX × 1, plus three independent regional rolls. **Garage:** 100 caps, SpareParts × 3, ScrapElectronics × 2, DuctTape × 2, WonderGlue × 1, NVRepairKit × 1 and two regional rolls. Restock target is 72 in-game hours while away. Use merchant-owned chests and confirm actual TTW restock timing in a clean profile. Apply normal Barter pricing. After Tulsa's job the chosen broker adds two regional rolls on restock; the other retains baseline stock. After Amarillo's job the canteen adds Cram × 2 and WaterPurified × 2 per restock. Private supply containers never restock emergency loot into the road economy. Fuel consumption and compulsory toll payments are outside the first economy.

## Balance checks

At level I a pair of high-road crew caches yields four tier rolls. At 15% per roll for six caps the mean is 3.6 loose caps, before loot sales. At level IV the same four rolls yield 24 loose caps on average. An electrical dead end has a 1 − 0.85² = 27.75% chance to contain at least one sensor module. The job evidence is always present. The eight one-time missions pay 880 caps and 1,300 XP in total. Check these figures against playthrough income including corpse resale, theft, quest rewards and restocks on both starting coasts. Spot-check an empty and a duplicate result from an actual GECK chest, test save/reload and waiting away, and log Hardcore and normal outcomes separately. Vendor buyback, reset and vehicle storage require live validation.
