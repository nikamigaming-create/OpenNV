using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>The land as somebody sees it who has to build a road: a net of points and what the way from one to the next costs.</summary>
internal sealed class TacticsRoadField
{
    internal const int Step = 3 * TacticsProvince.Scale;
    private readonly TacticsProvince _country;
    private readonly float[] _elevation;
    private readonly bool[] _taken;
    private readonly int _width, _depth;

    internal int Size => _elevation.Length;

    internal TacticsRoadField(TacticsProvince country)
    {
        _country = country;
        (_width, _depth) = (country.Width / Step + 1, country.Depth / Step + 1);
        _elevation = new float[checked(_width * _depth)];
        _taken = new bool[_elevation.Length];
        Parallel.For(0, _depth, new ParallelOptions { MaxDegreeOfParallelism = 4 }, row =>
        {
            for (int tile = row * _width; tile < (row + 1) * _width; tile++)
            {
                _elevation[tile] = country.Sample(Point(tile)).Height;
                _taken[tile] = country.IsTaken(Point(tile));
            }
        });
    }

    internal Vector2 Point(int tile) => new(tile % _width * Step, tile / _width * Step);

    /// <summary>Whether a road goes over the end of the land here.</summary>
    internal bool IsBorder(int tile) => tile % _width == 0 || tile % _width == _width - 1 || tile < _width || tile >= _width * (_depth - 1);

    /// <summary>The nearest point of the net from which one gets straight to a door, going on the way the door faces.</summary>
    internal int? Before(Vector2 door, Vector2 outward)
    {
        var middle = door + outward * Step;
        int column = (int)MathF.Round(middle.X / Step), row = (int)MathF.Round(middle.Y / Step);
        return Enumerable.Range(-1, 3).SelectMany(down => Enumerable.Range(-1, 3).Select(across => (X: column + across, Y: row + down)))
            .Where(at => at.X >= 0 && at.Y >= 0 && at.X < _width && at.Y < _depth).Select(at => at.Y * _width + at.X)
            .Where(tile => IsOpen(tile) && _country.IsPassable(door, Point(tile)))
            .OrderBy(tile => Vector2.DistanceSquared(Point(tile), middle)).Select(tile => (int?)tile).FirstOrDefault();
    }

    private bool IsOpen(int tile) => _elevation[tile] >= TacticsRoads.WaterMargin && !_taken[tile];

    /// <summary>Where one gets from a point in one step, and what it costs. Whether nothing lies between the two has still to be looked at.</summary>
    internal IEnumerable<(int Tile, float Cost)> Around(int tile)
    {
        int x = tile % _width, y = tile / _width;
        for (int dy = -1; dy <= 1; dy++)
            for (int dx = -1; dx <= 1; dx++)
            {
                if (dx == 0 && dy == 0 || (uint)(x + dx) >= _width || (uint)(y + dy) >= _depth) continue;
                int next = tile + dx + dy * _width;
                bool diagonal = dx != 0 && dy != 0;
                if (!IsOpen(next) || diagonal && (!IsOpen(tile + dx) || !IsOpen(tile + dy * _width))) continue;
                float run = diagonal ? Step * 1.41421356f : Step;
                float grade = MathF.Abs(_elevation[next] - _elevation[tile]) / run;
                if (grade <= TacticsRoads.GradeLimit) yield return (next, run * (1 + 24 * grade * grade));
            }
    }
}
