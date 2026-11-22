# Goodsprings to Sandy Valley Freight

**Starting point:** inspect exterior cells in the Mojave worldspace (FalloutNV.esm, FormID 000DA726) through the isolated test profile. Coordinates below are native world X and Y. The active record survey did not establish surface height, road grade, boundary clearance or the exact road the player remembers.

| Candidate | Landmark from the read-only survey | Check in the editor |
| --- | --- | --- |
| West Pass entry | Cell (-17, 5), road end cap near (-68400, 23184). No DLC or TTW teleport door or map marker found in this cell. | Inspect both approaches to the pass, terrain, collision barriers, visibility and adjacent cells. Cell (-17, 4) holds Victor's north trigger and a YUPTTW road edit. Preserve those references and their encounter. |
| Jean freight return | Cell (-15, -4), two road pieces around (-60000, -13600), plus YUPTTW vegetation and rock edits. | Walk the connection toward Jean. The approach in cell (-16, -3) has a Wild Wasteland trigger and a TTW placement. Verify terrain, trailer clearance and load-door/quest conflicts. |

The Gate to Long 15 and Canyon Wreckage have Lonesome Road records. Keep the new loop independent of those routes. A road end cap is a mesh piece. Its presence alone tells us little about where the player can actually drive.

## First GECK session

1. Use a dedicated MO2 authoring/test profile and the New Vegas GECK. Confirm the loaded TTW/YUPTTW winners in xEdit. Inspect both candidate sites with collision and markers visible. Write down the final marker XYZ and heading and the neighboring cells affected.
2. Start a development plugin with a unique editor ID prefix such as FCWastes. Create the new exterior worldspace and its own climate. Shape a deliberately plain road loop wide enough to pass a parked truck. Give each gateway a clear, level receiving lane beyond its trigger.
3. Build the on-foot two-way links. Then exercise the vehicle mod's supported transfer path on the same gates. Record driver and passenger identities, the car reference, cargo, heading and seat state on each side. Check that a car entering at speed neither bounces between gates nor spawns inside traffic. Repeat with travel started on the destination side.
4. Once the gates pass, lay out the freight yard, sleep and work markers, doors and local navigation. Place a water source, workshop and toilets where workers could actually use them. Keep the truck turning circle clear during the market shift. Use lamps at the two exits so a player can tell them apart during a storm.
5. Test a companion following from the highway through each public interior and back. Check door links and adjacent-cell navmesh edges. Save, quit to desktop and reload while parked in the yard. Re-enter the Mojave through the other road.

## Local asset palette

Search these Editor IDs in the GECK Object Window. The master survey identified the records. Inspect scripts and the winning override before placing an activator or container.

| Purpose | Installed examples |
| --- | --- |
| Freight and housing | BoxCar, TrainYardTerminal, BoxcarWall01, ShackWallReg01, DinerNoSign, NovacMotelLobbyDoor01 |
| Services and stock | WorkBench, FusionGenerator01, LootFirstAidKit, LootAmmoBoxBulletsRND |
| Dust, wind and sound | HVDustStorm (weather), AMBHiddenValleySandstormLoop (sound), NVLimestoneDustStormHalfViz (static), NVDLC04SandStorm1x1 (localized Lonesome Road effect) |
| Midwest and eastern variety | TTW-converted Fallout 3 diner01 and ShackWallRegTall01, Capital first-aid stock. Choose appropriate western/eastern base objects as the route crosses regions. |

Create a local yard quest for the outage. In the original scripts HVSandstormWeatherAddingScript and HVSandstormWeatherRemovingScript change VHiddenValleyDustStorm state, and the removal script explicitly forces NVWastelandClear. Use the visual and sound records and implement local entry, exit and recovery with this region's own state. Verify the approach during normal weather, while the storm is active, in interiors and after travel to the other wasteland.

The verified play profile lists TaleOfTwoWastelands.esm, YUPTTW.esm and UmDrivingVIIIb.esp. Test with locally installed assets, publish original plugin records and check permissions for any third-party asset proposed for redistribution.

## Acceptance log

| Check | Status |
| --- | --- |
| Find candidate references in installed DLC and TTW records | Survey complete for both candidate cells |
| Inspect terrain and DLC/TTW conflicts in GECK and xEdit | Pending |
| Two-way car and companion transfer, both gates, save/reload | Pending |
| Finished yard, merchant, traffic, quest and storm recovery | Pending |
| Frame timing and headset drive through both exits | Pending |

Next executable task: pin down the two gate transforms in GECK before authoring the road and testing a bare two-worldspace round trip.
