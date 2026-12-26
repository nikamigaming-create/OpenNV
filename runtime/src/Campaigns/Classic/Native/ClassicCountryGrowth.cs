using System.Collections.Concurrent;
using System.Diagnostics;
using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Everything that grows on the open land or lies about there. It is all planted before the land is first seen and stands there for good.
/// Only grass, of which there would be millions of tufts, is planted round whoever looks.
/// </summary>
internal sealed partial class ClassicCountryGrowth : Node3D
{
    /// <summary>All of one kind, planted bed by bed: a bed is a block of its squares, drawn in one go.</summary>
    private sealed class Stand(ClassicCountryKind kind, ClassicCountryModel model, int seed)
    {
        // A bed is drawn as a whole with as much detail as its nearest thing needs, so those of things with much detail are smaller. In metres.
        private const float SmallBed = 130, WideBed = 520;
        private const int MuchDetail = 2500;
        internal int Squares { get; } = Mathf.CeilToInt((model.Shape.GetFaces().Length < MuchDetail ? WideBed : SmallBed) / kind.Every);
        internal ClassicCountryKind Kind => kind;
        internal ClassicCountryModel Model => model;
        internal int Seed => seed;
        /// <summary>How wide a bed is, in cells of the map.</summary>
        internal float Wide => kind.Every * Squares / ClassicCountryMap.Metres;
        internal Dictionary<Vector2I, Bed> Beds { get; } = [];
        internal bool Grass => kind.Ground == ClassicCountryGround.Grass;
    }

    private sealed record Bed(MultiMeshInstance3D? Node, ClassicCountryPlant[] Plants);

    // Grass is gone at this many metres; each tuft goes at a distance of its own before that.
    internal const float GrassReach = 150;
    // The farthest anything solid reaches from the spot it stands on, in metres.
    private const float WidestSolid = 7;
    private const double MillisecondsAFrame = .5;

    private ClassicCountryMap _map = null!;
    private ClassicCountryPlanting _planting = null!;
    private readonly List<Stand> _stands = [];
    private readonly HashSet<(Stand, Vector2I)> _asked = [];
    private readonly ConcurrentQueue<(Stand Stand, Vector2I Bed, ClassicCountryPlant[] Plants)> _planted = new();
    private Vector2 _around = new(float.MinValue, 0);

    internal List<string> Missing { get; } = [];
    internal string Counts => string.Join("\n", _stands.Select(stand => $"{stand.Kind.Model.Split('/')[^1]} beds={stand.Beds.Count} things={stand.Beds.Values.Sum(bed => bed.Plants.Length)} corners={stand.Model.Shape.GetFaces().Length}"));

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets, IReadOnlyList<Vector2> boards)
    {
        Name = "ClassicCountryGrowth";
        _map = map;
        _planting = new(map, boards);
        for (var index = 0; index < ClassicCountryKind.All.Length; index++)
        {
            var kind = ClassicCountryKind.All[index];
            try { _stands.Add(new(kind, Model(kind, assets), index * 17 + 3)); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
            {
                Missing.Add(kind.Model + ": " + error.Message);
            }
        }
        foreach (var stand in _stands.Where(stand => !stand.Grass)) Ask(stand, Beds(stand, Vector2.Zero, new(map.Width, map.Height)));
        Finish();
    }

    private static ClassicCountryModel Model(ClassicCountryKind kind, ClassicOwnedWorldAssets assets)
    {
        var path = kind.Model.Contains('#') ? kind.Model + ".spt" : kind.Model.StartsWith("own:", StringComparison.Ordinal) ? kind.Model : $"meshes/{kind.Model}.nif";
        var parts = assets.Parts(path, plant: kind.Ground is ClassicCountryGround.Grass or ClassicCountryGround.Open && !kind.Rock);
        return new(kind.Rock ? ClassicRockShell.Close(parts) : parts);
    }

    /// <summary>The ground of a map is known now, and brush can grow where nobody built.</summary>
    internal void Yard(ClassicCountryPlace place, ClassicCountryYard yard)
    {
        if (_planting.Learn(place, yard)) Replant(place.At);
    }

    /// <summary>What a map covers has changed at a spot, so everything there and round it is planted anew.</summary>
    internal void Replant(Vector2 at)
    {
        var reach = Vector2.One * (new Vector2(ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong).Length() + 20) / ClassicCountryMap.Metres;
        foreach (var stand in _stands) Ask(stand, Beds(stand, at - reach, at + reach).Where(bed => !stand.Grass || stand.Beds.ContainsKey(bed)));
    }

    /// <summary>Brings the grass along with whoever looks at the land from a spot of the map.</summary>
    internal void Look(Vector2 at)
    {
        if (at.DistanceTo(_around) * ClassicCountryMap.Metres < 6) return;
        _around = at;
        const float reach = (GrassReach + 6) / ClassicCountryMap.Metres;
        foreach (var stand in _stands.Where(stand => stand.Grass))
        {
            var near = Beds(stand, at - Vector2.One * reach, at + Vector2.One * reach).Where(bed => at.DistanceTo(at.Clamp((Vector2)bed * stand.Wide, (Vector2)(bed + Vector2I.One) * stand.Wide)) < reach).ToHashSet();
            foreach (var bed in stand.Beds.Keys.Where(bed => !near.Contains(bed)).ToArray())
            {
                stand.Beds[bed].Node?.QueueFree();
                stand.Beds.Remove(bed);
            }
            Ask(stand, near.Where(bed => !stand.Beds.ContainsKey(bed)));
        }
    }

    private static IEnumerable<Vector2I> Beds(Stand stand, Vector2 from, Vector2 to)
    {
        Vector2I first = (Vector2I)(from / stand.Wide).Floor(), last = (Vector2I)(to / stand.Wide).Floor();
        for (var y = first.Y; y <= last.Y; y++) for (var x = first.X; x <= last.X; x++) yield return new(x, y);
    }

    private void Ask(Stand stand, IEnumerable<Vector2I> beds)
    {
        foreach (var bed in beds)
        {
            _asked.Add((stand, bed));
            Task.Run(() => _planted.Enqueue((stand, bed, Plant(stand, bed))));
        }
    }

    private ClassicCountryPlant[] Plant(Stand stand, Vector2I bed)
    {
        var plants = new List<ClassicCountryPlant>();
        for (var row = bed.Y * stand.Squares; row < (bed.Y + 1) * stand.Squares; row++)
            for (var column = bed.X * stand.Squares; column < (bed.X + 1) * stand.Squares; column++)
                if (_planting.In(column, row, stand.Kind, stand.Model, stand.Seed) is { } plant) plants.Add(plant);
        return [.. plants];
    }

    internal bool Settled => _asked.Count == 0;

    /// <summary>Puts up everything asked for at once, before the land is first seen.</summary>
    internal void Finish()
    {
        while (!Settled)
        {
            PutUp(double.PositiveInfinity);
            if (!Settled) Thread.Sleep(1);
        }
    }

    public override void _Process(double delta) => PutUp(MillisecondsAFrame);

    private void PutUp(double milliseconds)
    {
        var clock = Stopwatch.StartNew();
        while (clock.Elapsed.TotalMilliseconds < milliseconds && _planted.TryDequeue(out var planted))
        {
            var (stand, bed, plants) = planted;
            if (!_asked.Remove((stand, bed))) continue;
            if (stand.Beds.TryGetValue(bed, out var before)) before.Node?.QueueFree();
            var node = plants.Length == 0 ? null : Drawn(stand, plants);
            if (node is not null) AddChild(node);
            stand.Beds[bed] = new(node, plants);
        }
    }

    private static MultiMeshInstance3D Drawn(Stand stand, ClassicCountryPlant[] plants)
    {
        var places = new float[plants.Length * 12];
        for (var plant = 0; plant < plants.Length; plant++)
        {
            var place = plants[plant].Place;
            for (var row = 0; row < 3; row++)
            {
                var to = plant * 12 + row * 4;
                (places[to], places[to + 1], places[to + 2], places[to + 3]) = (place.Basis.X[row], place.Basis.Y[row], place.Basis.Z[row], place.Origin[row]);
            }
        }
        var crowd = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = stand.Model.Shape, InstanceCount = plants.Length, Buffer = places });
        return new()
        {
            Multimesh = crowd,
            Layers = ClassicWorldPreview.PresentationLayer,
            LodBias = stand.Kind.Most,
            CastShadow = stand.Grass ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On
        };
    }

    /// <summary>Whether something solid stands at a spot of the map, for somebody as wide as <c>girth</c> metres.</summary>
    internal bool Blocks(Vector2 at, float girth)
    {
        var round = Vector2.One * (WidestSolid + girth) / ClassicCountryMap.Metres;
        foreach (var stand in _stands.Where(stand => stand.Kind.Solid > 0))
            foreach (var bed in Beds(stand, at - round, at + round))
                if (stand.Beds.TryGetValue(bed, out var known) && known.Plants.Any(plant => plant.At.DistanceTo(at) * ClassicCountryMap.Metres < plant.Solid + girth)) return true;
        return false;
    }

    /// <summary>Everything bigger than grass: its model, the shape of that, and where it stands in the land.</summary>
    internal IEnumerable<(string Model, Mesh Shape, Transform3D Place)> Standing() =>
        from stand in _stands where !stand.Grass from bed in stand.Beds.Values from plant in bed.Plants select (stand.Kind.Model, (Mesh)stand.Model.Shape, plant.Place);
}
