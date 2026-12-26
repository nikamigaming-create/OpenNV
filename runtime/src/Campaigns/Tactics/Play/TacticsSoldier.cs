namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What somebody does when an enemy shows up and nobody has told them anything.</summary>
internal enum TacticsSentry { Off, Defensive, Aggressive }

/// <summary>Somebody in a mission, as they are at this moment.</summary>
internal sealed class TacticsSoldier(int slot, TacticsSheet sheet)
{
    /// <summary>The number of their entity.</summary>
    internal int Slot { get; } = slot;
    internal TacticsSheet Sheet { get; } = sheet;

    internal TacticsFoothold Foothold { get; set; }
    /// <summary>Where they are between two footholds.</summary>
    internal TacticsSpot Spot { get; set; }
    /// <summary>Which way they look, along the ground, one unit long.</summary>
    internal TacticsSpot Ahead { get; set; } = new(0, 0, 1);

    internal TacticsStance Stance { get; set; }
    internal TacticsSentry Sentry { get; set; }
    internal int LeastChance { get; set; } = 33;
    internal bool Sneaking { get; set; }
    internal int HitPoints { get; set; } = sheet.MostHitPoints;
    internal float ActionPoints { get; set; } = sheet.MostActionPoints;
    /// <summary>What they are about, or null when they just stand there.</summary>
    internal TacticsTask? Task { get; set; }

    internal List<TacticsItem> Pack { get; } = [];
    internal TacticsItem?[] Hands { get; } = new TacticsItem?[2];
    internal int ActiveHand { get; set; }
    internal TacticsItem? Armour { get; set; }
    /// <summary>What they strike with when the hand is empty.</summary>
    internal TacticsItem? Fist { get; set; }

    /// <summary>Whether they sleep until something wakes them.</summary>
    internal bool Sleeps { get; set; }
    /// <summary>Whether they only stand there and take blows, as targets do.</summary>
    internal bool IsDummy => Sheet.Nature == "Dummy";
    internal int? LastAttacker { get; set; }
    /// <summary>When they look around again, in the seconds of the mission.</summary>
    internal double NextLook { get; set; }

    internal bool IsDead => HitPoints <= 0;
    internal bool IsWalking => Task is TacticsWalk;
    internal bool IsMoving { get; set; }

    internal TacticsBearing Bearing => TacticsBearing.Of(Stance);
    internal TacticsSpot Eyes => Spot.Above(Bearing.EyeHeight);
    internal TacticsBox Body => TacticsBoard.Body(Foothold, Bearing.Height);

    /// <summary>What an attack is made with.</summary>
    internal TacticsItem? Weapon => Hands[ActiveHand] is { Kind.Weapon: not null } held ? held : Hands[ActiveHand] is null ? Fist : null;

    /// <summary>The chosen way of using it.</summary>
    internal TacticsWeaponMode? Mode => Weapon is { Kind.Weapon.Modes: { Count: > 0 } modes } weapon ? modes[Math.Min(weapon.Mode, modes.Count - 1)] : null;

    internal int ArmorClass => Sheet.ArmorClass + (Armour?.Kind.Armour?.ExtraArmorClass ?? 0);
    internal int ThresholdAgainst(TacticsHarm harm) => Sheet.Numbers.ThresholdAgainst(harm) + (Armour?.Kind.Armour?.ThresholdAgainst(harm) ?? 0);
    internal int ResistAgainst(TacticsHarm harm) => Sheet.Numbers.ResistAgainst(harm) + (Armour?.Kind.Armour?.ResistAgainst(harm) ?? 0);

    // As in Fallout 2, everybody can carry this much and more with every point of strength.
    internal float MostWeight => 25 + 25 * Sheet[TacticsStat.Strength];
    internal float Weight => Carried.Sum(item => item.Weight);
    internal IEnumerable<TacticsItem> Carried => Pack.Concat(Hands.OfType<TacticsItem>()).Concat(Armour is null ? [] : [Armour]);

    internal void Heal(int points) => HitPoints = Math.Min(HitPoints + points, Sheet.MostHitPoints);

    internal void Face(TacticsSpot target)
    {
        var way = target - Spot;
        if (way.Flat > .01f) Ahead = way with { Y = 0 } * (1 / way.Flat);
    }
}
