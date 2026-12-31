using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A spot somebody can stand on: the middle of their feet, in whole units.</summary>
internal readonly record struct TacticsFoothold(int X, int Y, int Z)
{
    internal TacticsSpot Spot => new(X, Y, Z);
}

/// <summary>Where people can stand, walk and look in a mission or on open land: what is solid, and the doors that open and close in it.</summary>
internal sealed class TacticsBoard
{
    // Half a metre up or down is a step. People drop a metre without being told to jump.
    internal const int Step = 2, Drop = 4;
    // Foot positions are coordinates, not cell indices. A reach of one extends one unit on each
    // side of the foot, up to but not into the next column, just like TacticsBox and map placements.
    private const int Reach = 1;

    private readonly ITacticsColumns _solids;
    private readonly TacticsPlacement[] _exits;

    internal IReadOnlyList<TacticsLadder> Ladders { get; }
    internal IReadOnlyList<TacticsGate> Gates { get; }

    /// <summary>Whether it goes on for so long that nobody can know all of it beforehand.</summary>
    internal bool IsOpenLand => _solids is TacticsOpenLand;

    internal TacticsBoard(TacticsOpenLand land) => (_solids, Ladders, _exits, Gates) = (land, [], [], []);

    internal TacticsBoard(TacticsMap map, IReadOnlyList<TacticsGate> gates) : this(map, new(map), gates) { }

    /// <param name="solids">What is solid in the map. Whoever begins a mission more than once needs to look it up only once.</param>
    internal TacticsBoard(TacticsMap map, TacticsSolids solids, IReadOnlyList<TacticsGate> gates)
    {
        _solids = solids;
        Ladders = TacticsLadder.All(map);
        _exits = map.Placements.Where(placed => placed.Traits.HasFlag(TacticsTraits.Exit)).ToArray();
        Gates = gates;
    }

    /// <summary>Finds what carries somebody near a height, if there is ground and room above it.</summary>
    internal bool TryStand(int x, int z, int nearY, int height, out TacticsFoothold foothold) => TryStand(x, z, nearY, Drop, height, out foothold);

    /// <summary>Everything in one place that somebody can stand on between two heights, from the top down.</summary>
    internal IEnumerable<TacticsFoothold> Floors(int x, int z, int lowest, int highest, int height)
    {
        for (var top = highest; top >= lowest;)
        {
            var isFree = TryStand(x, z, top - Step, short.MaxValue, height, out var floor);
            if (floor.Y < lowest) yield break;
            if (isFree) yield return floor;
            top = floor.Y - 1;
        }
    }

    /// <summary>The first ground at or below a spot, however far down, as when a mission sets somebody a little above the floor.</summary>
    internal bool TryLand(TacticsSpot spot, int height, out TacticsFoothold foothold) =>
        TryStand((int)MathF.Round(spot.X), (int)MathF.Round(spot.Z), (int)MathF.Round(spot.Y), short.MaxValue, height, out foothold);

    /// <summary>Finds the nearest place for somebody around a spot that nobody else has taken.</summary>
    internal bool TryFindRoom(TacticsSpot spot, int height, IReadOnlyList<TacticsFoothold> taken, out TacticsFoothold foothold)
    {
        const int Apart = 2, Farthest = 40;
        var (x, y, z) = ((int)MathF.Round(spot.X), (int)MathF.Round(spot.Y), (int)MathF.Round(spot.Z));
        for (var ring = 0; ring <= Farthest; ring += Apart)
            for (var side = -ring; side <= ring; side += Apart)
                foreach (var (across, along) in ((int, int)[])[(side, -ring), (side, ring), (-ring, side), (ring, side)])
                    if (TryStand(x + across, z + along, y + ring, Drop + ring * 2, height, out foothold) && !IsTaken(foothold, taken)) return true;
        foothold = default;
        return false;
    }

    private static bool IsTaken(TacticsFoothold place, IReadOnlyList<TacticsFoothold> taken)
    {
        foreach (var other in taken)
            if (Math.Abs(other.X - place.X) < 2 * Reach && Math.Abs(other.Z - place.Z) < 2 * Reach) return true;
        return false;
    }

    private bool TryStand(int x, int z, int nearY, int drop, int height, out TacticsFoothold foothold)
    {
        var ground = int.MinValue;
        for (var row = z - Reach; row < z + Reach; row++)
            for (var column = x - Reach; column < x + Reach; column++)
                foreach (var span in _solids.At(column, row))
                    if (span.Top <= nearY + Step && span.Top > ground) ground = span.Top;
        foothold = new(x, ground, z);
        return ground >= nearY - drop && HasRoom(x, z, ground, height);
    }

    private bool HasRoom(int x, int z, int ground, int height)
    {
        for (var row = z - Reach; row < z + Reach; row++)
            for (var column = x - Reach; column < x + Reach; column++)
                foreach (var span in _solids.At(column, row))
                    if (span.Bottom < ground + height && span.Top > ground) return false;
        return true;
    }

    /// <summary>The middles of the tiles from which one leaves the mission.</summary>
    internal IEnumerable<TacticsSpot> Exits => _exits.Select(tile => new TacticsSpot((tile.From.X + tile.To.X) / 2f, tile.To.Y, (tile.From.Z + tile.To.Z) / 2f));

    /// <summary>Whether one leaves the mission from here once that is allowed.</summary>
    internal bool IsExit(TacticsFoothold foothold) =>
        _exits.Any(tile => foothold.X >= tile.From.X && foothold.X < tile.To.X && foothold.Z >= tile.From.Z && foothold.Z < tile.To.Z && Math.Abs(foothold.Y - tile.To.Y) <= Drop);

    /// <summary>The room somebody takes up on a foothold.</summary>
    internal static TacticsBox Body(TacticsFoothold foothold, int height) =>
        new(new(foothold.X - Reach, foothold.Y, foothold.Z - Reach), new(foothold.X + Reach, foothold.Y + height, foothold.Z + Reach));

    /// <summary>The shut door that stands in the way of a body, if any.</summary>
    internal TacticsGate? ShutGateAt(TacticsBox body)
    {
        foreach (var gate in Gates)
            if (!gate.IsOpen && gate.Box.Touches(body)) return gate;
        return null;
    }

    /// <summary>The door in whose way a body would be, open or shut.</summary>
    internal TacticsGate? GateAt(TacticsBox body)
    {
        foreach (var gate in Gates)
            if (gate.Box.Touches(body)) return gate;
        return null;
    }

    /// <summary>Whether nothing solid lies between two places that one cannot look through.</summary>
    internal bool IsClear(TacticsSpot from, TacticsSpot to)
    {
        foreach (var gate in Gates)
            if (!gate.IsOpen && !gate.SeenThrough && gate.Box.Cuts(from, to)) return false;
        return !IsHidden(from, to);
    }

    private bool IsHidden(TacticsSpot from, TacticsSpot to) => Strike(from, to, looks: true) < 1;

    /// <summary>
    /// How far along the line from one place to another it meets something solid, as a share of the way. One when it meets nothing. It goes from
    /// column to column and looks in each for something at the height of the line.
    /// </summary>
    /// <param name="looks">Whether it goes through windows, as eyes do.</param>
    /// <param name="ceiling">The scenery counts only up to this height.</param>
    internal float Strike(TacticsSpot from, TacticsSpot to, bool looks, float ceiling = float.PositiveInfinity)
    {
        var way = to - from;
        var (x, z) = ((int)MathF.Floor(from.X), (int)MathF.Floor(from.Z));
        var (stepX, stepZ) = (Math.Sign(way.X), Math.Sign(way.Z));
        // The share of the way that lies between two columns, and at which the next one begins.
        var (eachX, eachZ) = (stepX == 0 ? float.PositiveInfinity : 1 / Math.Abs(way.X), stepZ == 0 ? float.PositiveInfinity : 1 / Math.Abs(way.Z));
        var nextX = stepX == 0 ? float.PositiveInfinity : (stepX > 0 ? x + 1 - from.X : from.X - x) * eachX;
        var nextZ = stepZ == 0 ? float.PositiveInfinity : (stepZ > 0 ? z + 1 - from.Z : from.Z - z) * eachZ;
        for (var share = 0f; share < 1;)
        {
            var next = Math.Min(Math.Min(nextX, nextZ), 1);
            var met = MeetIn(_solids.At(x, z), from.Y, way.Y, share, next, looks, ceiling);
            if (met < 1) return met;
            if (nextX < nextZ)
            {
                x += stepX;
                nextX += eachX;
            }
            else
            {
                z += stepZ;
                nextZ += eachZ;
            }
            share = next;
        }
        return 1;
    }

    /// <summary>Where a line meets something within one column, between two shares of its way.</summary>
    private static float MeetIn(ReadOnlySpan<TacticsSpan> column, float height, float rise, float share, float next, bool looks, float ceiling)
    {
        var (one, other) = (height + rise * share, height + rise * next);
        var (low, high) = (Math.Min(one, other), Math.Max(one, other));
        var met = 1f;
        foreach (var span in column)
        {
            var top = Math.Min(span.Top, ceiling);
            if (looks && span.SeenThrough || span.Bottom >= high || top <= low) continue;
            // It either comes in at the side, or down or up through the top or the bottom.
            var side = one > top ? top : one < span.Bottom ? span.Bottom : one;
            met = Math.Min(met, side == one ? share : (side - height) / rise);
        }
        return met;
    }
}
