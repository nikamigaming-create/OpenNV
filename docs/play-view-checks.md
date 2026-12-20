# Play views

Each game has one campaign state. Run each row from an ordinary new game
or a private test save, and repeat across a map boundary. A menu launch,
a simulator pose and a playable route answer different questions. Record
failures with the owning mode. Never promote a launch to a gameplay result.

| Game | Desktop eye view | Desktop hex | OpenXR eye view | OpenXR hex |
|---|---|---|---|---|
| Fallout 1 | Cavern walk | Door and lift | Walk and turn | Select a floor cell |
| Fallout 2 | Enter temple | Use a door | Walk and turn | Move and inspect |
| Fallout 3 | Approach Dad | Reach the range | Approach and turn | Talk without losing the board |
| New Vegas | Leave the clinic | Navigate outside | Walk and turn | Select a path past an obstacle |

These are checks to perform. A pass on an individual check does not certify
the rest of the game. Treat the installed TTW profile as an additional check.

## Changing views in play

Press F6 to change the desktop view. The classic campaigns also accept V.
The active player, map, inventory and quest state stay in the same session.
A scripted camera or a source control binding can own input temporarily.
On the Touch layout hold the left stick click and tap A to change the
OpenXR view. Release before repeating. No physical headset run is implied.

In tactical view press G to cycle between a radius, hidden outlines and
the full reachable grid. Ctrl + mouse wheel adjusts the radius from one
to six steps. The default shows two. Hiding the grid leaves movement
available. A narrow passage can carry a checked step even when the
whole outline would not fit there.

In Fallout 3 and New Vegas, left-click a hex to walk the highlighted route.
Left-click a usable object or actor to approach and interact. Right-click
to turn your character toward a position without walking, talking or firing.
Drag the right button to orbit the board, drag the middle button to pan,
scroll to zoom and press Home to recenter. Shift-click uses the equipped
weapon. The sightline from your character can be blocked even if the
board camera sees the target. With a Pip-Boy, F1, F2 and F3 select its pages.

When objects overlap in hex view, click the pile to fan out its entries.
Click an entry or press 1 to 5. Use Page Up and Page Down for longer
lists. Right-click or press Escape to cancel. Choosing an entry still
requires a valid approach and the normal interaction checks.

## Repeatable checks

* In NativeNifInstanceAudit run
  `--owned-controlled-lights <Data> fallout-3 024512 024733 024734`
  to check the two vault alarm lights. The test reads the cell, loads its
  actual models and compares the emitter to the controller's colour keys.
* NativeLocomotionAudit with `--owned-hex <Data> <campaign>` checks the
  world-space corners actually submitted for drawing. It exercises different
  surface normals, shifted stair stances, two grid spacings, reversed insertion,
  independent decks, click walking, blocked edges, facing and modal controls.
  Walk both directions through the narrow passage with an off-center stance.
  Confirm a full wall still stops movement. The audit clicks up a flight and back
  down, covering multiple physical risers within a single tile length.
  Check both stacked containers, cancellation, a removed object, a solid
  wall, six coincident items and paging. Its room is synthetic. Confirm
  the visible result on a real slope.
* NativeActorCombatAudit with `<Data> --defense <campaign>` checks resistance,
  threshold, Agility and reload speed against vanilla settings. Run each audit with
  `fallout-3` and `fallout-new-vegas` using the corresponding Data folder.
* PlayAudit's `switch` sends F6 and compares the same player's transform,
  inventory, vitals, active cell, weapon draw, quest and control state.
  Its `face` and `firebody` gestures go through the gameplay viewport. An
  off-screen or occluded subject receives no shot. Confirm hits, health,
  death events and quest changes independently. With the Pip-Boy open,
  `pipitem` clicks a visible item row through the rendered device. Check
  the equipped item, ammo consumption and damage separately.
* Test-GodotXrLaunch.ps1 with `-Gameplay -RoundTrip` exercises both views.
  Only request `-StereoMovie` for a specific visual check. It samples both
  Godot eye layers after transparents, before the headset compositor.

## Capture and acceptance

* Keep recording off until a bounded check starts. Keep captures local and
  retire scratch even on failure. Preserve only requested exports.
* In flat views verify visible player or sightline, roof clearance, walkable
  floor, mouse target, UI readability, a real action and its persistent
  result. From the same slot change view twice. Reopen inventory and check
  currency, equipment, weapon state, quest stage and active map against
  the recorded state. Load after a transition.
* At the headset boundary record runtime, display rate, actual interval,
  frame identifiers, head, grip and aim validity and the action consumed.
  Inspect both eyes at the final compositor. A Godot viewport capture is
  renderer evidence only. Keep pre-compositor, simulator and headset results
  separate. Reject empty, duplicated, displaced or incomplete eyes.
* Move and turn slowly and quickly. Lean sideways, rotate each wrist, move
  hands and head in opposite directions, point near the edge of the menu,
  close and reopen it, swap views with a held trigger and lose tracking.
  Check contact at the hands, forearms, grip, sightline and wrist device in
  first person. In hex, inspect the whole player, occluding ceilings, ray,
  hovered tile, path, target and actual result of the command. Avoid
  accidental actions when changing modes. Repeat through a cell transition.
* Verify stale pose, missing hand, blank panel and tracking loss are
  detected. Review frame order, audio sync and continuity at normal speed
  and frame by frame around a transition. Ergonomics, perceived scale,
  controller alignment and comfort require a physical headset.
