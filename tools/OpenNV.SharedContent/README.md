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
- Long lists go through `part.Arrays(name, origin)`. Our own models are named with `part.Model("props/wall_pod")`.
- Whatever else a part was made from is noted with `part.MadeFrom` or read with `part.ReadRepository`. A part made from
  owned files is `local` as a whole. What is authored gets a part of its own.
- `part.Unsupported(identity, reason)` says what could not be exported.
- `Version` of a module goes up when its code writes something else for the same input.

A module that needs the running game calls `GodotParts.Write(job, this, parts)`. That starts Godot once with
`runtime/tools/SharedContent/SharedContent.tscn`. `SharedContentHost.Make` there gets the same `SharedPart` for each part and
picks the maker by the module's name. The makers and their records then live in the runtime, beside what they describe.
Open the game with `NotedGameSource.Open` and wrap it in a `NotedGameSource` for each part.
