using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The ground of a country as those who draw it, plant it and walk on it know it: a net of cells, each <see cref="Metres"/> long, that
/// lies turned under the scene. Where its heights come from is up to each country. Holds no nodes, so any thread may read it.
/// </summary>
internal abstract class ClassicCountryTerrain
{
    internal const float Metres = 3, Sea = -4;
    // East and south of the world map as the hexes of every map lie.
    internal static readonly Vector2 East = new(.8660254f, .5f), South = new(-.5f, .8660254f);
    internal int Width { get; private protected init; }
    internal int Height { get; private protected init; }
    internal float[] Heights { get; private protected init; } = [];
    internal float[] Rugged { get; private protected init; } = [];
    /// <summary>How far each cell is from the middle of a road, in cells, up to sixteen.</summary>
    internal float[] Road { get; private protected init; } = [];
    internal bool[] Water { get; private protected init; } = [];
    /// <summary>How near each cell is to a wash: one in the middle of its bed, a half at the edge of that, nought where its damp ends.</summary>
    internal float[] Washes { get; private protected init; } = [];
    /// <summary>How far each cell lies below the land around it, in metres.</summary>
    internal float[] Hollow { get; private protected init; } = [];
    internal byte[] Colours { get; private protected init; } = [];
    internal ClassicCountryPlace[] Places { get; private protected init; } = [];

    /// <summary>From the map to the ground, in metres from the map's corner.</summary>
    // Rounding both rotated axes before multiplying by the scale costs several
    // millimetres of vertical agreement on a steep face kilometres from the origin.
    // Round once when handing each coordinate to the single-precision scene.
    private const double Cosine = .86602540378443864676, Sine = .5;
    internal static Vector2 Ground(Vector2 at) => new((float)((Cosine * at.X - Sine * at.Y) * Metres), (float)((Sine * at.X + Cosine * at.Y) * Metres));
    internal static Vector2 Map(Vector2 ground) => new((float)((Cosine * ground.X + Sine * ground.Y) / Metres), (float)((Cosine * ground.Y - Sine * ground.X) / Metres));

    /// <summary>A stretch of ground somebody was met on, level for as long as the party is there.</summary>
    internal ClassicCountryPlace? Clearing { get; private protected set; }

    /// <summary>The spots made by hand.</summary>
    internal List<ClassicCountrySite> Sites { get; } = [];

    /// <summary>How much of the ground of a cell is the crust of a dry lake, and how much blown sand.</summary>
    internal virtual (float Crust, float Sand) Cover(int x, int y) => default;

    /// <summary>Whether something stands within so many metres of a spot that the country itself knows nothing of.</summary>
    internal virtual bool IsTaken(Vector2 at, float room) => false;

    /// <summary>How far the land goes on beyond the map, in cells of the map.</summary>
    internal const int Outskirts = 1920;

    /// <summary>Lets the ground climb behind a way in, and the road come up to its front.</summary>
    /// <param name="roads">All roads, by the spots they go through.</param>
    protected void Open(ClassicCountryPlace place, IEnumerable<Vector2[]> roads)
    {
        var road = roads.SelectMany(way => way).Where(spot => spot.DistanceTo(place.At) is > 5 and < 30).ToArray();
        var ground = Ground(place.At);
        place.Opens = road.Length == 0 ? Vector2.Down : road.Aggregate(Vector2.Zero, (sum, spot) => sum + (Ground(spot) - ground).Normalized()).Normalized();
        if (!place.Opens.IsNormalized()) place.Opens = Vector2.Down;
        const int reach = 45;
        for (var y = Math.Max(0, (int)place.At.Y - reach); y < Math.Min(Height, place.At.Y + reach); y++)
            for (var x = Math.Max(0, (int)place.At.X - reach); x < Math.Min(Width, place.At.X + reach); x++)
            {
                var off = Ground(new(x, y)) - ground;
                var back = -off.Dot(place.Opens);
                var aside = off.Dot(place.Opens.Orthogonal());
                // A rocky spur: steep where the way in is, its face bending back to both sides, and running out behind in folds.
                var wild = Mathf.SmoothStep(7, 24, Math.Abs(aside));
                var face = back - aside * aside / 58 + wild * 22 * (Fractal(x * .13f, y * .13f, 3, 41) - .5f);
                var far = new Vector2(aside / 62, (back - 30) / 88).Length() / (.6f + .8f * Fractal(x * .05f + 7, y * .05f, 3, 43));
                var rise = Mathf.SmoothStep(5, 15 + 14 * wild, face) * (1 - Mathf.SmoothStep(.3f, 1, far));
                if (rise <= 0) continue;
                var fold = 1 - Math.Abs(2 * Fractal(x * .075f, y * .075f, 4, 19) - 1);
                var index = y * Width + x;
                Heights[index] = Math.Max(Heights[index], Mathf.Lerp(Heights[index], place.Level + 14 + 15 * fold * fold, rise));
            }
    }

    protected int Index(int x, int y) => Math.Clamp(y, 0, Height - 1) * Width + Math.Clamp(x, 0, Width - 1);

    /// <summary>The height of the ground at a spot of the map, over the same two triangles that are drawn there.</summary>
    internal virtual float HeightAt(Vector2 at)
    {
        int x = Mathf.FloorToInt(at.X), y = Mathf.FloorToInt(at.Y);
        return Between(at.X - x, at.Y - y, Cell(x, y), Cell(x + 1, y), Cell(x, y + 1), Cell(x + 1, y + 1));
    }

    /// <summary>The height within a cell, by those of its corners: the first, the one east of it, the one south of it and the last.</summary>
    protected static float Between(float u, float v, float a, float b, float c, float d) =>
        u + v <= 1 ? a + (b - a) * u + (c - a) * v : d + (c - d) * (1 - u) + (b - d) * (1 - v);

    /// <summary>The height of a cell, also beyond the edges of the map.</summary>
    internal abstract float Cell(int x, int y);

    internal float Slope(Vector2 at) => new Vector2(HeightAt(at + Vector2.Right * .5f) - HeightAt(at - Vector2.Right * .5f), HeightAt(at + Vector2.Down * .5f) - HeightAt(at - Vector2.Down * .5f)).Length() / Metres;
    /// <summary>Clearance from the paved line, including the radius of the object.
    /// Distance to a polyline changes by at most the distance travelled. Subtract the
    /// actual offset to each cell corner before accepting an off-centre position.</summary>
    internal bool ClearOfRoad(Vector2 at, float radius)
    {
        int x = Mathf.FloorToInt(at.X), y = Mathf.FloorToInt(at.Y);
        for (var i = x; i <= x + 1; i++)
            for (var j = y; j <= y + 1; j++)
                if ((Road[Index(i, j)] - at.DistanceTo(new(i, j))) * Metres >= radius + 1.05f) return true;
        return false;
    }

    internal bool Dry(Vector2 at) => HeightAt(at) > Sea + .35f;

    internal static float Hash(int x, int y, int seed)
    {
        unchecked
        {
            var value = (uint)(x * 374761393 + y * 668265263 + seed * 974634777);
            value = (value ^ value >> 13) * 1274126177u;
            value ^= value >> 16;
            return (value & 0xffffff) / 16777216f;
        }
    }

    internal static float Noise(float x, float y, int seed)
    {
        int column = Mathf.FloorToInt(x), row = Mathf.FloorToInt(y);
        float u = x - column, v = y - row;
        u = u * u * u * (u * (u * 6 - 15) + 10);
        v = v * v * v * (v * (v * 6 - 15) + 10);
        return Mathf.Lerp(Mathf.Lerp(Hash(column, row, seed), Hash(column + 1, row, seed), u), Mathf.Lerp(Hash(column, row + 1, seed), Hash(column + 1, row + 1, seed), u), v);
    }

    internal static float Fractal(float x, float y, int octaves, int seed)
    {
        float sum = 0, whole = 0, share = 1;
        for (var octave = 0; octave < octaves; octave++)
        {
            sum += Noise(x, y, seed + octave) * share;
            whole += share;
            share *= .5f;
            (x, y) = (x * 1.62f - y * 1.18f + 13.7f, x * 1.18f + y * 1.62f - 7.1f);
        }
        return sum / whole;
    }
}
