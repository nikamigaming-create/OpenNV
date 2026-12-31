// The same 17-by-17 source patch owns both meshes. Detail is selected per
// eight-cell block. Neighbouring blocks can always share their exact edge.
internal sealed class LandGrid
{
    internal const int Side = 17;
    internal const int Vertices = Side * Side;
    private const int Last = Side - 1;
    private const int Step = 4;
    private readonly record struct Blend(int A, int B, int C, float X, float Y, float Z);
    private readonly Blend[] projection = new Blend[Vertices];
    internal readonly int[] Samples;
    internal readonly int[] Indices;
    internal readonly int Perimeter;
    internal static readonly LandGrid Full = new(-1);
    internal static readonly LandGrid[] Reduced = Enumerable.Range(0, 16).Select(i => new LandGrid(i)).ToArray();

    internal static LandGrid At(int x, int y, int q)
    {
        int u = (x & 7) * 2 + (q & 1), v = (y & 7) * 2 + (q >> 1);
        return Reduced[(u == 0 ? 1 : 0) | (u == 15 ? 2 : 0) | (v == 0 ? 4 : 0) | (v == 15 ? 8 : 0)];
    }

    private LandGrid(int edge)
    {
        Perimeter = edge;
        if (edge < 0)
        {
            Samples = Enumerable.Range(0, Vertices).ToArray();
            Indices = new int[Last * Last * 6];
            for (int y = 0; y < Last; y++)
                for (int x = 0; x < Last; x++)
                    Atlas.Quad(Indices.AsSpan((y * Last + x) * 6), y * Side + x, Side, ((x + y) & 1) == 0);
            return;
        }
        var lookup = Enumerable.Repeat(-1, Vertices).ToArray();
        var nodes = new List<int>();
        var triangles = new List<int>();
        int Add(int index)
        {
            if (lookup[index] < 0)
            {
                lookup[index] = nodes.Count;
                nodes.Add(index);
            }
            return lookup[index];
        }
        for (int y = 0; y < Last; y += Step)
            for (int x = 0; x < Last; x += Step)
            {
                int a = x + y * Side, b = a + Step * Side, c = b + Step, d = a + Step;
                bool left = x == 0 && (edge & 1) != 0, right = x == Last - Step && (edge & 2) != 0;
                bool bottom = y == 0 && (edge & 4) != 0, top = y == Last - Step && (edge & 8) != 0;
                if (!(left || right || bottom || top))
                {
                    int[] pair = ((x + y) / Step & 1) == 0 ? [a, b, c, a, c, d] : [a, b, d, d, b, c];
                    foreach (int vertex in pair) triangles.Add(Add(vertex));
                    continue;
                }
                int center = Add(a + Step / 2 * (Side + 1));
                void Fan(int first, int stride, bool split)
                {
                    int increment = split ? 1 : Step;
                    for (int k = 0; k < Step; k += increment)
                    {
                        triangles.Add(center);
                        triangles.Add(Add(first + k * stride));
                        triangles.Add(Add(first + (k + increment) * stride));
                    }
                }
                Fan(a, Side, left);
                Fan(b, 1, top);
                Fan(c, -Side, right);
                Fan(d, -1, bottom);
            }
        Samples = nodes.ToArray();
        Indices = triangles.ToArray();
        // Compute the matching height of each dense vertex on the coarse
        // triangle once. Terrain movement never depends on the frame rate.
        int Cross(int a, int b, int p) => (b % Side - a % Side) * (p / Side - a / Side) - (b / Side - a / Side) * (p % Side - a % Side);
        for (int i = 0; i < Indices.Length; i += 3)
        {
            int a = Samples[Indices[i]], b = Samples[Indices[i + 1]], c = Samples[Indices[i + 2]];
            int area = Cross(a, b, c);
            if (area >= 0) throw new InvalidDataException("Coarse LAND winding");
            for (int j = 0; j < Vertices; j++)
            {
                int u = Cross(b, c, j), v = Cross(c, a, j), w = Cross(a, b, j);
                if (u <= 0 && v <= 0 && w <= 0) projection[j] = new(a, b, c, u / (float)area, v / (float)area, w / (float)area);
            }
        }
        if (projection.Any(t => t.X + t.Y + t.Z != 1)) throw new InvalidDataException("Incomplete LAND interpolation");
    }

    internal float Height(int sample, float[] source, int origin)
    {
        int Map(int k) => origin + k % Side + 33 * (k / Side);
        var t = projection[sample];
        return t.X * source[Map(t.A)] + t.Y * source[Map(t.B)] + t.Z * source[Map(t.C)];
    }

    internal static void Verify()
    {
        // Non-planar edges must agree bit-for-bit next to the full grid.
        float[] heights = Enumerable.Range(0, 33 * 33).Select(k => (float)((k * 137) % 29)).ToArray();
        foreach (var grid in Reduced)
            for (int k = 0; k < Vertices; k++)
            {
                int x = k % Side, y = k / Side;
                bool edge = x == 0 && (grid.Perimeter & 1) != 0 || x == Last && (grid.Perimeter & 2) != 0 ||
                    y == 0 && (grid.Perimeter & 4) != 0 || y == Last && (grid.Perimeter & 8) != 0;
                if ((edge || grid.Samples.Contains(k)) && grid.Height(k, heights, 0) != heights[y * 33 + x])
                    throw new InvalidDataException("Coarse LAND edge mismatch");
            }
        if (!Full.Indices.AsSpan(0, 12).SequenceEqual([0, 17, 18, 0, 18, 1, 1, 18, 2, 2, 18, 19]))
            throw new InvalidDataException("LAND diagonal order");
    }
}
