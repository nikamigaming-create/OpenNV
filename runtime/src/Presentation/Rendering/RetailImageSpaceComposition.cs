using System.Globalization;
using System.Text.Json;
using Godot;



namespace OpenNV.Runtime.Presentation.Rendering;

internal sealed class RetailImageSpaceComposition
{
    private const int ColorCurveComponentCount = 5;

    private const string FormIdPrefix = "0x";
    private const int FormIdHexCharacters = 8;
    private const float MultiplyIdentity = 1.0f;
    private const float AddIdentity = 0.0f;
    private const float NoStrength = 0.0f;
    private static readonly Vector4 NeutralTint = new(1.0f, 1.0f, 1.0f, 0.0f);
    private static readonly Vector4 NeutralFade = Vector4.Zero;

    private readonly RetailImageSpaceConfiguration _configuration;
    private readonly IReadOnlyDictionary<uint, Modifier> _modifiers;

    private RetailImageSpaceComposition(
        RetailImageSpaceConfiguration configuration,
        IReadOnlyDictionary<uint, Modifier> modifiers)
    {
        _configuration = configuration;
        _modifiers = modifiers;
    }

    internal static RetailImageSpaceComposition Load(
        JsonElement source,
        RetailImageSpaceConfiguration configuration)
    {
        var modifiers = source.EnumerateArray()
            .Select(value => ParseModifier(value, configuration))
            .ToArray();
        if (modifiers.Select(value => value.FormId).Distinct().Count() != modifiers.Length)
            throw new InvalidOperationException(
                "Owned environment contains duplicate IMAD FormIDs.");
        return new RetailImageSpaceComposition(
            configuration,
            modifiers.ToDictionary(value => value.FormId));
    }

    internal static ComposedImageSpace FromOwnedTraits(
        IReadOnlyList<float> traits,
        string sourceSha256,
        RetailImageSpaceConfiguration configuration)
    {
        if (traits.Count == 0 || traits.Any(value => !float.IsFinite(value)) ||
            string.IsNullOrWhiteSpace(sourceSha256))
            throw new InvalidOperationException("Owned CELL image-space traits are incomplete.");
        var indices = configuration.TraitIndices;
        if (indices.Values().Any(index => index >= traits.Count))
            throw new InvalidOperationException(
                "Configured image-space trait index is outside the owned CELL IMGS array.");
        return new ComposedImageSpace(
            traits.ToArray(),
            new Vector4(
                traits[indices.CinematicTintRed],
                traits[indices.CinematicTintGreen],
                traits[indices.CinematicTintBlue],
                MathF.Max(0.0f, traits[indices.CinematicTintStrength])),
            NeutralFade,
            1.0f,
            sourceSha256,
            Array.Empty<AppliedModifier>());
    }

    private void RequireRegister(Vector4 actual, Vector4 captured, string label)
    {
        var error = new[]
        {
            MathF.Abs(actual.X - captured.X),
            MathF.Abs(actual.Y - captured.Y),
            MathF.Abs(actual.Z - captured.Z),
            MathF.Abs(actual.W - captured.W),
        }.Max();
        if (error > _configuration.ShaderConstantTolerance)
            throw new InvalidOperationException(
                $"Owned IMGS/IMAD {label} differs from the captured retail shader " +
                $"constant by {error:R}.");
    }

    private static Modifier ParseModifier(
        JsonElement source,
        RetailImageSpaceConfiguration configuration)
    {
        var formId = ParseFormId(source.GetProperty("formId").GetString(), "IMAD");
        var duration = source.GetProperty("duration").GetSingle();
        if (!float.IsFinite(duration) || duration < 0.0f)
            throw new InvalidOperationException($"Owned IMAD 0x{formId:X8} duration is invalid.");
        return new Modifier(
            formId,
            RequireText(source, "editorId"),
            source.GetProperty("adapterFlags").GetUInt32(),
            duration,
            ParseFloatChannels(source.GetProperty("multiply"), configuration, "multiply"),
            ParseFloatChannels(source.GetProperty("add"), configuration, "add"),
            ParseColorCurve(source.GetProperty("tint"), $"IMAD 0x{formId:X8} tint"),
            ParseColorCurve(source.GetProperty("fade"), $"IMAD 0x{formId:X8} fade"),
            RequireText(source, "recordSha256"));
    }

    private static IReadOnlyDictionary<string, IReadOnlyList<FloatKey>> ParseFloatChannels(
        JsonElement source,
        RetailImageSpaceConfiguration configuration,
        string role)
    {
        var properties = source.EnumerateObject().ToArray();
        var expected = configuration.ModifierChannels
            .Select(channel => channel.Name)
            .ToHashSet(StringComparer.Ordinal);
        if (properties.Length != expected.Count ||
            !properties.Select(property => property.Name).ToHashSet(StringComparer.Ordinal)
                .SetEquals(expected))
            throw new InvalidOperationException(
                $"Owned IMAD {role} channels differ from the configured Fallout contract.");
        return properties.ToDictionary(
            property => property.Name,
            property => (IReadOnlyList<FloatKey>)ParseFloatCurve(
                property.Value,
                $"IMAD {role} {property.Name}"),
            StringComparer.Ordinal);
    }

    private static FloatKey[] ParseFloatCurve(JsonElement source, string label)
    {
        var keys = source.EnumerateArray().Select(value =>
        {
            var components = value.EnumerateArray().Select(item => item.GetSingle()).ToArray();
            if (components.Length != 2 || components.Any(item => !float.IsFinite(item)))
                throw new InvalidOperationException($"Owned {label} key is invalid.");
            return new FloatKey(components[0], components[1]);
        }).ToArray();
        RequireOrdered(keys.Select(key => key.TimeSeconds), label);
        return keys;
    }

    private static ColorKey[] ParseColorCurve(JsonElement source, string label)
    {
        var keys = source.EnumerateArray().Select(value =>
        {
            var components = value.EnumerateArray().Select(item => item.GetSingle()).ToArray();
            if (components.Length != ColorCurveComponentCount ||
                components.Any(item => !float.IsFinite(item)))
                throw new InvalidOperationException($"Owned {label} key is invalid.");
            return new ColorKey(
                components[0],
                new Vector4(components[1], components[2], components[3], components[4]));
        }).ToArray();
        RequireOrdered(keys.Select(key => key.TimeSeconds), label);
        return keys;
    }

    private static void RequireOrdered(IEnumerable<float> times, string label)
    {
        var values = times.ToArray();
        if (values.Any(value => value < 0.0f) ||
            values.Zip(values.Skip(1), (left, right) => right < left).Any(value => value))
            throw new InvalidOperationException($"Owned {label} keys are not time-ordered.");
    }

    private static float Evaluate(IReadOnlyList<FloatKey> keys, float time, float neutral)
    {
        if (keys.Count == 0)
            return neutral;
        if (keys.Count == 1 || time <= keys[0].TimeSeconds)
            return keys[0].Value;
        for (var index = 1; index < keys.Count; ++index)
        {
            if (time > keys[index].TimeSeconds)
                continue;
            var duration = keys[index].TimeSeconds - keys[index - 1].TimeSeconds;
            if (duration <= 0.0f)
                return keys[index].Value;
            var factor = Mathf.Clamp(
                (time - keys[index - 1].TimeSeconds) / duration,
                0.0f,
                1.0f);
            return Mathf.Lerp(keys[index - 1].Value, keys[index].Value, factor);
        }
        return keys[^1].Value;
    }

    private static Vector4 Evaluate(
        IReadOnlyList<ColorKey> keys,
        float time,
        Vector4 neutral)
    {
        if (keys.Count == 0)
            return neutral;
        if (keys.Count == 1 || time <= keys[0].TimeSeconds)
            return keys[0].Value;
        for (var index = 1; index < keys.Count; ++index)
        {
            if (time > keys[index].TimeSeconds)
                continue;
            var duration = keys[index].TimeSeconds - keys[index - 1].TimeSeconds;
            if (duration <= 0.0f)
                return keys[index].Value;
            var factor = Mathf.Clamp(
                (time - keys[index - 1].TimeSeconds) / duration,
                0.0f,
                1.0f);
            return keys[index - 1].Value.Lerp(keys[index].Value, factor);
        }
        return keys[^1].Value;
    }

    private static uint ParseFormId(string? value, string label)
    {
        if (value is null || value.Length != FormIdPrefix.Length + FormIdHexCharacters ||
            !value.StartsWith(FormIdPrefix, StringComparison.Ordinal))
            throw new InvalidOperationException($"Owned {label} FormID is not canonical.");
        return uint.Parse(
            value.AsSpan(FormIdPrefix.Length),
            NumberStyles.AllowHexSpecifier,
            CultureInfo.InvariantCulture);
    }

    private static string RequireText(JsonElement source, string property)
    {
        var value = source.GetProperty(property).GetString();
        if (string.IsNullOrWhiteSpace(value))
            throw new InvalidOperationException($"Owned IMAD {property} is empty.");
        return value;
    }

    internal readonly record struct Contribution(
        string SlotName,
        uint FormId,
        float Strength,
        float TimeSeconds);

    internal readonly record struct AppliedModifier(
        string SlotName,
        uint FormId,
        string EditorId,
        float Strength,
        float TimeSeconds,
        string RecordSha256);

    internal readonly record struct ComposedImageSpace(
        IReadOnlyList<float> Traits,
        Vector4 Tint,
        Vector4 Fade,
        float MatchedAdaptationSum,
        string MatchedAdaptationSourceSha256,
        IReadOnlyList<AppliedModifier> AppliedModifiers);

    private sealed record Modifier(
        uint FormId,
        string EditorId,
        uint AdapterFlags,
        float DurationSeconds,
        IReadOnlyDictionary<string, IReadOnlyList<FloatKey>> Multiply,
        IReadOnlyDictionary<string, IReadOnlyList<FloatKey>> Add,
        IReadOnlyList<ColorKey> Tint,
        IReadOnlyList<ColorKey> Fade,
        string RecordSha256);

    private readonly record struct ResolvedContribution(
        Contribution Source,
        Modifier? Modifier);

    private readonly record struct FloatKey(float TimeSeconds, float Value);
    private readonly record struct ColorKey(float TimeSeconds, Vector4 Value);
}
