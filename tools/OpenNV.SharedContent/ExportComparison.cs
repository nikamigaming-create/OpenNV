using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>What came, went and changed between two exports of one game, and whether their reader has to change with them.</summary>
internal sealed class ExportComparison(string olderFolder, string newerFolder)
{
    private readonly ExportManifest _older = ExportManifest.Read(olderFolder);
    private readonly ExportManifest _newer = ExportManifest.Read(newerFolder);

    internal void Print(TextWriter to)
    {
        if (_older.Game != _newer.Game) throw new InvalidDataException($"{_older.Game} and {_newer.Game} are two games.");
        Print(to, "file", Hashes(_older), Hashes(_newer));
        Print(to, "identity", Identities(olderFolder, _older), Identities(newerFolder, _newer));
        var broken = BrokenSchemas().ToArray();
        foreach (var schema in broken) to.WriteLine($"schema {schema}");
        to.WriteLine(broken.Length == 0 ? "The reader of the older export can read the newer one." : "The reader of the older export has to change.");
    }

    private static void Print(TextWriter to, string what, Dictionary<string, string> older, Dictionary<string, string> newer)
    {
        foreach (var name in newer.Keys.Except(older.Keys).Order(StringComparer.Ordinal)) to.WriteLine($"{what} came {name}");
        foreach (var name in older.Keys.Except(newer.Keys).Order(StringComparer.Ordinal)) to.WriteLine($"{what} went {name}");
        foreach (var name in newer.Keys.Where(name => older.TryGetValue(name, out var before) && before != newer[name]).Order(StringComparer.Ordinal)) to.WriteLine($"{what} changed {name}");
    }

    private static Dictionary<string, string> Hashes(ExportManifest manifest) => manifest.Files.ToDictionary(file => file.Path, file => file.Sha256);

    /// <summary>Everything with an identity, and all that is said about it.</summary>
    private static Dictionary<string, string> Identities(string folder, ExportManifest manifest)
    {
        var said = new Dictionary<string, string>();
        foreach (var file in manifest.Files.Where(file => file.Schema is not null)) Collect(JsonNode.Parse(File.ReadAllBytes(Path.Combine(folder, file.Path))), said);
        return said;
    }

    private static void Collect(JsonNode? node, Dictionary<string, string> said)
    {
        if (node is JsonArray list)
        {
            foreach (var item in list) Collect(item, said);
        }
        else if (node is JsonObject row)
        {
            if (row["Id"] is JsonValue id) said[id.ToString()] = row.ToJsonString();
            foreach (var (_, value) in row) Collect(value, said);
        }
    }

    /// <summary>A kind of document that is new, gone or in a new major version. A new minor version only adds.</summary>
    private IEnumerable<string> BrokenSchemas()
    {
        var before = Majors(_older);
        var now = Majors(_newer);
        return before.Except(now).Select(schema => $"{schema} is gone.").Concat(now.Except(before).Select(schema => $"{schema} is new."));
    }

    private static HashSet<string> Majors(ExportManifest manifest) =>
        [.. manifest.Files.Select(file => file.Schema).OfType<string>().Append(SharedDocument.Kind(typeof(ExportManifest)).Schema).Select(schema => schema.Split('.').SkipLast(1)).Select(words => string.Join('.', words))];
}
