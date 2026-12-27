using OpenNV.Runtime.Campaigns.Tactics.Scenery;

namespace OpenNV.TacticsPlayProbe;

internal static class PerimeterTests
{
    internal static void Run()
    {
        // A hollow, disconnected outline. Some rays to the middle cross no terrain.
        (int X, int Z)[] sites = [(0, 7), (0, 6), (1, 7), (10, 4), (10, 8), (3, 0), (4, 0), (5, 0), (9, 8), (8, 3)];
        foreach (var points in new[] { sites, sites.Reverse().ToArray() })
        {
            var land = new TacticsPerimeter(points);
            for (int x = 0; x <= 10; x++)
                for (int z = 0; z <= 8; z++)
                {
                    if (x is not (0 or 10) && z is not (0 or 8)) continue;
                    var closest = points.OrderBy(p => (p.X - x) * (p.X - x) + (p.Z - z) * (p.Z - z)).ThenBy(p => p).First();
                    if (land.Closest(x, z) != closest) throw new InvalidDataException("Sparse terrain edge picked the wrong surface.");
                }
        }
        if (new TacticsPerimeter([(-6, 4)]).Closest(-6, 4) != (-6, 4)) throw new InvalidDataException("Lost singleton terrain.");
        try { _ = new TacticsPerimeter([]); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("Empty terrain supplied a fabricated height.");
    }
}
