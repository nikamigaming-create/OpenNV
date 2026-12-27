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

    /// <summary>A direct sprite name wins. The installed effects also abbreviate several race and sprite names.
    /// Require the corresponding record and body together, since even non-turret objects can be GunTurret01.</summary>
    internal TacticsCry Cry(IReadOnlyList<TacticsRace> races, string race, string sprite, bool female, int slot, string how)
    {
        var path = sprite.Replace('\\', '/').ToLowerInvariant();
        if (path.StartsWith("sprites/", StringComparison.Ordinal)) path = path["sprites/".Length..];
        var name = Path.GetFileNameWithoutExtension(path);
        if (name.Length > 0 && For(name, how) is { Count: > 0 } exact) return new(name, exact);

        var kind = races.FirstOrDefault(row => row.Name.Equals(race, StringComparison.OrdinalIgnoreCase));
        var group = (kind?.Name, path) switch
        {
            ("RobotHumanoid", "robots/humanoid.spr") => "RBThum",
            ("RobotPacification", "robots/pacification.spr") => "RBTpac",
            ("RobotLifter", "robots/loadlifter.spr") => "RBTload",
            ("RobotHover", "robots/smallhover.spr") => "RBThov",
            ("RobotTank", "robots/mtt.spr") => "RBTmtt",
            ("RobotBehemoth", "robots/behemoth.spr") => "RBTbeh",
            ("RobotSecurity", "robots/security.spr") => "RBTsec",
            ("RobotScurry", "robots/scurry.spr") => "RBTscur",
            ("GunTurret01", "robots/robotturrets/popupturret.spr") => "RBTPopUpTurret",
            ("GunTurret01", "robots/robotturrets/genericturret.spr" or "robots/robotturrets/roboturret.spr") => "Turret",
            ("DeathclawBaby", "critters/deathclawbaby.spr") => "babdeathclaw",
            ("Dog", "critters/mutantdog.spr") => "Dog",
            ("Rat", "critters/giantrat.spr") => "Rat",
            ("Brahmin", "critters/twoheadedbrahmin.spr") => "Brahmin",
            // Actors with this variant also carry the Is Tippable Brahmin flag in the installed missions.
            ("UniqueOther", "critters/brahmintippable.spr") => "Brahmin",
            ("Radscorpion", "critters/radscorpion.spr") => "Scorpion",
            ("Komodo", "critters/mutantlizard.spr") => "Lizard",
            ("UniqueHumanoid", _) when name == "cyborggeneral" => "CyborgGen",
            // The slot keeps one voice for the same person across different sounds and a reload.
            ("Ghoul", "characters/ghoul.spr" or "characters/ghoularmour.spr") when !female => $"GhoulM{1 + (uint)slot % 2}",
            ("Mutant", "characters/mutant.spr" or "characters/mutantarmour.spr") when !female => $"MutantM{1 + (uint)slot % 2}",
            _ when Human(kind, race, path) => female ? $"NormalF{1 + (uint)slot % 4}" : $"NormalM{2 + (uint)slot % 7}",
            _ => null,
        };
        return new(group, group is null ? [] : For(group, how));
    }

    // The recruiter calls an omitted race Human. Do not put a human voice on a dummy or an unknown creature.
    private static bool Human(TacticsRace? kind, string race, string path) =>
        path.StartsWith("characters/", StringComparison.Ordinal) &&
        (kind is { Body: "Humanoid", Traits: "Human", Name: not "Dummy" } || race.Equals("Human", StringComparison.OrdinalIgnoreCase));

    private static string Purpose(string name) => Path.GetFileNameWithoutExtension(name).TrimEnd("0123456789".ToCharArray());
}

/// <summary>No group means an unrecognised actor. A known group may lack the particular effect.</summary>
internal readonly record struct TacticsCry(string? Group, IReadOnlyList<string> Files);
