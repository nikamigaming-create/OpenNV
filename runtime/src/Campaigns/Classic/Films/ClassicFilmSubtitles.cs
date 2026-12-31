using System.Globalization;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The lines under a film. Each stands from its own picture until the next line's.</summary>
internal sealed class ClassicFilmSubtitles
{
    private readonly (int Picture, string Text)[] _lines;

    private ClassicFilmSubtitles((int Picture, string Text)[] lines) => _lines = lines;

    internal int Count => _lines.Length;

    internal static ClassicFilmSubtitles Parse(string text) => new(
    [
        .. text.Split('\n').Select(line => line.Trim()).Where(line => line.Length > 0).Select(ParseLine).OrderBy(line => line.Picture),
    ]);

    /// <summary>The line under a picture, counted from one. Empty where nobody speaks.</summary>
    internal string At(int picture) => _lines.LastOrDefault(line => line.Picture <= picture).Text ?? "";

    private static (int Picture, string Text) ParseLine(string line)
    {
        var parts = line.Split(':', 2);
        if (parts.Length != 2 || !int.TryParse(parts[0], NumberStyles.None, CultureInfo.InvariantCulture, out var picture))
            throw new InvalidDataException("A film subtitle does not begin with the number of its picture.");
        return (picture, parts[1].Trim());
    }
}
