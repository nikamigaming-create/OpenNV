using System.Globalization;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>A single colour over the picture. Amount is 0 for none of it and 1 for nothing else.</summary>
internal readonly record struct ClassicFilmShade(float Red, float Green, float Blue, float Amount);

/// <summary>Where a film comes out of a single colour or goes into one.</summary>
internal sealed class ClassicFilmFades
{
    private const float BrightestComponent = 63;
    private const string InfoSection = "info";

    private sealed record Fade(int Picture, bool In, float[] Color, int Steps);

    private readonly Fade[] _fades;

    private ClassicFilmFades(Fade[] fades) => _fades = fades;

    internal int Count => _fades.Length;

    internal static ClassicFilmFades Parse(string text)
    {
        var sections = Sections(text);
        if (sections.Count == 0) return new([]);
        string Value(string section, string key) =>
            sections.TryGetValue(section, out var values) && values.TryGetValue(key, out var value)
                ? value : throw new InvalidDataException($"The film's fades do not say {key} for [{section}].");
        var pictures = Value(InfoSection, "effect_frames").Split(',', StringSplitOptions.TrimEntries);
        if (Number(Value(InfoSection, "total_effects")) != pictures.Length)
            throw new InvalidDataException("The film's fades do not match their count.");
        return new([.. pictures.Select(picture => new Fade(
            Number(picture),
            Value(picture, "fade_type").ToLowerInvariant() switch
            {
                "in" => true,
                "out" => false,
                var other => throw new InvalidDataException($"The film fades neither in nor out but {other}."),
            },
            [.. Value(picture, "fade_color").Split(',').Select(part => Number(part) / BrightestComponent)],
            Math.Max(1, Number(Value(picture, "fade_steps"))))).OrderBy(fade => fade.Picture)]);
    }

    /// <summary>What lies over a picture, counted from one. A finished fade stays until the next one begins.</summary>
    internal ClassicFilmShade At(int picture)
    {
        if (_fades.LastOrDefault(fade => fade.Picture <= picture) is not { } fade) return default;
        var done = Math.Min(1, (picture - fade.Picture) / (float)fade.Steps);
        return new(fade.Color[0], fade.Color[1], fade.Color[2], fade.In ? 1 - done : done);
    }

    private static Dictionary<string, Dictionary<string, string>> Sections(string text)
    {
        var sections = new Dictionary<string, Dictionary<string, string>>(StringComparer.OrdinalIgnoreCase);
        Dictionary<string, string>? current = null;
        foreach (var raw in text.Split('\n'))
        {
            var line = raw.Split(';', 2)[0].Trim();
            if (line.StartsWith('[') && line.EndsWith(']'))
                sections.Add(line[1..^1].Trim(), current = new(StringComparer.OrdinalIgnoreCase));
            else if (line.Split('=', 2, StringSplitOptions.TrimEntries) is [var key, var value])
                (current ?? throw new InvalidDataException("The film's fades begin outside a section."))[key] = value;
        }
        return sections;
    }

    private static int Number(string text) => int.Parse(text, NumberStyles.AllowLeadingWhite | NumberStyles.AllowTrailingWhite, CultureInfo.InvariantCulture);
}
