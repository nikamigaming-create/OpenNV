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

    private static readonly (int X, int Z, float Cost)[] Ways =
    [
        (Stride, 0, Stride), (-Stride, 0, Stride), (0, Stride, Stride), (0, -Stride, Stride),
        (Stride, Stride, Stride * Diagonal), (Stride, -Stride, Stride * Diagonal), (-Stride, Stride, Stride * Diagonal), (-Stride, -Stride, Stride * Diagonal),
    ];

    private const float Diagonal = 1.4142135f;

    private readonly TacticsBoard _board;
    private readonly ILookup<TacticsFoothold, TacticsClimb> _climbs;
    // Null on open land, which is one whole.
    private readonly TacticsRooms? _rooms;

    internal TacticsPathfinder(TacticsBoard board)
    {
        _board = board;
        _climbs = TacticsClimb.All(board).ToLookup(climb => climb.From);
        _rooms = board.IsOpenLand ? null : new(board, _climbs);
    }

    internal IEnumerable<TacticsClimb> Climbs => _climbs.SelectMany(climbs => climbs);

    /// <summary>Learns which parts of the mission hang together around a place, so that nobody waits for it later.</summary>
    internal void Know(TacticsFoothold place) => _rooms?.Know(place);

    private sealed record Step(TacticsFoothold Place, Step? Before, float Cost);

    /// <summary>
    /// The footholds from one place to another, without the first. When the target cannot be stood on, the way ends as near to it as
    /// allowed. Null when there is no way.
    /// </summary>
    internal List<TacticsFoothold>? Find(TacticsFoothold from, TacticsSpot to, float nearEnough, TacticsWalkerNeeds needs)
    {
        var near = Math.Max(nearEnough, Stride);
        // The room index is made for a crawling person. Smaller animals can pass through lower gaps.
        if (needs.Height >= TacticsBearing.Of(TacticsStance.Prone).Height && _rooms is not null && !_rooms.MayReach(from, to, (int)MathF.Ceiling(near), needs.CanOpen)) return null;
        var open = new PriorityQueue<Step, float>();
        var best = new Dictionary<TacticsFoothold, float> { [from] = 0 };
        var nearest = new Step(from, null, 0);
        var nearestGap = Gap(from, to);
        open.Enqueue(nearest, 0);
        var most = _board.IsOpenLand ? MostLooksAfield : MostLooks;
        for (var looks = 0; looks < most && open.TryDequeue(out var step, out _); looks++)
        {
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
        {
            var y = here.Y;
            if (x != 0 && z != 0)
            {
                // Halfway along a slanted step the body reaches into two corners that neither end covers.
                if (!_board.TryStand(here.X + x / 2, here.Z + z / 2, y, needs.Height, out var half)) continue;
                y = half.Y;
            }
            if (!_board.TryStand(here.X + x, here.Z + z, y, needs.Height, out var next)) continue;
            if (DoorsAndPeople(next, needs) is { } extra) yield return (next, cost + extra);
        }
        foreach (var climb in _climbs[here])
            if (DoorsAndPeople(climb.To, needs) is { } more) yield return (climb.To, climb.Length * ClimbCost + more);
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
