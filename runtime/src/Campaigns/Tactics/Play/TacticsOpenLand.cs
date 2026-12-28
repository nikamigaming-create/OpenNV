namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>
/// Open land with places standing in it, cut into the same columns as a mission. The land between the places is far larger than any of
/// them, so a piece of it is cut only when somebody comes near.
/// </summary>
/// <param name="land">What fills a column of the land up to its ground. Nothing where nobody can go.</param>
/// <param name="places">The places, which have their own ground.</param>
internal sealed class TacticsOpenLand(Func<int, int, TacticsSpan?> land, IReadOnlyList<TacticsSolids> places) : ITacticsColumns
{
    private const int SideBits = 6, Side = 1 << SideBits;

    private readonly Dictionary<(int X, int Z), TacticsSpan[]> _pieces = [];

    public ReadOnlySpan<TacticsSpan> At(int x, int z)
    {
        foreach (var place in places)
            if (place.Holds(x, z)) return place.At(x, z);
        var piece = (X: x >> SideBits, Z: z >> SideBits);
        if (!_pieces.TryGetValue(piece, out var columns)) _pieces[piece] = columns = Cut(piece.X * Side, piece.Z * Side);
        var column = (z - piece.Z * Side) * Side + x - piece.X * Side;
        return columns[column].Top > columns[column].Bottom ? columns.AsSpan(column, 1) : [];
    }

    private TacticsSpan[] Cut(int fromX, int fromZ)
    {
        var columns = new TacticsSpan[Side * Side];
        for (var z = 0; z < Side; z++)
            for (var x = 0; x < Side; x++) columns[z * Side + x] = land(fromX + x, fromZ + z) ?? default;
        return columns;
    }
}
