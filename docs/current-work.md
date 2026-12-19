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
  and reload works in both openings. V changes the flat camera. Home tracks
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
  switched back to hex before saving. This covers neither the trip to Primm
  nor combat against another actor.
* Fallout 3 ordinary controls in the nursery reached Dad, the gate, the book
  and the escorted exit to the hall. The saved CG01 stage history includes
  30, 40, 50, 70, 72–75, 80, 90 and 100. The room change, child, speech
  and Pip-Boy grant reached CG02 stage 12 in hex. A cold load, an approach
  and two replies to a party guest reached stage 21. The resulting slot
  contained the melee book with fighting disabled and fists lowered.
  Reproduce with the local PlayAudit scene, isolated profile paths and
  ordinary inputs. The opening driver's displayed quest number alone
  does not establish progress in subsequent quests.
* The indoor camera now uses active cell ownership during a floor rebuild.
  Only that camera cuts overhead scenery and foreground obstructions. The
  party transition and a conversation were checked visually. More camera
  angles, floors and actual control changes still need inspection. The
  native log retains per-reference AI, media, shader and save failures.
  Only a confirmed slot write produces a saved notification.
* The five launcher choices reached tracked stereo draws under the Meta
  simulator with head, controller and UI-surface checks. Capture was disabled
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
  The first FO2 melee encounter still stops at the additional-participant
  perception and hostility decision.

## Next owners

Exercise the party guest's Travel package targeting a live actor, its
continuation on load and the next birthday objectives. Investigate linked
Guard packages and missing placed sound files separately. Verify the exterior
route from Goodsprings to Primm with native movement and shared state.
Use Measure-ClassicWorlds.ps1 against each installation to rank unresolved
source families. Verify structural joins, door poses, mounted equipment,
light and floor placement in affected maps. Check actual player visibility
and access separately. The FO1 world-map exit, clock progression and combat
need ordinary input routes. Repeat the selected owned-data checks and the
full runtime gate before publishing. No whole-game, physical XR or retail
parity claim is accepted.
