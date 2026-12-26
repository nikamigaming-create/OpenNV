using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Interplay;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What a film staged in 3D may use: the models, the original's pictures, the open land if there is one, and who the player is.</summary>
internal sealed record ClassicFilmSet(ClassicMapCatalog Catalog, ClassicOwnedWorldAssets Assets, ClassicArtCache Art, Func<ClassicCountry?> Country, ClassicCharacterDraft? Hero)
{
    internal Node3D Own(string name) => Assets.OwnStation("own:" + name) ?? throw new InvalidOperationException($"The film has no {name}.");
}

/// <summary>
/// A film redone as a real scene. The original's own sound, subtitles, fades and length go with it, so a scene only has
/// to show what is seen at each moment. It brings its own camera and light.
/// </summary>
internal abstract partial class ClassicStagedFilm : Node3D
{
    internal abstract void Show(TimeSpan at);

    /// <summary>Moments that together show everything there is. They are drawn unseen before the film begins, so that nothing is left to be made ready while it runs.</summary>
    internal virtual IEnumerable<TimeSpan> Rehearsal => [TimeSpan.Zero];

    /// <summary>The seconds, in order, at which something jumps instead of moving: the camera to another place, or what a screen shows.</summary>
    internal virtual IEnumerable<float> CutTimes => [];

    /// <summary>The next piece of the film's sound, a little before it is heard.</summary>
    internal virtual void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) { }

    /// <summary>Gives back what the scene had borrowed from the game.</summary>
    internal virtual void Strike() { }
}

/// <summary>The films that have been redone well enough to stand in for the original.</summary>
internal static class ClassicStagedFilms
{
    /// <summary>The films of a campaign that have a scene.</summary>
    internal static IReadOnlyList<string> Names(string campaign) => campaign == "fallout-1"
        ? ["intro", "walkm", "walkw", "ovrintro", "ovrrun", "dipedv", "vexpld", "boil1", "boil2", "boil3", "cathexp"]
        : ["intro", "credits", "timeout", "elder", "artimer1", "artimer2", "artimer3", "artimer4", "afailed", "tanker", "derrick", "vsuit"];

    /// <summary>The scene for a film, or nothing where there is none yet or the open land it needs is switched off.</summary>
    internal static ClassicStagedFilm? Open(string campaign, string film, ClassicFilmSet set) => (campaign, film) switch
    {
        ("fallout-1", "walkm" or "walkw") => new ClassicWalkFilm(set, female: film == "walkw"),
        ("fallout-1", "intro") => new ClassicIntroFilm(set),
        ("fallout-1", "ovrintro") => new ClassicOverseerFilm(set),
        ("fallout-1", "ovrrun") => new ClassicOverrunFilm(set),
        ("fallout-1", "dipedv") => new ClassicVatFilm(set),
        ("fallout-1", "vexpld") => new ClassicVatBlastFilm(set),
        ("fallout-1", "boil1") => new ClassicWaterFilm(set, left: 1),
        ("fallout-1", "boil2") => new ClassicWaterFilm(set, left: .56f),
        ("fallout-1", "boil3") => new ClassicWaterFilm(set, left: 0),
        ("fallout-1", "cathexp") when set.Country() is { } country => new ClassicCathedralFilm(set, country),
        ("fallout-2", "intro") => new ClassicLeavingFilm(set),
        ("fallout-2", "credits") => new ClassicCreditsFilm(set),
        ("fallout-2", "timeout") when set.Country() is { } country => new ClassicTimeFilm(set, country),
        ("fallout-2", "elder") when set.Country() is { } country => new ClassicElderFilm(set, country),
        ("fallout-2", "artimer1") => new ClassicDreamFilm(set, 18, need: 0),
        ("fallout-2", "artimer2") => new ClassicDreamFilm(set, 18.7f, need: .33f),
        ("fallout-2", "artimer3") => new ClassicDreamFilm(set, 11.5f, need: .67f),
        ("fallout-2", "artimer4") => new ClassicDreamFilm(set, 24.1f, need: 1),
        ("fallout-2", "afailed") => new ClassicDreamFilm(set, 10.7f, need: 1),
        ("fallout-2", "tanker") => new ClassicTankerFilm(set),
        ("fallout-2", "derrick") => new ClassicRigFilm(set),
        ("fallout-2", "vsuit") => new ClassicSuitFilm(set),
        _ => null,
    };
}
