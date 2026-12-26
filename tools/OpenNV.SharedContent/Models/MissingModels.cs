using System.Text.Json;
using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Models;

/// <summary>Finds out who needs a model of ours that does not exist, before the part that names it enters the export.</summary>
internal static class MissingModels
{
    internal static void Refuse(string repository, string staging, SharedHandover handover)
    {
        var missing = handover.Models.Where(name => !File.Exists(Path.Combine(repository, SharedModels.InRepository(name)))).ToArray();
        if (missing.Length > 0)
            throw new FileNotFoundException(string.Join(' ', missing.Select(name =>
                $"{User(SharedModels.InExport(name), staging, handover) ?? "Nobody in particular"} needs {SharedModels.InRepository(name)}, which does not exist.")));
    }

    private static string? User(string model, string staging, SharedHandover handover) => handover.Files.Where(file => file.Schema is not null)
        .Select(file => User(SharedDocument.Parse(File.ReadAllBytes(Path.Combine(staging, file.Path))), model, file.Path)).OfType<string>().FirstOrDefault();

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
