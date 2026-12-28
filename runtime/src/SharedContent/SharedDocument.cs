using System.Reflection;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace OpenNV.Runtime.SharedContent;

/// <summary>
/// Marks a record that is written as a document of its own. Name is the module, or module and kind where a module has several
/// kinds of documents. A new minor version only adds; a new major version may break its readers.
/// </summary>
[AttributeUsage(AttributeTargets.Class)]
internal sealed class SharedDocumentAttribute(string name, int major = 1, int minor = 0) : Attribute
{
    internal string Name => name;
    internal int Major => major;
    /// <summary>Written without line breaks, because it would be several times as large with them.</summary>
    public bool Dense { get; init; }
    internal string Schema => $"opennv-shared/{name}/v{major}.{minor}";
}

/// <summary>How every document of the export is spelled.</summary>
internal static class SharedDocument
{
    // A long sum in a script nests deeper than most readers of JSON expect.
    private const int Deepest = 512;

    internal static readonly JsonSerializerOptions Spelling = new()
    {
        MaxDepth = Deepest,
        WriteIndented = true,
        IndentSize = 1,
        NewLine = "\n",
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        RespectNullableAnnotations = true,
        RespectRequiredConstructorParameters = true,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase) },
        TypeInfoResolver = new System.Text.Json.Serialization.Metadata.DefaultJsonTypeInfoResolver(),
    };

    private static readonly JsonSerializerOptions DenseSpelling = new(Spelling) { WriteIndented = false };

    internal static SharedDocumentAttribute Kind(Type type) => type.GetCustomAttribute<SharedDocumentAttribute>()
        ?? throw new InvalidOperationException($"{type.Name} is not a document of the shared content.");

    internal static byte[] Write(object document)
    {
        var content = JsonSerializer.SerializeToNode(document, document.GetType(), Spelling)!.AsObject();
        content.Insert(0, "Schema", Kind(document.GetType()).Schema);
        return JsonSerializer.SerializeToUtf8Bytes(content, Kind(document.GetType()).Dense ? DenseSpelling : Spelling);
    }

    internal static JsonNode? Parse(byte[] bytes) => JsonNode.Parse(bytes, documentOptions: new() { MaxDepth = Deepest });

    internal static T Read<T>(byte[] bytes) => Read<T>(Parse(bytes) ?? throw new InvalidDataException("The document is empty."));

    internal static T Read<T>(JsonNode document)
    {
        var content = document.DeepClone().AsObject();
        var schema = (string?)content["Schema"];
        if (schema != Kind(typeof(T)).Schema) throw new InvalidDataException($"Expected {Kind(typeof(T)).Schema}, but found {schema ?? "no schema"}.");
        content.Remove("Schema");
        return content.Deserialize<T>(Spelling)!;
    }
}
