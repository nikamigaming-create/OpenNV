using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>
/// The race table supplies the base of a character sprite name. Only a missing, unarmoured
/// human can use this generic body. The actor, identity and portrait still come from the record.
/// </summary>
internal static class TacticsRaceSprite
{
    internal static string? Of(IReadOnlyList<TacticsRace> races, TacticsLooks looks, Func<string, bool> has,
        string declared, string? raceName, TacticsGender gender, bool wearsArmour)
    {
        if (wearsArmour || raceName is not { Length: > 0 } || gender is not (TacticsGender.Male or TacticsGender.Female) ||
            !TacticsLooks.Plain(declared).StartsWith("characters/", StringComparison.Ordinal) || has(declared))
            return null;
        var race = races.FirstOrDefault(row => row.Name.Equals(raceName, StringComparison.OrdinalIgnoreCase));
        if (race is not { Body: "Humanoid", Traits: "Human" } || !race.Name.All(char.IsAsciiLetterOrDigit))
            return null;
        var sprite = $"sprites/characters/{race.Name.ToLowerInvariant()}{(gender == TacticsGender.Female ? "female" : "male")}.spr";
        return looks.Of(sprite) is TacticsPeopleLook && has(sprite) ? sprite : null;
    }
}
