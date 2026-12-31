using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Actor sounds from combat. Damage and a subsequent death can arrive
/// in the same simulation step. Only the death is heard for a fatal blow.</summary>
internal readonly record struct TacticsReaction(TacticsSoldier Speaker, string How, TacticsCry Cry)
{
    /// <summary>An animal's own bite or claw may have no weapon sound. Never replace an equipped weapon or a ranged attack.</summary>
    internal static TacticsReaction? Attack(TacticsAttacked attack, TacticsPlay play, TacticsContent content)
    {
        if (attack.Weapon.Sound.Length != 0 || attack.Mode.Skill != TacticsSkill.Unarmed || !attack.Weapon.Family.Equals("Unarmed", StringComparison.OrdinalIgnoreCase)) return null;
        var actor = play.Soldier(attack.Attacker);
        if (actor?.Fist is not { } fist || !ReferenceEquals(fist.Kind.Weapon, attack.Weapon)) return null;
        // Some fixtures carry the editor's invalid punch instead of a natural attack.
        if (fist.Kind.Name.Equals("Error with punch", StringComparison.OrdinalIgnoreCase)) return new(actor, "attack", new(null, []));
        var voice = Of(actor, "attack", content);
        return voice.Cry.Files.Count > 0 ? voice : null;
    }

    internal static TacticsReaction? From(TacticsHappening happening, TacticsPlay play, TacticsContent content)
    {
        var slot = happening switch
        {
            TacticsAttacked { Harm: > 0 } shot => shot.Target,
            TacticsBlasted { Harm: > 0 } blast => blast.Target,
            TacticsDied death => death.Soldier,
            _ => (int?)null,
        };
        if (slot is null) return null;
        var actor = play.Soldier(slot.Value) ?? throw new InvalidDataException($"A combat sound has no actor in slot {slot}.");
        if (happening is not TacticsDied && actor.IsDead) return null;

        return Of(actor, happening is TacticsDied ? "death" : "hit", content);
    }

    private static TacticsReaction Of(TacticsSoldier actor, string how, TacticsContent content)
    {
        var sheet = actor.Sheet;
        var cry = content.Sounds.Cry(content.Tables.Races, sheet.Race, sheet.Sprite, sheet.Female, actor.Slot, how);
        return new(actor, how, cry);
    }
}
