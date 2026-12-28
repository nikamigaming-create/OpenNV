namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// The empty places between the ragged edge of a mission and the straight line where the land around it begins. A hole within the
/// mission does not belong to it, for the game means that one.
/// </summary>
internal static class TacticsMargin
{
    private static readonly (int X, int Z)[] Beside = [(1, 0), (-1, 0), (0, 1), (0, -1)];

    /// <summary>All cells from the least to the most without a floor that can be reached from outside without crossing one.</summary>
    internal static HashSet<(int X, int Z)> Open((int X, int Z) least, (int X, int Z) most, Predicate<(int X, int Z)> isFloor)
    {
        HashSet<(int X, int Z)> open = [];
        Queue<(int X, int Z)> next = [];
        void Reach((int X, int Z) cell)
        {
            if (cell.X >= least.X && cell.X <= most.X && cell.Z >= least.Z && cell.Z <= most.Z && !isFloor(cell) && open.Add(cell)) next.Enqueue(cell);
        }
        for (var x = least.X; x <= most.X; x++) { Reach((x, least.Z)); Reach((x, most.Z)); }
        for (var z = least.Z; z <= most.Z; z++) { Reach((least.X, z)); Reach((most.X, z)); }
        while (next.TryDequeue(out var cell))
            foreach (var (x, z) in Beside) Reach((cell.X + x, cell.Z + z));
        return open;
    }

    /// <summary>Gives every corner what the nearest corner that already has something has.</summary>
    internal static void Spread<T>(Dictionary<(int X, int Z), T> known, IReadOnlySet<(int X, int Z)> corners)
    {
        var next = new Queue<(int X, int Z)>(known.Keys);
        while (next.TryDequeue(out var corner))
            foreach (var (x, z) in Beside)
                if ((corner.X + x, corner.Z + z) is var beside && corners.Contains(beside) && known.TryAdd(beside, known[corner])) next.Enqueue(beside);
    }
}
