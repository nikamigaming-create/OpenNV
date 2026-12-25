using System.Collections.Concurrent;

namespace OpenNV.Runtime.Content;

/// <summary>
/// What the ground of a square of cells looks like, told in its own points: which textures lie on it and how much of each, its colour and
/// which way it faces. It says the same as the full land does, so the two look alike at any distance.
/// </summary>
internal sealed class FalloutGroundPaint
{
    /// <summary>One texture under everything, and the most that can be painted over it.</summary>
    internal const int Layers = 9;
    internal const int WeightsPerPage = 4;
    private const int QuadrantLast = FalloutLandscapeTransportResolver.QuadrantVertexSide - 1, CellLast = FalloutLandscapeTransportResolver.VertexSide - 1;

    private readonly int _step;

    /// <param name="cells">How many cells it is wide.</param>
    /// <param name="step">Every how many points of the land it keeps one.</param>
    internal FalloutGroundPaint(int cells, int step)
    {
        (Cells, _step) = (cells, step);
        Quadrants = cells * 2;
        QuadrantPoints = QuadrantLast / step + 1;
        WeightSide = Quadrants * QuadrantPoints;
        PointSide = cells * CellLast / step + 1;
        Textures = new FalloutLandscapeTexture?[Quadrants * Quadrants * Layers];
        Weights = [new byte[WeightSide * WeightSide * WeightsPerPage], new byte[WeightSide * WeightSide * WeightsPerPage]];
        Colors = Enumerable.Repeat(byte.MaxValue, PointSide * PointSide * 4).ToArray();
        Facing = new byte[PointSide * PointSide * 4];
    }

    internal int Cells { get; }
    internal int Quadrants { get; }
    /// <summary>How many points a quadrant has along one side. Neighbours do not share theirs, because each has textures of its own.</summary>
    internal int QuadrantPoints { get; }
    internal int WeightSide { get; }
    internal int PointSide { get; }
    /// <summary>The textures of each quadrant, lowest first, row by row from the south-west.</summary>
    internal FalloutLandscapeTexture?[] Textures { get; }
    /// <summary>How much of each painted texture shows, four to a page. Whatever they leave belongs to the lowest.</summary>
    internal byte[][] Weights { get; }
    internal byte[] Colors { get; }
    internal byte[] Facing { get; }
    /// <summary>Whether anything is painted that needs the second page.</summary>
    internal bool Deep { get; private set; }
    /// <summary>Whether some cell has no ground of its own to tell of.</summary>
    internal bool Gaps { get; private set; }

    internal void LeaveOut() => Gaps = true;

    internal void Put(int cellX, int cellY, float[] normals, byte[] colors, FalloutLandscapeLayer[] bases, FalloutLandscapeLayer[] painted,
        Func<FalloutFormKey, FalloutLandscapeTexture> texture)
    {
        PutPoints(cellX, cellY, normals, colors);
        for (var quadrant = 0; quadrant < 4; quadrant++)
            PutLayers(cellX * 2 + quadrant % 2, cellY * 2 + quadrant / 2, bases[quadrant], [.. painted.Where(layer => layer.Quadrant == quadrant)], texture);
    }

    private void PutPoints(int cellX, int cellY, float[] normals, byte[] colors)
    {
        for (var y = 0; y <= CellLast; y += _step)
            for (var x = 0; x <= CellLast; x += _step)
            {
                var from = (y * (CellLast + 1) + x) * 3;
                var to = ((cellY * CellLast + y) / _step * PointSide + (cellX * CellLast + x) / _step) * 4;
                for (var part = 0; part < 3; part++)
                {
                    Colors[to + part] = colors[from + part];
                    Facing[to + part] = (byte)MathF.Round((normals[from + part] * .5f + .5f) * byte.MaxValue);
                }
            }
    }

    private void PutLayers(int quadrantX, int quadrantY, FalloutLandscapeLayer basis, FalloutLandscapeLayer[] painted, Func<FalloutFormKey, FalloutLandscapeTexture> texture)
    {
        var weights = FalloutLandscapeMaterialInputs.Weights(painted);
        // Should a quadrant ever have more than there is room for, those that show least are left out.
        int[] kept = [.. Enumerable.Range(0, painted.Length).OrderByDescending(layer => weights[layer + 1].Sum()).Take(Layers - 1).Order()];
        Deep |= kept.Length > WeightsPerPage;
        var names = (quadrantY * Quadrants + quadrantX) * Layers;
        Textures[names] = texture(basis.Texture);
        for (var place = 0; place < kept.Length; place++)
        {
            Textures[names + 1 + place] = texture(painted[kept[place]].Texture);
            var (page, part) = (Weights[place / WeightsPerPage], place % WeightsPerPage); var weight = weights[kept[place] + 1];
            for (var y = 0; y < QuadrantPoints; y++)
                for (var x = 0; x < QuadrantPoints; x++)
                    page[((quadrantY * QuadrantPoints + y) * WeightSide + quadrantX * QuadrantPoints + x) * WeightsPerPage + part] =
                        (byte)MathF.Round(weight[y * _step * (QuadrantLast + 1) + x * _step] * byte.MaxValue);
        }
    }
}

/// <summary>Reads what the ground of one world looks like, as many cells at once as are asked for. Any thread may ask.</summary>
internal sealed class FalloutGroundPainter(FalloutPluginStack records, FalloutFormKey world, FalloutLandscapeTexture usual)
{
    private readonly ConcurrentDictionary<FalloutFormKey, FalloutLandscapeTexture> _textures = new(FalloutFormKeyComparer.Instance);

    /// <summary>The ground of a square of cells, or nothing when no cell in it has any.</summary>
    internal FalloutGroundPaint? Read(int west, int south, int cells, int step, CancellationToken cancellation)
    {
        var paint = new FalloutGroundPaint(cells, step); var any = false;
        for (var y = 0; y < cells; y++)
            for (var x = 0; x < cells; x++)
            {
                cancellation.ThrowIfCancellationRequested();
                if (Put(paint, x, y, (west + x, south + y))) any = true;
                else paint.LeaveOut();
            }
        return any ? paint : null;
    }

    private bool Put(FalloutGroundPaint paint, int x, int y, (int X, int Y) at)
    {
        if (FalloutExteriorGrid.CellAt(records, world, at) is not { } cell || FalloutLandscapeTransportResolver.LandOf(records, cell, world, at) is not { } land) return false;
        var fields = land.ReadSubrecords().ToArray();
        if (!FalloutLandscapeTransportResolver.HasShape(land, fields)) return false;
        var (bases, painted) = FalloutLandscapeTransportResolver.ReadLayers(records, land, fields);
        paint.Put(x, y, FalloutLandscapeTransportResolver.ReadNormals(land, fields), FalloutLandscapeTransportResolver.ReadColors(land, fields), bases, painted, Texture);
        return true;
    }

    private FalloutLandscapeTexture Texture(FalloutFormKey key) => key.ObjectId == 0 ? usual :
        _textures.GetOrAdd(key, static (key, records) => FalloutLandscapeTransportResolver.ReadTexture(records, key), records);
}
