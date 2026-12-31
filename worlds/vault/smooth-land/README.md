# Smooth Land

New Vegas stutters when new land comes in. We looked at what its main thread did in the long frames of a fast flight and found three waits.

- **The crossing.** Into a cell whose files still load, the game waits in naps of 50 ms. The naps are now 1 ms when the player crosses into a cell. Loading screens keep the long ones. The game still waits until the land is there, so nobody falls through it.
- **The textures.** Drawing took the renderer's lock for every texture and waited while the loader made another one. A finished texture no longer needs the lock.
- **The clock.** The game timed each picture with a clock that moves about every 15.6 ms. If that had not moved, it slept. It now reads an exact clock and does not sleep. Leave the display's own sync on: physics at hundreds of pictures a second is not checked yet.

It works in flat and beside TTWVR, whose own memory and drawing it does not touch. Each part checks the game's code first and stays out if another mod was there before. Both can be switched off in `OpenNVSmoothLand.ini`. `OpenNVSmoothLand.log` in the game's folder says what is on.

Build with `build.cmd`. Compare with and without through `game-wire/graphics_wire.py`: `FC_QUICK=5`, `FC_SMOOTH=0` or `1`, and `FC_TRAVERSAL_XR=1` for TTWVR in the simulated headset.

It needs Fallout: New Vegas 1.4.0.525 and xNVSE 6 or newer.
