using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A stretch of a column that something solid fills, from its bottom up to its top.</summary>
/// <param name="SeenThrough">Whether one can look and shoot through it, as through a window or a fence.</param>
internal readonly record struct TacticsSpan(short Bottom, short Top, bool SeenThrough);

/// <summary>
/// Everything solid in the scenery of a mission, looked up by where it stands. The ground is cut into columns one unit wide, and each
/// column keeps the stretches that tiles fill, from the lowest to the highest.
/// </summary>
internal sealed class TacticsSolids
{
    private readonly TacticsSpan[] _spans;
    // Where the spans of each column begin. One more stands at the end.
    private readonly int[] _begins;

    internal int FromX { get; }
    internal int FromZ { get; }
    internal int Across { get; }
    internal int Along { get; }

    internal TacticsSolids(TacticsMap map)
    {
        var solid = map.Placements.Where(placed => !placed.Traits.HasFlag(TacticsTraits.Ethereal)).ToArray();
        (FromX, FromZ) = (map.From.X, map.From.Z);
        (Across, Along) = (map.To.X - FromX, map.To.Z - FromZ);
        _begins = new int[Across * Along + 1];
        foreach (var placed in solid)
            foreach (var column in Columns(placed)) _begins[column + 1]++;
        for (var column = 0; column < Across * Along; column++) _begins[column + 1] += _begins[column];
        _spans = new TacticsSpan[_begins[^1]];
        var filled = new int[Across * Along];
        foreach (var placed in solid)
        {
            var span = new TacticsSpan((short)placed.From.Y, (short)placed.To.Y, placed.Traits.HasFlag(TacticsTraits.Window));
            foreach (var column in Columns(placed)) _spans[_begins[column] + filled[column]++] = span;
        }
        for (var column = 0; column < Across * Along; column++)
            _spans.AsSpan(_begins[column], filled[column]).Sort((one, other) => one.Bottom.CompareTo(other.Bottom));
    }

    /// <summary>What fills the column, from the lowest to the highest. Nothing outside the map.</summary>
    internal ReadOnlySpan<TacticsSpan> At(int x, int z)
    {
        var (column, row) = (x - FromX, z - FromZ);
        if (column < 0 || row < 0 || column >= Across || row >= Along) return [];
        var number = row * Across + column;
        return _spans.AsSpan(_begins[number], _begins[number + 1] - _begins[number]);
    }

    private IEnumerable<int> Columns(TacticsPlacement placed)
    {
        var (firstX, lastX) = (Math.Max(placed.From.X - FromX, 0), Math.Min(placed.To.X - FromX, Across));
        var (firstZ, lastZ) = (Math.Max(placed.From.Z - FromZ, 0), Math.Min(placed.To.Z - FromZ, Along));
        for (var z = firstZ; z < lastZ; z++)
            for (var x = firstX; x < lastX; x++) yield return z * Across + x;
    }
}
