namespace OpenNV.Runtime.Gameplay.State;

/// <summary>The eight things that can be asked of a companion, numbered as the game's own wheel numbers its slices.</summary>
internal enum FalloutCompanionOrder { Temper, Stimpak, Stay, Talk, BackUp, Distance, Inventory, Weapon }

/// <summary>How a companion was told to behave, as the variables of their own script say.</summary>
internal sealed record FalloutCompanionStanding(bool Waiting, bool Far, bool Melee, bool Aggressive)
{
    /// <summary>All companions of the game keep their orders under the same names. A variable that somebody's script lacks counts as not set.</summary>
    internal static FalloutCompanionStanding Read(Func<string, double?> variable)
    {
        bool Set(string name) => variable(name) is { } value && value != 0;
        return new(Set("Waiting"), Set("IsFollowingLong"), Set("CombatStyleMelee"), Set("FollowerSwitchAggressive"));
    }
}

/// <summary>
/// The rules of the companion wheel. An order is given by a line of talk of the game's own: what the companion answers and what that changes is
/// written there, and an order that a companion has no answer to cannot be given.
/// </summary>
internal static class FalloutCompanionWheel
{
    internal const string Acknowledgement = "FollowersAcknowledgeMyOrder";

    /// <summary>Whether the slice shows its other face: the order that is offered now is the opposite of the first one drawn for it.</summary>
    internal static bool Turned(FalloutCompanionOrder order, FalloutCompanionStanding standing) => order switch
    {
        FalloutCompanionOrder.Temper => !standing.Aggressive,
        FalloutCompanionOrder.Stay => !standing.Waiting,
        FalloutCompanionOrder.Distance => !standing.Far,
        FalloutCompanionOrder.Weapon => standing.Melee,
        _ => false,
    };

    /// <summary>The line of talk that gives this order, if it is one that is given by talking.</summary>
    internal static string? Topic(FalloutCompanionOrder order, FalloutCompanionStanding standing) => (order, Turned(order, standing)) switch
    {
        (FalloutCompanionOrder.Temper, false) => "FollowersTacticsCombatPassive",
        (FalloutCompanionOrder.Temper, true) => "FollowersTacticsCombatAggressive",
        (FalloutCompanionOrder.Stay, false) => "FollowersLetsGo",
        (FalloutCompanionOrder.Stay, true) => "FollowersWait",
        (FalloutCompanionOrder.Distance, false) => "FollowersTacticsDistanceDefault",
        (FalloutCompanionOrder.Distance, true) => "FollowersTacticsDistanceLong",
        (FalloutCompanionOrder.Weapon, false) => "FollowersTacticsCombatMelee",
        (FalloutCompanionOrder.Weapon, true) => "FollowersTacticsCombatRanged",
        _ => null,
    };

    /// <summary>The game setting that holds the words for what the slice does now.</summary>
    internal static string Words(FalloutCompanionOrder order, FalloutCompanionStanding standing) => (order, Turned(order, standing)) switch
    {
        (FalloutCompanionOrder.Temper, false) => "sCWheelBePassive",
        (FalloutCompanionOrder.Temper, true) => "sCWheelBeAggressive",
        (FalloutCompanionOrder.Stay, false) => "sCWheelFollowMe",
        (FalloutCompanionOrder.Stay, true) => "sCWheelWaitHere",
        (FalloutCompanionOrder.Distance, false) => "sCWheelStayClose",
        (FalloutCompanionOrder.Distance, true) => "sCWheelKeepDistance",
        (FalloutCompanionOrder.Weapon, false) => "sCWheelUseMelee",
        (FalloutCompanionOrder.Weapon, true) => "sCWheelUseRanged",
        (FalloutCompanionOrder.Stimpak, _) => "sCWheelUseStimpak",
        (FalloutCompanionOrder.Talk, _) => "sCWheelTalkTo",
        (FalloutCompanionOrder.BackUp, _) => "sCWheelBackUp",
        _ => "sCWheelOpenInventory",
    };

    /// <summary>The direction of a point from the middle of the wheel, clockwise from straight up, in radians from nought to a full turn.</summary>
    internal static float Angle(float right, float down) => (MathF.Atan2(right, -down) + MathF.Tau) % MathF.Tau;
}

/// <summary>One slice of the wheel: the angles between which it lies and how far from the middle it begins and ends.</summary>
internal readonly record struct FalloutWheelSlice(FalloutCompanionOrder Order, float From, float To, float Inner, float Outer)
{
    internal float Middle => (From + To) / 2;

    /// <summary>The slice under a point, or none between two slices, in the hub or outside the rim.</summary>
    internal static FalloutWheelSlice? At(IReadOnlyList<FalloutWheelSlice> slices, float right, float down)
    {
        var angle = FalloutCompanionWheel.Angle(right, down);
        var away = MathF.Sqrt(right * right + down * down);
        foreach (var slice in slices) if (angle >= slice.From && angle < slice.To && away >= slice.Inner && away <= slice.Outer) return slice;
        return null;
    }

    /// <summary>The slice that a stick pushed this way points to, which need not hit one exactly.</summary>
    internal static FalloutWheelSlice Towards(IReadOnlyList<FalloutWheelSlice> slices, float right, float down)
    {
        var angle = FalloutCompanionWheel.Angle(right, down);
        return slices.MinBy(slice =>
        {
            var off = MathF.Abs(slice.Middle - angle);
            return MathF.Min(off, MathF.Tau - off);
        });
    }

    /// <summary>The next slice round the wheel, clockwise or the other way. Without one to start from it is the first at the top.</summary>
    internal static FalloutWheelSlice Beside(IReadOnlyList<FalloutWheelSlice> slices, FalloutCompanionOrder? from, int step)
    {
        var round = slices.OrderBy(slice => slice.From).ToArray();
        var at = Array.FindIndex(round, slice => slice.Order == from);
        return at < 0 ? round[step > 0 ? 0 : ^1] : round[(at + step % round.Length + round.Length) % round.Length];
    }
}
