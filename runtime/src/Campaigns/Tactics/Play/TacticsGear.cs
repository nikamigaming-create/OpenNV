using System.Text.Json.Serialization;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>One or several things of a kind that somebody carries or a chest holds.</summary>
internal sealed class TacticsGear(int slot, TacticsGearKind kind)
{
    /// <summary>The number of its entity.</summary>
    internal int Slot { get; } = slot;
    internal TacticsGearKind Kind { get; } = kind;
    internal int Count { get; set; } = 1;

    /// <summary>How many rounds are in a gun, or how often a kit can still be used.</summary>
    internal int Left { get; set; }

    /// <summary>What a gun is loaded with. Null while it is empty or needs nothing.</summary>
    internal TacticsGearKind? Loaded { get; set; }

    /// <summary>Which way of using a weapon is chosen.</summary>
    internal int Mode { get; set; }

    internal float Weight => Kind.Weight * Count;

    /// <summary>Whether the two are so much alike that they can lie on one heap. Guns and kits are not: each has something left in it.</summary>
    internal bool IsLike(TacticsGear other) => Kind.IsHeaped && Kind.Name == other.Kind.Name && Kind.Tag == other.Kind.Tag;
}

/// <summary>What all things of one kind have in common.</summary>
/// <param name="Name">What the game's own texts call it by.</param>
/// <param name="Tag">The name by which locks and triggers know it. Empty when it has none.</param>
internal sealed record TacticsGearKind(string Name, string Tag, string Entity, float Weight, int Value, string Sprite)
{
    /// <summary>Whether several of them are one thing with a number.</summary>
    internal bool IsHeaped => Kit is null && Armour is null && Weapon is not { Calibre.Length: > 0 };

    [JsonInclude]
    internal TacticsArms? Weapon { get; init; }
    [JsonInclude]
    internal TacticsAmmunition? Ammunition { get; init; }
    [JsonInclude]
    internal TacticsAttributes? Armour { get; init; }
    [JsonInclude]
    internal TacticsRemedy? Remedy { get; init; }
    /// <summary>Rounds as they lie in a gun.</summary>
    internal static TacticsGearKind Of(TacticsAmmunition rounds) => new(rounds.Calibre, "", "Ammo", 0, 0, "") { Ammunition = rounds };

    /// <summary>The skill a kit is needed for.</summary>
    [JsonInclude]
    internal TacticsSkill? Kit { get; init; }

    /// <summary>How often a new kit can be used.</summary>
    [JsonInclude]
    internal int Uses { get; init; }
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
internal sealed record TacticsArmsMode(string Name, TacticsSkill Skill, string Movement, float Metres, TacticsSpread Spread, int Rounds, float DamageTimes, bool Aimed, int ActionPoints, int Critical, bool UsedUp)
{
    /// <summary>How many metres each point of perception is good for with it before the distance counts against whoever shoots.</summary>
    [JsonInclude]
    internal int MetresEachPerception { get; init; } = TacticsWeaponTable.MetresEachPerception("Short");
}

/// <param name="Family">Such as rifle or knife, by which people hold it.</param>
/// <param name="Calibre">What it is loaded with. Empty when it needs nothing.</param>
/// <param name="BlastMetres">How far around the hit it does harm. Nothing for most.</param>
internal sealed record TacticsArms(string Family, int Least, int Most, TacticsHarm Harm, string Calibre, int Magazine, float BlastMetres, int Strength, IReadOnlyList<TacticsArmsMode> Modes)
{
    /// <summary>What the names of its sounds begin with. Empty when it makes none.</summary>
    [JsonInclude]
    internal string Sound { get; init; } = "";

    internal bool IsLoaded(TacticsGear item, TacticsArmsMode mode) => Calibre.Length == 0 || item.Left >= mode.Rounds;
}
