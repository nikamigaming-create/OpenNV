namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Whether one live character notices an object: same floor, inside its perception, and no blocker on the line.</summary>
internal sealed class ClassicSight(ClassicPlayerSession player, IReadOnlyDictionary<int, ClassicIntWorldObject> objects,
    IReadOnlyDictionary<(int Object, int Stat), int> stats) : IClassicIntActorQueries
{
    private const int Perception = 1;
    private const int Player = int.MaxValue;

    public bool CanSee(int observerHandle, int targetHandle)
    {
        if (observerHandle == 0 || targetHandle == 0) return false;
        if (!objects.TryGetValue(observerHandle, out var observer) || !objects.TryGetValue(targetHandle, out var target) || observer.Pid >> 24 != 1)
            return false; // Something carried or gone neither sees nor is seen.
        if (observer.Elevation != target.Elevation || observer.Tile < 0 || target.Tile < 0) return false;
        var facing = observerHandle == Player ? player.Rotation
            : player.ActorMotion.Rotation(player.MapPath, player.Level.Objects.TopLevelObjects.Single(row => row.Serial == observerHandle - 1));
        // Sneaking and translucent bodies shorten this range. Neither exists
        // for a live character yet, so there is no state to read here.
        var range = Range(stats[(observerHandle, Perception)],
            observer.Tile == target.Tile || InFront(facing, ClassicMapProjection.RotationToward(observer.Tile, target.Tile)), player.CombatActive?.Invoke() == true);
        if (ClassicHexGrid.Distance(observer.Tile, target.Tile) > range) return false;
        var blocked = new ClassicMapNavigation(player.Level.Map, player.Level.Objects, observer.Elevation,
            row => player.Combat.Dead(row.Serial) ? false : player.Doors.Blocks(row), row => player.ActorMotion.Tile(player.MapPath, row)).Blocked;
        return Line(observer.Tile, target.Tile).All(tile => tile == observer.Tile || tile == target.Tile || !blocked.Contains(tile));
    }

    public bool CanHear(int listenerHandle, int targetHandle)
    {
        if (!objects.TryGetValue(listenerHandle, out var listener) || !objects.TryGetValue(targetHandle, out var target) ||
            listener.Elevation != target.Elevation || listener.Tile < 0 || target.Tile < 0 || listener.Pid >> 24 != 1) return false;
        return ClassicHexGrid.Distance(listener.Tile, target.Tile) <= Range(stats[(listenerHandle, Perception)], false, player.CombatActive?.Invoke() == true);
    }

    public bool Sheltered(int fromTile, int toTile, int elevation)
    {
        var walls = new ClassicMapNavigation(player.Level.Map, player.Level.Objects, elevation,
            row => row.Prototype.ObjectType == 1 ? false : player.Doors.Blocks(row)).Blocked;
        return Line(fromTile, toTile).Any(tile => tile != fromTile && tile != toTile && walls.Contains(tile));
    }

    internal static int Range(int perception, bool front, bool combat) => front ? perception * 5 : combat ? perception * 2 : perception;
    internal static bool InFront(int facing, int toward) => Math.Abs(facing - toward) is 0 or 1 or 5;

    /// <summary>Hexes under the straight line between two hex centers in the authored projection.</summary>
    internal static IReadOnlyList<int> Line(int from, int to)
    {
        var start = ClassicMapProjection.HexScreen(from);
        var end = ClassicMapProjection.HexScreen(to);
        var steps = Math.Max(1, (int)Math.Max(Math.Abs(end.X - start.X), Math.Abs(end.Y - start.Y)));
        var line = new List<int> { from };
        for (var step = 1; step <= steps && line[^1] != to; step++)
        {
            var x = start.X + (end.X - start.X) * step / steps;
            var y = start.Y + (end.Y - start.Y) * step / steps;
            // Rows lie 12 pixels apart for a 16 pixel half width. Scaling them
            // to a regular lattice makes the nearest center the containing hex.
            double Offset(int tile)
            {
                var center = ClassicMapProjection.HexScreen(tile);
                var (dx, dy) = (center.X - x, (center.Y - y) * 4 / Math.Sqrt(3));
                return dx * dx + dy * dy;
            }
            var next = ClassicHexGrid.Neighbors(line[^1]).Append(line[^1]).MinBy(Offset);
            if (next != line[^1]) line.Add(next);
        }
        return line;
    }
}
