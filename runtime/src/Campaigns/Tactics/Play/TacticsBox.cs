namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>An upright box of space in the game's units, from its nearest lower to its farthest upper corner.</summary>
internal readonly record struct TacticsBox(TacticsSpot From, TacticsSpot To)
{
    internal bool Touches(TacticsBox other) =>
        From.X < other.To.X && other.From.X < To.X &&
        From.Y < other.To.Y && other.From.Y < To.Y &&
        From.Z < other.To.Z && other.From.Z < To.Z;

    /// <summary>Whether a straight line from one place to another goes through the box.</summary>
    internal bool Cuts(TacticsSpot from, TacticsSpot to) => Meets(from, to) is not null;

    /// <summary>At which share of its way a line comes into the box. Null when it misses it.</summary>
    internal float? Meets(TacticsSpot from, TacticsSpot to)
    {
        var way = to - from;
        var (enter, leave) = (0f, 1f);
        var isMet = Narrow(from.X, way.X, From.X, To.X, ref enter, ref leave) &&
            Narrow(from.Y, way.Y, From.Y, To.Y, ref enter, ref leave) &&
            Narrow(from.Z, way.Z, From.Z, To.Z, ref enter, ref leave);
        return isMet ? enter : null;
    }

    /// <summary>Keeps only the part of the line that lies between two sides of the box, and says whether any is left.</summary>
    private static bool Narrow(float from, float way, float low, float high, ref float enter, ref float leave)
    {
        if (way == 0) return from > low && from < high;
        var (first, second) = ((low - from) / way, (high - from) / way);
        enter = Math.Max(enter, Math.Min(first, second));
        leave = Math.Min(leave, Math.Max(first, second));
        return enter < leave;
    }
}
