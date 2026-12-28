using OpenNV.Runtime.Campaigns.Tactics.Scenery;

namespace OpenNV.TacticsPlayProbe;

internal static class PerimeterTests
{
    internal static void Run()
    {
        FillsWhatLiesOutside();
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

    private static void FillsWhatLiesOutside()
    {
        // A mission with a notch at its right side and a pit in its middle that must stay open.
        string[] plan = ["######", "####..", "##.###", "######"];
        var open = TacticsMargin.Open((0, 0), (5, 3), cell => plan[cell.Z][cell.X] == '#');
        if (!open.SetEquals([(4, 1), (5, 1)])) throw new InvalidDataException("The land beside a mission filled the wrong cells.");
        Dictionary<(int X, int Z), int> known = new() { [(0, 0)] = 7, [(5, 0)] = 9 };
        TacticsMargin.Spread(known, new HashSet<(int X, int Z)>([(1, 0), (2, 0), (3, 0), (4, 0), (8, 0)]));
        if ((known[(1, 0)], known[(4, 0)]) != (7, 9) || known.ContainsKey((8, 0))) throw new InvalidDataException("An empty corner did not take after its nearest land.");
    }
}
