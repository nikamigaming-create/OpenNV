using System.Text.Json;
using System.Text.Json.Nodes;

namespace OpenNV.SharedContent;

/// <summary>
/// Holds a document against one of our schemas. It knows the rules that occur in them and refuses a schema with any other
/// rule, instead of passing over it.
/// </summary>
internal sealed class SchemaRules(JsonObject schema)
{
    private static readonly HashSet<string> Remarks = ["$schema", "$id", "description", "default"];

    internal IEnumerable<string> Complaints(JsonNode? document) => Check(document, schema, "$");

    private IEnumerable<string> Check(JsonNode? value, JsonNode rule, string at)
    {
        if (rule is JsonValue always) return always.GetValue<bool>() ? [] : [$"{at} must not be there."];
        var rules = rule.AsObject();
        if (rules.ContainsKey("$ref")) rules = Follow((string)rules["$ref"]!);
        return rules.Where(row => !Remarks.Contains(row.Key)).SelectMany(row => row.Key switch
        {
            "type" => CheckType(value, row.Value!, at),
            "const" => JsonNode.DeepEquals(value, row.Value) ? [] : [$"{at} is not {row.Value}."],
            "enum" => row.Value!.AsArray().Any(allowed => JsonNode.DeepEquals(allowed, value)) ? [] : [$"{at} is not one of the known words."],
            "required" => CheckRequired(value, row.Value!.AsArray(), at),
            "properties" => CheckProperties(value, row.Value!.AsObject(), rules["additionalProperties"], at),
            "additionalProperties" => rules.ContainsKey("properties") ? [] : CheckProperties(value, [], row.Value, at),
            "items" => value is JsonArray list ? list.SelectMany((item, index) => Check(item, row.Value!, $"{at}[{index}]")) : [],
            _ => throw new NotSupportedException($"The schema uses the unknown rule {row.Key}."),
        });
    }

    private static IEnumerable<string> CheckType(JsonNode? value, JsonNode allowed, string at)
    {
        var names = allowed is JsonArray several ? several.Select(name => (string)name!) : [(string)allowed!];
        return names.Any(name => IsOf(value, name)) ? [] : [$"{at} is not of type {allowed.ToJsonString()}."];
    }

    private static bool IsOf(JsonNode? value, string name) => (name, value?.GetValueKind() ?? JsonValueKind.Null) switch
    {
        ("object", JsonValueKind.Object) or ("array", JsonValueKind.Array) or ("string", JsonValueKind.String) => true,
        ("boolean", JsonValueKind.True or JsonValueKind.False) or ("null", JsonValueKind.Null) or ("number", JsonValueKind.Number) => true,
        ("integer", JsonValueKind.Number) => value!.AsValue().TryGetValue<long>(out _),
        _ => false,
    };

    private static IEnumerable<string> CheckRequired(JsonNode? value, JsonArray names, string at) => value is JsonObject there
        ? names.Select(name => (string)name!).Where(name => !there.ContainsKey(name)).Select(name => $"{at}.{name} is missing.") : [];

    private IEnumerable<string> CheckProperties(JsonNode? value, JsonObject known, JsonNode? others, string at) => value is JsonObject there
        ? there.SelectMany(row => (known[row.Key] ?? others) is { } rule ? Check(row.Value, rule, $"{at}.{row.Key}") : []) : [];

    /// <summary>A record met a second time is described where it was met first, by the way there.</summary>
    private JsonObject Follow(string pointer) => pointer.TrimStart('#').Split('/', StringSplitOptions.RemoveEmptyEntries)
        .Aggregate((JsonNode)schema, (node, step) => node is JsonArray list
            ? list[int.Parse(step, System.Globalization.CultureInfo.InvariantCulture)]! : node[Uri.UnescapeDataString(step).Replace("~1", "/").Replace("~0", "~")]!).AsObject();
}
