using System.Threading.Channels;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// The land beyond the full world. Whoever arrives sees all of it at once, coarse towards the horizon. The finest tiles of the
/// whole world then follow, nearest first, and stay: from there on nothing out there changes however far one goes.
/// </summary>
internal sealed partial class RuntimeNativeExteriorLod : Node3D
{
    private sealed record Built(FalloutLodBlock Block, NativeLodTile Tile, IReadOnlyList<(string Path, Exception Error)> Faults);

    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _source = null!;
    private FalloutExteriorLod _catalog = null!;
    private (string World, IReadOnlyList<string> Files) _shipped;
    private Func<bool> _inRuins = () => false;
    private RuntimeNativeExteriorStandIns? _standIns;
    private NativeFarGround _ground = null!;
    private FalloutFormKey _world;
    private float _units;
    private bool _farObjects, _loading;

    private readonly Dictionary<FalloutLodBlock, NativeLodTile> _tiles = [];
    private readonly HashSet<FalloutLodBlock> _failed = [];
    private readonly Dictionary<string, string> _errors = [];
    private readonly List<NativeLodTile.Part> _fading = [];
    private IReadOnlyList<FalloutLodBlock>? _wanted;
    private bool _landWhole, _thingsWhole;

    private Task? _read;
    private ChannelReader<Built>? _arrived;
    private readonly CancellationTokenSource _cancellation = new();
    private readonly NativePublicationTiming _uploadTiming = new();

    private readonly NativeExteriorDetailBlend.Reach _reach = new();
    private ImageTexture? _cells;
    private Vector4 _cellBounds;
    private int _cellRadius;

    private bool Reading => _read is not null || _arrived is not null;
    internal object State => new
    {
        sourceTiles = _catalog.Blocks.Count,
        loadedTiles = _tiles.Count,
        wantedTiles = _wanted?.Count ?? 0,
        failedTiles = _failed.Count,
        finest = ReferenceEquals(_wanted, _catalog.Finest) && !Reading,
        landWhole = _landWhole,
        thingsWhole = _thingsWhole,
        reading = Reading,
        standIns = _standIns?.State,
        errors = _errors.ToArray(),
        maximumUploadMilliseconds = _uploadTiming.MaximumStepMilliseconds,
        maximumUploadSource = _uploadTiming.MaximumStepSource
    };

    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutExteriorGridScene grid, float units,
        Func<FalloutPlacedReference, bool>? enabled = null, Func<bool>? inRuins = null)
    {
        _source = source; _units = units; _records = records;
        _world = grid.Scene.Cell.Worldspace ?? throw new InvalidDataException("Exterior LOD has no worldspace.");
        var (shown, worldName) = FalloutExteriorLod.Shown(records, _world);
        _ground = new(records, source, shown, units);
        _shipped = (worldName, source.ResourcePathsUnder($"meshes/landscape/lod/{worldName}")); _inRuins = inRuins ?? _inRuins;
        _catalog = new(_shipped.World, _shipped.Files, _inRuins());
        Name = "OwnedExteriorLod";
        _farObjects = _catalog.Blocks.Any(block => block.Objects is not null);
        if (enabled is null) return;
        _standIns = new(); _standIns.Configure(records, source, _world, grid.PersistentCell, units, grid.Radius, _farObjects, enabled); AddChild(_standIns);
    }

    /// <summary>Tells the distant land where the full world stands, so that it gives way there and nowhere else.</summary>
    internal void SetDetailGrid(FalloutExteriorGridScene grid)
    {
        _cellRadius = grid.Radius;
        var cells = grid.Cells.Select(cell => cell.Coordinates ?? throw new InvalidDataException("LOD near grid is not spatial.")).ToArray();
        int west = cells.Min(cell => cell.X), east = cells.Max(cell => cell.X), south = cells.Min(cell => cell.Y), north = cells.Max(cell => cell.Y);
        using var image = Image.CreateEmpty(east - west + 1, north - south + 1, false, Image.Format.R8);
        foreach (var cell in cells) image.SetPixel(cell.X - west, north - cell.Y, Colors.White);
        if (_cells is { } standing && standing.GetSize() == image.GetSize()) standing.Update(image);
        else _cells = ImageTexture.CreateFromImage(image);
        _cellBounds = new Vector4(west, -(north + 1), east + 1, -south) * 4096 * _units;
        RenderingServer.GlobalShaderParameterSet("opennv_detail_cells", _cells);
        RenderingServer.GlobalShaderParameterSet("opennv_detail_bounds", _cellBounds);
        NativeExteriorDetailBlend.LoadedLand = _cellBounds;
    }

    /// <summary>Loads the first view of the whole world behind the loading screen, where a frame may take as long as it likes.</summary>
    internal async Task PrepareInitialSelection(Vector3 viewPosition)
    {
        if (!GetTree().Paused || CanProcess() || !viewPosition.IsFinite())
            throw new InvalidOperationException("Initial distant-world preparation requires the loading pause and finite destination view.");
        _loading = NativePublicationBudget.Loading = true;
        try
        {
            Advance(viewPosition, 0);
            while (Reading && !(_landWhole && _thingsWhole) || _standIns is { Busy: true })
            {
                _cancellation.Token.ThrowIfCancellationRequested();
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                Advance(viewPosition, 0);
            }
        }
        finally { _loading = NativePublicationBudget.Loading = false; }
        if (_wanted is { Count: not 0 } && _tiles.Count == 0)
            throw new InvalidDataException("The selected distant world has no admitted geometry; see its source failures.");
        GD.Print($"OPENNV_NATIVE_LOD_PREPARED tiles={_tiles.Count} failed={_failed.Count} landWhole={_landWhole} thingsWhole={_thingsWhole} " +
            $"sourceFailures={_errors.Count} parity=unverified standIns={System.Text.Json.JsonSerializer.Serialize(_standIns?.State)}");
    }

    // The land is kept while the player is indoors, and comes back into another scene.
    public override void _EnterTree()
    {
        foreach (var tile in _tiles.Values) tile.MeetRays();
    }

    public override void _Process(double delta)
    {
        if (GetViewport().GetCamera3D() is not { } camera) return;
        camera.Far = Math.Max(camera.Far, _catalog.Span * _units);
        Advance(camera.GlobalPosition, (float)delta);
    }

    private void Advance(Vector3 eye, float delta)
    {
        var edge = Math.Min(Math.Min(eye.X - _cellBounds.X, _cellBounds.Z - eye.X), Math.Min(eye.Z - _cellBounds.Y, _cellBounds.W - eye.Z));
        _reach.Publish(eye, 4096 * _units, _cellRadius, edge, _landWhole, _thingsWhole, _farObjects, delta, _loading || FreeFlight.Settling);
        // One change of tiles comes to its end before the next begins. What is shown stays whole all the while.
        if (_fading.Count != 0 && _fading.RemoveAll(part => part.Advance(delta)) != 0 && _fading.Count == 0) ShowBest();
        if (_read is { IsCompleted: true } read)
        {
            _read = null;
            if (read.Exception is { } failure) Report("source-read", failure.GetBaseException());
        }
        var waiting = _arrived is { Count: not 0 };
        NativePublicationBudget.SetPending(true, waiting || _standIns is { Uploading: true });
        if (!waiting || (Engine.GetProcessFrames() & 2) != 0) _standIns?.Advance(eye, delta, _loading);
        if (_arrived is { } arrived) Publish(arrived);
        if (Reading) return;
        if (_catalog.InRuins != _inRuins()) { _catalog = new(_shipped.World, _shipped.Files, !_catalog.InRuins); Want(_catalog.Finest, eye); }
        else if (_wanted is null) Want(_catalog.FirstView(eye.X / _units, -eye.Z / _units), eye);
        else if (!_loading && !ReferenceEquals(_wanted, _catalog.Finest)) Want(_catalog.Finest, eye);
    }

    private void Want(IReadOnlyList<FalloutLodBlock> wanted, Vector3 eye)
    {
        _wanted = wanted;
        FalloutLodBlock[] missing = [.. wanted.Where(block => !_tiles.ContainsKey(block) && !_failed.Contains(block))
            .OrderBy(block => block.Distance(eye.X / _units, -eye.Z / _units))];
        // What stands now stays until something better has come.
        if (missing.Length == 0) ShowBest(); else Read(missing);
    }

    // Tiles are read and built on the workers; the game itself only hangs up what is finished. Only so many wait in line,
    // so that a fast disk does not fill the memory with tiles that nobody has had time to take.
    private void Read(FalloutLodBlock[] blocks)
    {
        var line = Channel.CreateBounded<Built>(FalloutContentWorkers.Concurrency * 2);
        var cancellation = _cancellation.Token;
        _arrived = line.Reader;
        _read = Task.Run(async () =>
        {
            try
            {
                await Parallel.ForEachAsync(blocks, new ParallelOptions
                { MaxDegreeOfParallelism = FalloutContentWorkers.Concurrency, CancellationToken = cancellation }, async (block, token) =>
                {
                    var built = await FalloutContentWorkers.Run(() => Build(block), token);
                    try { await line.Writer.WriteAsync(built, token); }
                    catch (OperationCanceledException) { built.Tile.Root.Free(); throw; }
                });
            }
            catch (OperationCanceledException) when (cancellation.IsCancellationRequested) { }
            finally { line.Writer.TryComplete(); }
        }, CancellationToken.None);
    }

    private Built Build(FalloutLodBlock block)
    {
        var root = new Node3D { Name = $"LOD_{block.Level}_{block.X}_{block.Y}" };
        var faults = new List<(string, Exception)>();
        try { return new(block, new(root, Part(block.Terrain, shipped => _ground.Paint(block, shipped, _cancellation.Token)), Part(block.Objects, null)), faults); }
        catch { root.Free(); throw; }

        Node3D? Part(string? path, Func<Action<ShaderMaterial>, ShaderMaterial?>? paint)
        {
            if (path is null) return null;
            try
            {
                var built = BuildPart(path, paint, faults);
                root.AddChild(built);
                return built;
            }
            catch (Exception error) when (error is not System.OperationCanceledException) { faults.Add((path, error)); return null; }
        }
    }

    // What has a painter is land; the rest are the things that stand on it.
    private Node3D BuildPart(string path, Func<Action<ShaderMaterial>, ShaderMaterial?>? paint, List<(string, Exception)> faults)
    {
        if (!_source.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException(path);
        var source = FalloutNifFile.Read(bytes); var waters = new List<MeshInstance3D>();
        var built = RuntimeNativeNifMeshBuilder.Build(source, _units, contentSource: _source, farGround: paint, unboundPropertyFreeLod: paint is null ? null : geometry =>
        {
            if (FarWater(source, geometry) is { } sheet) waters.Add(sheet);
            else faults.Add(($"{path}#geometry{geometry.Block.Index}", new NotSupportedException("Distant geometry without a look of its own is neither land nor water; it is not drawn.")));
        }).Root;
        foreach (var sheet in waters) built.AddChild(sheet);
        foreach (var mesh in built.FindChildren("*", "", true, false).OfType<MeshInstance3D>()) mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        built.Visible = false;
        return built;
    }

    private void Publish(ChannelReader<Built> arrived)
    {
        var published = false;
        while ((arrived.Count != 0 || _ground.Uploading) && NativePublicationBudget.TryBegin(true, out var started))
        {
            // What a tile is painted with was asked for before the tile was finished, so once nothing waits all of it is there.
            if (_ground.Uploading) { _ground.Advance(); NativePublicationBudget.Complete(started); continue; }
            if (!arrived.TryRead(out var built)) { NativePublicationBudget.Complete(started); break; }
            var (block, tile, faults) = built;
            foreach (var (path, error) in faults) Report(path, error);
            if (tile.Land.Loaded || tile.Things.Loaded)
            {
                foreach (var painted in tile.Land.Painted) _ground.Hang(painted);
                AddChild(tile.Root);
                tile.MeetRays();
                _tiles.Add(block, tile);
            }
            else { _failed.Add(block); tile.Root.Free(); }
            published = true;
            _uploadTiming.RecordStep(block.Terrain, NativePublicationBudget.Complete(started), faulted: false);
        }
        if (arrived.Count == 0 && _read is null) _arrived = null;
        if (published) ShowBest();
    }

    // The second and third shapes of a far tile carry no look of their own: they are the land's far water.
    private MeshInstance3D? FarWater(FalloutNifFile source, FalloutNifGeometry geometry)
    {
        if (RuntimeNativeNifMeshBuilder.TerrainStreamRoles(source).GetValueOrDefault(geometry.Block.Index) is not
            (RuntimeNativeNifMeshBuilder.TerrainStreamRole.OrdinaryWater or RuntimeNativeNifMeshBuilder.TerrainStreamRole.ReflectiveWater) ||
            RuntimeNativeWater.Shape(source, geometry, _units) is not { } shape) return null;
        // A reflecting river was already lifted out of its tile when it was written, so it carries the tile's place itself.
        var root = source.ReadNode(source.Roots[0]); var place = RuntimeNativeWater.Local(geometry.Transform, _units);
        if (geometry.Transform.Translation != root.Transform.Translation) place = RuntimeNativeWater.Local(root.Transform, _units) * place;
        return new MeshInstance3D
        {
            Name = $"Water_{geometry.Block.Index}",
            Mesh = shape,
            Transform = place,
            MaterialOverride = NativeWaterMaterial.For(_records, _source, FalloutWaterLook.FarAway(_records, _world), _units, true)
        };
    }

    /// <summary>Shows the best tiles there are of what is wanted, and lets go of those that finer ones have replaced.</summary>
    private void ShowBest()
    {
        if (_fading.Count != 0 || _wanted is not { } wanted) return;
        var land = _catalog.Cover(wanted, block => _tiles.TryGetValue(block, out var tile) && tile.Land.Loaded);
        var things = _catalog.Cover(wanted, block => _tiles.TryGetValue(block, out var tile) && (tile.Things.Loaded || block.Objects is null));
        (_landWhole, _thingsWhole) = (land.Whole, things.Whole);
        var shownLand = land.Tiles.ToHashSet(); var shownThings = things.Tiles.ToHashSet();
        foreach (var (block, tile) in _tiles)
        {
            if (tile.Land.Want(shownLand.Contains(block), _loading)) _fading.Add(tile.Land);
            if (tile.Things.Want(shownThings.Contains(block), _loading)) _fading.Add(tile.Things);
        }
        var needed = wanted.ToHashSet();
        foreach (var block in _tiles.Where(pair => !pair.Value.Shown && !needed.Contains(pair.Key)).Select(pair => pair.Key).ToArray())
        {
            _tiles.Remove(block, out var replaced);
            foreach (var painted in replaced!.Land.Painted) _ground.Forget(painted);
            replaced.Root.Free();
        }
    }

    public override void _ExitTree()
    {
        NativePublicationBudget.SetPending(true, false);
        _reach.Leave();
    }

    // Out of the tree this only waits to be wanted again; it ends when it is freed.
    public override void _Notification(int what)
    {
        if (what != NotificationPredelete) return;
        _ = StopReading();
        _ground?.Dispose();
    }

    internal Task StopSourceReads()
    {
        SetProcess(false);
        return StopReading();
    }

    private Task StopReading()
    {
        _cancellation.Cancel(); _standIns?.Stop();
        return Retire(_read ?? Task.CompletedTask, _arrived);

        // Finished tiles that were still waiting in line belong to nobody else.
        static async Task Retire(Task read, ChannelReader<Built>? line)
        {
            await read.ConfigureAwait(false);
            while (line?.TryRead(out var left) == true) left.Tile.Root.Free();
        }
    }

    private void Report(string path, Exception error)
    {
        if (_errors.TryGetValue(path, out var prior) && prior == error.Message) return;
        _errors[path] = error.Message;
        GD.PushError($"OPENNV_LOD_DIVERGENCE source={path}: {error.Message}");
    }
}
