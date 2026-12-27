using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The load-bearing rectangle of a building, in metres. The model's survey mark need not be at its centre.</summary>
internal sealed record ClassicFoundation(float Width, float Depth, float X = 0, float Z = 0)
{
    internal ClassicFootprint Put(Vector2 mark, float yaw, float scale)
    {
        if (!(Width > 0 && Depth > 0 && scale > 0) || !float.IsFinite((Width + Depth + Math.Abs(X) + Math.Abs(Z)) * scale))
            throw new InvalidDataException("A building footprint has no finite positive extent.");
        var across = Vector2.Right.Rotated(-yaw);
        var along = new Vector2(-across.Y, across.X);
        return new(mark, mark + (across * X + along * Z) * scale, across, along, new(Width * scale / 2, Depth * scale / 2));
    }
}

/// <summary>One floor in country coordinates. Ground and obstacles share the same rotation and extent.</summary>
internal readonly record struct ClassicFootprint(Vector2 Mark, Vector2 Centre, Vector2 Across, Vector2 Along, Vector2 Half)
{
    internal float Outside(Vector2 ground)
    {
        var off = ground - Centre;
        var d = new Vector2(Math.Abs(off.Dot(Across)), Math.Abs(off.Dot(Along))) - Half;
        return d.Max(Vector2.Zero).Length();
    }

    /// <summary>Fit the ground under whole floors, after erosion. A margin covers the cells interpolated under
    /// the last course of masonry. Adjacent foundations share the transition without moving each other's survey marks.</summary>
    internal static void Grade(ClassicCountryMap map, IReadOnlyDictionary<string, ClassicFoundation> plans, bool[] fixedGround)
    {
        var levels = new Dictionary<int, (float Height, float Weight)>();
        foreach (var site in map.Sites)
            foreach (var floor in site.Measure(plans))
            {
                var centre = ClassicCountryMap.Map(floor.Centre);
                var level = map.HeightAt(ClassicCountryMap.Map(floor.Mark));
                const float blend = 10;
                var reach = (floor.Half.Length() + blend) / ClassicCountryMap.Metres;
                for (var y = Math.Max(0, Mathf.FloorToInt(centre.Y - reach)); y <= Math.Min(map.Height - 1, centre.Y + reach); y++)
                    for (var x = Math.Max(0, Mathf.FloorToInt(centre.X - reach)); x <= Math.Min(map.Width - 1, centre.X + reach); x++)
                    {
                        Vector2 spot = new(x, y);
                        var off = floor.Outside(ClassicCountryMap.Ground(spot));
                        if (off >= blend || map.Places.Any(place => ClassicCountryMap.Outside(place, spot) <= 0)) continue;
                        var weight = 1 - Mathf.SmoothStep(ClassicCountryMap.Metres, blend, off);
                        var index = y * map.Width + x;
                        // A transition never pulls a neighbouring floor down into the ground.
                        if (levels.TryGetValue(index, out var previous) &&
                            (previous.Weight > weight || previous.Weight == weight && previous.Height <= level)) continue;
                        levels[index] = (level, weight);
                    }
            }
        foreach (var (index, result) in levels)
        {
            map.Heights[index] = Mathf.Lerp(map.Heights[index], result.Height, result.Weight);
            map.Washes[index] *= 1 - result.Weight;
            if (result.Weight == 1) fixedGround[index] = true;
            if (result.Weight == 1 && result.Height > ClassicCountryMap.Sea) map.Water[index] = false;
        }
    }
}
