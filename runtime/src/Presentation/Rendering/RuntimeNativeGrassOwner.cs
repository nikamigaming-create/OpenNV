using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.Content;
using NumericsVector3 = System.Numerics.Vector3;

namespace OpenNV.Runtime.Presentation.Rendering;

// Retains definitions only while the actual decoded LAND owner exists. Grass
// batches have their own source camera-distance/frustum admission, not a warm ring.
internal partial class RuntimeNativeGrassOwner : Node
{
    private sealed record SourceCell(RuntimeNativeLandscapeTransport Node, float Water, IReadOnlyList<FalloutGrassArea> Areas);
    private sealed record Growth(float Water, IReadOnlyList<FalloutGrassArea> Areas);
    private readonly Dictionary<FalloutFormKey, Task<Growth>> _growing = [];
    private sealed record LiveArea(FalloutFormKey Cell, byte Quadrant, RuntimeNativeGrassDraw Draw, int Count);
    private readonly Dictionary<(int X, int Y), SourceCell> _cells = [];
    private readonly Dictionary<(FalloutFormKey Grass, uint Area), LiveArea> _live = [];
    private readonly Dictionary<string, RuntimeNativeGrassModel> _models = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<FalloutFormKey, ShaderMaterial> _materials = [];
    private RuntimeLiveContentSource _content = null!;
    private FalloutPluginStack _records = null!;
    private FalloutInstallationSettings _ini = null!;
    private FalloutGrassSettings _settings = null!;
    private FalloutGrassAreas _areas = null!;
    private FalloutGrassPopulation _population = null!;
    private RuntimeNativeExteriorEnvironment _environment = null!;
    private Node3D _root = null!;
    private Shader _program = null!;
    private float _units, _maximumWind, _start, _fade, _minimumStart, _defaultFov;
    private NumericsVector3? _lastEye, _lastForward;
    private NativeXrFrustum? _lastStereo;
    private bool _dirty = true, _disposed;
    private (int X, int Y) _center;
    private int _radius, _deferred;
    internal string? Error { get; private set; }
    private RuntimeNativeGrassFrame? _lastFrame;
    private readonly HashSet<FalloutFormKey> _sampled = [];
    internal object State => new
    {
        error = Error,
        sourceCells = _cells.Count,
        residentCenter = new[] { _center.X, _center.Y },
        deferredCells = _deferred,
        batches = _live.Count,
        instances = _live.Values.Sum(value => value.Count),
        models = _models.Keys.ToArray(),
        grasses = _live.GroupBy(value => value.Key.Grass).Select(group => new
        {
            form = group.Key.ToString(),
            definition = group.First().Value.Draw.Source,
            batches = group.Count(),
            instances = group.Sum(value => value.Value.Count)
        }).ToArray(),
        frame = _lastFrame is not { } frame ? null : new
        {
            frame.GameHour,
            wind = new[] { frame.WindDirection.X, frame.WindDirection.Y, frame.WindMagnitude },
            ambient = new[] { frame.Ambient.X, frame.Ambient.Y, frame.Ambient.Z },
            diffuseDirection = new[] { frame.DiffuseDirection.X, frame.DiffuseDirection.Y, frame.DiffuseDirection.Z },
            diffuseColor = new[] { frame.DiffuseColor.X, frame.DiffuseColor.Y, frame.DiffuseColor.Z },
            frame.DirectionalScale,
            fog = new[] { frame.FogColor.X, frame.FogColor.Y, frame.FogColor.Z }
        }
    };

    internal void Configure(Node3D root, RuntimeLiveContentSource content, FalloutPluginStack records,
        RuntimeNativeExteriorEnvironment environment, float units)
    {
        _root = root; _content = content; _records = records; _environment = environment; _units = units;
        _ini = FalloutInstallationSettings.Read(content);
        _settings = FalloutGrassSettings.Read(_ini); _areas = new(records);
        var terrain = new FalloutGrassLandscape((x, y) => _cells.TryGetValue((x, y), out var cell) ? cell.Node.Source : null);
        _population = new(_settings, terrain);
        _maximumWind = Math.Max(MathF.Abs(_ini.Number("Grass", "fGrassWindMagnitudeMin")), MathF.Abs(_ini.Number("Grass", "fGrassWindMagnitudeMax")));
        _start = _ini.Number("Grass", "fGrassStartFadeDistance");
        _fade = _ini.Number("Grass", "fGrassFadeRange");
        _minimumStart = _ini.Number("Grass", "fGrassMinStartFadeDistance");
        _defaultFov = FalloutCameraProjection.Read(_ini).ReferenceHorizontalFovDegrees;
        _program = new() { Code = RuntimeNativeGrassShader.Code };
    }

    /// <summary>Works out, away from the game's own thread, what grows on land that will soon be resident.</summary>
    internal void Prepare(FalloutLandscapeTransport land) => _growing.TryAdd(land.ActiveCell, FalloutContentWorkers.Run(() => GrowthOf(land), CancellationToken.None));

    private Growth GrowthOf(FalloutLandscapeTransport land) =>
        new(FalloutGrassWater.Read(_records, FalloutCellSceneReader.ReadDefinition(_records, land.ActiveCell)), _areas.Build(land, _settings));

    internal void Register(IEnumerable<RuntimeNativeLandscapeTransport> nodes, (int X, int Y) center, int radius)
    {
        if (_center != center || _radius != radius)
        {
            _center = center; _radius = radius;
            _dirty = true;
        }
        foreach (var node in nodes)
        {
            var land = node.Source;
            if (_cells.TryGetValue(land.ActiveCoordinates, out var existing))
            {
                if (!ReferenceEquals(existing.Node, node)) throw new InvalidOperationException("Grass LAND coordinate has two live owners.");
                continue;
            }
            var growth = _growing.Remove(land.ActiveCell, out var prepared) ? prepared.GetAwaiter().GetResult() : GrowthOf(land);
            _cells.Add(land.ActiveCoordinates, new(node, growth.Water, growth.Areas));
            node.TreeExiting += () => RetireLand(node);
            _dirty = true;
        }
        // Land that was asked for but not entered after all.
        _growing.Clear();
    }

    private void RetireLand(RuntimeNativeLandscapeTransport node)
    {
        if (_disposed || !_cells.TryGetValue(node.Source.ActiveCoordinates, out var current) || !ReferenceEquals(current.Node, node)) return;
        RetireWhere(value => value.Cell == node.Source.ActiveCell);
        _cells.Remove(node.Source.ActiveCoordinates); _dirty = true;
    }

    public override void _Process(double delta)
    {
        using var frameWork = Diagnostics.RuntimeFrameWork.Measure(Diagnostics.RuntimeFrameWork.Owner.Grass);
        if (Error is not null || _disposed) return;
        try
        {
            if (!_ini.Boolean("Grass", "bDrawShaderGrass") || _start <= _minimumStart + .5f) return;
            var camera = GetViewport().GetCamera3D();
            if (camera is null) return;
            NativeXrFrustum? stereo = camera is XRCamera3D tracked ? NativeXrFrustum.Read(tracked) : null;
            if (_ini.Boolean("Grass", "bGrassPointLighting")) throw new NotSupportedException("Grass point-light shader inputs have no shared owner.");
            var position = camera.GlobalPosition / _units;
            var direction = -camera.GlobalBasis.Z;
            var eye = new NumericsVector3(position.X, -position.Z, position.Y);
            var forward = NumericsVector3.Normalize(new(direction.X, -direction.Z, direction.Y));
            // The display window has no bearing on the XR projections.
            var referenceFov = stereo.HasValue ? _defaultFov :
                new FalloutCameraProjection(camera.Fov, camera.Near / _units).ReferenceHorizontalFovDegrees;
            var view = new FalloutGrassVisibility.View(eye, forward, referenceFov,
                stereo.HasValue ? 1 : GetViewport().GetVisibleRect().Size.Aspect(),
                camera.Near / _units, camera.Far / _units, referenceFov / _defaultFov);
            if (_dirty || _lastEye is not { } previous ||
                _lastStereo != stereo || new NumericsVector3(eye.X - previous.X, eye.Y - previous.Y, 0).Length() > 64 ||
_unfinished)
            {
                var started = System.Diagnostics.Stopwatch.GetTimestamp();
                Update(view, stereo); _lastStereo = stereo; _lastEye = eye; _lastForward = forward; _dirty = false;
                SetMeta("opennv_grass_population_milliseconds", System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds);
            }
            var frame = _environment.GrassFrame(camera, _ini, _start, _fade);
            _lastFrame = frame;
            _sampled.Clear();
            foreach (var (key, live) in _live)
            {
                if (_sampled.Add(key.Grass)) live.Draw.Sample(frame);
                else live.Draw.Show();
                live.Draw.Grow((float)delta);
            }
        }
        catch (Exception error)
        {
            Error = error.Message; SetMeta("opennv_grass_error", Error);
            GD.PushError($"OPENNV_GRASS_DIVERGENCE {error}");
        }
    }

    private static readonly (int X, int Y)[] Around = [.. Enumerable.Range(0, 25).Select(index => (X: index / 5, Y: index % 5)).OrderBy(at => (at.X - 2) * (at.X - 2) + (at.Y - 2) * (at.Y - 2))];
    private bool _unfinished;

    private void Update(FalloutGrassVisibility.View view, NativeXrFrustum? stereo)
    {
        NumericsVector3 Source(Vector3 point) => new(point.X / _units, -point.Z / _units, point.Y / _units);
        bool Cell(FalloutLandscapeTransport land) => stereo is { } views ?
            FalloutGrassVisibility.CellAdmitted(land, Source(views.Left.Position), _start + _fade) ||
            FalloutGrassVisibility.CellAdmitted(land, Source(views.Right.Position), _start + _fade) :
            FalloutGrassVisibility.CellAdmitted(land, view.Eye, _start + _fade);
        // Grass stands all round the eye and not only where it looks: a turned head must not make any. What is past seeing goes a little later than it came.
        bool Quadrant(FalloutLandscapeTransport land, byte quadrant, float slack)
        {
            var (center, half) = FalloutGrassVisibility.QuadrantBounds(land, quadrant); var reach = _start + _fade + slack;
            bool Near(NumericsVector3 eye) { var (east, north) = (Math.Max(0, MathF.Abs(eye.X - center.X) - half.X), Math.Max(0, MathF.Abs(eye.Y - center.Y) - half.Y)); return east * east + north * north <= reach * reach; }
            return stereo is { } views ? Near(Source(views.Left.Position)) || Near(Source(views.Right.Position)) : Near(view.Eye);
        }
        // A few patches each frame, the nearest ones first.
        var began = System.Diagnostics.Stopwatch.GetTimestamp(); _unfinished = false;
        var centerX = FalloutGrassVisibility.CameraCell(view.Eye.X);
        var centerY = FalloutGrassVisibility.CameraCell(view.Eye.Y);
        _deferred = 0;
        var admitted = new HashSet<FalloutFormKey>();
        foreach (var (x, y) in Around)
        {
            if (!_cells.TryGetValue((centerX + x - 2, centerY + y - 2), out var cell)) continue;
            var land = cell.Node.Source;
            if (x is 0 or 4 || y is 0 or 4 || !Cell(land))
            { RetireWhere(value => value.Cell == land.ActiveCell); continue; }
            if (!FalloutGrassVisibility.HasSampleMargin(land.ActiveCoordinates, _center, _radius))
            {
                ++_deferred;
                continue;
            }
            admitted.Add(land.ActiveCell);
            for (byte quadrant = 0; quadrant < 4; quadrant++)
            {
                if (!Quadrant(land, quadrant, 128))
                { if (!Quadrant(land, quadrant, 1024)) RetireWhere(value => value.Cell == land.ActiveCell && value.Quadrant == quadrant); continue; }
                foreach (var area in cell.Areas.Where(area => area.Quadrant == quadrant))
                    foreach (var slot in area.Slots)
                    {
                        var key = (slot.Grass.Form, area.Key);
                        if (_live.ContainsKey(key)) continue;
                        if (System.Diagnostics.Stopwatch.GetElapsedTime(began).TotalMilliseconds > 1.5) { _unfinished = true; continue; }
                        var batch = _population.Prepare(land, area, slot, cell.Water);
                        if (batch.Instances.Length == 0) continue;
                        if (!_models.TryGetValue(slot.Grass.Model, out var model))
                            _models.Add(slot.Grass.Model, model = RuntimeNativeGrassModel.Read(_content, slot.Grass.Model));
                        if ((slot.Grass.Flags & 1) != 0 && !model.HasNormals)
                            throw new InvalidDataException($"GRAS {slot.Grass.Form} requires missing authored model normals.");
                        if (!_materials.TryGetValue(slot.Grass.Form, out var material))
                            _materials.Add(slot.Grass.Form, material = new() { Shader = _program });
                        _live.Add(key, new(land.ActiveCell, quadrant,
                            new(_root, _program, model, batch, _units, _maximumWind, material), batch.Instances.Length));
                    }
            }
        }
        // A large pan or a grid change can leave old batches entirely
        // outside the new camera loop, including cached inactive terrain.
        RetireWhere(value => !admitted.Contains(value.Cell));
    }

    private void RetireWhere(Func<LiveArea, bool> predicate)
    {
        foreach (var key in _live.Where(row => predicate(row.Value)).Select(row => row.Key).ToArray())
        { _live[key].Draw.Dispose(); _live.Remove(key); }
    }

    public override void _ExitTree()
    {
        if (_disposed) return;
        _disposed = true;
        foreach (var live in _live.Values) live.Draw.Dispose();
        _live.Clear(); _cells.Clear();
        foreach (var material in _materials.Values) { material.Shader = null; material.Dispose(); }
        foreach (var model in _models.Values) model.Dispose();
        _materials.Clear(); _models.Clear(); _program?.Dispose();
    }
}
