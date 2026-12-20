# Current work

## Integration

Root owns one unified launcher and runtime for Fallout 1, Fallout 2, Fallout 3,
New Vegas and an installed TTW profile. Keep classic interiors, ordinary
progression and shared flat/OpenXR state in focus. Preserve the
[implementation plan](implementation-plan.md) and the [classic game plan](classic-fallout-plan.md).
Use installed content directly. Keep recordings off outside a bounded visual check.

## Verified paths

* The Windows developer export opens its picker with a persistent per-user
  profile. The exported FO1 and FO2 openings load with no prepared assets.
  The classic player shares hex, eye and tracked play. A one-hex walk, save
  and reload works in both openings. V or F6 changes the flat camera. Home tracks
  the player again after panning. An elevator arrival resets the gameplay
  orbit so a map browser's whole-floor framing cannot carry over.
* The selected New Vegas, Fallout 3 and portable TTWVR profiles reach
  their title menus and new-game bootstrap cells. Replay the title route with
  Test-StartMenu.ps1. See [architecture](architecture.md) for the MO2 reader,
  plugin boundary and input handling.
* New Vegas ordinary hex inputs at the clinic completed the tester, couch,
  assessment, tags, traits and exit conversation. VCG01 reached 200. The
  exterior save at Doc's door cold-loaded, switched from hex to the eye
  camera, lowered and raised fists, swung at air, lowered fists again and
  switched back to hex before saving. A later cold load at the fence on
  the road through Goodsprings selected a 25-step detour in hex. The player
  walked it, switched to first person, walked farther and saved. Exterior
  travel crossed multiple cell boundaries. The shared ground corners were
  checked on uneven terrain. A round trip, Pip-Boy pages and menu dismissal
  worked west of the highway. The player walked west toward the radio
  station, changed view and saved. A cold load preserved the location.
  In Primm, a single hex click offered three stacked crates. Each opened
  a distinct placed container. The player picked up two separate pieces
  of scrap from the bench, selected the repair with parts and gained
  Enhanced Sensors. A cold load retained the repaired teammate, consumed
  parts and disabled damaged robot. ED-E stayed on the counter when the
  player moved away. The controller reported no vertical navigation
  projection at its start. Following through the door remains unverified.
* Fallout 3 ordinary controls in the nursery reached Dad, the gate, the book
  and the escorted exit to the hall. The saved CG01 stage history includes
  30, 40, 50, 70, 72–75, 80, 90 and 100. The room change, child, speech
  and Pip-Boy grant reached CG02 stage 12 in hex. A cold load, an approach
  and two replies to a party guest reached stage 21. The guest continued
  toward a live actor. Further conversations, the intercom and the diner
  exit reached stage 40. The save on the lower landing includes stage 22
  and the melee book with fighting disabled and fists lowered. The player
  walked both flights in hex using the same collision body. On a cold
  load the approach to Jonas reached stage 42 and three reply choices.
  The BB gun, three target hits, radroach kill and Dad's photo package
  reached CG02 stage 80 in a reloadable save. Turning toward Jonas in
  place in hex triggered the photo. After CG02 stage 100, the player left
  the clinic, spoke with the teacher, sat at a free desk, answered the ten
  test prompts, handed in the exam and accepted the skill tags. The player
  retraced the desk to hall route in both directions. One click covered
  fourteen hexes to the hall and the slot committed. The class exit reached
  CG03 stage 100. The next wake and conversation reached CG04 stage 10
  with a pistol and ammunition. The first ambush reached 12 and 15.
  The combat save loaded with live player contacts. Equipping the pistol
  through the rendered device and firing in hex killed the hostile guard.
  A reload kept the guard dead. The hall trigger and subsequent checkpoint
  reached stage 18. The player crossed open thresholds and climbed the next
  flight in hex. Gomez spoke in both views. In hex, a reply and another
  walk reached the upper landing. A save there records the conversation.
  A radroach died on the way to the next cell door. The equipped pistol
  reloaded from one round to twelve, conserving all 25 rounds. Clicking
  the door loaded the atrium, reached CG04 stage 33 and committed a slot
  beside the entrance. From the atrium, the player fought through the hall,
  opened the office, read the terminal and saved at stage 120. Ordinary
  controls operated both switches, the gear and the exit, reaching the
  exterior at stage 150. The old guard state blocked a subsequent save.
  Repeat from the atrium with the revised package binding. These runs
  retained an earlier script error on Gomez.
  Visual detection uses the resident bodies, sight ray
  and distance. Audio detection, stealth and retail agreement remain open.
  Standalone Fallout 3 uses resistance and an unscaled base reload clock.
  New Vegas and TTW apply threshold, minimum damage and Agility settings.
  Reload-speed perk modifiers operate on the selected base clock.
  Reproduce with the local PlayAudit scene, isolated profile paths and
  ordinary inputs. The opening driver's displayed quest number alone
  does not establish progress in subsequent quests.
* The two modern profiles pass the installed-configuration locomotion probe
  on a synthetic 163-column floor. It admits 136 complete pads, with 19
  visible within two moves on open ground. Two agents reached distinct
  positions while a wall blocked a third. A pad requires support at all
  six corners and space around the stance. A narrow edge may carry an
  independently swept step between pads. The probe does not establish
  traversal across arbitrary scenery or all combat packages.
* Weather motion and palette checks read 45 Fallout 3 and 98 New Vegas
  weather records. In Fallout 3, the placed alarm light test bound both
  animated points and sampled five source keys per instance. Colour and
  radius checks do not establish the rendered result.
* The indoor camera now uses active cell ownership during a floor rebuild.
  Only that camera cuts overhead scenery and foreground obstructions. The
  party transition and a conversation were checked visually. More camera
  angles, floors and actual control changes still need inspection. The
  native log retains per-reference AI, media, shader and save failures.
  Only a confirmed slot write produces a saved notification.
* The five launcher choices reached tracked stereo draws under the Meta
  simulator with head, controller and UI-surface checks. The four base
  campaigns passed simulated two-way view switches with movement in
  both views and distinct eye buffers before composition. Capture was disabled
  during normal use. Physical eye visibility, actual controller play and
  sustained frame timing remain unverified. The installed TTWVR profile
  resolves 28 plugins. Gameplay native extensions stay disabled. The
  isolated TTWVR plugin passes Query and Load. PostLoad raises an access
  violation before a message completes. The missing dependency at start-menu
  element creation and its ordering remain unbound.
* Test-ClassicInteriors.ps1 checked the opening cavern, three Vault 13 floors
  and three Temple of Trials floors from installed maps. The measured wall
  and ceiling samples have no open spans. These checks exclude likeness,
  other maps, dialogue, combat and navigation acceptance. The temple
  entrance walk reaches the interior in both flat cameras. The optional
  -Graphics run draws both views and checks Godot's shader log.
* The classic 3D renderer sends the installed character, skin, equipment
  and vegetation materials through the Godot environment. The gloss and
  reflectance conversion is approximate. The modern renderer retains its
  own lighting. Steel rooms use the source panel and door types and
  original Blender assemblies. The remaining flat fixtures are counted
  separately. Use ClassicHeldItemAudit for source sockets and walking.
* The FO1 control route uses a test clock to meet the source time condition.
  The scripted controls operate the door, the next MAP selects its landing
  and creates an armed resident, and a spatial script offers a three-stop
  lift. The third-floor landing, resident, inventory and callbacks survive
  cold load. See [interaction checks](classic-interactions.md).
  An ordinary FO1 overland choice reached Shady Sands. Entry had art
  and script failures. The next walk stopped on the unbound object
  visibility opcode in a timer. The FO2 opening exit reached the temple
  interior. A continuous route to the village has not passed.
  The first FO2 melee encounter still stops at the additional-participant
  perception and hostility decision.

## Next owners

Check the off-mesh follow start at an elevated counter. Require real
capsule clearance, a supported landing and a connected source floor before
continuing to the leader. Retest the full hex conversation with the posed
creature bounds and a fresh save. Check view changes during melee separately.
Verify cold restoration during Escape, including independent combat poses
and the scripted relocation at the gear. Check the exterior approach to
Megaton. Investigate missing placed sound files separately.
Use Measure-ClassicWorlds.ps1 against each installation to rank unresolved
source families. Verify structural joins, door poses, mounted equipment,
light and floor placement in affected maps. Check actual player visibility
and access separately. The next classic checks are a second overland trip,
clock progression, encounter handling and combat. Repeat the selected owned-data checks and the
full runtime gate before publishing. No whole-game, physical XR or retail
parity claim is accepted.
