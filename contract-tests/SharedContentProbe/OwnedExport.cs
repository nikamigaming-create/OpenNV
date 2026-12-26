using System.Runtime.InteropServices;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent;
using OpenNV.SharedContent.Creatures;
using OpenNV.SharedContent.Items;
using OpenNV.SharedContent.People;
using OpenNV.SharedContent.Talk;

namespace OpenNV.SharedContentProbe;

/// <summary>
/// Holds an export against the classes the running game asks: who stands where, what they look like, what things are, and
/// that no command of a script was lost on the way to its steps.
/// </summary>
internal sealed class OwnedExport
{
    private const int CritterType = 1, CritterPrototype = 1 << 24;

    private readonly string _folder;
    private readonly string _game;
    private readonly ClassicMapCatalog _catalog;
    private readonly HashSet<string> _unsupported;
    private readonly List<string> _complaints = [];

    private OwnedExport(string folder, IFalloutClassicOwnedSource owned)
    {
        _folder = folder;
        var manifest = ExportManifest.Read(folder);
        _game = manifest.Game;
        _catalog = new(owned, _game);
        _unsupported = [.. manifest.Files.Where(file => file.Schema == SharedDocument.Kind(typeof(UnsupportedList)).Schema)
            .SelectMany(file => Read<UnsupportedList>(file.Path).Unsupported).Select(row => row.Subject)];
    }

    internal static void Check(string folder, string install, string stage)
    {
        using var owned = NotedGameSource.Open(ExportManifest.Read(folder).Game, install);
        var export = new OwnedExport(folder, owned);
        var actors = export.CheckPlaced();
        var looks = export.CheckLooks(stage);
        var items = export.CheckItems();
        var critters = export.CheckCritters();
        var (procedures, commands) = export.CheckScripts();
        Expect.None(export._complaints, $"The export of {export._game}");
        Console.WriteLine($"OPENNV_SHARED_CONTENT_OWNED_PASS game={export._game} placed={actors} looks={looks} items={items} critters={critters} procedures={procedures} commands={commands}");
    }

    private T Read<T>(string path) => SharedDocument.Read<T>(File.ReadAllBytes(Path.Combine(_folder, path)));

    private void Same(object? exported, object? owned, string what)
    {
        if (!Equals(exported, owned)) _complaints.Add($"{what} is {exported ?? "nothing"}, but the game says {owned ?? "nothing"}.");
    }

    private int CheckPlaced()
    {
        var count = 0;
        foreach (var map in _catalog.Maps)
        {
            var level = _catalog.Load(map);
            var exported = Read<PlacedPeople>($"people/placed/{SharedIdentity.MapName(map)}.json").Actors.ToDictionary(actor => actor.Id);
            var placed = level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == CritterType).ToArray();
            Same(exported.Count, placed.Length, $"The number of people on {map}");
            foreach (var actor in placed)
            {
                var id = SharedIdentity.Placed(_game, level.Path, actor.Elevation, actor.Serial);
                if (exported.TryGetValue(id, out var row)) ComparePlaced(row, actor, _catalog.People.Who(level, actor));
                else _complaints.Add($"{id} is not in the export.");
            }
            count += placed.Length;
        }
        return count;
    }

    private void ComparePlaced(PlacedActor row, Fallout1NativeMapObject actor, ClassicIdentity who)
    {
        Same(row.Person, who.Person?.Identity, $"The person behind {row.Id}");
        Same((row.Female, row.Old, row.Kind), (who.Female, who.Old, who.Kind), $"The nature of {row.Id}");
        Same((row.Tile, row.Rotation), (actor.Tile, actor.Rotation), $"The place of {row.Id}");
        Same(row.Critter, SharedIdentity.Critter(_game, actor.Pid), $"The kind of {row.Id}");
        var voice = ClassicVoices.For(_game, who);
        Same(row.Voice, new ActorVoice(voice.Id, voice.Pitch, voice.Seed), $"The voice of {row.Id}");
        Same(string.Join(' ', row.Carries.Select(item => $"{item.Item}x{item.Count}")),
            string.Join(' ', actor.Inventory.Select(item => $"{SharedIdentity.Item(_game, item.Pid)}x{item.Quantity}")), $"The bag of {row.Id}");
    }

    private int CheckLooks(string data)
    {
        using var stage = RuntimeLiveContentSource.Open(data, RuntimeLiveContentSource.FalloutNewVegasGame,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(data), includeImplicitPlugins: false);
        using var records = FalloutPluginStack.Load(stage.PluginSources);
        var recipe = ClassicHumanRecipe.Read(File.ReadAllBytes(Path.Combine(OurRepository.Root, "runtime", ClassicHumanRecipe.Path)));
        var dressing = new ClassicDressing(stage, records, recipe, localFaces: null);
        var exported = Read<PeopleLooks>("people/looks.json").Looks.ToDictionary(look => look.Person);
        var people = ClassicPeople.Known.Where(person => person.Campaign == _game).ToArray();
        Same(exported.Count, people.Length, "The number of looks");
        foreach (var person in people.Where(person => person.Face is not null))
            CompareLook(exported[person.Identity].Look!, dressing.Portray(person), person.Identity);
        return people.Length;
    }

    private void CompareLook(HumanLook look, ClassicDressed dressed, string id)
    {
        var appearance = dressed.Appearance;
        Same(look.Donor.Form, $"{dressed.Face.ObjectId:x6}", $"The donor of {id}");
        Same(look.Hair?.Form, appearance.Hair is { } hair ? $"{hair.ObjectId:x6}" : null, $"The hair of {id}");
        Same(look.Eyes?.Form, appearance.Eyes is { } eyes ? $"{eyes.ObjectId:x6}" : null, $"The eyes of {id}");
        Same(string.Join(' ', look.Parts.Select(part => part.Model)), string.Join(' ', appearance.Models.Select(part => part.ModelPath)), $"The body of {id}");
        Same(string.Join(' ', (look.Outfits ?? []).Select(outfit => outfit.Model)), string.Join(' ', dressed.Ours.Select(outfit => $"models/people/{outfit.File}.glb")), $"Our clothes of {id}");
        var face = appearance.FaceGen;
        foreach (var (numbers, bytes) in new[] { (look.Face!.Even, face.SymmetricGeometry), (look.Face.Uneven, face.AsymmetricGeometry), (look.Face.Skin, face.SymmetricTexture) })
            if (!MemoryMarshal.AsBytes<float>(numbers).SequenceEqual(bytes)) _complaints.Add($"The face of {id} has other numbers.");
    }

    private int CheckItems()
    {
        var definitions = new ClassicItemDefinitions(_catalog);
        var kinds = Fallout1NativeLists.Read(_catalog.Read("proto/items/items.lst", out _)).Count;
        var exported = Read<ItemCatalog>("items/catalog.json").Items.ToDictionary(item => item.Pid);
        for (var pid = 1; pid <= kinds; pid++)
        {
            var id = SharedIdentity.Item(_game, pid);
            if (!exported.TryGetValue(pid, out var row))
            {
                if (!_unsupported.Contains(id)) _complaints.Add($"{id} is neither exported nor unsupported.");
                continue;
            }
            var item = definitions.Read(pid);
            Same((row.Name, row.Weight, row.Size, row.Cost, (int)row.Kind), (item.Name, item.Weight, item.Size, item.Cost, item.Subtype), $"What {id} is");
            Same((row.Weapon?.MinimumDamage, row.Weapon?.MaximumDamage, row.Weapon?.Capacity, row.Weapon?.Calibre),
                (item.Weapon?.MinimumDamage, item.Weapon?.MaximumDamage, item.Weapon?.Capacity, item.Weapon?.Caliber), $"How {id} strikes");
        }
        return exported.Count;
    }

    private int CheckCritters()
    {
        var exported = Read<CritterKinds>("creatures/critters.json").Kinds;
        var kinds = Fallout1NativeLists.Read(_catalog.Read("proto/critters/critters.lst", out _)).Count;
        Same(exported.Length + Enumerable.Range(1, kinds).Count(number => _unsupported.Contains(SharedIdentity.Critter(_game, number))), kinds, "The number of kinds of critters");
        foreach (var row in exported)
        {
            var number = int.Parse(row.Id.Split('/')[^1], System.Globalization.CultureInfo.InvariantCulture);
            var kind = ClassicCritterDefinition.Read(_catalog.Read(Fallout1NativeObjectGraphReader.ResolvePrototype(_catalog, CritterPrototype | number).LogicalPath!, out _));
            if (!row.Stats.AsSpan().SequenceEqual(kind.Stats) || !row.Skills.AsSpan().SequenceEqual(kind.Skills)) _complaints.Add($"{row.Id} has other stats or skills.");
        }
        return exported.Length;
    }

    private (int Procedures, int Commands) CheckScripts()
    {
        var names = Read<CommandBook>("talk/commands.json").Commands.Where(command => command.Only is null || command.Only == _game)
            .ToDictionary(command => ushort.Parse(command.Code, System.Globalization.NumberStyles.HexNumber, System.Globalization.CultureInfo.InvariantCulture), command => command.Name);
        var (procedures, commands) = (0, 0);
        foreach (var file in Directory.EnumerateFiles(Path.Combine(_folder, "talk", "scripts"), "*.json"))
        {
            var script = Read<ScriptDocument>($"talk/scripts/{Path.GetFileName(file)}");
            if (script.Procedures.Length == 0) continue;
            var path = $"scripts/{Path.GetFileNameWithoutExtension(file)}.int";
            var program = ClassicNativeIntReader.Read(_catalog.Read(path, out _), path);
            foreach (var procedure in program.ProcedureOrder.Where(row => row.Name.Any(letter => letter != '.') && !_unsupported.Contains($"{script.Id}/{row.Name}")))
            {
                var end = procedure.CanonicalEpilogueOffset ?? int.MaxValue;
                var compiled = procedure.Instructions.Where(row => row.Offset < end && names.ContainsKey(row.Opcode)).Select(row => names[row.Opcode]).Order(StringComparer.Ordinal).ToArray();
                var steps = script.Procedures.Single(row => row.Name == procedure.Name).Steps;
                var told = DoneIn(steps).Order(StringComparer.Ordinal).ToArray();
                Same(string.Join(' ', told), string.Join(' ', compiled), $"What {script.Id}/{procedure.Name} does");
                procedures++;
                commands += compiled.Length;
            }
        }
        return (procedures, commands);
    }

    private static IEnumerable<string> DoneIn(IEnumerable<ScriptStep> steps) => steps.SelectMany(step =>
        new[] { step.Do }.OfType<string>().Where(name => name != "declare").Concat(DoneIn([.. step.With ?? [], .. new[] { step.To, step.If, step.While, step.Answer }.OfType<ScriptValue>()]))
            .Concat(DoneIn(step.Then ?? [])).Concat(DoneIn(step.Else ?? [])).Concat(DoneIn(step.Repeat ?? []))
            .Concat((step.ElseIf ?? []).SelectMany(further => DoneIn([further.If]).Concat(DoneIn(further.Then)))));

    private static IEnumerable<string> DoneIn(IEnumerable<ScriptValue> values) =>
        values.SelectMany(value => new[] { value.Do }.OfType<string>().Concat(DoneIn(value.With ?? [])));
}
