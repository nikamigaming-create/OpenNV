namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>One or several things of a kind that somebody carries or a chest holds.</summary>
internal sealed class TacticsItem(int slot, TacticsItemKind kind)
{
    /// <summary>The number of its entity.</summary>
    internal int Slot { get; } = slot;
    internal TacticsItemKind Kind { get; } = kind;
    internal int Count { get; set; } = 1;

    /// <summary>How many rounds are in a gun, or how often a kit can still be used.</summary>
    internal int Left { get; set; }

    /// <summary>What a gun is loaded with. Null while it is empty or needs nothing.</summary>
    internal TacticsItemKind? Loaded { get; set; }

    /// <summary>Which way of using a weapon is chosen.</summary>
    internal int Mode { get; set; }

    internal float Weight => Kind.Weight * Count;
}

/// <summary>What all things of one kind have in common.</summary>
/// <param name="Name">What the game's own texts call it by.</param>
/// <param name="Tag">The name by which locks and triggers know it. Empty when it has none.</param>
internal sealed record TacticsItemKind(string Name, string Tag, string Entity, float Weight, int Value, string Sprite)
{
    internal TacticsWeapon? Weapon { get; init; }
    internal TacticsAmmunition? Ammunition { get; init; }
    internal TacticsAttributes? Armour { get; init; }
    internal TacticsRemedy? Remedy { get; init; }
    /// <summary>The skill a kit helps with, and by how many uses.</summary>
    internal (TacticsSkill Skill, int Uses)? Kit { get; init; }
}

/// <summary>Rounds of one calibre.</summary>
internal sealed record TacticsAmmunition(string Calibre, string Variant, TacticsHarm Harm);

/// <summary>A chem that gives health at once.</summary>
internal sealed record TacticsRemedy(int Least, int Most);

internal enum TacticsSpread { Straight, Burst, Cone, Radial }

/// <summary>One way to use a weapon.</summary>
/// <param name="Metres">How far it reaches.</param>
/// <param name="Rounds">How many it uses up each time.</param>
/// <param name="Aimed">Whether one can aim at a part of the body with it.</param>
internal sealed record TacticsWeaponMode(string Name, TacticsSkill Skill, string Movement, float Metres, TacticsSpread Spread, int Rounds, float DamageTimes, bool Aimed, int ActionPoints, int Critical, bool UsedUp);

/// <param name="Family">Such as rifle or knife, by which people hold it.</param>
/// <param name="Calibre">What it is loaded with. Empty when it needs nothing.</param>
/// <param name="BlastMetres">How far around the hit it does harm. Nothing for most.</param>
internal sealed record TacticsWeapon(string Family, int Least, int Most, TacticsHarm Harm, string Calibre, int Magazine, float BlastMetres, int Strength, IReadOnlyList<TacticsWeaponMode> Modes)
{
    internal bool IsLoaded(TacticsItem item, TacticsWeaponMode mode) => Calibre.Length == 0 || item.Left >= mode.Rounds;
}
