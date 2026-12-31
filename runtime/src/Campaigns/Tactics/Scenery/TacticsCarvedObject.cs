using Godot;
using OpenNV.Runtime.Formats.Tactics;
using V = System.Numerics.Vector3;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>The same directional object can occur under different tile numbers,
/// rotations or passability flags. Its source geometry is shared by all of them.</summary>
internal sealed class TacticsCarvedObject
{
    internal string Source { get; }
    internal TacticsFabric Fabric { get; } = new();
    internal TacticsPicture Page { get; }
    internal float[] Coverage { get; }
    internal int[] Turns { get; }
    internal List<(TacticsPlacement Origin, Transform3D Pose)> Places { get; } = [];

    private TacticsCarvedObject(string source, TacticsSculpture model)
    {
        var surface = new TacticsCarvedSurface(model);
        Source = source;
        Page = surface.Page;
        Coverage = model.Coverage;
        Turns = [.. model.Views.Select(p => p.Turn)];
        for (var i = 0; i < surface.Points.Length; i++)
        {
            var p = Axes(surface.Points[i]) * (TacticsPoint.Metres / TacticsSilhouette.Scale);
            var uv = surface.Uvs[i];
            Fabric.Point(p, Axes(surface.Normals[i]), new(uv.X, uv.Y), 0);
        }
        // Surface nets use outward cross products. Godot fronts wind clockwise.
        for (var i = 0; i < surface.Order.Length; i += 3)
            Fabric.Triangle(surface.Order[i], surface.Order[i + 2], surface.Order[i + 1]);
    }

    internal static Vector3 Axes(V p) => new((p.X + p.Y) * .70710678f, p.Z, (p.X - p.Y) * .70710678f);

    internal static Basis Quarter(int quarter) => quarter switch
    {
        0 => Basis.Identity,
        1 => new(Vector3.Back, Vector3.Up, Vector3.Left),
        2 => new(Vector3.Left, Vector3.Up, Vector3.Forward),
        3 => new(Vector3.Forward, Vector3.Up, Vector3.Right),
        _ => throw new ArgumentOutOfRangeException(nameof(quarter))
    };

    internal void Place(TacticsPlacement item, string name)
    {
        var (a, b) = (item.From, item.To);
        var foot = TacticsWorldShape.Metres((a.X + b.X) * .5f, a.Y, (a.Z + b.Z) * .5f);
        Places.Add((item, new(Quarter(TacticsSculpture.TurnOf(name)), foot)));
    }

    internal static Dictionary<int, TacticsCarvedObject> Read(TacticsInstall install, TacticsMap map, IReadOnlyDictionary<int, object?> recipes,
        IReadOnlyDictionary<int, TacticsTile> tiles)
    {
        var groups = recipes.Where(e => e.Value is null && tiles.ContainsKey(e.Key) && TacticsSculpture.TurnOf(map.Names[e.Key]) >= 0)
            .GroupBy(e => map.Names[e.Key][..^6].Replace('\\', '/'), StringComparer.OrdinalIgnoreCase).ToArray();
        var shapes = new TacticsCarvedObject?[groups.Length];
        Parallel.For(0, groups.Length, new ParallelOptions { MaxDegreeOfParallelism = 4 }, index =>
        {
            var group = groups[index];
            var reference = map.Names[group.First().Key];
            var views = TacticsSculpture.Read(install, reference);
            if (TacticsSculpture.Carve(views) is { Supported: true } made)
                shapes[index] = new(reference, made);
        });
        var answer = new Dictionary<int, TacticsCarvedObject>();
        for (var i = 0; i < groups.Length; i++)
            if (shapes[i] is { } shape)
                foreach (var item in groups[i])
                    if (shape.Turns.Contains(TacticsSculpture.TurnOf(map.Names[item.Key]))) answer.Add(item.Key, shape);
        return answer;
    }
}
