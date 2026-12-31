using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A stretch of a column that something solid fills, from its bottom up to its top.</summary>
/// <param name="SeenThrough">Whether one can look and shoot through it, as through a window or a fence.</param>
internal readonly record struct TacticsSpan(short Bottom, short Top, bool SeenThrough);

/// <summary>What is solid, looked up by where it stands. The ground is cut into columns one unit wide.</summary>
internal interface ITacticsColumns
{
    /// <summary>What fills the column, from the lowest to the highest. Nothing where there is no ground.</summary>
    ReadOnlySpan<TacticsSpan> At(int x, int z);
}

/// <summary>
/// Everything solid in the scenery of a mission. Each column keeps the stretches that tiles fill, from the lowest to the highest.
/// </summary>
internal sealed class TacticsSolids : ITacticsColumns
{
    private readonly TacticsSpan[] _spans;
    // Where the spans of each column begin. One more stands at the end.
    private readonly int[] _begins;

    internal int FromX { get; }
    internal int FromZ { get; }
    internal int Across { get; }
    internal int Along { get; }

    /// <summary>The part of a mission that is in use.</summary>
    internal TacticsSolids(TacticsMap map) : this(map, map.From, map.To, default, []) { }

    /// <summary>A mission as it stands in open land.</summary>
    /// <param name="from">From where to where it counts, in its own units.</param>
    /// <param name="shift">Where in the land its own beginning lies.</param>
    /// <param name="others">What else is solid there, in its own units: its shut doors, which nobody opens from the land, and ground that was made up.</param>
    internal TacticsSolids(TacticsMap map, TacticsPoint from, TacticsPoint to, TacticsPoint shift, IEnumerable<TacticsBox> others)
    {
        var solid = map.Placements.Where(placed => !placed.Traits.HasFlag(TacticsTraits.Ethereal))
            .Select(placed => (placed.From, placed.To, SeenThrough: placed.Traits.HasFlag(TacticsTraits.Window)))
            .Concat(others.Select(box => (From: Whole(box.From), To: Whole(box.To), SeenThrough: false))).ToArray();
        (FromX, FromZ) = (from.X + shift.X, from.Z + shift.Z);
        (Across, Along) = (to.X - from.X, to.Z - from.Z);
        _begins = new int[Across * Along + 1];
        foreach (var part in solid)
            foreach (var column in Columns(part.From - from, part.To - from)) _begins[column + 1]++;
        for (var column = 0; column < Across * Along; column++) _begins[column + 1] += _begins[column];
        _spans = new TacticsSpan[_begins[^1]];
        var filled = new int[Across * Along];
        foreach (var part in solid)
        {
            var span = new TacticsSpan((short)(part.From.Y + shift.Y), (short)(part.To.Y + shift.Y), part.SeenThrough);
            foreach (var column in Columns(part.From - from, part.To - from)) _spans[_begins[column] + filled[column]++] = span;
        }
        for (var column = 0; column < Across * Along; column++)
            _spans.AsSpan(_begins[column], filled[column]).Sort((one, other) => one.Bottom.CompareTo(other.Bottom));
    }

    /// <summary>Whether a column is one of these, empty or not.</summary>
    internal bool Holds(int x, int z) => x >= FromX && z >= FromZ && x < FromX + Across && z < FromZ + Along;

    public ReadOnlySpan<TacticsSpan> At(int x, int z)
    {
        if (!Holds(x, z)) return [];
        var number = (z - FromZ) * Across + x - FromX;
        return _spans.AsSpan(_begins[number], _begins[number + 1] - _begins[number]);
    }

    private static TacticsPoint Whole(TacticsSpot spot) => new((int)MathF.Round(spot.X), (int)MathF.Round(spot.Y), (int)MathF.Round(spot.Z));

    private IEnumerable<int> Columns(TacticsPoint from, TacticsPoint to)
    {
        var (firstX, lastX) = (Math.Max(from.X, 0), Math.Min(to.X, Across));
        var (firstZ, lastZ) = (Math.Max(from.Z, 0), Math.Min(to.Z, Along));
        for (var z = firstZ; z < lastZ; z++)
            for (var x = firstX; x < lastX; x++) yield return z * Across + x;
    }
}
