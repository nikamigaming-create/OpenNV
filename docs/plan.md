# Miniature branch

Run [Explore.cmd](../tools/Miniatures/Explore.cmd) to choose a base game.
The standalone Godot viewer reads owned masters and archives with no gameplay
or save-state authority. See [controls and scope](../tools/Miniatures/README.md).

The six launcher destinations have been inspected locally. Balmora, Imperial
City Waterfront, Whiterun, Megaton, Goodsprings and Boston Common have textured
scenery placed from records. The newer five use a four-by-four cell model
window during low free flight. The destination index includes editor IDs and
worldspaces. A searchable entry does not establish complete city coverage.

The inspected shots have visible gaps. Megaton has missing ground around the
walls and bright objects. Boston has material and color mismatches. Terrain
layers, water, region edges and distant scenery need work. Missing models,
unresolved enable chains and unselected references remain in the denominator.
The single-master selection cannot establish mod or save-state behavior.

The next owner is the live actor runtime. The viewer counts placed actors and
direct package lists in the newer masters. It does not render residents or
run AI. Connect resolved outfits, rigs, schedules, navigation and animation to
the same actor state that owns movement. Verify an actual scheduled journey,
including idle, path changes, arrival and reload, before claiming moving crowds.
