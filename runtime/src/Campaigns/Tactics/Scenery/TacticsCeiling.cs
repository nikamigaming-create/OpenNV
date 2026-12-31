using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Closes the rooms of a bunker above their walls, with beams under the ceiling and a lamp wherever the mission has a light. It is for those
/// who walk through the rooms: from above one looks in as the game does.
/// </summary>
internal sealed class TacticsCeiling
{
    private const int Cell = TacticsGround.Cell;
    // A wall and the cap on it, in units.
    private const int WallHeight = 13;
    // A beam runs over every so manieth cell.
    private const int BeamEach = 3;
    private const float BeamWide = .32f, BeamHigh = .26f;

    private readonly Dictionary<(int X, int Z), int> _heights = [];
    private readonly int _ceiling, _beam;

    internal TacticsFabric Fabric { get; } = new();
    /// <summary>Where a lamp hangs from the ceiling.</summary>
    internal List<Vector3> Lamps { get; } = [];

    /// <param name="floors">The height of the highest floor of each cell, in units.</param>
    /// <param name="ceiling">The number of what the ceiling is made of.</param>
    /// <param name="lights">Where the mission is lit from.</param>
    internal TacticsCeiling(IReadOnlyDictionary<(int X, int Z), int> floors, int ceiling, int beam, IEnumerable<Vector3> lights)
    {
        (_ceiling, _beam) = (ceiling, beam);
        foreach (var (cell, floor) in floors) _heights[cell] = floor + WallHeight;
        foreach (var (cell, height) in _heights) Close(cell, height);
        foreach (var light in lights) Hang(light);
    }

    private void Close((int X, int Z) cell, int height)
    {
        var (from, to) = (At(cell.X, height, cell.Z), At(cell.X + 1, height, cell.Z + 1));
        Side(from, new(from.X, from.Y, to.Z), to, new(to.X, from.Y, from.Z), Vector3.Down, _ceiling);
        // Where the next room is lower, its ceiling meets this one at a step.
        foreach (var (x, z) in ((int, int)[])[(1, 0), (-1, 0), (0, 1), (0, -1)])
        {
            if (!_heights.TryGetValue((cell.X + x, cell.Z + z), out var beside) || beside >= height) continue;
            var (first, last) = (new Vector3(x > 0 ? to.X : from.X, height * TacticsPoint.Metres, z > 0 ? to.Z : from.Z), new Vector3(x < 0 ? from.X : to.X, height * TacticsPoint.Metres, z < 0 ? from.Z : to.Z));
            var low = Vector3.Up * ((beside - height) * TacticsPoint.Metres);
            Side(first, last, last + low, first + low, new(-x, 0, z), _ceiling);
        }
        if (cell.X % BeamEach == 0) Beam(from, to);
    }

    private void Beam(Vector3 from, Vector3 to)
    {
        var (left, right, top, low) = (from.X - BeamWide / 2, from.X + BeamWide / 2, from.Y, from.Y - BeamHigh);
        Side(new(left, low, from.Z), new(left, low, to.Z), new(right, low, to.Z), new(right, low, from.Z), Vector3.Down, _beam);
        Side(new(left, top, from.Z), new(left, top, to.Z), new(left, low, to.Z), new(left, low, from.Z), Vector3.Left, _beam);
        Side(new(right, top, from.Z), new(right, top, to.Z), new(right, low, to.Z), new(right, low, from.Z), Vector3.Right, _beam);
    }

    private void Hang(Vector3 light)
    {
        var cell = (Mathf.FloorToInt(light.X / TacticsPoint.Metres / Cell), Mathf.FloorToInt(-light.Z / TacticsPoint.Metres / Cell));
        if (_heights.TryGetValue(cell, out var height)) Lamps.Add(new(light.X, height * TacticsPoint.Metres, light.Z));
    }

    private static Vector3 At(int x, int height, int z) => TacticsWorldShape.Metres(x * Cell, height, z * Cell);

    private void Side(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, int stuff)
    {
        // Seen from the front, corners go round with the clock.
        if ((b - a).Cross(c - a).Dot(normal) > 0) (b, d) = (d, b);
        Fabric.Square(Fabric.Point(a, normal, default, stuff), Fabric.Point(b, normal, default, stuff), Fabric.Point(c, normal, default, stuff), Fabric.Point(d, normal, default, stuff));
    }
}
