# OpenNV

OpenNV by Filthy Casuals opens New Vegas up to the other games. It has two parts:

1. **Mods for New Vegas**, still being built and not yet released. They bring the
   worlds of Fallout, Fallout 2 and Fallout Tactics into New Vegas or Tale of Two
   Wastelands, flat or in a headset, and later the land between them.
2. **A clean-room C# and Godot engine** of our own, in this repository. It reads
   Fallout, Fallout 2, Fallout Tactics, Fallout 3, New Vegas and Tale of Two
   Wastelands straight from their folders.

You need your own copy of each game. Everything is read from it on your PC and it stays unchanged. We never
distribute game files. This is a free fan project, not connected with Bethesda.

**No campaign can be finished in the engine yet.** New Vegas and Fallout 3 start from
their original files and have playable stretches of their openings. Fallout and
Fallout 2 show their worlds in 3D and support parts of their openings. Headset
play has not been accepted on physical hardware. See the [plan](docs/plan.md)
for what is checked, what is partial and what comes next.

## Views

One game state feeds every view. Fallout, Fallout 2, Fallout 3 and New Vegas
offer a hex view and an eye-level view; press V or F6 to switch. OpenXR views
are experimental.

## Build and run the engine

You need Windows, the .NET SDK pinned in `global.json`, and the Godot build
pinned in `runtime/godot-toolchain.json`.

Our own 3D models lie in a GitHub release. The first command below fetches them, about 2 GB.

```powershell
.\scripts\Get-Models.ps1
$godot = .\scripts\Install-GodotToolchain.ps1 -IncludeExportTemplates
.\scripts\Start-OpenNV.ps1
```

The launcher asks for your installation folder. Saves go to your OpenNV profile;
original saves are neither read nor changed. To use a portable Mod Organizer 2
profile, add `-Mo2Profile <folder>`. Native plugin DLLs do not run.

## Check

```powershell
.\scripts\Test-GodotRuntime.ps1 -Godot $godot
```

The [plan](docs/plan.md#how-to-check) lists the checks that use owned files.
The [architecture](docs/architecture.md) page says which code owns what.
Contributors and agents follow [AGENTS.md](AGENTS.md).
