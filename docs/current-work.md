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
  their title menus and new-game bootstrap cells. New Vegas and Fallout 3
  exercised short hex moves, obstruction rejection and return to eye view.
  Unresolved AI, sound, collision and later story progression remain open.
  Replay the title route with Test-StartMenu.ps1. See [architecture](architecture.md)
  for the MO2 reader, plugin boundary and input handling.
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

Use Measure-ClassicWorlds.ps1 against each installation to rank unresolved
source families. Verify structural joins, door poses, mounted equipment,
light and floor placement in affected maps. Check actual player visibility
and access separately. The FO1 world-map exit, clock progression and combat
need ordinary input routes. Repeat the selected owned-data checks and the
full runtime gate before publishing. No whole-game, physical XR or retail
parity claim is accepted.
