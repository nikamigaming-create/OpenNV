using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Small collision buckets independent of the much larger beds used to draw the country.</summary>
internal sealed class ClassicPlantObstacles
{
    // Positions are in map cells. Both radii in the distance test are in metres.
    private const float Across = 6;
    private readonly Dictionary<Vector2I, List<(Vector2 At, float Radius)>> _buckets = [];
    private float _widest;

    private static Vector2I Bucket(Vector2 at) => (Vector2I)(at / Across).Floor();

    internal void Add(ReadOnlySpan<ClassicCountryPlant> plants)
    {
        foreach (var plant in plants)
        {
            if (plant.Solid <= 0) continue;
            var key = Bucket(plant.At);
            if (!_buckets.TryGetValue(key, out var near)) _buckets.Add(key, near = []);
            near.Add((plant.At, plant.Solid));
            _widest = Math.Max(_widest, plant.Solid);
        }
    }

    internal void Remove(ReadOnlySpan<ClassicCountryPlant> plants)
    {
        foreach (var plant in plants)
        {
            if (plant.Solid <= 0) continue;
            var key = Bucket(plant.At);
            if (!_buckets.TryGetValue(key, out var near) || !near.Remove((plant.At, plant.Solid)))
                throw new InvalidOperationException($"No plant at {plant.At} to uproot.");
            if (near.Count == 0) _buckets.Remove(key);
        }
    }

    internal bool Blocks(Vector2 at, float girth)
    {
        var reach = Vector2.One * ((_widest + girth) / ClassicCountryMap.Metres);
        var first = Bucket(at - reach);
        var last = Bucket(at + reach);
        for (var y = first.Y; y <= last.Y; y++)
            for (var x = first.X; x <= last.X; x++)
                if (_buckets.TryGetValue(new(x, y), out var near))
                    foreach (var plant in near)
                        if (plant.At.DistanceTo(at) * ClassicCountryMap.Metres < plant.Radius + girth) return true;
        return false;
    }
}
