using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Builds a piece that is broken or has openings. Its two faces follow the outline of its picture, moved a little by chance, and between
/// them runs a rough edge. Under plaster lies masonry that reaches further than the plaster does.
/// </summary>
/// <param name="isPlastered">Whether the face is only a skin on the core.</param>
internal sealed class TacticsBreak(TacticsBlockWork work, TacticsOutline outline, int face, int core, bool isPlastered)
{
    // Of the plaster, in units: three centimetres thick, and on the whole seven broken off.
    private const float Skin = .12f;
    private const float Bare = .07f;
    // One stone or brick of the masonry, in metres.
    private static readonly Vector3 Stone = new(.25f, .125f, .25f);

    private readonly float[] _core = new float[outline.Columns * outline.Rows];
    private readonly float[] _skin = new float[outline.Columns * outline.Rows];
    private readonly List<(Vector2 From, Vector2 To)> _edges = [];

    private TacticsFrame Frame => work.Frame;

    internal void Build(Func<TacticsBlockWork, Vector3, bool, bool> hides)
    {
        Roughen();
        var inside = isPlastered ? Skin : 0;
        Sheet(_core, inside, Frame.Way(0, 0, -1), core, coveredBy: isPlastered ? _skin : null);
        var edges = _edges.ToArray();
        Sheet(_core, Frame.Depth - inside, Frame.Way(0, 0, 1), core, coveredBy: isPlastered ? _skin : null);
        foreach (var (from, to) in edges) Rough(from, to, inside, Frame.Depth - inside);
        if (isPlastered)
        {
            _edges.Clear();
            Sheet(_skin, 0, Frame.Way(0, 0, -1), face, coveredBy: null);
            foreach (var (from, to) in _edges)
            {
                Sharp(from, to, 0, Skin);
                Sharp(from, to, Frame.Depth - Skin, Frame.Depth);
            }
            Sheet(_skin, Frame.Depth, Frame.Way(0, 0, 1), face, coveredBy: null);
        }
        Ends(hides);
    }

    /// <summary>Moves the outline by chance: the plaster in soft waves, the masonry by whole stones.</summary>
    private void Roughen()
    {
        for (var row = 0; row < outline.Rows; row++)
            for (var column = 0; column < outline.Columns; column++)
            {
                var (sample, inside) = (row * outline.Columns + column, outline[column, row]);
                var place = work.World(At(column, row, 0));
                var stone = (place / Stone).Floor();
                var loose = TacticsRoughness.Chance((int)stone.X, (int)stone.Y, (int)stone.Z) - .5f;
                _core[sample] = inside + loose * (isPlastered ? .1f : .04f) + TacticsRoughness.Wave(place * 3.1f) * .04f;
                _skin[sample] = inside - Bare + TacticsRoughness.Waves(place * 2.2f, 7) * .1f;
            }
    }

    private static Vector3 At(float column, float row, float deep) => new(column / TacticsOutline.Fine, row / TacticsOutline.Fine, deep);

    /// <summary>One face of the piece: every square of samples that is full, and of the others what lies inside the edge.</summary>
    private void Sheet(float[] field, float deep, Vector3 normal, int stuff, float[]? coveredBy)
    {
        for (var column = 0; column + 1 < outline.Columns; column++)
        {
            var from = -1;
            for (var row = 0; row <= outline.Rows - 1; row++)
            {
                var isLast = row == outline.Rows - 1;
                var isFull = !isLast && IsFull(field, column, row) && (coveredBy is null || !IsFull(coveredBy, column, row));
                // Full squares above each other are one.
                if (isFull && from < 0) from = row;
                if (!isFull && from >= 0)
                {
                    work.Side(At(column, from, deep), At(column + 1, from, deep), At(column + 1, row, deep), At(column, row, deep), normal, stuff);
                    from = -1;
                }
                if (!isLast && !IsFull(field, column, row)) Cut(field, column, row, deep, normal, stuff);
            }
        }
    }

    private bool IsFull(float[] field, int column, int row)
    {
        var sample = row * outline.Columns + column;
        return field[sample] > 0 && field[sample + 1] > 0 && field[sample + outline.Columns] > 0 && field[sample + outline.Columns + 1] > 0;
    }

    /// <summary>What lies inside the edge of one square, and where the edge crosses it.</summary>
    private void Cut(float[] field, int column, int row, float deep, Vector3 normal, int stuff)
    {
        Span<(int X, int Y)> corners = [(column, row), (column + 1, row), (column + 1, row + 1), (column, row + 1)];
        Span<Vector3> kept = stackalloc Vector3[8];
        Span<Vector2> crossed = stackalloc Vector2[4];
        var (count, crossings) = (0, 0);
        for (var corner = 0; corner < corners.Length; corner++)
        {
            var (here, next) = (corners[corner], corners[(corner + 1) % corners.Length]);
            var (inside, beyond) = (field[here.Y * outline.Columns + here.X], field[next.Y * outline.Columns + next.X]);
            if (inside > 0) kept[count++] = At(here.X, here.Y, deep);
            if (inside > 0 == beyond > 0) continue;
            var share = inside / (inside - beyond);
            var crossing = new Vector2(here.X + (next.X - here.X) * share, here.Y + (next.Y - here.Y) * share);
            crossed[crossings++] = crossing;
            kept[count++] = At(crossing.X, crossing.Y, deep);
        }
        if (count > 2) work.Flat(kept[..count], normal, stuff);
        for (var crossing = 0; crossing + 1 < crossings; crossing += 2) _edges.Add((crossed[crossing], crossed[crossing + 1]));
    }

    /// <summary>The way out of the piece at a place on its edge, in the plane of its face.</summary>
    private Vector2 Outwards(Vector2 at)
    {
        var (column, row) = (Math.Clamp((int)MathF.Round(at.X), 1, outline.Columns - 2), Math.Clamp((int)MathF.Round(at.Y), 1, outline.Rows - 2));
        var slope = new Vector2(outline[column + 1, row] - outline[column - 1, row], outline[column, row + 1] - outline[column, row - 1]);
        return slope.LengthSquared() > 1e-8f ? -slope.Normalized() : Vector2.Down;
    }

    /// <summary>The broken side between both faces. Its middle stands out or lies back, by chance.</summary>
    private void Rough(Vector2 from, Vector2 to, float front, float rear)
    {
        const int Steps = 3;
        for (var step = 0; step < Steps; step++)
        {
            var (near, far) = (step / (float)Steps, (step + 1f) / Steps);
            var (a, b, c, d) = (Middle(from, near), Middle(to, near), Middle(to, far), Middle(from, far));
            Facing(a, b, c, from, to);
            Facing(a, c, d, from, to);
        }

        Vector3 Middle(Vector2 at, float share)
        {
            var place = At(at.X, at.Y, Mathf.Lerp(front, rear, share));
            if (share is <= 0 or >= 1) return place;
            var out2 = Outwards(at) * (TacticsRoughness.Wave(work.World(place) * 6, 3) * .3f);
            return place + new Vector3(out2.X, out2.Y, 0);
        }
    }

    private void Sharp(Vector2 from, Vector2 to, float front, float rear)
    {
        var way = Outwards((from + to) / 2);
        work.Side(At(from.X, from.Y, front), At(to.X, to.Y, front), At(to.X, to.Y, rear), At(from.X, from.Y, rear), Frame.Way(way.X, way.Y, 0), face);
    }

    private void Facing(Vector3 a, Vector3 b, Vector3 c, Vector2 from, Vector2 to)
    {
        var way = Outwards((from + to) / 2);
        var normal = (work.World(b) - work.World(a)).Cross(work.World(c) - work.World(a)).Normalized();
        if (normal.Dot(Frame.Way(way.X, way.Y, 0)) < 0) normal = -normal;
        work.Flat([a, b, c], normal, core);
    }

    /// <summary>The straight sides of the box, as far as the piece reaches them and nothing stands against them.</summary>
    private void Ends(Func<TacticsBlockWork, Vector3, bool, bool> hides)
    {
        var (last, top) = (outline.Columns - 1, outline.Rows - 1);
        if (!hides(work, Frame.Way(-1, 0, 0), true)) Upright(0, Frame.Way(-1, 0, 0));
        if (!hides(work, Frame.Way(1, 0, 0), true)) Upright(last, Frame.Way(1, 0, 0));
        if (!hides(work, Frame.Way(0, 1, 0), true)) Level(top, Frame.Way(0, 1, 0));
        if (!hides(work, Frame.Way(0, -1, 0), true)) Level(0, Frame.Way(0, -1, 0));

        void Upright(int column, Vector3 normal)
        {
            for (var row = 0; row < top; row++)
                if (Reach(_core[row * outline.Columns + column], _core[(row + 1) * outline.Columns + column]) is var (from, to))
                    work.Side(At(column, row + from, 0), At(column, row + from, Frame.Depth), At(column, row + to, Frame.Depth), At(column, row + to, 0), normal, core);
        }

        void Level(int row, Vector3 normal)
        {
            for (var column = 0; column < last; column++)
                if (Reach(_core[row * outline.Columns + column], _core[row * outline.Columns + column + 1]) is var (from, to))
                    work.Side(At(column + from, row, 0), At(column + from, row, Frame.Depth), At(column + to, row, Frame.Depth), At(column + to, row, 0), normal, core);
        }
    }

    /// <summary>The part of a step from one sample to the next that lies inside the edge.</summary>
    private static (float From, float To)? Reach(float here, float next) => (here > 0, next > 0) switch
    {
        (true, true) => (0, 1),
        (true, false) => (0, here / (here - next)),
        (false, true) => (here / (here - next), 1),
        _ => null,
    };
}
