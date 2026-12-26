using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>
/// The sounds of the game by what they are for. Sounds that only differ in the number at the end of their name are for the same thing, and any of them will do.
/// The names are made of what makes the sound and what happens to it, such as pistolLight and OutOfAmmo.
/// </summary>
/// <param name="Effects">Shots, steps, doors, cries and the clicks of the interface.</param>
/// <param name="Ambience">What the missions let sound in their zones.</param>
/// <param name="Music">Of the interface, of the missions and of fights. A piece for a fight has one of the same name with _END, which ends it.</param>
internal sealed record TacticsSounds(IReadOnlyDictionary<string, IReadOnlyList<string>> Effects, IReadOnlyList<string> Ambience, IReadOnlyList<string> Music)
{
    private const string EffectsFolder = "sound/game/", AmbienceFolder = "sound/ambient/", MusicFolder = "music/";

    internal static TacticsSounds Read(TacticsInstall install)
    {
        var all = install.Files(".wav").Concat(install.Files(".mp3")).ToArray();
        string[] In(string folder) => [.. all.Where(name => name.StartsWith(folder, StringComparison.OrdinalIgnoreCase))];
        var effects = In(EffectsFolder).GroupBy(Purpose, StringComparer.OrdinalIgnoreCase).ToDictionary(sounds => sounds.Key, sounds => (IReadOnlyList<string>)[.. sounds], StringComparer.OrdinalIgnoreCase);
        return new(effects, In(AmbienceFolder), In(MusicFolder));
    }

    /// <summary>The sounds for something, such as a weapon and what happens to it.</summary>
    internal IReadOnlyList<string> For(string maker, string happening) => Effects.TryGetValue(maker + happening, out var sounds) ? sounds : [];

    private static string Purpose(string name) => Path.GetFileNameWithoutExtension(name).TrimEnd("0123456789".ToCharArray());
}
