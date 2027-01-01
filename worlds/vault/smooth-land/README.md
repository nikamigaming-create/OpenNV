# Smooth Land

New Vegas stutters when new land comes in. We looked at what its main thread did in the long frames of a fast flight and found five waits. In a film of the same flight we found one blink.

- **The crossing.** Into a cell whose files still load, the game waits in naps of 50 ms. The naps are now 1 ms when the player crosses into a cell. Loading screens keep the long ones. The game still waits until the land is there, so nobody falls through it.
- **The textures.** Drawing took the renderer's lock for every texture and waited while the loader made another one. A finished texture no longer needs the lock.
- **The clock.** The game timed each picture with a clock that moves about every 15.6 ms. If that had not moved, it slept. It now reads an exact clock and does not sleep. Leave the display's own sync on: physics at hundreds of pictures a second is not checked yet.
- **The loading pictures.** A picture file without its smaller sizes gets them made on the spot, on the main thread. That took about 20 ms for each picture of a loading screen and was done again at every door, even at doors that only fade to black. Nobody sees those sizes on a screen of 960 lines or more, so these pictures are now made in their own size only. The three pictures at the start of the game took 1.5 seconds together and now take 5 ms. In the headset nothing changes.
- **The memory pages.** For small things the game takes memory out of pages of 4 KB. It looked for a free one from the start of a list, number by number, each time, and a door takes thousands. The search now reads 32 numbers at a time and finds the same page (`free_page.hpp`). It remembers nothing, runs under the game's own lock and changes nothing else about the game's memory. It stays out if TTWVR is loaded or if the code is not the one it knows. Flat only, `bFastPages=0` turns it off.
- **The rooms.** What stands in a room is written in the plugin files, so it can be known before the player has ever been there. With `bRoomsAhead=1` a thread of our own reads every interior of the load order once at the start, and the models of the room behind the nearest door are loaded by the game's own loader while the player walks up to it. Nothing is placed ahead. At most two rooms are held, none when less than 700 MB of address space is free. Flat only, and off by default until it is proven.
- **The far blocks.** With a big far-land pack the game copies every block of far buildings and rocks that has loaded to the graphics card in one picture. It now stops after 2 ms and goes on in the next picture. Loading screens still copy them all.
- **The blink.** When far land changes to finer or coarser pieces, the old ones went in the same picture that brought the new ones. The new ones do not show until the next picture, so whole mountains vanished for one. The old ones now stay for two pictures more.

Both modes load the same DLL. The table that keeps track of terrain transitions grows through the public xNVSE FormHeap allocation and release calls. This uses the game's active memory provider, including TTWVR's redirects in stereo. Smooth Land installs no allocator. It drops old keys on load, new game and return to the main menu, and serializes none of them. Each hook checks the game's code first and stays out if another mod was there before. Each can be switched off in `OpenNVSmoothLand.ini`. `OpenNVSmoothLand.log` in the game's folder says what is on.

For one MO2 profile with automatic graphics selection, see [OpenNV flat DXVK](../flat-dxvk/README.md). The standalone plugin still works with the system renderer.

The terrain manager uses the xNVSE main game loop for its frame number. Block attachment and pending swaps continue to work with the clock setting off. The timer hook only measures time. A helper thread cannot advance the handoff.

## Cell lookup

An exterior cell has signed grid coordinates. Without a lookup table the loader may scan many entries in a master to find the cell, or to decide that the master has no entry there. [Cell Offset Generator](https://www.nexusmods.com/newvegas/mods/92182) and its [published work on missing offsets](https://github.com/WallSoGB/Fallout-Cell-Offset-Generator/tree/0669344bd8deb439b8eb8abc3a925c42a3b43c65) identify this problem.

With `bIndexCells=1`, Smooth Land does one pass at xNVSE DeferredInit. It uses the [native file cursor](https://github.com/carxt/JohnnyGuitarNVSE/blob/de79e2fc33d3b16ac128194784266f92258baa7b/JG/internal/Game/Bethesda/TESFile.cpp) and [world queries](https://github.com/carxt/JohnnyGuitarNVSE/blob/de79e2fc33d3b16ac128194784266f92258baa7b/JG/internal/Game/Bethesda/TESWorldSpace.cpp) on an independent thread. The game opens the files and decodes the fields. The worker skips child groups by their declared extent. It compares each slot with the game's answer and checks representative results with the game's original search. The main thread joins the worker before publishing anything.

The [x86 file layout](https://github.com/frakkin64/commonlibnv/blob/febc19faf8c47233921a7ed03e37c09bd9c16ad4/include/RE/T/TESFile.h) has a 24-byte current header, distinct file and record offsets, and an endian conversion flag. Only the little-endian layout is accepted. Each table holds 32-bit offsets relative to the owning world header, with zero for an absent cell. The game thread rechecks the owner, bounds and base before offering a fully initialized FormHeap allocation to a vacant slot. Another provider's table always wins. Published storage belongs to the game. The plugin never changes the world's extent, schedules cell loads, rewrites a master or stores offsets in a save.

Startup time pays for this work. Non-masters, existing tables and unsupported groups stay on the normal path. A duplicate slot, an unknown header or a disagreement rejects the whole affected table. The log separates installed and skipped tables. To test against another index provider, enable one provider at a time.

For an independent check add `--trace --audit-cells` to a private flat or stereo flight. It queries the same cells and empty slots on both sides of publication. After exit, the C# diagnostic reconstructs every published table from [the plugin reader](../../../runtime/src/Content/FalloutPluginReader.cs) using the disposable profile's winning files and compares every slot. The audit leaves no launch cache.

Build with `build.cmd`. Use `FC_QUICK=5`, `FC_SMOOTH=0` or `1`, and `FC_TRAVERSAL_XR=1` for TTWVR in the simulated headset with `game-wire/graphics_wire.py`.

It needs Fallout: New Vegas 1.4.0.525 and xNVSE 6 or newer.
