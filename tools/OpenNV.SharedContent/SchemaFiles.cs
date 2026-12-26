using System.ComponentModel;
using System.Reflection;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Schema;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>
/// The schemas in shared/schemas. They are made from the records that are written, so that a schema can never say anything
/// else than the exporter does. The files are kept because their readers have no other way to see a change.
/// </summary>
internal static class SchemaFiles
{
    internal static IReadOnlyDictionary<string, JsonObject> FromRecords { get; } = Records()
        .ToDictionary(type => SharedDocument.Kind(type).Schema, Describe);

    /// <summary>The file a schema is kept in. A minor version replaces the one before it.</summary>
    internal static string FileName(string schema)
    {
        var words = schema.Split('/');
        return $"{words[1]}.{words[2].Split('.')[0]}.json";
    }

    internal static byte[] Spell(JsonObject schema) => JsonSerializer.SerializeToUtf8Bytes(schema, SharedDocument.Spelling);

    internal static void Write(string folder)
    {
        Directory.CreateDirectory(folder);
        foreach (var (name, schema) in FromRecords) File.WriteAllBytes(Path.Combine(folder, FileName(name)), Spell(schema));
    }

    /// <summary>Everything that differs between the kept schemas and the records.</summary>
    internal static IEnumerable<string> Drift(string folder)
    {
        var expected = FromRecords.ToDictionary(row => FileName(row.Key), row => Spell(row.Value));
        foreach (var (file, bytes) in expected)
        {
            var kept = Path.Combine(folder, file);
            if (!File.Exists(kept)) yield return $"{file} is missing.";
            else if (!File.ReadAllBytes(kept).AsSpan().SequenceEqual(bytes)) yield return $"{file} no longer says what the exporter writes.";
        }
        foreach (var file in Directory.EnumerateFiles(folder, "*.json").Select(path => Path.GetFileName(path)).Where(file => !expected.ContainsKey(file)))
            yield return $"{file} describes nothing the exporter writes.";
    }

    private static IEnumerable<Type> Records() => new[] { typeof(SharedDocument).Assembly, typeof(SchemaFiles).Assembly }
        .SelectMany(assembly => assembly.GetTypes()).Where(type => type.GetCustomAttribute<SharedDocumentAttribute>() is not null);

    private static JsonObject Describe(Type type)
    {
        var kind = SharedDocument.Kind(type);
        var schema = SharedDocument.Spelling.GetJsonSchemaAsNode(type, new()
        {
            TreatNullObliviousAsNonNullable = true,
            TransformSchemaNode = (context, node) => AddDescription(context, WithoutNeedForNothing(node)),
        }).AsObject();
        schema["type"] = "object";
        schema["properties"]!.AsObject().Insert(0, "Schema", new JsonObject { ["const"] = kind.Schema });
        if (schema["required"] is JsonArray required) required.Insert(0, "Schema");
        else schema["required"] = new JsonArray("Schema");
        schema.Insert(0, "$id", kind.Schema);
        schema.Insert(0, "$schema", "https://json-schema.org/draft/2020-12/schema");
        return schema;
    }

    /// <summary>A value that may be nothing is left out when it is, so nobody can count on it.</summary>
    private static JsonNode WithoutNeedForNothing(JsonNode schema)
    {
        if (schema is not JsonObject { } rules || rules["required"] is not JsonArray required || rules["properties"] is not JsonObject properties) return schema;
        var sure = required.Select(name => (string)name!).Where(name => !MayBeNothing(properties[name])).ToArray();
        if (sure.Length > 0) rules["required"] = new JsonArray([.. sure.Select(name => (JsonNode)name)]);
        else rules.Remove("required");
        return schema;
    }

    private static bool MayBeNothing(JsonNode? value) => value?["type"] is JsonArray types && types.Any(type => (string?)type == "null");

    private static JsonNode AddDescription(JsonSchemaExporterContext context, JsonNode schema)
    {
        // What a property says of itself counts more than what its type says of all such values.
        var said = new[] { context.PropertyInfo?.AttributeProvider, context.TypeInfo.Type }.OfType<ICustomAttributeProvider>()
            .SelectMany(told => told.GetCustomAttributes(typeof(DescriptionAttribute), inherit: false)).OfType<DescriptionAttribute>().FirstOrDefault();
        if (said is not null && schema is JsonObject node) node.Insert(0, "description", said.Description);
        return schema;
    }
}
