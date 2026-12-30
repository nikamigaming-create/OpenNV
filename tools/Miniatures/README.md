# Miniature flights

Open **Explore.cmd** on the development machine and choose a game. **Balmora.cmd**
goes straight to Morrowind. The launcher builds with the repository's pinned
SDK and runs Godot .NET. No installation is modified.

| Control | Action |
| --- | --- |
| M | Search places and worldspaces. Enter flies to the first match. Double-click another result to choose it. |
| O | Use OpenNV’s wildlife camera when residents are available, or survey the destination. |
| N | Follow a resident. Press again to cycle. Esc returns to orbit. |
| T | Advance one game hour in the Fallout 3 or New Vegas viewer. |
| F | Enter free flight or return to orbit. |
| Mouse, WASD, Q/E | Look, fly and descend/ascend. Hold Shift to go faster. |
| Wheel | Change flight speed or orbit distance. |
| Space, R, End | Pause the orbit, replay the descent or jump to town. |
| H, Esc | Toggle the title or leave the current mode. Esc in orbit exits. |

For a continuous flight in one worldspace, run
`./Explore.ps1 -Game 1 -Place 'Seyda Neen' -Stops @('Balmora')`.
Each stop uses an exact destination name. The route loads its endpoints before
the camera moves. For a live observation run `./Explore.ps1 -Game 5 -Observe`.

Miniatures compiles the existing OpenNV FlightAudit WildlifeWatch, WildlifeHide
and WildlifeLens sources directly. The project checks this tree and the host
OpenNV checkout when nested in its local directory. For a separate checkout
set `$env:FlightSource` to the absolute `runtime/tools/FlightAudit` directory
from the OpenNV filmmaking branch (`asterisk/next`). That source is required.

From PowerShell, run `./Explore.ps1 -Game 5 -Place Goodsprings`. Use `-Steam`
to change the common folder. Alternatively run `./Fly.ps1 -Master '...\Data\Skyrim.esm' -Place WhiterunWorld`.
Use `-Place '*'` to list names for the selected world and `-World` to disambiguate.
A substring selects the shortest match. The menu covers places with height tiles,
including editor IDs and test spaces. It is not a curated city list.

Use `-Check` for headless model loading, menu search, camera and paging checks.
After building, Godot .NET accepts `--headless --path . -- audit <master> ...`
for a synthetic terrain check and per-worldspace record inventory.

## Scope

The viewer reads a single base master with its adjacent archives. It omits
plugins, loose overrides, interiors, scripts and saves. It has no gameplay
authority. The camera flies through geometry. The New Vegas and Fallout 3 adapters read the base master,
installed executable calendar and archives. They use native NPC appearance,
clothing, animation and package owners with a fresh level-one simulation.
The observer has no player, interior transitions or saved quest progress.
`--residents` checks five seconds of movement in headless Godot after the
master and destination arguments. The Morrowind reader supports a subset of
humanoid body parts, skeletal tracks and simple pathgrid wandering. Timed
packages, script changes, exact spline interpolation, obstacle avoidance and
several rigs are unresolved. Oblivion, Skyrim and Fallout 4 lack live actors.

Morrowind uses a sea plane and places props within two cells of the selected
town. Distant static meshes need a scaled diagonal of at least 512 units.
The other five games use a six-by-six cell window with a retention margin for models. At low
altitude the window follows the free camera. Loading can pause flight,
especially in Boston. Detailed ground textures stay near the destination.
The viewer mixes terrain layers from LAND weights or Morrowind texture tiles.
Shader, decal, particle, precombined mesh, distant detail and water behavior
remain incomplete.
Unresolved enable chains, unsupported meshes, untextured surfaces and editor
markers can reduce coverage. The console reports placement and texture counts.
Rendered instances do not prove visibility or gameplay parity.
