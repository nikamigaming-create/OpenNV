namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>Tiles that the editor tied together. What its two lists of numbers mean is not known yet.</summary>
internal sealed record TacticsGroup(string Name, IReadOnlyList<int> First, IReadOnlyList<int> Second)
{
    /// <summary>First those the game made itself, which the placed tiles refer to, then those made by hand.</summary>
    internal static (TacticsGroup[] Made, TacticsGroup[] ByHand) ReadAll(TacticsReader reader)
    {
        var made = reader.List(12, () => Read(reader));
        var byHand = new TacticsGroup[Math.Max(0, reader.Count(1) - 1)];
        // The first of these is never written.
        for (var number = 0; number < byHand.Length; number++) byHand[number] = Read(reader);
        return (made, byHand);
    }

    private static TacticsGroup Read(TacticsReader reader) => new(reader.Text(), reader.List(4, reader.Int), reader.List(4, reader.Int));
}
