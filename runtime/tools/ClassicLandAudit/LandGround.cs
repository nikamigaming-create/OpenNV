using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Something the scan of a square found wrong. <c>At</c> is its middle and <c>Size</c> its extent in the square's own
/// measure; <c>Metres</c> says how wide, high or deep the fault is, and <c>Beside</c> what stands on its other side.
/// </summary>
internal sealed record LandFinding(string Kind, string Place, string Name, string Model, Vector3 At, Vector3 Size, float Metres, string? Beside = null)
{
    internal Vector3 ViewAxis { get; init; }
    internal int? ClearRays { get; init; }
    internal LandWallPair? Walls { get; init; }
}

/// <summary>The ground of a square as rays from straight above meet it, one every half metre, and what is wrong with it.</summary>
internal sealed partial class LandGround
{
    // The rays go on past the edge of the square, for what stands across it.
    private const float Step = .5f, Margin = 24;
    // A step is a jump between two neighbouring rays with nothing like it before or after.
    private const float LeastStep = .4f, Abrupt = 3;
    // Steep is what falls more than so many metres in one, over the length of a cell of the land.
    private const float Steepest = 1.2f, Run = 3;
    // Steep places smaller than this, in rays, are the sides of a ditch or a bank.
    private const int LeastSteep = 40;

    private readonly Vector2 _metres;
    private readonly int _columns, _rows;
    // Not a number where a ray met nothing.
    private readonly float[] _heights;

    internal LandGround(Vector2 metres, Transform3D toSquare, IEnumerable<LandPiece> ground, LandShapes shapes)
    {
        _metres = metres;
        _columns = Mathf.CeilToInt((metres.X + 2 * Margin) / Step);
        _rows = Mathf.CeilToInt((metres.Y + 2 * Margin) / Step);
        _heights = new float[_columns * _rows];
        Array.Fill(_heights, float.NaN);
        Add(toSquare, ground, shapes);
    }

    internal void Add(Transform3D toSquare, IEnumerable<LandPiece> ground, LandShapes shapes)
    {
        foreach (var piece in ground)
        {
            var at = toSquare * piece.At;
            if (!Reaches(_metres, at, piece.Mesh)) continue;
            var corners = shapes.Corners(piece.Mesh);
            for (var corner = 0; corner + 2 < corners.Length; corner += 3) Meet(at * corners[corner], at * corners[corner + 1], at * corners[corner + 2]);
        }
    }

    // The ray test is on rendered triangles, before a street, platform or raised floor can hide the terrain.
    // Compare with the actual player height at the same point, including both halves of each cell diagonal.
    internal sealed record Agreement(int Rays, int Missing, int Mismatched, int EdgeRays, int EdgeFaults, float PeakMm, float RmsMm);
    internal Agreement Check(ClassicCountryMap map, LandSquare square, List<LandFinding> findings)
    {
        const float tolerance = .003f;
        int checkedRays = 0, missing = 0, wrong = 0, edge = 0, badEdge = 0;
        var errors = new float[_heights.Length];
        float peak = 0;
        double sum = 0;
        for (var row = Ray(0, _rows); Spot(row) < _metres.Y; row++)
            for (var column = Ray(0, _columns); Spot(column) < _metres.X; column++)
            {
                checkedRays++;
                var ray = row * _columns + column;
                var spot = new Vector2(Spot(column), Spot(row));
                var rim = spot.X < Step || spot.Y < Step || _metres.X - spot.X <= Step || _metres.Y - spot.Y <= Step;
                if (rim) edge++;
                var expected = map.HeightAt(square.Cells.Position + spot / ClassicCountryMap.Metres);
                var error = Math.Abs(_heights[ray] - expected);
                errors[ray] = error;
                if (!float.IsFinite(error))
                {
                    missing++;
                    if (rim) badEdge++;
                    continue;
                }
                peak = Math.Max(peak, error);
                sum += (double)error * error;
                if (error <= tolerance) continue;
                wrong++;
                if (rim) badEdge++;
            }
        if (missing != 0)
            foreach (var hole in Patches(ray => !float.IsFinite(errors[ray]), 1))
                findings.Add(Fault("terrain-hole", hole, Math.Max(hole.Size.X, hole.Size.Y)));
        if (wrong != 0)
            foreach (var patch in Patches(ray => errors[ray] > tolerance, 1))
                findings.Add(Fault("height", patch, patch.Rays.Max(ray => errors[ray])));
        return new(checkedRays, missing, wrong, edge, badEdge, peak * 1000,
            (float)Math.Sqrt(sum / Math.Max(1, checkedRays - missing)) * 1000);
    }

    // A square used to read back and rasterise every terrain tile and piece of every site, even
    // kilometres beyond its last ray. Test the transformed box before requesting the triangles.
    // Include the entire scan margin and an extra metre for rounded sample points and edge hits.
    internal static bool Reaches(Vector2 metres, Transform3D at, Mesh mesh)
    {
        const float extra = Margin + 1;
        var box = at * mesh.GetAabb();
        return box.End.X >= -extra && box.Position.X <= metres.X + extra &&
            box.End.Z >= -extra && box.Position.Z <= metres.Y + extra;
    }

    /// <summary>The highest ground of the square, and its height on the whole.</summary>
    internal float Highest => Met().Max();
    internal float Middle => Met().Average();
    private IEnumerable<float> Met() => _heights.Where(float.IsFinite).DefaultIfEmpty(0);

    /// <summary>The height of the ground between the four rays around a spot; not a number over a hole or outside of the scan.</summary>
    internal float HeightAt(float x, float z)
    {
        float across = (x + Margin) / Step - .5f, down = (z + Margin) / Step - .5f;
        int column = Mathf.FloorToInt(across), row = Mathf.FloorToInt(down);
        if (column < 0 || row < 0 || column + 1 >= _columns || row + 1 >= _rows) return float.NaN;
        var ray = row * _columns + column;
        across -= column;
        down -= row;
        return Mathf.Lerp(Mathf.Lerp(_heights[ray], _heights[ray + 1], across), Mathf.Lerp(_heights[ray + _columns], _heights[ray + _columns + 1], across), down);
    }

    internal IEnumerable<LandFinding> Faults()
    {
        foreach (var hole in Patches(ray => float.IsNaN(_heights[ray]), 1)) yield return Fault("hole", hole, Math.Max(hole.Size.X, hole.Size.Y));
        foreach (var step in Patches(ray => Jump(ray) > 0, 2)) yield return Fault("step", step, step.Rays.Max(Jump));
        foreach (var steep in Patches(ray => Fall(ray) > Steepest * Run, LeastSteep))
        {
            var heights = steep.Rays.Select(ray => _heights[ray]).ToArray();
            yield return Fault("steep", steep, heights.Max() - heights.Min());
        }
    }

    // Every ray whose middle lies in the triangle meets it. Of several surfaces the highest counts. Upright ones are met by none.
    private void Meet(Vector3 a, Vector3 b, Vector3 c)
    {
        Vector3 one = b - a, other = c - a;
        var area = one.X * other.Z - one.Z * other.X;
        if (Math.Abs(area) < 1e-6f) return;
        // A ray that falls on the edge between two triangles must not slip through for the sake of rounding.
        const float slack = 1e-4f;
        int left = Ray(Math.Min(a.X, Math.Min(b.X, c.X)), _columns), right = Ray(Math.Max(a.X, Math.Max(b.X, c.X)), _columns);
        int top = Ray(Math.Min(a.Z, Math.Min(b.Z, c.Z)), _rows), bottom = Ray(Math.Max(a.Z, Math.Max(b.Z, c.Z)), _rows);
        for (var row = top; row <= bottom; row++)
            for (var column = left; column <= right; column++)
            {
                float x = Spot(column) - a.X, z = Spot(row) - a.Z;
                float u = (x * other.Z - z * other.X) / area, v = (one.X * z - one.Z * x) / area;
                if (u < -slack || v < -slack || u + v > 1 + slack) continue;
                var ray = row * _columns + column;
                var height = a.Y + u * one.Y + v * other.Y;
                if (!(_heights[ray] >= height)) _heights[ray] = height;
            }
    }

    private static float Spot(int ray) => (ray + .5f) * Step - Margin;
    private static int Ray(float metres, int count) => Math.Clamp(Mathf.FloorToInt((metres + Margin) / Step), 0, count - 1);

    private float Jump(int ray) => Math.Max(Jump(ray, 1), Jump(ray, _columns));
    private float Jump(int ray, int next)
    {
        float before = Math.Abs(_heights[ray] - _heights[ray - next]), jump = Math.Abs(_heights[ray + next] - _heights[ray]), after = Math.Abs(_heights[ray + 2 * next] - _heights[ray + next]);
        return jump > LeastStep && jump > Abrupt * Math.Max(before, after) ? jump : 0;
    }

    // The fall from one side of a ray to the other.
    private float Fall(int ray)
    {
        const int half = (int)(Run / Step / 2);
        float east = Math.Abs(_heights[ray + half] - _heights[ray - half]), south = Math.Abs(_heights[ray + half * _columns] - _heights[ray - half * _columns]);
        return float.IsNaN(east) || float.IsNaN(south) ? 0 : Math.Max(east, south);
    }

    private sealed record Patch(Rect2 Extent, List<int> Rays) { internal Vector2 Size => Extent.Size; }

    // Neighbouring rays of the square that a rule holds for are one patch. Smaller ones than so many rays are left out.
    private IEnumerable<Patch> Patches(Func<int, bool> holds, int least)
    {
        int left = Ray(0, _columns), right = Ray(_metres.X, _columns), top = Ray(0, _rows), bottom = Ray(_metres.Y, _rows);
        if (Spot(right) < _metres.X) right++;
        if (Spot(bottom) < _metres.Y) bottom++;
        var seen = new bool[_heights.Length];
        for (var row = top; row < bottom; row++)
            for (var column = left; column < right; column++)
            {
                var start = row * _columns + column;
                if (!Takes(start)) continue;
                var rays = new List<int> { start };
                var extent = new Rect2(Spot(column) - Step / 2, Spot(row) - Step / 2, Step, Step);
                for (var next = 0; next < rays.Count; next++)
                {
                    int x = rays[next] % _columns, z = rays[next] / _columns;
                    extent = extent.Merge(new(Spot(x) - Step / 2, Spot(z) - Step / 2, Step, Step));
                    for (var down = Math.Max(top, z - 1); down <= Math.Min(bottom - 1, z + 1); down++)
                        for (var across = Math.Max(left, x - 1); across <= Math.Min(right - 1, x + 1); across++)
                            if (Takes(down * _columns + across)) rays.Add(down * _columns + across);
                }
                if (rays.Count >= least) yield return new(extent, rays);
            }

        bool Takes(int ray)
        {
            if (seen[ray]) return false;
            seen[ray] = true;
            return holds(ray);
        }
    }

    private LandFinding Fault(string kind, Patch patch, float metres)
    {
        var heights = patch.Rays.Select(ray => _heights[ray]).Where(float.IsFinite).DefaultIfEmpty(0).ToArray();
        float low = heights.Min(), high = heights.Max();
        var middle = patch.Extent.GetCenter();
        return new(kind, LandThing.OpenLand, "ground", "", new(middle.X, (low + high) / 2, middle.Y), new(patch.Size.X, high - low, patch.Size.Y), metres);
    }

    /// <summary>A map of the square from above: pale is high, slopes are lit from the west, and holes are magenta.</summary>
    internal Image Chart(int side)
    {
        var chart = Image.CreateEmpty(side, side, false, Image.Format.Rgb8);
        float low = Met().Min(), high = Math.Max(Highest, low + 1);
        for (var down = 0; down < side; down++)
            for (var across = 0; across < side; across++)
            {
                float x = (across + .5f) / side * _metres.X, z = (down + .5f) / side * _metres.Y;
                var height = HeightAt(x, z);
                if (float.IsNaN(height))
                {
                    chart.SetPixel(across, down, Colors.Magenta);
                    continue;
                }
                var slope = HeightAt(x + 1, z) - height;
                var light = .2f + .45f * (height - low) / (high - low) + (float.IsNaN(slope) ? 0 : Math.Clamp(slope * .35f, -.2f, .35f));
                chart.SetPixel(across, down, new Color(light, light * .93f, light * .8f));
            }
        return chart;
    }
}
