namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What somebody does when an enemy shows up and nobody has told them anything.</summary>
internal enum TacticsSentry { Off, Defensive, Aggressive }

/// <summary>Somebody in a mission, as they are at this moment.</summary>
internal sealed class TacticsSoldier(int slot, TacticsSheet sheet)
{
    private const int EachDieHard = 10, LostWithTheEyes = 5;
    private const float EachBonusMove = .2f, Limping = .5f;

    /// <summary>The number of their entity.</summary>
    internal int Slot { get; } = slot;
    /// <summary>What they can do. It changes when they learn something.</summary>
    internal TacticsSheet Sheet { get; set; } = sheet;

    internal TacticsFoothold Foothold { get; set; }
    /// <summary>Where they are between two footholds.</summary>
    internal TacticsSpot Spot { get; set; }
    /// <summary>Where they were one step ago.</summary>
    internal TacticsSpot Before { get; set; }
    /// <summary>Which way they look, along the ground, one unit long.</summary>
    internal TacticsSpot Ahead { get; set; } = new(0, 0, 1);

    internal TacticsStance Stance { get; set; }
    internal TacticsSentry Sentry { get; set; }
    internal int LeastChance { get; set; } = 33;
    internal bool Sneaking { get; set; }
    internal int HitPoints { get; set; } = sheet.MostHitPoints;
    internal float ActionPoints { get; set; } = sheet.MostActionPoints;
    internal TacticsInjury Injuries { get; set; }
    /// <summary>When what passes by itself is over, in the seconds of the mission.</summary>
    internal double? RecoversAt { get; set; }
    internal bool IsAwake => !Injuries.HasFlag(TacticsInjury.KnockedOut);
    internal bool CanWalk => !Injuries.HasFlag(TacticsInjury.Legs);
    private bool CanRun => (Injuries & (TacticsInjury.Legs | TacticsInjury.Winded)) == 0;
    internal int Perception => Math.Max(1, Sheet[TacticsStat.Perception] - (Injuries.HasFlag(TacticsInjury.Blinded) ? LostWithTheEyes : 0));

    /// <summary>What they are about, or null when they just stand there.</summary>
    internal TacticsTask? Task { get; set; }

    internal List<TacticsGear> Pack { get; } = [];
    internal TacticsGear?[] Hands { get; } = new TacticsGear?[2];
    internal int ActiveHand { get; set; }
    internal TacticsGear? Armour { get; set; }
    /// <summary>What they strike with when the hand is empty.</summary>
    internal TacticsGear? Fist { get; set; }

    /// <summary>Whether they sleep until something wakes them.</summary>
    internal bool Sleeps { get; set; }
    /// <summary>Whether they only stand there and take blows, as targets do.</summary>
    internal bool IsDummy => Sheet.Nature == "Dummy";
    internal int? LastAttacker { get; set; }
    /// <summary>When they look around again, in the seconds of the mission.</summary>
    internal double NextLook { get; set; }

    /// <summary>Whether they are not in the mission yet, or no longer.</summary>
    internal bool IsAway { get; set; }
    /// <summary>How many they have killed.</summary>
    internal int Kills { get; set; }
    /// <summary>The player whose people killed them, if any did.</summary>
    internal int? Killer { get; set; }

    /// <summary>The speech that floats over their head now and then, and the one they give when spoken to.</summary>
    internal string? SaysInPassing { get; set; }
    internal string? SaysWhenAsked { get; set; }

    /// <summary>Where they belong while the computer moves them. They come back to it, and do not chase anybody too far from it.</summary>
    internal TacticsSpot Home { get; set; }

    /// <summary>The waypoint they go to or wait at, until when they wait there, and whether there is no way on.</summary>
    internal int? Post { get; set; }
    internal double? PauseEnds { get; set; }
    internal bool WayEnds { get; set; }

    /// <summary>Lets go of what they are doing and does something else. Whoever is on their way takes the last step to its end first.</summary>
    internal void TakeUp(TacticsTask? task)
    {
        if (IsMoving && Task is TacticsWalk { Way.Count: > 0 } walk)
        {
            var next = walk.Way.Peek();
            Task = new TacticsWalk(new([next]), next.Spot, walk.Runs, task);
            return;
        }
        (IsMoving, Task) = (false, task);
    }

    internal bool IsDead => HitPoints <= 0;
    internal bool IsHere => !IsDead && !IsAway;
    internal bool IsWalking => Task is TacticsWalk;
    internal bool IsMoving { get; set; }

    /// <summary>The strength that anger gives those who are badly hurt, if it does.</summary>
    internal int Fury => IsBelow(.5f) ? Sheet.Rank("adrenalineRush") + Sheet.Rank("boneHead") : 0;

    private bool IsBelow(float share) => HitPoints < Sheet.MostHitPoints * share;

    internal float MetresPerSecond(bool runs)
    {
        var usual = runs && CanRun ? TacticsBearing.RunMetresPerSecond : Stance == TacticsStance.Prone && Sheet.Rank("tunnelRat") > 0 ? TacticsBearing.Of(TacticsStance.Stand).MetresPerSecond : Bearing.MetresPerSecond;
        if ((Injuries & TacticsInjury.Legs) != 0) usual *= Limping;
        return usual * (1 + EachBonusMove * Sheet.Rank("bonusMove"));
    }

    /// <summary>Gets up to run. Few can do that without being heard.</summary>
    internal void GetUpToRun() => (Stance, Sneaking) = (TacticsStance.Stand, Sneaking && Sheet.Rank("silentRunning") > 0);

    internal TacticsBearing BearingFor(TacticsStance stance) => TacticsBearing.Of(stance, Sheet.StandHeight);
    internal bool Resting => Sleeps && Stance == TacticsStance.Prone && IsHere;
    internal TacticsBearing Bearing => Resting ? TacticsBearing.Rest : BearingFor(Stance);
    internal TacticsSpot Eyes => Spot.Above(Bearing.EyeHeight);
    internal TacticsBox Body => TacticsBoard.Body(Foothold, Bearing.Height);

    /// <summary>What an attack is made with.</summary>
    internal TacticsGear? Weapon => Injuries.HasFlag(TacticsInjury.Arms) ? Fist : Hands[ActiveHand] is { Kind.Weapon: not null } held ? held : Hands[ActiveHand] is null ? Fist : null;

    /// <summary>The chosen way of using it.</summary>
    internal TacticsArmsMode? Mode => Weapon is { Kind.Weapon.Modes: { Count: > 0 } modes } weapon ? modes[Math.Min(weapon.Mode, modes.Count - 1)] : null;

    internal int ArmorClass => Sheet.ArmorClass + (Armour?.Kind.Armour?["armorClass"] ?? 0);
    internal int ThresholdAgainst(TacticsHarm harm) => Sheet.ThresholdAgainst(harm) + (Armour?.Kind.Armour is { } worn ? TacticsSheet.Against(worn, harm, "Thresh") : 0);
    internal int ResistAgainst(TacticsHarm harm) => Sheet.ResistAgainst(harm) + (Armour?.Kind.Armour is { } worn ? TacticsSheet.Against(worn, harm, "Resist") : 0) + (IsBelow(.2f) ? EachDieHard * Sheet.Rank("dieHard") : 0);

    internal float MostWeight => Sheet.MostWeight;
    internal float Weight => Carried.Sum(item => item.Weight);
    internal IEnumerable<TacticsGear> Carried => Pack.Concat(Hands.OfType<TacticsGear>()).Concat(Armour is null ? [] : [Armour]);

    /// <summary>Puts something into the pack, onto a heap of its like if there is one.</summary>
    internal void Stow(TacticsGear gear)
    {
        if (Pack.Find(gear.IsLike) is { } heap) heap.Count += gear.Count;
        else Pack.Add(gear);
    }

    /// <summary>Dies. What they held and wore lies with the rest of their things, for whoever wants it.</summary>
    internal void Fall()
    {
        (HitPoints, Task, IsMoving, Stance) = (0, null, false, TacticsStance.Prone);
        foreach (var held in Hands.Append(Armour).OfType<TacticsGear>()) Pack.Add(held);
        (Hands[0], Hands[1], Armour) = (null, null, null);
    }

    internal void Heal(int points) => HitPoints = Math.Min(HitPoints + points, Sheet.MostHitPoints);

    /// <summary>Stands at a place from now on, without having walked there.</summary>
    internal void StandAt(TacticsFoothold foothold)
    {
        (Foothold, Spot, Home) = (foothold, foothold.Spot, foothold.Spot);
        Before = Spot;
    }

    internal void Face(TacticsSpot target)
    {
        var way = target - Spot;
        if (way.Flat > .01f) Ahead = way with { Y = 0 } * (1 / way.Flat);
    }
}
