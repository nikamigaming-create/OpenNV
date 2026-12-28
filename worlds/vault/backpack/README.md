# The backpack in the flat game

Whoever has Kupo's headset mod (TTWVR) on this PC can open its backpack in the flat game too. Nothing of that mod comes with ours: the look of the pack
is read from the player's own copy. Without it the game's own inventory is all there is. In a headset this plugin does nothing.

B opens and closes it. Hold the left button and move the mouse to turn it, or use W, A, S and D; the wheel brings it closer. A click uses a thing or puts it on,
a right click drops one. Q and E turn the page. Guns hang outside, everything else lies inside. Keys and speeds are in `FCBackpack.ini`.

| File | |
|---|---|
| `layout.hpp` | where things go and which one the pointer is on; knows nothing of the game |
| `contents.hpp` | what the player carries, and what can be done with it |
| `finder.hpp` | looks for the pack: switched on, or lying beside our mod in the mod manager |
| `plugin.cpp` | mouse, keys, and the pack in the world |
| `try.cpp` | tries the layout without the game |

`build.cmd` builds and tries it. `game-wire/pack.sh` tests it in the game, with the pack and without.
