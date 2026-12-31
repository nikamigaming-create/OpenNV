# Architecture

There is one path from the owned installation to the screen:

```text
owned files (read-only) -> C# readers -> C# gameplay state -> Godot view
```

C# owns formats, records, scripts, quests, inventory, combat and saves. Godot
owns drawing, sound output, input devices and OpenXR. Desktop, hex and headset
views read the same state and write the same saves. Changing the view never
changes the game.

## Where things live

| Concern | Owner |
| --- | --- |
| Launch and session composition | `RuntimeCoordinator`, `RuntimeLaunchRequest`, `RuntimeLaunchValidator` |
| Installed files, archives and load order | `RuntimeLiveContentSource`, `FalloutPluginStack` |
| Models, materials and animation files | `runtime/src/Formats/Gamebryo` |
| Quests, conditions, scripts, dialogue | `runtime/src/Content`, `FalloutConditionRuntime`, `FalloutQuestScripts` |
| Placed objects, actors, movement | `runtime/src/World` |
| Player state and campaign saves | `runtime/src/Gameplay/State`, `FalloutNativeCampaignSave` |
| Fallout and Fallout 2 | `runtime/src/Campaigns/Classic`, plus one folder for each game |
| Films of Fallout and Fallout 2 | `runtime/src/Formats/Interplay` reads them, `runtime/src/Campaigns/Classic/Films` shows them: the original pictures, or a `ClassicStagedFilm` in their place |
| Menus and Pip-Boy | `runtime/src/Presentation/Ui` |
| Headset | `NativeXrRig`, `NativeXrCanvas` |
| Script extender plugins | `runtime/src/Compatibility/NativePlugins`, diagnostics only |

## Rules

- One owner for each piece of state. Do not add a second player, session, save
  or quest runner beside the live one.
- No named-location exceptions, stand-in actors, forced stages or silent
  defaults. Unsupported behavior stops with its source identity.
- Decoded files may be cached in memory. They are never written out as a second
  set of inputs.
- Original models and voices made for this project live in `art` and
  `runtime/assets`. Game files never enter the repository.
- Use published formats and controlled observation. Never paste decompiled code
  or code from another engine.
- Code that no launch route, tool or check reaches is deleted. Git keeps it.
