using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicMapCatalog
{
    private IReadOnlyDictionary<int, ClassicMapSounds>? _sounds;

    /// <summary>The music heard on the way from one town to the next, on foot and by car.</summary>
    internal string RoadMusic(bool driving) => Campaign == "fallout-1" ? "03wrldmp" : driving ? "20car" : "23world";

    internal ClassicSoundSettings MusicSettings => ClassicSoundSettings.ReadMusic(File.ReadAllText(ConfigurationPath));

    internal ClassicMapSounds Sounds(string path) =>
        (_sounds ??= ReadSounds()).GetValueOrDefault(MapIndex(Canonical(path)), ClassicMapSounds.Silence);

    /// <summary>The packed piece, or nothing where the game names one that it never shipped.</summary>
    internal byte[]? Song(string name) => Exists(SongPath(name)) ? Read(SongPath(name), out _) : null;

    private static string SongPath(string name) => $"sound/music/{name.ToLowerInvariant()}.acm";

    private IReadOnlyDictionary<int, ClassicMapSounds> ReadSounds()
    {
        // A map whose row is misspelt in the game's own list has no music there either.
        if (Campaign == "fallout-2") return Sections(Read("data/maps.txt", out _), "Map", passOverMistakes: true).ToDictionary(row => row.Key, row => ClassicMapSounds.Read(row.Value));
        return ClassicMapSounds.ReadProgram(Program(), _mapIndices.Keys.Max() + 1, name => Piece().IsMatch(name) && Exists(SongPath(name)))
            .Select((song, map) => (song, map)).ToDictionary(row => row.map, row => new ClassicMapSounds(row.song, []));
    }

    [GeneratedRegex(@"^\d\d[A-Z]+$")]
    private static partial Regex Piece();
}
