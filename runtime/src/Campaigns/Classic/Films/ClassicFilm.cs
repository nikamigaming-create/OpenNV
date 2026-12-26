using System.Text;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>One original film as it lies in the installed game, with what is laid over its pictures.</summary>
internal sealed record ClassicFilm(string Name, byte[] File, ClassicFilmSubtitles Subtitles, ClassicFilmFades Fades,
    byte[] SubtitlePalette, byte[]? Music)
{
    internal static ClassicFilm Load(IFalloutClassicOwnedSource source, string campaign, string name)
    {
        byte[]? Optional(string path)
        {
            try { return source.Read(path, out _); }
            catch (FileNotFoundException) { return null; }
        }
        string Text(string path) => Optional(path) is { } bytes ? Encoding.Latin1.GetString(bytes) : "";
        return new(name,
            source.Read($"art/cuts/{name}.mve", out _),
            ClassicFilmSubtitles.Parse(Text($"text/english/cuts/{name}.sve")),
            ClassicFilmFades.Parse(Text($"art/cuts/{name}.cfg")),
            source.Read($"art/cuts/{SubtitlePaletteName(campaign, name)}.pal", out _),
            MusicOf(campaign, name) is { } music ? source.Read(music, out _) : null);
    }

    /// <summary>The two films that end the first game are silent. The song of its opening accompanies them.</summary>
    internal static string? MusicOf(string campaign, string name) =>
        campaign == "fallout-1" && name is "walkm" or "walkw" ? $"sound/music/{ClassicFilms.ClosingSong(campaign)}.acm" : null;

    private static string SubtitlePaletteName(string campaign, string name) => (campaign, name) switch
    {
        ("fallout-2", "intro") => "introsub",
        ("fallout-2", "elder") => "eldersub",
        ("fallout-2", "credits") => "crdtssub",
        ("fallout-2", "afailed" or "artimer1" or "artimer2" or "artimer3" or "artimer4") => "artmrsub",
        _ => "subtitle",
    };
}
