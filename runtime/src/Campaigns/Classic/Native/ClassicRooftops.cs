using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// What people put on a roof: the engines of the house, its water, an ear for the radio, and here and there somebody's bed or garden.
/// All of it follows from the roof alone, so a town seen from afar carries the same things as the town one walks into.
/// </summary>
internal sealed class ClassicRooftops(ClassicOwnedWorldAssets assets)
{
    /// <summary>One of the things: its model, how many squares of roof there are for each of it, and how many a roof takes at most.</summary>
    private sealed record Piece(string Model, float Squares, int Most);

    /// <summary>One thing where it stands.</summary>
    private readonly record struct Thing(string Model, Vector3 At, float Turn);

    // The largest come first, while there is room for them.
    private static readonly Dictionary<string, Piece[]> Kinds = new()
    {
        ["works"] =
        [
            new("architecture/wasteland/exteriorwatertank01", 60, 1), new("architecture/urban/ductkit/ductacunit03", 22, 4), new("architecture/urban/oldtown/antennaresidential01", 50, 1),
            new("clutter/satellitedish/satellitedish01", 70, 1), new("clutter/acunit", 13, 6), new("clutter/ventbox", 15, 5), new("clutter/nvvent01", 17, 5)
        ],
        ["homes"] = [new("architecture/urban/oldtown/antennaresidential02", 34, 1), new("architecture/urban/oldtown/antennaresidential03", 60, 1), new("clutter/acunit", 20, 3), new("clutter/nvvent01", 18, 3)]
    };

    // Who lives up there, once for each town: every scene around one spot, each thing so far east and south of it and turned so far.
    private static readonly (string Model, float East, float South, float Turn)[][] Dwellers =
    [
        // Somebody cannot sleep indoors since the war.
        [("furniture/bedmattress01static", 0, 0, .2f), ("clutter/graves/gravelantern", 1.05f, -.6f, 0), ("clutter/ashtray/ashtray01", .95f, -.1f, 1)],
        // The highest garden of the town, where nobody steals from it.
        [("clutter/makeshiftplanter01", -.9f, 0, .05f), ("clutter/makeshiftplanter02", .9f, .15f, -.1f), ("landscape/plants/maize_healthy01", -.9f, 0, .7f), ("landscape/plants/maize_withered", .9f, .15f, 2.1f)],
        // The best seat for the end of the day.
        [("clutter/umbrella", 0, 0, 0), ("clutter/gardengnome/gardengnome", 1.1f, .5f, -1.2f), ("clutter/ashtray/ashtray01", .5f, .7f, 0)]
    ];

    private readonly Dictionary<string, ClassicCountryModel?> _models = [];
    private readonly ClassicFinishes _finishes = new(assets, assets.Recipe.RoofFinishes);
    internal static ClassicRooftops For(ClassicOwnedWorldAssets assets) => assets.Rooftops ??= new(assets);

    // What the picture of a roof is made of says what stands on it. Tents, caves and vaults carry nothing.
    private string? Kind(string path) => _finishes.Of(path)?.Carries;

    /// <summary>Furnishes one roof. The first roof of a town that is large enough gets the first dweller, and so on.</summary>
    /// <param name="squares">The squares of the map the roof covers.</param>
    /// <param name="height">How high the roof lies.</param>
    /// <param name="path">The picture of the roof at a square.</param>
    /// <param name="dwellers">Counts who already lives on the roofs of the town.</param>
    internal IEnumerable<(ArrayMesh Shape, Transform3D[] Places)> Furnish(IReadOnlyCollection<int> squares, float height, Func<int, string> path, ref int dwellers)
    {
        if (squares.Count < 9 || Kind(path(squares.Min())) is not { } kind) return [];
        var roof = squares.ToHashSet();
        var taken = new List<(Vector3 At, float Half)>();
        var things = new List<Thing>();
        // Whoever walks along the edge has room, and nothing looks over it.
        bool Fits(Vector3 at, float half)
        {
            const float path = .7f;
            var reach = half + path;
            return taken.All(other => other.At.DistanceTo(at) > other.Half + half + .4f) && Corners(at, reach).All(corner => roof.Contains(ClassicHexGrid.FloorIndex(Fo1HexMath.NearestTile(corner))));
        }
        float Dice(int square, int number) => ClassicCountryMap.Hash(square, number, 977);
        var order = squares.OrderBy(square => Dice(square, 0)).ToArray();
        if (squares.Count >= 30 && dwellers < Dwellers.Length && order.Select(Fo1HexMath.FloorPatchCenter).Cast<Vector3?>().FirstOrDefault(at => Fits(at!.Value, 1.6f)) is { } home)
        {
            foreach (var (model, east, south, turn) in Dwellers[dwellers++]) things.Add(new(model, home + new Vector3(east, 0, south), turn));
            taken.Add((home, 1.6f));
        }
        for (var piece = 0; piece < Kinds[kind].Length; piece++)
        {
            var (name, each, most) = Kinds[kind][piece];
            if (Model(name) is not { } model) continue;
            var left = Math.Min(most, (int)(squares.Count / each + Dice(order[0], 40 + piece)));
            foreach (var square in order)
            {
                if (left == 0) break;
                var at = Fo1HexMath.FloorPatchCenter(square) + new Vector3(Dice(square, 60 + piece) - .5f, 0, Dice(square, 80 + piece) - .5f);
                if (!Fits(at, model.Half)) continue;
                // Square with the house, as builders set them.
                things.Add(new(name, at, MathF.PI / 2 * MathF.Floor(4 * Dice(square, 20 + piece))));
                taken.Add((at, model.Half));
                left--;
            }
        }
        return [.. things.GroupBy(thing => thing.Model).Where(row => Model(row.Key) is not null).Select(row => (Model(row.Key)!.Shape, row.Select(thing =>
            new Transform3D(new Basis(Vector3.Up, thing.Turn), thing.At + Vector3.Up * (height - Model(row.Key)!.Box.Position.Y))).ToArray()))];
    }

    private static IEnumerable<Vector3> Corners(Vector3 at, float reach)
    {
        for (var step = 0; step < 8; step++) yield return at + new Vector3(reach, 0, 0).Rotated(Vector3.Up, step * MathF.PI / 4);
    }

    private ClassicCountryModel? Model(string name)
    {
        if (_models.TryGetValue(name, out var known)) return known;
        try { return _models[name] = new(assets.Parts($"meshes/{name}.nif", plant: false)); }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
        {
            Console.WriteLine($"OPENNV_CLASSIC_ROOFTOP_MISSING {name}: {error.Message}");
            return _models[name] = null;
        }
    }

    /// <summary>All things of one kind on one roof, or on all roofs of a town.</summary>
    internal static MultiMeshInstance3D Stand(ArrayMesh shape, IReadOnlyList<Transform3D> places)
    {
        var instances = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = shape, InstanceCount = places.Count });
        for (var one = 0; one < places.Count; one++) instances.SetInstanceTransform(one, places[one]);
        return new() { Name = "Rooftop", Multimesh = instances, Layers = ClassicWorldPreview.ModelLayer };
    }
}
