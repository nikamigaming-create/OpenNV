using System.Text.Json;
using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Models;

/// <summary>Finds out who needs a model of ours that does not exist, before anything in the export is touched.</summary>
internal static class MissingModels
{
    /// <param name="folder">Where the documents lie that name the models.</param>
    internal static void Refuse(string repository, IEnumerable<string> models, string folder, IEnumerable<string> documents)
    {
        var missing = models.Where(name => !File.Exists(Path.Combine(repository, SharedModels.InRepository(name)))).ToArray();
        if (missing.Length > 0)
            throw new FileNotFoundException(string.Join(' ', missing.Select(name =>
                $"{User(SharedModels.InExport(name), folder, documents) ?? "Nobody in particular"} needs {SharedModels.InRepository(name)}, which does not exist.")));
    }

    private static string? User(string model, string folder, IEnumerable<string> documents) => documents
        .Select(path => User(SharedDocument.Parse(File.ReadAllBytes(Path.Combine(folder, path))), model, path)).OfType<string>().FirstOrDefault();

    /// <summary>The closest thing around the model that has an identity.</summary>
    private static string? User(JsonNode? node, string model, string around) => node switch
    {
        JsonObject row => row.Select(property => User(property.Value, model, Named(row) ?? around)).OfType<string>().FirstOrDefault(),
        JsonArray list => list.Select(item => User(item, model, around)).OfType<string>().FirstOrDefault(),
        JsonValue value when value.GetValueKind() == JsonValueKind.String && (string)value! == model => around,
        _ => null,
    };

    private static string? Named(JsonObject row) => (row["Id"] ?? row["Person"]) is JsonValue name && name.GetValueKind() == JsonValueKind.String ? (string)name! : null;
}
