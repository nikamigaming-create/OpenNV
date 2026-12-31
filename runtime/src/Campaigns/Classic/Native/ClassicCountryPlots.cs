using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Travel uses the locations in the campaign data. A full exterior MAP
/// can extend beyond its marker and through another town. Fit its physical plot
/// before building roads, grading floors or deriving the street entrances.</summary>
internal static class ClassicCountryPlots
{
    // Ground has to leave enough room for the graded shoulder at both plots.
    private const float Clearance = 14;

    internal static void Separate(ClassicCountryPlace[] places, int width, int height, ClassicSiteRecipe[]? layouts = null)
    {
        var pads = (layouts ?? []).Where(layout => layout.At is { Length: 2 } && layout.Between is null)
            .Select(layout => (Position: ClassicCountryMap.Ground(new(layout.At![0], layout.At[1])), Room: layout.Clear + 2)).ToArray();
        var source = places.ToArray();
        var order = Enumerable.Range(0, places.Length).OrderByDescending(i => places[i].Ways.Length)
            .ThenBy(i => places[i].Area).ThenBy(i => places[i].Address.X).ThenBy(i => places[i].Address.Y).ToArray();
        bool Crosses(int a, int b)
        {
            var offset = (ClassicCountryMap.Ground(source[a].At) - ClassicCountryMap.Ground(source[b].At)).Abs();
            var span = source[a].Half + source[b].Half + Vector2.One * Clearance;
            return a != b && offset.X < span.X && offset.Y < span.Y;
        }
        var conflict = order.Where(i => order.Any(j => Crosses(i, j))).ToArray();
        if (conflict.Length == 0) return;
        var fixedPlots = order.Except(conflict).ToArray();
        // A single narrow gap may force a large move if its neighbour was
        // fixed first. Compare the possible last occupants and keep the
        // lowest total squared movement, preserving stable itinerary order.
        long least = long.MaxValue;
        foreach (var last in conflict.Reverse())
        {
            var placed = fixedPlots.Select(index => source[index]).ToList();
            var trial = source.ToArray();
            long total = 0;
            foreach (var index in conflict.Where(i => i != last).Append(last))
            {
                var town = source[index];
                var stops = placed.Select(existing => (Centre: ClassicCountryMap.Ground(existing.At),
                    Extent: town.Half + existing.Half + Vector2.One * Clearance)).ToArray();
                bool Free(Vector2 at)
                {
                    var point = ClassicCountryMap.Ground(at);
                    foreach (var (centre, extent) in stops)
                    {
                        var offset = (point - centre).Abs();
                        if (offset.X < extent.X && offset.Y < extent.Y) return false;
                    }
                    foreach (var (centre, room) in pads)
                        if (((point - centre).Abs() - town.Half).Max(Vector2.Zero).LengthSquared() < room * room) return false;
                    return true;
                }
                if (!Free(town.At))
                {
                    // Stay on integer map coordinates. Search by square rings and
                    // stop as soon as even the nearest cell of the next ring loses.
                    long best = long.MaxValue;
                    var candidate = town.Address;
                    void Try(int dx, int dy)
                    {
                        long cost = (long)dx * dx + (long)dy * dy;
                        if (cost >= best) return;
                        var at = town.Address + new Vector2(dx, dy);
                        if (at.X < 0 || at.Y < 0 || at.X >= width || at.Y >= height || !Free(at)) return;
                        candidate = at;
                        best = cost;
                    }
                    for (int r = 1; (long)r * r < best && r <= Math.Max(width, height); r++)
                        for (int i = -r; i < r; i++)
                        {
                            Try(i, -r);
                            Try(r, i);
                            Try(-i, r);
                            Try(-r, -i);
                        }
                    if (best == long.MaxValue) throw new InvalidDataException($"No room for the full plot of {town.Name}.");
                    trial[index] = town with { At = candidate };
                    total += best;
                }
                placed.Add(trial[index]);
            }
            if (total >= least) continue;
            least = total;
            trial.CopyTo(places, 0);
        }
    }
}
