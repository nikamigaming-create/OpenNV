using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>
/// Reads an export of one game the way a stranger would, without the owned games: do the files say what the schemas
/// promise, is everything there that is named, is nothing named twice, and may each file be where it is.
/// </summary>
internal sealed partial class ExportCheck(string folder, string shared)
{
    private readonly List<string> _complaints = [];
    private readonly Dictionary<string, string> _named = [];
    private readonly List<(string Identity, string Where)> _references = [];
    private readonly Dictionary<string, SchemaRules> _schemas = [];
    private readonly HashSet<string> _files = [];

    // The module in which a kind of thing gets its identity.
    private static readonly Dictionary<string, string> Homes = new()
    {
        ["person"] = "people",
        ["placed"] = "people",
        ["item"] = "items",
        ["creature"] = "creatures",
        ["critter"] = "creatures",
        ["map"] = "world",
        ["talk"] = "talk",
        ["film"] = "films",
        ["mission"] = "missions",
        ["entity"] = "missions",
    };

    /// <summary>Everything that is wrong. With partial, parts that were never exported are no fault.</summary>
    internal IReadOnlyList<string> Run(bool partial = false, bool forPackage = false)
    {
        CheckSchema(ExportManifest.FileName);
        if (_complaints.Count > 0) return _complaints;
        var manifest = ExportManifest.Read(folder);
        CheckFiles(manifest);
        if (forPackage) Complain(manifest.Files.Where(file => file.Origin != SharedOrigin.Authored).Select(file => $"{file.Path} is local and may not be in a package."));
        if (!partial) Complain(manifest.Modules.SelectMany(module => module.Missing.Select(part => $"{module.Name}/{part} was never exported.")));
        foreach (var file in manifest.Files.Where(file => file.Schema is not null && _files.Contains(file.Path))) CheckDocument(manifest.Game, file);
        CheckReferences(manifest);
        CheckRetired();
        return _complaints;
    }

    private void Complain(IEnumerable<string> complaints) => _complaints.AddRange(complaints);

    private void CheckFiles(ExportManifest manifest)
    {
        // Parts may share a file that is named after what it holds.
        foreach (var file in manifest.Files.Distinct())
        {
            if (!_files.Add(file.Path)) _complaints.Add($"{file.Path} is listed as two different files.");
            else if (!File.Exists(Path.Combine(folder, file.Path))) _complaints.Add($"{file.Path} is missing.");
            else if (!file.IsIntact(folder)) _complaints.Add($"{file.Path} is not the file that was exported.");
        }
        Complain(ExportFolder.Files(folder).Where(file => file != ExportManifest.FileName && !_files.Contains(file)).Select(file => $"{file} belongs to nothing."));
        Complain(manifest.Modules.GroupBy(module => module.Name).Where(same => same.Count() > 1).Select(same => $"The module {same.Key} is listed twice."));
        var models = manifest.Models.Select(file => file.Path).ToHashSet();
        Complain(manifest.Models.Where(file => file.Origin != SharedOrigin.Authored).Select(file => $"{file.Path} says it is local, but models are ours."));
        Complain(manifest.Modules.SelectMany(module => module.Parts).SelectMany(part => part.Models).Distinct()
            .Where(name => !models.Contains(SharedModels.InExport(name))).Select(name => $"The model {name} is missing."));
        Complain(manifest.Modules.SelectMany(module => module.Parts).Where(IsMadeFromOwned).SelectMany(part => part.Files)
            .Where(file => file.Origin == SharedOrigin.Authored).Select(file => $"{file.Path} says it is authored, but it was made from the player's own games."));
    }

    // A part is ours or it is not. Whoever has both makes two parts of them.
    private static bool IsMadeFromOwned(ExportedPart part) => part.MadeFrom.Any(input => input.Store != SharedStore.Repository && input.Sha256 is not null);

    private void CheckDocument(string game, ExportedFile file)
    {
        var document = CheckSchema(file.Path);
        if (document is null) return;
        if ((string?)document["Schema"] != file.Schema) _complaints.Add($"{file.Path} is not the {file.Schema} it is listed as.");
        // What is unsupported may well be missing.
        if (file.Schema != SharedDocument.Kind(typeof(UnsupportedList)).Schema) Walk(document, game, file.Path);
        CheckLand(document, file.Path);
    }

    private void CheckLand(JsonNode document, string path)
    {
        try { Complain(new LandCheck(folder).Complaints(document).Select(complaint => $"{path}: {complaint}")); }
        catch (Exception error) when (error is JsonException or IOException) { _complaints.Add($"{path} cannot be followed: {error.Message}"); }
    }

    private JsonNode? CheckSchema(string path)
    {
        try
        {
            var document = SharedDocument.Parse(File.ReadAllBytes(Path.Combine(folder, path)));
            var name = (string?)document?["Schema"] ?? "";
            if (Rules(name) is not { } rules) _complaints.Add($"{path} has the unknown schema '{name}'.");
            else Complain(rules.Complaints(document).Select(complaint => $"{path}: {complaint}"));
            return document;
        }
        catch (Exception error) when (error is JsonException or FileNotFoundException or DirectoryNotFoundException)
        {
            _complaints.Add($"{path} cannot be read: {error.Message}");
            return null;
        }
    }

    private SchemaRules? Rules(string schema)
    {
        if (_schemas.TryGetValue(schema, out var known)) return known;
        if (!SchemaName().IsMatch(schema)) return null;
        var file = Path.Combine(shared, "schemas", SchemaFiles.FileName(schema));
        if (!File.Exists(file)) return null;
        return _schemas[schema] = new(JsonNode.Parse(File.ReadAllBytes(file))!.AsObject());
    }

    /// <summary>Id gives something its identity. The same words anywhere else speak of it.</summary>
    private void Walk(JsonNode? node, string game, string where)
    {
        switch (node)
        {
            case JsonArray list:
                foreach (var item in list) Walk(item, game, where);
                break;
            case JsonObject row:
                if (row["Id"] is JsonValue id && id.GetValueKind() == JsonValueKind.String) Name((string)id!, game, where);
                if (row.ContainsKey("Offset") && row.ContainsKey("File")) CheckArray(row.Deserialize<SharedArray>()!, where);
                foreach (var (_, value) in row.Where(property => property.Key != "Id")) Walk(value, game, where);
                break;
            case JsonValue text when text.GetValueKind() == JsonValueKind.String:
                var words = (string)text!;
                if (Identity().IsMatch(words)) _references.Add((words, where));
                else if (ExportedPath().IsMatch(words) && !_files.Contains(words)) _complaints.Add($"{where} names {words}, which is not in the export.");
                break;
        }
    }

    private void Name(string identity, string game, string where)
    {
        if (!Identity().IsMatch(identity)) return;
        if (!identity.StartsWith(game + "/", StringComparison.Ordinal)) _complaints.Add($"{where} names {identity}, which belongs to another game.");
        if (!_named.TryAdd(identity, where)) _complaints.Add($"{identity} is in {where} and in {_named[identity]}.");
    }

    private void CheckArray(SharedArray array, string where)
    {
        var place = Path.Combine(folder, array.File);
        if (!File.Exists(place)) return;
        if (array.Offset < 0 || array.Count < 0 || array.Offset + (long)array.Count * SharedArrays.ElementSize(array.Type) > new FileInfo(place).Length)
            _complaints.Add($"{where} asks for more than {array.File} holds.");
    }

    /// <summary>Whoever is spoken of must be there, as far as their module was exported completely.</summary>
    private void CheckReferences(ExportManifest manifest)
    {
        var complete = manifest.Modules.Where(module => module.Missing.Length == 0).Select(module => module.Name).ToHashSet();
        Complain(_references.Where(row => !_named.ContainsKey(row.Identity) && complete.Contains(Homes[row.Identity.Split('/')[1]]))
            .Distinct().Select(row => $"{row.Where} speaks of {row.Identity}, who is not there."));
    }

    private void CheckRetired()
    {
        var retired = SharedDocument.Read<RetiredIdentities>(File.ReadAllBytes(Path.Combine(shared, "retired.json")));
        Complain(retired.Identities.Where(row => _named.ContainsKey(row.Identity)).Select(row => $"{row.Identity} was retired and may not be used again."));
    }

    [GeneratedRegex(@"^opennv-shared/[a-z.-]+/v\d+\.\d+$")]
    private static partial Regex SchemaName();

    [GeneratedRegex(@"^fallout-(1|2|tactics)/(person|placed|item|creature|critter|map|talk|film|mission|entity)/\S+$")]
    private static partial Regex Identity();

    [GeneratedRegex(@"^(models|world|districts|people|items|creatures|talk|films|missions)/\S+\.(glb|png|bin|json)$")]
    private static partial Regex ExportedPath();
}

/// <summary>Identities that were published once and are gone. They are never given again.</summary>
[SharedDocument("retired")]
internal sealed record RetiredIdentities(RetiredIdentity[] Identities);

internal sealed record RetiredIdentity(string Identity, string Reason);
