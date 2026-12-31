using System.Text.Json;
using System.Text.Json.Nodes;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Reads a version-three game without writing to the player's file. That version predates wounds
/// and did not store a weapon's range class. Resolve missing data against the installed entities.</summary>
internal static class TacticsEarlierSave
{
    internal static TacticsGameSave Read(JsonElement document, TacticsContent content)
    {
        var root = JsonObject.Create(document) ?? throw new InvalidDataException("The saved game is empty.");
        root["Version"] = TacticsGameSave.CurrentVersion;
        if (root["Mission"]?["Soldiers"] is JsonArray soldiers)
        {
            foreach (var person in soldiers)
            {
                var row = person!.AsObject();
                row.Add("Injuries", (int)TacticsInjury.None);
                row.Add("RecoversAt", null);
            }
        }
        var kits = new Lazy<ILookup<string, TacticsGearKind>>(() => Weapons(content).ToLookup(gear => gear.Name, StringComparer.OrdinalIgnoreCase));
        var actors = new Dictionary<string, TacticsActor>(StringComparer.OrdinalIgnoreCase);
        Visit(root);
        return root.Deserialize<TacticsGameSave>(TacticsSave.Options) ?? throw new InvalidDataException("Empty Tactics game.");

        void Visit(JsonNode? node)
        {
            if (node is JsonArray list)
            {
                foreach (var child in list) Visit(child);
            }
            else if (node is JsonObject fields)
            {
                if (fields["Weapon"] is JsonObject weapon && weapon["Modes"] is JsonArray modes)
                {
                    var name = fields["Name"]!.GetValue<string>();
                    var sprite = fields["Sprite"]!.GetValue<string>();
                    var choices = kits.Value[name].Where(kind => string.Equals(kind.Sprite, sprite, StringComparison.OrdinalIgnoreCase));
                    foreach (var item in modes)
                    {
                        if (item is not JsonObject written) throw new InvalidDataException($"Invalid firing mode for {name}.");
                        var old = written.Deserialize<TacticsArmsMode>(TacticsSave.Options) ?? throw new InvalidDataException($"Missing firing mode for {name}.");
                        // A bare-handed blow, including one defined within an actor, has no range penalty.
                        if (!TacticsFightRules.UsesRange(old)) continue;
                        var lengths = choices.SelectMany(kind => kind.Weapon!.Modes)
                            .Where(mode => mode.Name == old.Name && mode.Metres == old.Metres && mode.Movement == old.Movement)
                            .Select(mode => mode.MetresEachPerception).Distinct().ToArray();
                        if (lengths.Length != 1) throw new InvalidDataException($"Cannot resolve the saved range for {name} / {old.Name} ({sprite}, {lengths.Length} matches).");
                        written.Add("MetresEachPerception", lengths[0]);
                    }
                }
                if (fields["Sheet"] is JsonObject sheet && sheet["File"]?.GetValue<string>() is { Length: > 0 } file)
                {
                    if (!actors.TryGetValue(file, out var actor)) actors.Add(file, actor = content.Actor(file));
                    sheet["TakesCover"] = actor.Mind?.TakesCover ?? false;
                    if (!sheet.ContainsKey("StandHeight")) sheet["StandHeight"] = actor.State.StandHeight;
                }
                foreach (var pair in fields) Visit(pair.Value);
            }
        }
    }

    private static IEnumerable<TacticsGearKind> Weapons(TacticsContent content)
    {
        var reader = new TacticsGearReader();
        var others = new TacticsEntityReader(new Dictionary<int, TacticsEntity>());
        foreach (var file in content.Install.Files(".ent"))
        {
            var entity = TacticsEntity.ReadFile(content.Install.Read(file), file);
            if (entity.Kind != "Weapon") continue;
            yield return reader.Gear(TacticsItem.Read(entity, others))!.Kind;
        }
    }
}
