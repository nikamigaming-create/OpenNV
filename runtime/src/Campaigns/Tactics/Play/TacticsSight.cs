namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Who can see whom, and how much of them. How far eyes reach is our own rule; the manual only says what helps and what hinders.</summary>
internal sealed class TacticsSight(TacticsBoard board)
{
    private const float LeastMetres = 10, MetresEachPerception = 4;
    // People notice less of what goes on behind them, and of whoever lies flat.
    private const float Behind = .4f, Crouching = .85f, Lying = .65f;
    // The heights at which a body is looked for, from its feet to the top of its head.
    private static readonly float[] Heights = [.15f, .4f, .65f, .9f];

    internal bool Sees(TacticsSoldier one, TacticsSoldier other) =>
        one.Spot.MetresTo(other.Spot) <= Metres(one, other) && Shown(one, other) > 0;

    /// <summary>How much of somebody shows from where another looks, from nothing to all.</summary>
    internal float Shown(TacticsSoldier one, TacticsSoldier other)
    {
        var seen = 0;
        foreach (var height in Heights)
            if (board.IsClear(one.Eyes, other.Spot.Above(other.Bearing.Height * height))) seen++;
        return seen / (float)Heights.Length;
    }

    private static float Metres(TacticsSoldier one, TacticsSoldier other)
    {
        var metres = LeastMetres + MetresEachPerception * one.Sheet[TacticsStat.Perception];
        var way = other.Spot - one.Spot;
        if (way.X * one.Ahead.X + way.Z * one.Ahead.Z < 0) metres *= Behind;
        metres *= other.Stance switch { TacticsStance.Prone => Lying, TacticsStance.Crouch => Crouching, _ => 1 };
        // Even a master is seen at arm's length.
        if (other.Sneaking) metres *= 1 - Math.Clamp(other.Sheet.Skill(TacticsSkill.Sneak), 0, 95) / 100f;
        return Math.Max(metres, TacticsWeaponTable.ArmsLengthMetres);
    }
}
