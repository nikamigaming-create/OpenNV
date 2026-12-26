using System.Collections.Concurrent;
using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Diagnostics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// What grows on the land, all round the eye and far out. It is worked out one square of the land at a time and away from the game's own
/// thread, and does not wait for the square itself to be loaded. A square always grows the same tufts at the same places. With distance fewer
/// and fewer of them stand, one by one and each sinking slowly, so there is no edge where the grass ends.
/// </summary>
internal sealed partial class RuntimeNativeGrassOwner : Node3D
{
    // How many times farther than the installed settings have it end the grass thins out.
    private const float Farther = 6;
    // How far the eye moves before it is asked again which squares lie around it, and how much farther away one has to be to go than to come.
    private const float Step = 8, Lingers = 60;
    private const double PublishMilliseconds = 1;
    private const float Side = 4096;

    /// <summary>All tufts of one kind on one square, those that stand to the last at the front.</summary>
    private readonly record struct Tufts(FalloutGrassDefinition Grass, RuntimeNativeGrassModel Model, float[] Places, Aabb Bounds)
    {
        internal int Count => Places.Length / Numbers;
    }
    private sealed class Stand(MultiMeshInstance3D node, MultiMesh crowd, int count)
    {
        internal MultiMeshInstance3D Node { get; } = node;
        internal int Count { get; } = count;
        internal int Shown { get; private set; } = count;

        /// <summary>The card need not hear of tufts that nobody can see. A few more than needed do no harm, but asking for each one less would.</summary>
        internal void Show(float share)
        {
            var needed = (int)MathF.Ceiling(Count * share);
            if (needed <= Shown && needed > Shown * .85f) return;
            Shown = Math.Min(Count, needed + needed / 10);
            crowd.VisibleInstanceCount = Shown;
        }
    }
    private sealed class Square(Task<Tufts[]> growing)
    {
        internal Task<Tufts[]>? Growing { get; set; } = growing;
        internal List<Stand> Standing { get; } = [];
        internal float Grown { get; set; }
    }

    // Twelve numbers for a place that is not used, and four for the tuft itself.
    private const int Numbers = 16;
    private static readonly StringName Grown = "opennv_grass_grown", Count = "opennv_grass_count";

    private readonly Dictionary<(int X, int Y), Square> _squares = [];
    private readonly ConcurrentDictionary<(int X, int Y), Lazy<FalloutLandscapeTransport?>> _lands = [];
    private readonly ConcurrentDictionary<string, Lazy<RuntimeNativeGrassModel>> _models = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<FalloutFormKey, RuntimeNativeGrassLook> _looks = [];
    private readonly CancellationTokenSource _cancellation = new();
    private RuntimeLiveContentSource _content = null!;
    private FalloutPluginStack _records = null!;
    private FalloutInstallationSettings _ini = null!;
    private FalloutGrassSettings _settings = null!;
    private FalloutGrassAreas _areas = null!;
    private FalloutGrassPopulation _population = null!;
    private FalloutFormKey _world, _persistentCell;
    private FalloutLandscapeTexture _usual = null!;
    private float _units, _maximumWind, _whole;
    private Vector3? _lookedFrom;
    private RuntimeNativeGrassFrame? _lastFrame;

    /// <summary>What gives the grass its light, wind and haze. Another scene brings another one.</summary>
    internal RuntimeNativeExteriorEnvironment? Environment { get; set; }
    internal string? Error { get; private set; }
    /// <summary>Whether something that would be seen from here is still growing.</summary>
    internal bool Busy => _squares.Values.Any(square => square.Growing is not null);
    private float Ends => _whole * Farther;

    internal object State => new
    {
        error = Error,
        whole = _whole,
        ends = Ends,
        squares = _squares.Count,
        growing = _squares.Values.Count(square => square.Growing is not null),
        batches = _squares.Values.Sum(square => square.Standing.Count),
        instances = _squares.Values.Sum(square => square.Standing.Sum(stand => stand.Count)),
        shown = _squares.Values.Sum(square => square.Standing.Sum(stand => stand.Shown)),
        models = _models.Keys.Order().ToArray(),
        grasses = _looks.Keys.Select(form => form.ToString()).Order().ToArray(),
        frame = _lastFrame?.ToString()
    };

    internal void Configure(RuntimeLiveContentSource content, FalloutPluginStack records, FalloutFormKey world, FalloutFormKey persistentCell, float units)
    {
        (Name, _content, _records, _world, _persistentCell, _units) = ("Grass", content, records, world, persistentCell, units);
        _ini = FalloutInstallationSettings.Read(content);
        _usual = FalloutLandscapeTransportResolver.ReadDefaultTexture(_ini);
        _settings = FalloutGrassSettings.Read(_ini);
        _areas = new(records);
        _population = new(_settings, new((x, y) => LandAt((x, y))));
        _maximumWind = Math.Max(MathF.Abs(_ini.Number("Grass", "fGrassWindMagnitudeMin")), MathF.Abs(_ini.Number("Grass", "fGrassWindMagnitudeMax")));
        var start = _ini.Number("Grass", "fGrassStartFadeDistance");
        var wanted = _ini.Boolean("Grass", "bDrawShaderGrass") && start > _ini.Number("Grass", "fGrassMinStartFadeDistance") + .5f;
        if (wanted && _ini.Boolean("Grass", "bGrassPointLighting")) throw new NotSupportedException("Grass point-light shader inputs have no shared owner.");
        // The original measures along the ray and the depth together, which makes everything seem farther by the root of two.
        _whole = wanted ? start * units / MathF.Sqrt(2) : 0;
    }

    /// <summary>Goes on with what grows around an eye, as far as this frame has time for it.</summary>
    internal void Advance(Vector3 eye, float delta, bool loading)
    {
        if (_whole <= 0 || Error is not null) return;
        using var frameWork = RuntimeFrameWork.Measure(RuntimeFrameWork.Owner.Grass);
        try
        {
            if (_lookedFrom is not { } before || before.DistanceTo(eye) >= Step) LookAround(eye);
            Publish(loading);
            foreach (var square in _squares.Values) Grow(square, delta, loading);
            Light();
        }
        catch (Exception error)
        {
            Error = error.Message;
            GD.PushError($"OPENNV_GRASS_DIVERGENCE {error}");
        }
    }

    private void LookAround(Vector3 eye)
    {
        _lookedFrom = eye;
        foreach (var (at, _) in _squares.Where(pair => Away(pair.Key, eye) > Ends + Lingers).ToArray()) Leave(at);
        foreach (var at in _lands.Keys) if (Away(at, eye) > Ends + Lingers + Side * _units * 2) _lands.TryRemove(at, out _);
        var side = Side * _units;
        int x = (int)MathF.Floor(eye.X / side), y = (int)MathF.Floor(-eye.Z / side), reach = (int)MathF.Ceiling(Ends / side);
        var missing = from north in Enumerable.Range(y - reach, reach * 2 + 1)
                      from east in Enumerable.Range(x - reach, reach * 2 + 1)
                      let away = Away((east, north), eye)
                      where away <= Ends && !_squares.ContainsKey((east, north))
                      orderby away
                      select (east, north);
        foreach (var at in missing) _squares.Add(at, new(FalloutContentWorkers.Run(() => WhatGrows(at), _cancellation.Token)));
        foreach (var (at, square) in _squares) Thin(square, Away(at, eye));
    }

    /// <summary>How far a square is from the eye, seen from above.</summary>
    private float Away((int X, int Y) square, Vector3 eye)
    {
        var side = Side * _units;
        float west = square.X * side, north = -(square.Y + 1) * side;
        return new Vector2(eye.X - Math.Clamp(eye.X, west, west + side), eye.Z - Math.Clamp(eye.Z, north, north + side)).Length();
    }

    private FalloutLandscapeTransport? LandAt((int X, int Y) at) => _lands.GetOrAdd(at, key => new(() =>
        FalloutExteriorGrid.CellAt(_records, _world, key) is { } cell
            ? FalloutLandscapeTransportResolver.ResolveCell(_records, FalloutCellSceneReader.ReadDefinition(_records, cell), _persistentCell, _usual) : null)).Value;

    private RuntimeNativeGrassModel ModelOf(string path) => _models.GetOrAdd(path, key => new(() => RuntimeNativeGrassModel.Read(_content, key))).Value;

    private Tufts[] WhatGrows((int X, int Y) at)
    {
        if (LandAt(at) is not { } land) return [];
        var water = FalloutGrassWater.Read(_records, FalloutCellSceneReader.ReadDefinition(_records, land.ActiveCell));
        // The place alone decides what grows there, so whoever comes back finds it as it was.
        var seed = unchecked(at.X * 73856093 ^ at.Y * 19349663);
        var chance = new Random(seed);
        var draws = new FalloutSharedUnsignedRandom(() => (uint)seed | 1);
        return [.. from area in _areas.Build(land, _settings)
                   from slot in area.Slots
                   group _population.Prepare(land, area, slot, water, draws).Instances by slot.Grass into kind
                   let all = kind.SelectMany(instances => instances).ToArray()
                   where all.Length != 0
                   select Gathered(kind.Key, all)];

        Tufts Gathered(FalloutGrassDefinition grass, System.Numerics.Vector4[] tufts)
        {
            var model = ModelOf(grass.Model);
            if ((grass.Flags & 1) != 0 && !model.HasNormals) throw new InvalidDataException($"GRAS {grass.Form} requires missing authored model normals.");
            // Whoever stands farther back in the row goes first. The order must not follow the ground, or grass would thin out in stripes.
            chance.Shuffle(tufts);
            var places = new float[tufts.Length * Numbers];
            Aabb? bounds = null;
            for (var tuft = 0; tuft < tufts.Length; tuft++)
            {
                var numbers = places.AsSpan(tuft * Numbers, Numbers);
                var packed = tufts[tuft];
                numbers[0] = numbers[5] = numbers[10] = 1;
                (numbers[12], numbers[13], numbers[14], numbers[15]) = (packed.X, packed.Y, packed.Z, packed.W);
                var stands = new Vector3(packed.X, packed.Z, -packed.Y) * _units;
                bounds = bounds?.Expand(stands) ?? new(stands, Vector3.Zero);
            }
            // Up to twice as high as authored, by its own kind's chance, and half as high again far off.
            var spare = (model.Radius * RuntimeNativeGrassLook.Highest(Farther) * (1 + MathF.Abs(grass.HeightRange)) * 1.5f + _maximumWind * model.MaximumAlphaSquared) * _units;
            return new(grass, model, places, bounds!.Value.Grow(spare));
        }
    }

    // What has grown is put up a few squares at a time, all of a square at once.
    private void Publish(bool loading)
    {
        var started = Stopwatch.GetTimestamp();
        foreach (var (at, square) in _squares)
        {
            if (square.Growing is not { IsCompleted: true } grown) continue;
            square.Growing = null;
            foreach (var tufts in grown.GetAwaiter().GetResult()) square.Standing.Add(Put(tufts));
            Thin(square, Away(at, _lookedFrom!.Value));
            if (!loading && Stopwatch.GetElapsedTime(started).TotalMilliseconds > PublishMilliseconds) return;
        }
    }

    private Stand Put(Tufts tufts)
    {
        if (!_looks.TryGetValue(tufts.Grass.Form, out var look)) _looks.Add(tufts.Grass.Form, look = new(tufts.Grass, tufts.Model, _units, _maximumWind, _whole, Farther));
        var crowd = NativeHold.Keep(new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            UseCustomData = true,
            Mesh = tufts.Model.Mesh,
            InstanceCount = tufts.Count,
            CustomAabb = tufts.Bounds
        });
        RenderingServer.MultimeshSetBuffer(crowd.GetRid(), tufts.Places);
        var node = new MultiMeshInstance3D { Multimesh = crowd, MaterialOverride = look.Material, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
        node.SetInstanceShaderParameter(Count, (float)tufts.Count);
        AddChild(node);
        return new(node, crowd, tufts.Count);
    }

    private void Thin(Square square, float away)
    {
        var share = RuntimeNativeGrassLook.Share(away, _whole, Ends);
        foreach (var stand in square.Standing) stand.Show(share);
    }

    // Grass that is made within sight comes up out of nothing in a second instead of being there at once.
    private static void Grow(Square square, float seconds, bool atOnce)
    {
        if (square.Grown >= 1 || square.Growing is not null) return;
        square.Grown = atOnce ? 1 : Math.Min(1, square.Grown + Math.Min(seconds, .05f));
        foreach (var stand in square.Standing) stand.Node.SetInstanceShaderParameter(Grown, square.Grown);
    }

    private void Light()
    {
        if (Environment is not { } environment || !IsInstanceValid(environment) || GetViewport()?.GetCamera3D() is not { } camera) return;
        _lastFrame = environment.GrassFrame(camera, _ini);
        foreach (var look in _looks.Values) look.Sample(_lastFrame);
    }

    private void Leave((int X, int Y) at)
    {
        if (!_squares.Remove(at, out var square)) return;
        foreach (var stand in square.Standing) stand.Node.QueueFree();
    }

    public override void _Notification(int what)
    {
        if (what == NotificationPredelete) _cancellation.Cancel();
    }
}
