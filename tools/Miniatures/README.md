# Miniature flights

Open **Explore.cmd** on the development machine and choose a game. **Balmora.cmd**
goes straight to Morrowind. The launcher builds with the repository's pinned
SDK and runs Godot .NET. No installation is modified.

| Control | Action |
| --- | --- |
| M | Search places and worldspaces. Enter flies to the first match. Double-click another result to choose it. |
| F | Enter free flight or return to orbit. |
| Mouse, WASD, Q/E | Look, fly and descend/ascend. Hold Shift to go faster. |
| Wheel | Change flight speed or orbit distance. |
| Space, R, End | Pause the orbit, replay the descent or jump to town. |
| H, Esc | Toggle the title or leave the current mode. Esc in orbit exits. |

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
authority. The camera flies through geometry. Moving actors require the live
actor, navigation, animation and schedule systems and are not rendered.

Morrowind uses a sea plane and places props within two cells of the selected
town. Distant static meshes need a scaled diagonal of at least 512 units.
The other five games use a four-by-four cell window for models. At low
altitude the window follows the free camera. Loading can pause flight,
especially in Boston. Detailed ground textures stay near the destination.
The viewer uses base terrain layers and diffuse textures, without full shader,
decal, terrain blending, particle, precombined mesh or water simulation.
Unresolved enable chains, unsupported meshes, untextured surfaces and editor
markers can reduce coverage. The console reports placement and texture counts.
Rendered instances do not prove visibility or gameplay parity.
