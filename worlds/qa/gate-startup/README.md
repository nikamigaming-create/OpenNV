# Automatic gate registration QA candidate

Existing Sandy Valley geometry is production source, not a new DC connector. The
existing build's boot-time `gr_` callback previously needed a manual console
registration. This candidate removes that early registration and uses JIP's
load-or-new-game runner. The gate polls in gameplay and retires before the next
load; the existing three-frame seat restore remains independent from movement.

The `overlay` folder only replaces the two startup text scripts. Never stage in
the main play profile. With MO2's **FC Wastes Loop QA** selected, stage only these
two files over matching QA copies, preserve original bytes for restoration, and
keep the same ESP. Do not change the save, worlds, references, vehicle plugin,
default profile, executable, launcher, or tracker configuration.

Acceptance: cold load Before West, observe a successful native registration
without console commands that register it, drive West Pass and check original
vehicle/cargo/passenger, cold reload at Sandy Freight and drive back via Jean.
Test a second load within one process and a new game. Each boundary should fire
once. Check a missing vehicle plugin and a walk-up both fail closed. Uninstall the
QA overlay by restoring the two matching original files.

Reference: JIP's installed build still needs runtime verification. The local
public source shows `kRunOn_LoadOrNewGame` on successful PostLoadGame/NewGame and
uses bit 8 to retire a main-loop registration on load. GECK API references:
https://geckwiki.com/index.php?title=JIP_Script_Runner and
https://geckwiki.com/index.php?title=SetGameMainLoopCallback.

