using System.Threading.Channels;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// The land beyond the full world. The ground is there once and for all. Of what was shipped to stand on it whoever arrives sees all at once,
/// coarse towards the horizon; the finest tiles of the whole world then follow, nearest first, and stay.
/// </summary>
internal sealed partial class RuntimeNativeExteriorLod : Node3D
{
    private sealed record Built(FalloutLodBlock Block, NativeLodTile Tile, IReadOnlyList<(string Path, Exception Error)> Faults);

    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _source = null!;
    private FalloutExteriorLod _catalog = null!;
    private (string World, IReadOnlyList<string> Files) _shipped;
    private Func<bool> _inRuins = null!;
    private RuntimeNativeExteriorStandIns _standIns = null!;
    private NativeGround _ground = null!;
    /// <summary>What grows on the land.</summary>
    internal RuntimeNativeGrassOwner Grass { get; } = new();
    private FalloutFormKey _world;
    private float _units;
    private bool _loading;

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
    private (int X, int Y)[] _loadedCells = [];
    private Vector4 _loadedBounds;
    // The land goes along from place to place, and rays meet the same land everywhere.
    private readonly NativeRayWorld _rays = new();
    private int _cellRadius;

    private bool Reading => _read is not null || _arrived is not null;
    /// <summary>Whether everything stands, out to the horizon.</summary>
    internal RuntimeNativeExteriorStandIns StandIns => _standIns;
    internal bool Whole => _ground.Whole && !_standIns.Busy && !Grass.Busy;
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
        ground = _ground.State,
        standIns = _standIns.State,
        errors = _errors.ToArray(),
        maximumUploadMilliseconds = _uploadTiming.MaximumStepMilliseconds,
        maximumUploadSource = _uploadTiming.MaximumStepSource
    };

    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutExteriorGridScene grid, float units,
        Func<FalloutFormKey, bool, bool> stands, Func<FalloutFormKey, Func<float[]>> emittance,
        Func<FalloutPlacedReference, FalloutBaseObjectDefinition, Transform3D, RuntimeNativePlacedLight> light, Func<bool> inRuins)
    {
        _source = source;
        _units = units;
        _records = records;
        _world = grid.Scene.Cell.Worldspace ?? throw new InvalidDataException("Exterior LOD has no worldspace.");
        var (shown, worldName) = FalloutExteriorLod.Shown(records, _world);
        _ground = new();
        _ground.Configure(records, source, _world, shown, units, _rays);
        _shipped = (worldName, source.ResourcePathsUnder($"meshes/landscape/lod/{worldName}"));
        _inRuins = inRuins;
        _catalog = new(_shipped.World, _shipped.Files, _inRuins());
        Name = "OwnedExteriorLod";
        _standIns = new();
        _standIns.Configure(records, source, _world, ownHorizon: shown == _world, grid.PersistentCell, units, stands, emittance, light, _rays);
        Grass.Configure(source, records, _world, grid.PersistentCell, units);
        AddChild(_standIns);
        AddChild(_ground);
        AddChild(Grass);
    }

    /// <summary>Tells the distant land where the full world stands, so that it gives way there and nowhere else.</summary>
    internal void SetDetailGrid(FalloutExteriorGridScene grid)
    {
        _cellRadius = grid.Radius;
        _loadedCells = [.. grid.Cells.Select(cell => cell.Coordinates ?? throw new InvalidDataException("LOD near grid is not spatial."))];
        _loadedBounds = Bounds(_loadedCells).Place;
        MarkCells();
    }

    /// <summary>
    /// The full world is about to move on. What it leaves is cleared at once, so the distant view has to stand there in the same picture; what
    /// it comes to counts only once its scenery is up, which <see cref="SetDetailGrid"/> says.
    /// </summary>
    internal void LeaveDetailGrid(FalloutExteriorGridScene next)
    {
        var staying = next.Cells.Select(cell => cell.Coordinates).ToHashSet();
        _loadedCells = [.. _loadedCells.Where(cell => staying.Contains(cell))];
        _loadedBounds = _loadedCells.Length == 0 ? Vector4.Zero : Bounds(_loadedCells).Place;
        MarkCells();
    }

    // Tells the shipped distant land where the world has ground of its own, and where it merely has a cell loaded.
    private void MarkCells()
    {
        var (west, north, size, place) = Bounds([.. _ground.Extent, .. _loadedCells]);
        using var image = Image.CreateEmpty(size.X, size.Y, false, Image.Format.R8);
        foreach (var (x, y) in _loadedCells) image.SetPixel(x - west, north - y, Colors.Gray);
        foreach (var (x, y) in _ground.Known) image.SetPixel(x - west, north - y, Colors.White);
        if (_cells is { } standing && standing.GetSize() == image.GetSize()) standing.Update(image);
        else _cells = ImageTexture.CreateFromImage(image);
        RenderingServer.GlobalShaderParameterSet("opennv_detail_cells", _cells);
        RenderingServer.GlobalShaderParameterSet("opennv_detail_bounds", place);
    }

    private (int West, int North, Vector2I Size, Vector4 Place) Bounds(IReadOnlyCollection<(int X, int Y)> cells)
    {
        int west = cells.Min(cell => cell.X), east = cells.Max(cell => cell.X), south = cells.Min(cell => cell.Y), north = cells.Max(cell => cell.Y);
        return (west, north, new(east - west + 1, north - south + 1), new Vector4(west, -(north + 1), east + 1, -south) * 4096 * _units);
    }

    /// <summary>Loads the first view of the whole world behind the loading screen, where a frame may take as long as it likes.</summary>
    internal async Task PrepareInitialSelection(Vector3 viewPosition)
    {
        if (!GetTree().Paused || CanProcess() || !viewPosition.IsFinite())
            throw new InvalidOperationException("Initial distant-world preparation requires the loading pause and finite destination view.");
        _loading = NativePublicationBudget.Loading = true;
        // The loading screen covers the world on a flat screen, so there is no use in drawing it before it is whole. A headset shows both.
        var view = GetViewport();
        var drawn = !view.Disable3D;
        view.Disable3D |= !view.UseXR;
        try
        {
            Advance(viewPosition, 0);
            while (!_ground.Whole || Reading && !(_landWhole && _thingsWhole) || _standIns.Busy || Grass.Busy)
            {
                _cancellation.Token.ThrowIfCancellationRequested();
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                Advance(viewPosition, 0);
            }
        }
        finally
        {
            _loading = NativePublicationBudget.Loading = false;
            view.Disable3D = !drawn;
        }
        // The first pictures of a new world take the longest. They too belong behind the loading screen.
        for (var picture = 0; picture < 2; picture++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        if (_wanted is { Count: not 0 } && _tiles.Count == 0)
            throw new InvalidDataException("The selected distant world has no admitted geometry; see its source failures.");
        GD.Print($"OPENNV_NATIVE_LOD_PREPARED tiles={_tiles.Count} failed={_failed.Count} landWhole={_landWhole} thingsWhole={_thingsWhole} " +
            $"sourceFailures={_errors.Count} ground={System.Text.Json.JsonSerializer.Serialize(_ground.State)} parity=unverified standIns={System.Text.Json.JsonSerializer.Serialize(_standIns.State)}");
    }

    // The land is kept while the player is indoors, and comes back into another scene.
    public override void _EnterTree()
    {
        if (NativeRayScene.PlaceOf(this) is { } place) place.Land = _rays;
    }

    public override void _Process(double delta)
    {
        if (GetViewport().GetCamera3D() is not { } camera) return;
        camera.Far = Math.Max(camera.Far, Math.Max(_catalog.Span * _units, _ground.Span));
        Advance(camera.GlobalPosition, (float)delta);
    }

    private void Advance(Vector3 eye, float delta)
    {
        _reach.Publish(eye, 4096 * _units, _cellRadius, _loadedBounds, _landWhole, _standIns.Reach, delta, _loading || FreeFlight.Settling);
        if (_ground.Advance(eye)) MarkCells();
        // One change of tiles comes to its end before the next begins. What is shown stays whole all the while.
        if (_fading.Count != 0 && _fading.RemoveAll(part => part.Advance(delta)) != 0 && _fading.Count == 0) ShowBest();
        if (_read is { IsCompleted: true } read)
        {
            _read = null;
            if (read.Exception is { } failure) Report("source-read", failure.GetBaseException());
        }
        var waiting = _arrived is { Count: not 0 };
        NativePublicationBudget.SetPending(true, waiting);
        using (Diagnostics.RuntimeFrameWork.Measure(Diagnostics.RuntimeFrameWork.Owner.FarThings))
        {
            _standIns.Load();
            _standIns.Follow();
        }
        Grass.Advance(eye, delta, _loading || FreeFlight.Settling);
        if (_standIns.WholeHorizon) foreach (var tile in _tiles.Values) tile.Things.Want(false, atOnce: true);
        if (_arrived is { } arrived) Publish(arrived);
        if (Reading || !_ground.Whole) return;
        if (_catalog.InRuins != _inRuins())
        {
            _catalog = new(_shipped.World, _shipped.Files, !_catalog.InRuins);
            Want(_catalog.Finest, eye);
        }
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
                    catch (OperationCanceledException)
                    {
                        built.Tile.Root.Free();
                        throw;
                    }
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
        try
        {
            return new(block, new(root, Part(block.Terrain, land: true), !Cells(block).Any(_ground.Knows), Part(block.Objects, land: false)), faults);
        }
        catch
        {
            root.Free();
            throw;
        }

        Node3D? Part(string? path, bool land)
        {
            if (path is null) return null;
            try
            {
                var built = land && Cells(block).All(_ground.Knows) ? FarWaters(path) : BuildPart(path, land, faults);
                foreach (var mesh in built.GetChildren().OfType<MeshInstance3D>()) mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                built.Visible = false;
                root.AddChild(built);
                return built;
            }
            catch (Exception error) when (error is not System.OperationCanceledException)
            {
                faults.Add((path, error));
                return null;
            }
        }
    }

    private static IEnumerable<(int X, int Y)> Cells(FalloutLodBlock block) =>
        Enumerable.Range(0, block.Level * block.Level).Select(at => (block.X + at % block.Level, block.Y + at / block.Level));

    private FalloutNifFile Shape(string path) =>
        FalloutNifFile.Read(_source.TryRead(path, null, out var bytes, out _) ? bytes : throw new FileNotFoundException(path));

    // Where the world has ground of its own, only its waters are left to take from the shipped land.
    private Node3D FarWaters(string path)
    {
        var source = Shape(path);
        var waters = new Node3D();
        foreach (var index in RuntimeNativeNifMeshBuilder.TerrainStreamRoles(source).Keys)
            if (source.ReadObject(index) is FalloutNifGeometry geometry && FarWater(source, geometry) is { } sheet) waters.AddChild(sheet);
        return waters;
    }

    private Node3D BuildPart(string path, bool land, List<(string, Exception)> faults)
    {
        var source = Shape(path);
        var waters = new List<MeshInstance3D>();
        var built = RuntimeNativeNifMeshBuilder.Build(source, _units, contentSource: _source, unboundPropertyFreeLod: !land ? null : geometry =>
        {
            if (FarWater(source, geometry) is { } sheet) waters.Add(sheet);
            else faults.Add(($"{path}#geometry{geometry.Block.Index}", new NotSupportedException("Distant geometry without a look of its own is neither land nor water; it is not drawn.")));
        }).Root;
        foreach (var sheet in waters) built.AddChild(sheet);
        foreach (var mesh in built.FindChildren("*", "", true, false).OfType<MeshInstance3D>()) mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        return built;
    }

    private void Publish(ChannelReader<Built> arrived)
    {
        var published = false;
        while (arrived.Count != 0 && NativePublicationBudget.TryBegin(true, out var started))
        {
            if (!arrived.TryRead(out var built))
            {
                NativePublicationBudget.Complete(started);
                break;
            }
            var (block, tile, faults) = built;
            foreach (var (path, error) in faults) Report(path, error);
            if (tile.Land.Loaded || tile.Things.Loaded)
            {
                AddChild(tile.Root);
                tile.MeetRays();
                _tiles.Add(block, tile);
            }
            else
            {
                _failed.Add(block);
                tile.Root.Free();
            }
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
        var root = source.ReadNode(source.Roots[0]);
        var place = RuntimeNativeWater.Local(geometry.Transform, _units);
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
        var shownLand = land.Tiles.ToHashSet();
        var shownThings = things.Tiles.ToHashSet();
        foreach (var (block, tile) in _tiles)
        {
            if (tile.Land.Want(shownLand.Contains(block), _loading)) _fading.Add(tile.Land);
            if (tile.Things.Want(!_standIns.WholeHorizon && shownThings.Contains(block), _loading)) _fading.Add(tile.Things);
        }
        var needed = wanted.ToHashSet();
        foreach (var block in _tiles.Where(pair => !pair.Value.Shown && !needed.Contains(pair.Key)).Select(pair => pair.Key).ToArray())
        {
            _tiles.Remove(block, out var replaced);
            replaced!.Free();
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
        foreach (var tile in _tiles.Values)
        {
            tile.Land.LeaveRays();
            tile.Things.LeaveRays();
        }
        _rays.Retire();
        _ = StopReading();
    }

    internal Task StopSourceReads()
    {
        SetProcess(false);
        return StopReading();
    }

    private Task StopReading()
    {
        _cancellation.Cancel();
        _standIns?.Stop();
        return Task.WhenAll(_ground?.Stop() ?? Task.CompletedTask, Retire(_read ?? Task.CompletedTask, _arrived));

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
