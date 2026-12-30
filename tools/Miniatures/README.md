# Miniature flights

Double-click **Balmora.cmd** on the development machine, or run
`./Fly.ps1 -Master '...\Data Files\Morrowind.esm' -Place Balmora`.
The launcher accepts a Godot .NET executable via `-Godot` and uses the repository's
pinned SDK. The original Morrowind.bsa must sit beside the master.

The ten-second descent continues into an orbit. Space pauses, R replays,
End jumps to town, H toggles the title and Esc exits. Drag horizontally to
turn or scroll to zoom. Use `-Place '*'` to list names, `-World` to select
a worldspace and `-Check` to construct the scene headlessly. A substring
selects the shortest matching name. The default world has the most height tiles.

This is a single-master viewer. It reads base placements before scripts or
save state, without plugins, loose overrides or interior cells. The Morrowind
shot uses exterior cell centers, a sea plane, hard terrain texture boundaries
and stored poses. Within two cells on each axis it attempts modeled scenery
and props. Farther away, it selects static meshes with a scaled bounding box
diagonal of at least 512 game units. Actors, dynamic lights, particle systems,
animation playback and some NIF blocks are unsupported. Inspect console counts
for omissions. A placement submitted to Godot is not evidence of visibility.

Oblivion, Skyrim SE, Fallout 3, New Vegas and Fallout 4 VR have terrain relief
and a reference index only. Supply the base master and a place name or editor
ID. The index does not establish visibility, enable-parent state or resolved
models. To run the height decoder test and inventory multiple masters after
building, run Godot .NET with `--headless --path . -- audit <master> ...`.
