using System.Numerics;

namespace OpenNV.Runtime.Formats.SpeedTree;

/// <param name="Shade">How deep inside the crown it sits: 0 in the middle, 1 at the outside.</param>
internal readonly record struct FalloutSpeedTreeLeafPlace(Vector3 Point, Vector3 Outward, int Leaf, float Shade, float Chance);

/// <summary>
/// A tree grown from its file: from the trunk outward, each order of branches set on the one before it by that order's own curves.
/// Heights along z, in the file's own measure. The same file and seed always grow the same tree; the original's exact chances are not known.
/// </summary>
internal sealed class FalloutSpeedTreeGrowth
{
    internal List<Vector3> Points { get; } = [];
    internal List<Vector3> Normals { get; } = [];
    internal List<Vector2> Texture { get; } = [];
    internal List<int> Triangles { get; } = [];
    internal List<FalloutSpeedTreeLeafPlace> Leaves { get; } = [];
    internal Vector3 Low { get; private set; } = new(float.MaxValue);
    internal Vector3 High { get; private set; } = new(float.MinValue);

    private const int MostBranches = 20000;
    private readonly FalloutSpeedTreeFile _file;
    private readonly float _size;
    private uint _state;
    private int _branches;

    internal FalloutSpeedTreeGrowth(FalloutSpeedTreeFile file, int seed)
    {
        _file = file;
        _state = (uint)seed * 2654435761u + 0x9e3779b9u;
        _size = file.Size;
        Branch(0, Vector3.Zero, Vector3.UnitZ, 0, float.MaxValue);
        ThinLeaves();
        foreach (var point in Points.Concat(Leaves.Select(leaf => leaf.Point)))
        {
            Low = Vector3.Min(Low, point);
            High = Vector3.Max(High, point);
        }
        var middle = (Low + High) / 2;
        middle.Z = Low.Z + (High.Z - Low.Z) * .35f;
        var half = Vector3.Max((High - Low) / 2, new(.001f));
        for (var index = 0; index < Leaves.Count; index++)
        {
            var from = Leaves[index].Point - middle;
            var out_ = from.LengthSquared() > 1e-6f ? Vector3.Normalize(from) : Vector3.UnitZ;
            Leaves[index] = Leaves[index] with { Outward = out_, Shade = Math.Clamp((from / half).Length(), 0, 1) };
        }
    }

    private float Chance()
    {
        _state ^= _state << 13;
        _state ^= _state >> 17;
        _state ^= _state << 5;
        return (_state >> 8) / 16777216f;
    }
    private float Swing() => Chance() * 2 - 1;

    private static Vector3 Across(Vector3 way) => Vector3.Normalize(Vector3.Cross(way, MathF.Abs(way.Z) < .9f ? Vector3.UnitZ : Vector3.UnitX));

    private void Branch(int order, Vector3 from, Vector3 way, float place, float thickest)
    {
        if (++_branches > MostBranches) throw new InvalidDataException("Tree grows without end.");
        var level = _file.Levels[order];
        var length = level.Length.At(place, Swing()) * _size;
        var radius = Math.Min(MathF.Max(0, level.Radius.At(place, Swing())) * _size, thickest);
        if (length <= 0) return;
        var segments = level.Segments;
        var step = length / segments;
        var spine = new Vector3[segments + 1];
        var ways = new Vector3[segments + 1];
        spine[0] = from;
        ways[0] = way;
        for (var index = 1; index <= segments; index++)
        {
            var along = index / (float)segments;
            var wander = level.Disturbance.Variance * level.Disturbance.Shape(along) * MathF.PI / 180 / MathF.Sqrt(segments);
            if (wander != 0)
            {
                var side = Across(way);
                var other = Vector3.Cross(way, side);
                var turn = Chance() * MathF.Tau;
                way = Vector3.Normalize(way + (side * MathF.Cos(turn) + other * MathF.Sin(turn)) * MathF.Tan(MathF.Min(1.2f, wander * Chance())));
            }
            // Weight pulls a branch down as far as its share of a quarter turn.
            var weight = level.Gravity.At(along) / segments;
            if (weight != 0) way = Vector3.Normalize(way - Vector3.UnitZ * weight);
            spine[index] = spine[index - 1] + way * step;
            ways[index] = way;
        }
        if (radius > 0) Skin(level, spine, ways, radius, length);
        if (order + 1 >= _file.Levels.Count || level.ChildFrequency <= 0 || level.LastChild <= level.FirstChild) return;
        var children = level.ChildFrequency * (length / _size) * (level.LastChild - level.FirstChild);
        var count = (int)children + (Chance() < children - MathF.Floor(children) ? 1 : 0);
        var leaves = order + 2 == _file.Levels.Count;
        var round = Chance() * MathF.Tau;
        for (var child = 0; child < count; child++)
        {
            var at = level.FirstChild + (level.LastChild - level.FirstChild) * (child + Chance()) / count;
            var spot = at * segments;
            var index = Math.Min((int)spot, segments - 1);
            var point = Vector3.Lerp(spine[index], spine[index + 1], spot - index);
            var along = Vector3.Normalize(Vector3.Lerp(ways[index], ways[index + 1], spot - index));
            // One after another round the branch, the way buds sit, with some play.
            round += 2.39996f + Swing() * .5f;
            var side = Across(along);
            var other = Vector3.Cross(along, side);
            var outward = side * MathF.Cos(round) + other * MathF.Sin(round);
            var next = _file.Levels[order + 1];
            var angle = next.StartAngle.At(at, Swing()) * MathF.PI / 180;
            var heading = Vector3.Normalize(along * MathF.Cos(angle) + outward * MathF.Sin(angle));
            if (!leaves)
            {
                Branch(order + 1, point, heading, at, radius * level.Taper.At(at) * 1.02f + 1e-5f);
                continue;
            }
            if (_file.Leaves.Count == 0) continue;
            Leaves.Add(new(point + outward * next.Length.At(at, Swing()) * _size, default, Math.Min((int)(Chance() * _file.Leaves.Count), _file.Leaves.Count - 1), 1, Chance()));
        }
    }

    private void Skin(FalloutSpeedTreeLevel level, Vector3[] spine, Vector3[] ways, float radius, float length)
    {
        var start = Points.Count;
        var sides = level.Sides;
        var side = Across(ways[0]);
        var tiles = level.WholeTilesAlong ? level.TileAlong : level.TileAlong * length / _size;
        for (var ring = 0; ring < spine.Length; ring++)
        {
            var way = ring == 0 ? ways[Math.Min(1, ways.Length - 1)] : ways[ring];
            side = side - way * Vector3.Dot(side, way);
            side = side.LengthSquared() > 1e-8f ? Vector3.Normalize(side) : Across(way);
            var other = Vector3.Cross(way, side);
            var along = ring / (float)(spine.Length - 1);
            var thick = radius * Math.Clamp(level.Taper.At(along), 0, 4);
            for (var index = 0; index <= sides; index++)
            {
                var turn = index * MathF.Tau / sides;
                var normal = side * MathF.Cos(turn) + other * MathF.Sin(turn);
                Points.Add(spine[ring] + normal * thick);
                Normals.Add(normal);
                Texture.Add(new(index / (float)sides * level.TileAround, -along * tiles));
            }
        }
        for (var ring = 0; ring + 1 < spine.Length; ring++)
            for (var index = 0; index < sides; index++)
            {
                int a = start + ring * (sides + 1) + index, b = a + 1, c = a + sides + 1, d = c + 1;
                Triangles.AddRange([a, b, c, b, d, c]);
            }
    }

    // Leaves that would sit in one another's place are left out, as the file asks.
    private void ThinLeaves()
    {
        if (_file.LeafSpacing <= 0 || Leaves.Count == 0) return;
        var gap = _file.LeafSpacing * _file.Leaves.Average(leaf => MathF.Max(leaf.Width, leaf.Height));
        if (gap <= 0) return;
        var kept = new List<FalloutSpeedTreeLeafPlace>();
        var near = new Dictionary<(int, int, int), List<Vector3>>();
        foreach (var leaf in Leaves)
        {
            var (x, y, z) = ((int)MathF.Floor(leaf.Point.X / gap), (int)MathF.Floor(leaf.Point.Y / gap), (int)MathF.Floor(leaf.Point.Z / gap));
            var free = true;
            for (var i = -1; i <= 1 && free; i++) for (var j = -1; j <= 1 && free; j++) for (var k = -1; k <= 1 && free; k++)
                if (near.TryGetValue((x + i, y + j, z + k), out var others)) free = others.TrueForAll(other => Vector3.DistanceSquared(other, leaf.Point) >= gap * gap);
            if (!free) continue;
            kept.Add(leaf);
            if (!near.TryGetValue((x, y, z), out var cell)) near.Add((x, y, z), cell = []);
            cell.Add(leaf.Point);
        }
        Leaves.Clear();
        Leaves.AddRange(kept);
    }
}
