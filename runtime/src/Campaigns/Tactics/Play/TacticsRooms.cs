namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>
/// Which parts of a mission hang together when all its doors are shut, and which doors join them. It answers at once that there is no way,
/// which a search would only find out after it has been everywhere. That there may be one it cannot promise: some ways only lead down.
/// </summary>
internal sealed class TacticsRooms
{
    private static readonly (int X, int Z)[] Sides = [(1, 0), (-1, 0), (0, 1), (0, -1)];
    // Whoever crawls gets everywhere that others get.
    private static readonly int Height = TacticsBearing.Of(TacticsStance.Prone).Height;

    private readonly TacticsBoard _board;
    private readonly ILookup<TacticsFoothold, TacticsClimb> _climbs;
    private readonly Dictionary<TacticsFoothold, int> _rooms = [];
    // Rooms that turned out to be one point to the one they became part of.
    private readonly List<int> _partOf = [];
    private readonly HashSet<(int Room, TacticsGate Gate)> _doors = [];

    internal TacticsRooms(TacticsBoard board, ILookup<TacticsFoothold, TacticsClimb> climbs) => (_board, _climbs) = (board, climbs);

    /// <summary>Whether somebody may get from one place to within a distance of another. No means that there surely is no way.</summary>
    internal bool MayReach(TacticsFoothold from, TacticsSpot to, int nearEnough, Func<TacticsGate, bool> canOpen)
    {
        var rooms = new HashSet<int>();
        var (x, z) = ((int)MathF.Round(to.X), (int)MathF.Round(to.Z));
        for (var row = z - nearEnough; row <= z + nearEnough; row++)
            for (var column = x - nearEnough; column <= x + nearEnough; column++)
                if (_board.TryStand(column, row, (int)MathF.Round(to.Y), Height, out var place)) rooms.Add(RoomOf(place));
        return Joined(RoomOf(from), canOpen).Overlaps(rooms);
    }

    /// <summary>Looks around from a place beforehand, which takes a moment in a large mission.</summary>
    internal void Know(TacticsFoothold place) => RoomOf(place);

    private HashSet<int> Joined(int room, Func<TacticsGate, bool> canOpen)
    {
        var reached = new HashSet<int> { room };
        var open = new Queue<int>([room]);
        while (open.TryDequeue(out var here))
            foreach (var (_, gate) in _doors.Where(door => Whole(door.Room) == here && (door.Gate.IsOpen || canOpen(door.Gate))).ToArray())
                foreach (var (other, _) in _doors.Where(door => door.Gate == gate))
                    if (reached.Add(Whole(other))) open.Enqueue(Whole(other));
        return reached;
    }

    private int RoomOf(TacticsFoothold place)
    {
        if (!_rooms.ContainsKey(place)) Explore(place);
        return Whole(_rooms[place]);
    }

    private void Explore(TacticsFoothold from)
    {
        var room = _partOf.Count;
        _partOf.Add(room);
        _rooms[from] = room;
        var open = new Stack<TacticsFoothold>([from]);
        while (open.TryPop(out var here))
        {
            // One may stand in a doorway, but the doorway itself joins nothing.
            if (GateAt(here) is { } gate)
            {
                _doors.Add((room, gate));
                if (here != from) continue;
            }
            foreach (var next in Neighbours(here))
                if (_rooms.TryAdd(next, room)) open.Push(next);
                else if (GateAt(next) is { } shared) _doors.Add((room, shared));
                else Join(_rooms[next], room);
        }
    }

    private IEnumerable<TacticsFoothold> Neighbours(TacticsFoothold here)
    {
        foreach (var (x, z) in Sides)
            if (_board.TryStand(here.X + x, here.Z + z, here.Y, Height, out var next)) yield return next;
        foreach (var climb in _climbs[here]) yield return climb.To;
    }

    private TacticsGate? GateAt(TacticsFoothold place) => _board.GateAt(TacticsBoard.Body(place, Height));

    private void Join(int one, int other)
    {
        (one, other) = (Whole(one), Whole(other));
        if (one != other) _partOf[Math.Max(one, other)] = Math.Min(one, other);
    }

    private int Whole(int room)
    {
        while (_partOf[room] != room) room = _partOf[room];
        return room;
    }
}
