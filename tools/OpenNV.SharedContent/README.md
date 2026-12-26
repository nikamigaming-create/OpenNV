# Shared content exporter

`docs/shared-content.md` is the contract. This tool writes, checks and compares exports.

A module is an `IContentModule` and is named in `Program.cs`. It lists its parts and makes the ones that are asked for:

```csharp
foreach (var name in parts)
{
    var part = job.Begin(this, name);           // an empty folder of its own
    var catalog = job.OpenGame(part);           // everything read from the owned game is noted by itself
    part.Document("junkent", record, SharedOrigin.Local);
    part.Finish();                              // the exporter hashes the files and moves them into the export
}
```

- A document is a record with `[SharedDocument("<module>.<kind>")]`. Optional values come last and default to null.
  `dotnet run ... -- schemas` writes `shared/schemas` from these records.
- A value that may be nothing is left out when it is, and the schema never asks for it. Records of the running game may
  therefore stand in a document as they are.
- A document marked `Dense` is written without line breaks. Scripts are: with them they would be three times as long.
- Long lists go through `part.Arrays(name, origin)`. Our own models are named with `part.Model("props/wall_pod")`.
- Whatever else a part was made from is noted with `part.MadeFrom` or read with `part.ReadRepository`. A part made from
  owned files is `local` as a whole. What is authored gets a part of its own.
- `part.Unsupported(identity, reason)` says what could not be exported.
- `Version` of a module goes up when its code writes something else for the same input. Otherwise older parts stay.
- `dotnet run ... -- fixture` writes `shared/fixtures` anew from the authored parts. Both it and the schemas are committed
  with the change that makes them differ; `contract-tests/SharedContentProbe` refuses anything else.

| Module | Authored parts | Local parts |
| --- | --- | --- |
| `people` | `described`, `moves` | `looks`, one for each map |
| `items` | `weapons` | `catalog`, `sounds` |
| `creatures` | `models` | `catalog`, `critters` |
| `talk` | `commands` | `state`, `quests`, `travel`, `scripts` |
| `missions` | `steps` | `entities`, `rules`, `texts`, `campaign`, `sounds`, `films`, one for each mission |

`Talk/commands.json` is the vocabulary of the scripts: what each command of the old games is given and does, in our words.
A script is read back into steps by following the compiler's stack, never by running it.

`missions` is the only module of Fallout Tactics and `Missions/steps.json` its vocabulary: what each condition and action of a
trigger is given and does. The names are those of the running game's own records, and the module refuses a book that says less or
more than there is. Open the game with `job.Tactics.OpenFor(part)`; what is read then is noted by itself.

A module that needs the running game calls `GodotParts.Write(job, this, parts)`. That starts Godot once with
`runtime/tools/SharedContent/SharedContent.tscn`. `SharedContentHost.Make` there gets the same `SharedPart` for each part and
picks the maker by the module's name. The makers and their records then live in the runtime, beside what they describe.
Open the game with `NotedGameSource.Open` and wrap it in a `NotedGameSource` for each part.
