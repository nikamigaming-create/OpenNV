using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Where the face of a painted piece is there and where it is broken away or open. The painted dots are only a rough hint of that, so
/// this keeps how far every place lies inside of the smoothed edge.
/// </summary>
internal sealed class TacticsOutline
{
    /// <summary>Samples of the outline in one unit of the game.</summary>
    internal const int Fine = 2;

    private const int Looks = 2 * Fine;
    // The edge is smoothed over that many looks to each side, which is a little less than a hand is long.
    private const int Around = 3;
    // The outermost dots of a picture are only its rim.
    private const float Rim = .3f;

    private readonly float[] _inside;

    internal int Columns { get; }
    internal int Rows { get; }
    /// <summary>Whether nothing of the piece is missing.</summary>
    internal bool IsWhole { get; }

    internal TacticsOutline(TacticsTile tile, float? thick)
    {
        var frame = new TacticsFrame(tile.Shape.Size, thick);
        var (across, up) = ((int)frame.Length * Looks + 1, (int)frame.Height * Looks + 1);
        var there = There(new(tile), frame, across, up);
        (Columns, Rows) = ((int)frame.Length * Fine + 1, (int)frame.Height * Fine + 1);
        IsWhole = Array.TrueForAll(there, spot => spot);
        _inside = new float[Columns * Rows];
        for (var row = 0; row < Rows; row++)
            for (var column = 0; column < Columns; column++) _inside[row * Columns + column] = Smoothed(there, across, up, column * Looks / Fine, row * Looks / Fine);
    }

    /// <summary>How far a sample lies inside the edge, in metres. Less than nothing is outside.</summary>
    internal float this[int column, int row] => _inside[row * Columns + column];

    /// <summary>The front is there where the whole depth behind it is painted too. Otherwise one would see the core of a broken edge as its face.</summary>
    private static bool[] There(TacticsTileView view, TacticsFrame frame, int across, int up)
    {
        var there = new bool[across * up];
        for (var row = 0; row < up; row++)
            for (var column = 0; column < across; column++)
            {
                var along = Math.Clamp(column / (float)Looks, Rim, frame.Length - Rim);
                var height = Math.Clamp(row / (float)Looks, Rim, frame.Height - Rim);
                var painted = true;
                var skin = Math.Min(Rim, frame.Depth / 2);
                for (var deep = skin; painted && deep <= frame.Depth - skin; deep += .5f)
                {
                    var at = frame.At(along, height, deep);
                    painted = view.IsPainted(at.X, at.Y, at.Z);
                }
                there[row * across + column] = painted;
            }
        return there;
    }

    private static float Smoothed(bool[] there, int across, int up, int column, int row)
    {
        var full = 0;
        for (var y = row - Around; y <= row + Around; y++)
            for (var x = column - Around; x <= column + Around; x++)
                if (there[Math.Clamp(y, 0, up - 1) * across + Math.Clamp(x, 0, across - 1)]) full++;
        const int All = (2 * Around + 1) * (2 * Around + 1);
        const float Reach = Around / (float)Looks * TacticsPoint.Metres;
        return (full / (float)All - .5f) * 2 * Reach;
    }
}
