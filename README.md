# OpenNV

OpenNV is a clean-room C# and Godot engine for Fallout, Fallout 2, Fallout 3,
New Vegas and Tale of Two Wastelands. It reads the installation you own, leaves
it unchanged and never distributes game files.

**No campaign can be finished in it yet.** New Vegas and Fallout 3 start from
their original files and have playable stretches of their openings. Fallout and
Fallout 2 show their worlds in 3D and support parts of their openings. Headset
play has not been accepted on physical hardware. See the [plan](docs/plan.md)
for what is checked, what is partial and what comes next.

## Views

One game state feeds every view. Fallout, Fallout 2, Fallout 3 and New Vegas
offer a hex view and an eye-level view; press V or F6 to switch. OpenXR views
are experimental.

## Build and run

You need Windows, the .NET SDK pinned in `global.json`, and the Godot build
pinned in `runtime/godot-toolchain.json`.

```powershell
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
