using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What a film staged in 3D may use: the models, the open land if there is one, and who the player is.</summary>
internal sealed record ClassicFilmSet(ClassicOwnedWorldAssets Assets, Func<ClassicCountry?> Country, ClassicCharacterDraft? Hero);

/// <summary>
/// A film redone as a real scene. The original's own sound, subtitles, fades and length go with it, so a scene only has
/// to show what is seen at each moment. It brings its own camera and light.
/// </summary>
internal abstract partial class ClassicStagedFilm : Node3D
{
    internal abstract void Show(TimeSpan at);

    /// <summary>Gives back what the scene had borrowed from the game.</summary>
    internal virtual void Strike() { }
}

/// <summary>The films that have been redone well enough to stand in for the original.</summary>
internal static class ClassicStagedFilms
{
    /// <summary>The scene for a film, or nothing where there is none yet or the open land it needs is switched off.</summary>
    internal static ClassicStagedFilm? Open(string campaign, string film, ClassicFilmSet set) => (campaign, film) switch
    {
        ("fallout-1", "walkm" or "walkw") when set.Country() is { } country => new ClassicWalkFilm(set, country, female: film == "walkw"),
        ("fallout-2", "vsuit") => new ClassicSuitFilm(set),
        _ => null,
    };
}
