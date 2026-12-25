using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// A film redone as a real scene, shot for shot with the original. The original's own sound, subtitles, fades and length
/// go with it, so a scene only has to show what is seen at each moment. It brings its own camera and light.
/// </summary>
internal abstract partial class ClassicStagedFilm : Node3D
{
    internal abstract void Show(TimeSpan at);
}

/// <summary>The films that have been redone well enough to stand in for the original.</summary>
internal static class ClassicStagedFilms
{
    // None yet. The original plays in place of every film that is missing here.
    private static readonly Dictionary<(string Campaign, string Film), Func<ClassicStagedFilm>> Ready = [];

    internal static ClassicStagedFilm? Open(string campaign, string film) =>
        Ready.TryGetValue((campaign, film), out var open) ? open() : null;
}
