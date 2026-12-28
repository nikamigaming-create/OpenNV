namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Who is looking for a way: how tall they are, which doors stop them, and who else stands around.</summary>
internal sealed record TacticsWalkerNeeds(int Height, Func<TacticsGate, bool> CanOpen, TacticsCrowd Others);

/// <summary>Finds the shortest way over the ground, up and down ladders and through doors.</summary>
internal sealed class TacticsPathfinder
{
    // Half a metre at a time, the width of a person's two-unit footprint.
    private const int Stride = 2;
    // Opening a door takes as long as walking two metres.
    private const float DoorCost = 8;
    // Climbing takes twice as long as walking.
    private const float ClimbCost = 2;
    // About four hundred metres of ground on every side. Who has not got there by then is not going to.
    private const int MostLooks = 400_000;
    // Open land has no edge near, and nobody knows beforehand whether there is a way. Nobody shall wait long for that.
    private const int MostLooksAfield = 60_000;
    // Once the way ends near enough, only so much is spent on ending it nearer.
    private const int LooksForNearer = 300;

    // A way that is not found so soon may not be there at all. Then it is worth looking from its end as well, but only so far.
    private const int LooksAtOnce = 200, MostLooksBack = 4_000;

    private static readonly (int X, int Z, float Cost)[] Ways =
    [
        (Stride, 0, Stride), (-Stride, 0, Stride), (0, Stride, Stride), (0, -Stride, Stride),
        (Stride, Stride, Stride * Diagonal), (Stride, -Stride, Stride * Diagonal), (-Stride, Stride, Stride * Diagonal), (-Stride, -Stride, Stride * Diagonal),
    ];

    private const float Diagonal = 1.4142135f;

    private readonly TacticsBoard _board;
    private readonly ILookup<TacticsFoothold, TacticsClimb> _climbs, _climbsTo;
    // Null on open land, which is one whole.
    private readonly TacticsRooms? _rooms;
    private readonly Dictionary<(TacticsFoothold From, TacticsSpot To, float NearEnough, int Height), List<TacticsFoothold>> _prepared = [];

    internal TacticsPathfinder(TacticsBoard board)
    {
        _board = board;
        _climbs = TacticsClimb.All(board).ToLookup(climb => climb.From);
        _climbsTo = Climbs.ToLookup(climb => climb.To);
        _rooms = board.IsOpenLand ? null : new(board, _climbs);
    }

    internal IEnumerable<TacticsClimb> Climbs => _climbs.SelectMany(climbs => climbs);

    /// <summary>Learns which parts of the mission hang together around a place, so that nobody waits for it later.</summary>
    internal void Know(TacticsFoothold place) => _rooms?.Know(place);

    /// <summary>Looks for a way that somebody will ask for, so that they need not wait for it then.</summary>
    internal void Prepare(TacticsFoothold from, TacticsSpot to, float nearEnough, TacticsWalkerNeeds needs)
    {
        if (Find(from, to, nearEnough, needs) is { } way) _prepared[(from, to, nearEnough, needs.Height)] = way;
    }

    private sealed record Step(TacticsFoothold Place, Step? Before, float Cost);

    /// <summary>
    /// The footholds from one place to another, without the first. When the target cannot be stood on, the way ends as near to it as
    /// allowed. Null when there is no way.
    /// </summary>
    internal List<TacticsFoothold>? Find(TacticsFoothold from, TacticsSpot to, float nearEnough, TacticsWalkerNeeds needs)
    {
        // Whoever has come since may stand in it.
        if (_prepared.Remove((from, to, nearEnough, needs.Height), out var prepared) && prepared.All(place => DoorsAndPeople(place, needs) is not null)) return prepared;
        var near = Math.Max(nearEnough, Stride);
        // The room index is made for a crawling person. Smaller animals can pass through lower gaps.
        if (needs.Height >= TacticsBearing.Of(TacticsStance.Prone).Height && _rooms is not null && !_rooms.MayReach(from, to, (int)MathF.Ceiling(near), needs.CanOpen)) return null;
        var open = new PriorityQueue<Step, float>();
        var best = new Dictionary<TacticsFoothold, float> { [from] = 0 };
        var nearest = new Step(from, null, 0);
        var nearestGap = Gap(from, to);
        open.Enqueue(nearest, 0);
        var most = _board.IsOpenLand ? MostLooksAfield : MostLooks;
        using var back = LookBack(from, to, near, needs).GetEnumerator();
        for (var looks = 0; looks < most && open.TryDequeue(out var step, out _); looks++)
        {
            if (nearestGap > near && looks is >= LooksAtOnce and < LooksAtOnce + MostLooksBack && back.MoveNext() && back.Current) return null;
            if (step.Cost > best[step.Place]) continue;
            var gap = Gap(step.Place, to);
            if (gap < nearestGap) (nearest, nearestGap) = (step, gap);
            if (gap <= near) most = Math.Min(most, looks + LooksForNearer);
            if (gap <= Stride) break;
            foreach (var (next, cost) in Neighbours(step.Place, needs))
            {
                var whole = step.Cost + cost;
                if (best.TryGetValue(next, out var known) && known <= whole) continue;
                best[next] = whole;
                open.Enqueue(new(next, step, whole), whole + Ahead(next, to));
            }
        }
        return nearestGap <= near ? Unwind(nearest) : null;
    }

    private IEnumerable<(TacticsFoothold Place, float Cost)> Neighbours(TacticsFoothold here, TacticsWalkerNeeds needs)
    {
        foreach (var (x, z, cost) in Ways)
            if (TryStep(here, x, z, needs.Height, out var next) && DoorsAndPeople(next, needs) is { } extra) yield return (next, cost + extra);
        foreach (var climb in _climbs[here])
            if (DoorsAndPeople(climb.To, needs) is { } more) yield return (climb.To, climb.Length * ClimbCost + more);
    }

    private bool TryStep(TacticsFoothold here, int x, int z, int height, out TacticsFoothold next)
    {
        next = default;
        var y = here.Y;
        if (x != 0 && z != 0)
        {
            // Halfway along a slanted step the body reaches into two corners that neither end covers.
            if (!_board.TryStand(here.X + x / 2, here.Z + z / 2, y, height, out var half)) return false;
            y = half.Y;
        }
        return _board.TryStand(here.X + x, here.Z + z, y, height, out next);
    }

    /// <summary>
    /// Goes back from where a way would end, one place at a time, and says each time whether that end is shut in, so that nobody comes there from
    /// outside. Somebody with their people all round them is not to be reached, and the search from the other side finds that out last of all.
    /// </summary>
    private IEnumerable<bool> LookBack(TacticsFoothold from, TacticsSpot to, float near, TacticsWalkerNeeds needs)
    {
        var ends = Ends(to, near, needs.Height).Where(place => DoorsAndPeople(place, needs) is not null).ToArray();
        var known = new HashSet<TacticsFoothold>(ends);
        var open = new Queue<TacticsFoothold>(ends);
        while (open.TryDequeue(out var here))
        {
            foreach (var before in Before(here, needs.Height))
            {
                // They do come there, or may. It is for the other search to say how.
                if (before == from) yield break;
                if (!known.Contains(before) && DoorsAndPeople(before, needs) is not null && known.Add(before)) open.Enqueue(before);
            }
            yield return false;
        }
        yield return true;
    }

    /// <summary>All places at which a way to a spot may end.</summary>
    private IEnumerable<TacticsFoothold> Ends(TacticsSpot to, float near, int height)
    {
        var (x, y, z, reach) = ((int)MathF.Round(to.X), (int)MathF.Round(to.Y), (int)MathF.Round(to.Z), (int)MathF.Ceiling(near) + 1);
        for (var row = z - reach; row <= z + reach; row++)
            for (var column = x - reach; column <= x + reach; column++)
                foreach (var floor in _board.Floors(column, row, y - reach, y + reach, height))
                    if (Gap(floor, to) <= near) yield return floor;
    }

    /// <summary>The places from which one step or climb leads to another.</summary>
    private IEnumerable<TacticsFoothold> Before(TacticsFoothold here, int height)
    {
        foreach (var (x, z, _) in Ways)
            // A slanted step may go up or down twice, at its half and at its end.
            foreach (var floor in _board.Floors(here.X - x, here.Z - z, here.Y - 2 * TacticsBoard.Step, here.Y + 2 * TacticsBoard.Drop, height))
                if (TryStep(floor, x, z, height, out var next) && next == here) yield return floor;
        foreach (var climb in _climbsTo[here]) yield return climb.From;
    }

    /// <summary>What doors add to the cost of a foothold. Null when a door or somebody keeps it shut.</summary>
    private float? DoorsAndPeople(TacticsFoothold place, TacticsWalkerNeeds needs)
    {
        var body = TacticsBoard.Body(place, needs.Height);
        if (needs.Others.Takes(place, body)) return null;
        if (_board.ShutGateAt(body) is not { } gate) return 0;
        return needs.CanOpen(gate) ? DoorCost : null;
    }

    private static float Gap(TacticsFoothold place, TacticsSpot to) => (to - place.Spot).Length;

    /// <summary>The least it can still cost: along the slant as far as that helps, then straight on.</summary>
    private static float Ahead(TacticsFoothold place, TacticsSpot to)
    {
        var (x, z) = (Math.Abs(to.X - place.X), Math.Abs(to.Z - place.Z));
        return Math.Max(x, z) + (Diagonal - 1) * Math.Min(x, z);
    }

    private static List<TacticsFoothold> Unwind(Step last)
    {
        var way = new List<TacticsFoothold>();
        for (var step = last; step.Before is not null; step = step.Before) way.Add(step.Place);
        way.Reverse();
        return way;
    }
}
