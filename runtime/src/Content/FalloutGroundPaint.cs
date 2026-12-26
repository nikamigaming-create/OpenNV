using System.Collections.Concurrent;

namespace OpenNV.Runtime.Content;

/// <summary>
/// The ground of a square of cells, point by point as the land itself tells it: how high it is, which way it faces, its colour, which
/// textures lie on it and how much of each.
/// </summary>
internal sealed class FalloutGroundPaint
{
    /// <summary>How many cells it is wide.</summary>
    internal const int Cells = 4;
    internal const int Quadrants = Cells * 2;
    /// <summary>One texture under everything, and the most that can be painted over it.</summary>
    internal const int Layers = 9;
    internal const int WeightsPerPage = 4;
    /// <summary>How many points a quadrant has along one side. Neighbours do not share theirs, because each has textures of its own.</summary>
    internal const int QuadrantPoints = FalloutLandscapeTransportResolver.QuadrantVertexSide;
    internal const int WeightSide = Quadrants * QuadrantPoints;
    /// <summary>From one point to the next, along the whole square.</summary>
    internal const int Spans = Cells * CellSpans;
    internal const int PointSide = Spans + 1;
    private const int CellSpans = FalloutLandscapeTransportResolver.VertexSide - 1;

    private readonly bool[] _known = new bool[Cells * Cells];

    /// <summary>In game units, row by row from the south-west like everything else here.</summary>
    internal float[] Heights { get; } = new float[PointSide * PointSide];
    /// <summary>The textures of each quadrant, lowest first.</summary>
    internal FalloutLandscapeTexture?[] Textures { get; } = new FalloutLandscapeTexture?[Quadrants * Quadrants * Layers];
    /// <summary>How much of each painted texture shows, four to a page. Whatever they leave belongs to the lowest.</summary>
    internal byte[][] Weights { get; } = [new byte[WeightSide * WeightSide * WeightsPerPage], new byte[WeightSide * WeightSide * WeightsPerPage]];
    internal byte[] Colors { get; } = new byte[PointSide * PointSide * 4];
    internal byte[] Facing { get; } = new byte[PointSide * PointSide * 4];
    /// <summary>Whether anything is painted that needs the second page.</summary>
    internal bool Deep { get; private set; }
    internal float Lowest { get; private set; } = float.MaxValue;
    internal float Highest { get; private set; } = float.MinValue;

    /// <summary>Whether a cell, counted from the south-west, has any ground.</summary>
    internal bool Knows(int cellX, int cellY) => _known[cellY * Cells + cellX];

    internal void Put(int cellX, int cellY, float[] heights, float[] normals, byte[] colors, FalloutLandscapeLayer[] bases, FalloutLandscapeLayer[] painted,
        Func<FalloutFormKey, FalloutLandscapeTexture> texture)
    {
        PutPoints(cellX, cellY, heights, normals, colors);
        for (var quadrant = 0; quadrant < 4; quadrant++)
            PutLayers(cellX * 2 + quadrant % 2, cellY * 2 + quadrant / 2, bases[quadrant], [.. painted.Where(layer => layer.Quadrant == quadrant)], texture);
        _known[cellY * Cells + cellX] = true;
    }

    private void PutPoints(int cellX, int cellY, float[] heights, float[] normals, byte[] colors)
    {
        for (var y = 0; y <= CellSpans; y++)
            for (var x = 0; x <= CellSpans; x++)
            {
                var from = y * (CellSpans + 1) + x;
                var to = (cellY * CellSpans + y) * PointSide + cellX * CellSpans + x;
                Heights[to] = heights[from];
                (Lowest, Highest) = (Math.Min(Lowest, heights[from]), Math.Max(Highest, heights[from]));
                for (var part = 0; part < 3; part++)
                {
                    Colors[to * 4 + part] = colors[from * 3 + part];
                    Facing[to * 4 + part] = (byte)MathF.Round((normals[from * 3 + part] * .5f + .5f) * byte.MaxValue);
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
            var (page, part) = (Weights[place / WeightsPerPage], place % WeightsPerPage);
            var weight = weights[kept[place] + 1];
            for (var y = 0; y < QuadrantPoints; y++)
                for (var x = 0; x < QuadrantPoints; x++)
                    page[((quadrantY * QuadrantPoints + y) * WeightSide + quadrantX * QuadrantPoints + x) * WeightsPerPage + part] =
                        (byte)MathF.Round(weight[y * QuadrantPoints + x] * byte.MaxValue);
        }
    }
}

/// <summary>
/// Reads the ground of one world, as many squares at once as are asked for. Any thread may ask. Where the world has no cell of its own,
/// the land that is seen beyond it lies there.
/// </summary>
/// <param name="beyond">The world whose land is seen in the distance, which may be this one itself.</param>
internal sealed class FalloutGroundPainter(FalloutPluginStack records, FalloutFormKey world, FalloutFormKey beyond, FalloutLandscapeTexture usual)
{
    private readonly ConcurrentDictionary<FalloutFormKey, FalloutLandscapeTexture> _textures = new(FalloutFormKeyComparer.Instance);

    /// <summary>Every cell there is, whether or not it has any ground.</summary>
    internal IReadOnlySet<(int X, int Y)> Extent { get; } =
        FalloutExteriorGrid.Extent(records, world).Concat(FalloutExteriorGrid.Extent(records, beyond)).ToHashSet();

    /// <summary>The ground of a square of cells, or nothing when no cell in it has any.</summary>
    internal FalloutGroundPaint? Read(int west, int south, Action<FalloutFormKey, Exception> fault, CancellationToken cancellation)
    {
        var paint = new FalloutGroundPaint();
        var any = false;
        for (var y = 0; y < FalloutGroundPaint.Cells; y++)
            for (var x = 0; x < FalloutGroundPaint.Cells; x++)
            {
                cancellation.ThrowIfCancellationRequested();
                any |= Put(paint, x, y, (west + x, south + y), fault);
            }
        return any ? paint : null;
    }

    private bool Put(FalloutGroundPaint paint, int x, int y, (int X, int Y) at, Action<FalloutFormKey, Exception> fault)
    {
        var owner = world;
        if (FalloutExteriorGrid.CellAt(records, world, at) is not { } cell)
        {
            if (FalloutExteriorGrid.CellAt(records, beyond, at) is not { } farther) return false;
            (owner, cell) = (beyond, farther);
        }
        try
        {
            if (FalloutLandscapeTransportResolver.LandOf(records, cell, owner, at) is not { } land) return false;
            var fields = land.ReadSubrecords().ToArray();
            if (!FalloutLandscapeTransportResolver.HasShape(land, fields)) return false;
            var (bases, painted) = FalloutLandscapeTransportResolver.ReadLayers(records, land, fields);
            paint.Put(x, y, FalloutLandscapeTransportResolver.ReadHeights(land, fields), FalloutLandscapeTransportResolver.ReadNormals(land, fields),
                FalloutLandscapeTransportResolver.ReadColors(land, fields), bases, painted, Texture);
            return true;
        }
        catch (InvalidDataException error)
        {
            fault(cell, error);
            return false;
        }
    }

    private FalloutLandscapeTexture Texture(FalloutFormKey key) => key.ObjectId == 0 ? usual :
        _textures.GetOrAdd(key, static (key, records) => FalloutLandscapeTransportResolver.ReadTexture(records, key), records);
}
