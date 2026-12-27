using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Builds the walls, caps, steps and floors of a mission as solid pieces of the size their tiles have. Where a picture shows them broken or
/// open, so are they: the plaster ends first, and behind it the masonry breaks off stone by stone.
/// </summary>
internal sealed class TacticsMasonry
{
    // As large as the other pieces of the world.
    private const int PieceSide = 128;
    private static readonly float[][] Straight = [[0, 0], [1, 0]];

    internal readonly record struct Piece(int X, int Z, int Sheet, bool Solid);

    private readonly record struct Block(TacticsPlacement Placed, TacticsSolidRow Row, TacticsTile Tile, TacticsSheetPlace Picture, TacticsOutline Outline)
    {
        internal bool IsBroken => Row.Breaks && !Outline.IsWhole;
    }

    private readonly List<Block> _blocks = [];
    private readonly Dictionary<int, TacticsOutline> _outlines = [];
    private readonly Dictionary<int, ITacticsForm> _forms = [];
    private readonly Dictionary<string, int> _stuffs;
    // What is full to its very sides, and what only seems so from the end of it.
    private readonly TacticsFilled _full, _shaped;

    internal Dictionary<Piece, TacticsFabric> Fabrics { get; } = [];
    internal TacticsWallPaint Paint { get; } = new();

    /// <param name="stuffs">The numbers of what things are made of.</param>
    internal TacticsMasonry(TacticsPoint size, Dictionary<string, int> stuffs) => (_stuffs, _full, _shaped) = (stuffs, new(size), new(size));

    internal void Add(TacticsPlacement placed, TacticsSolidRow row, TacticsTile tile, TacticsSheetPlace picture)
    {
        if (!_outlines.TryGetValue(placed.Tile, out var outline)) _outlines[placed.Tile] = outline = new(tile, row.Thick);
        var block = new Block(placed, row, tile, picture, outline);
        _blocks.Add(block);
        if (row.Shape != TacticsShape.Block) return;
        if (block.IsBroken) FillBroken(block);
        else if (row.Profile is null && row.Thick is null) _full.Fill(placed.From, placed.To);
        else _shaped.Fill(placed.From, placed.To);
    }

    private void FillBroken(Block block)
    {
        const float Safe = .12f;
        var from = block.Placed.From;
        var frame = new TacticsFrame(block.Placed.To - from);
        for (var up = 0; up < (int)frame.Height; up++)
            for (var along = 0; along < (int)frame.Length; along++)
            {
                if (block.Outline[along * TacticsOutline.Fine + 1, up * TacticsOutline.Fine + 1] < Safe) continue;
                for (var deep = 0; deep < (int)frame.Depth; deep++)
                {
                    var unit = frame.At(along + .5f, up + .5f, deep + .5f);
                    _shaped.Fill(from.X + (int)unit.X, from.Y + (int)unit.Y, from.Z + (int)unit.Z);
                }
            }
    }

    /// <summary>Makes the triangles, once everything is known that stands beside a piece.</summary>
    internal void Build()
    {
        foreach (var block in _blocks)
        {
            var work = new TacticsBlockWork(FabricOf(block), block.Placed, block.Picture, block.Row.Thick);
            var first = work.Fabric.CornerCount;
            var (face, core) = (_stuffs[block.Row.Face], _stuffs[block.Row.Core ?? block.Row.Face]);
            if (block.Row.Shape != TacticsShape.Block) FormOf(block).Build(work.Fabric, block.Placed, block.Picture, face);
            else if (block.IsBroken) new TacticsBreak(work, block.Outline, face, core, block.Row.Core is not null).Build(Hides);
            else BuildWhole(work, block.Row.Profile ?? Straight, face);
            Paint.On(block.Placed, work.Fabric, first);
        }
    }

    private ITacticsForm FormOf(Block block)
    {
        if (_forms.TryGetValue(block.Placed.Tile, out var known)) return known;
        var size = block.Tile.Shape.Size;
        return _forms[block.Placed.Tile] = block.Row.Shape switch
        {
            TacticsShape.Sloped => new TacticsSlope(block.Tile, block.Row.Thick ?? 1),
            TacticsShape.Pipe => TacticsRods.Pipe(block.Tile),
            TacticsShape.Truss => TacticsRods.Truss(size),
            TacticsShape.Ladder => TacticsRods.Ladder(size),
            TacticsShape.Bars => TacticsRods.Bars(size),
            _ when block.Row.Fitted => new TacticsFitting(block.Row, size),
            _ => throw new InvalidDataException($"A tile cannot be shaped as {block.Row.Shape}."),
        };
    }

    private TacticsFabric FabricOf(Block block)
    {
        var piece = new Piece(block.Placed.From.X / PieceSide, block.Placed.From.Z / PieceSide, block.Picture.Sheet,
            !block.Placed.Traits.HasFlag(TacticsTraits.Ethereal));
        if (!Fabrics.TryGetValue(piece, out var fabric)) Fabrics[piece] = fabric = new();
        return fabric;
    }

    /// <summary>Whether a side of a piece leans on something, so that nobody sees it.</summary>
    /// <param name="isEnd">Whether it is an end, where pieces of the same shape go on.</param>
    private bool Hides(TacticsBlockWork work, Vector3 way, bool isEnd)
    {
        var @out = new TacticsPoint((int)MathF.Round(way.X), (int)MathF.Round(way.Y), -(int)MathF.Round(way.Z));
        var (from, to) = (work.Placed.From, work.Placed.To);
        return _full.Covers(from, to, @out) || isEnd && _shaped.Covers(from, to, @out);
    }

    private void BuildWhole(TacticsBlockWork work, float[][] profile, int stuff)
    {
        var frame = work.Frame;
        var (front, rear) = (!Hides(work, frame.Way(0, 0, -1), false), !Hides(work, frame.Way(0, 0, 1), false));
        var (left, right) = (!Hides(work, frame.Way(-1, 0, 0), true), !Hides(work, frame.Way(1, 0, 0), true));
        for (var step = 0; step + 1 < profile.Length; step++)
        {
            var (low, high) = (profile[step][0] * frame.Height, profile[step + 1][0] * frame.Height);
            var (inLow, inHigh) = (profile[step][1] / TacticsPoint.Metres, profile[step + 1][1] / TacticsPoint.Metres);
            // A face that stands back further up looks up a little.
            var lean = new Vector2(high - low, inHigh - inLow).Normalized();
            if (front) work.Side(new(0, low, inLow), new(frame.Length, low, inLow), new(frame.Length, high, inHigh), new(0, high, inHigh), frame.Way(0, lean.Y, -lean.X), stuff);
            if (rear) work.Side(new(0, low, frame.Depth - inLow), new(frame.Length, low, frame.Depth - inLow), new(frame.Length, high, frame.Depth - inHigh), new(0, high, frame.Depth - inHigh), frame.Way(0, lean.Y, lean.X), stuff);
            if (left) work.Side(new(0, low, inLow), new(0, low, frame.Depth - inLow), new(0, high, frame.Depth - inHigh), new(0, high, inHigh), frame.Way(-1, 0, 0), stuff);
            if (right) work.Side(new(frame.Length, low, inLow), new(frame.Length, low, frame.Depth - inLow), new(frame.Length, high, frame.Depth - inHigh), new(frame.Length, high, inHigh), frame.Way(1, 0, 0), stuff);
        }
        var (foot, head) = (profile[0][1] / TacticsPoint.Metres, profile[^1][1] / TacticsPoint.Metres);
        if (!Hides(work, frame.Way(0, 1, 0), false)) work.Side(new(0, frame.Height, head), new(frame.Length, frame.Height, head), new(frame.Length, frame.Height, frame.Depth - head), new(0, frame.Height, frame.Depth - head), frame.Way(0, 1, 0), stuff);
        if (!Hides(work, frame.Way(0, -1, 0), false)) work.Side(new(0, 0, foot), new(frame.Length, 0, foot), new(frame.Length, 0, frame.Depth - foot), new(0, 0, frame.Depth - foot), frame.Way(0, -1, 0), stuff);
    }
}
