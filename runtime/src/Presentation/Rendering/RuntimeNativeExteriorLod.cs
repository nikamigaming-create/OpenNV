using System.Diagnostics;
using System.Threading.Channels;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.Rendering;

internal partial class RuntimeNativeExteriorLod : Node3D
{
    private sealed record Tile(string? Path, FalloutNifFile? Source, long Bytes, Exception? Error);
    private sealed record Payload(FalloutLodBlock Block, Tile Terrain, Tile Objects);
    private sealed record Resident(Node3D Root, Node3D? Terrain, Node3D? Objects, ShaderMaterial[] Materials,
        long Bytes, bool TerrainComplete, bool ObjectsComplete, bool OrdinaryWaterComplete, bool ReflectiveWaterComplete,
        int MissingOrdinaryWaterGeometries, int MissingReflectiveWaterGeometries)
    {
        internal ulong LastUse;
        internal readonly Fade Land = new(Terrain, Of(Terrain, Materials)), Things = new(Objects, Of(Objects, Materials));
        private static ShaderMaterial[] Of(Node3D? part, ShaderMaterial[] all)
        {
            if (part is null) return [];
            var used = part.FindChildren("*", "", true, false).OfType<MeshInstance3D>().SelectMany(mesh =>
                Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(mesh.GetActiveMaterial)).OfType<ShaderMaterial>().ToHashSet();
            return [.. all.Where(used.Contains)];
        }
    }
    // One tile taking over from another draws exactly the grains the other has already given up.
    private sealed class Fade(Node3D? node, ShaderMaterial[] materials)
    {
        private float _share; private bool _wanted;
        internal bool Moving => node is not null && _share != (_wanted ? 1 : 0);
        internal void Want(bool wanted, bool atOnce)
        {
            if (node is null) return;
            _wanted = wanted; if (atOnce) { _share = wanted ? 1 : 0; Draw(); } else if (wanted && !node.Visible) Draw();
        }
        internal void Advance(float step) { if (!Moving) return; _share = Math.Clamp(_share + (_wanted ? step : -step), 0, 1); Draw(); }
        private void Draw()
        {
            node!.Visible = _share > 0 || _wanted;
            var shown = _wanted ? new Vector2(0, _share) : new Vector2(1 - _share, 1);
            foreach (var material in materials) material.SetShaderParameter("shown", shown);
        }
    }
    private const float FadeSeconds = .7f;
    private bool _loading;
    private readonly NativeExteriorDetailBlend.Reach _reach = new();
    private RuntimeNativeExteriorStandIns? _standIns;
    private bool _farObjects;
    private FalloutExteriorLod _catalog = null!;
    private RuntimeLiveContentSource _source = null!;
    private float _units;
    private readonly Dictionary<FalloutLodBlock, Resident> _cache = [];
    private readonly HashSet<FalloutLodBlock> _failed = [];
    private readonly Dictionary<string, string> _errors = [];
    private IReadOnlyList<FalloutLodBlock> _selected = [];
    private Task? _read;
    private CancellationTokenSource? _batchCancellation;
    private bool _selectionDirty;
    private Vector2 _forward;
    private ChannelReader<Payload>? _uploads;
    private IEnumerator<bool>? _upload;
    private string? _uploadSource;
    private readonly CancellationTokenSource _readCancellation = new();
    private ImageTexture _mask = null!;
    private Vector4 _detailBounds;
    private Vector3 _lastSelection = new(float.PositiveInfinity, 0, 0);
    private float _updateTime;
    private ulong _generation;
    private long _residentBytes;
    private int _detailRadius;
    private bool _completeTerrainCover, _completeObjectCover;
    private FalloutPluginStack _records = null!;
    private FalloutFormKey _world;
    private bool _completeOrdinaryWaterCover, _completeReflectiveWaterCover;
    private double _detailImageMilliseconds, _detailTextureMilliseconds, _detailBindingMilliseconds;
    private int _detailBoundMaterials;
    private bool _detailTextureReused;
    internal const long CacheBudgetBytes = 512L * 1024 * 1024;
    internal float ViewDistanceMeters => _catalog.LoadDistance * _units;
    internal object State => new
    {
        sourceBlocks = _catalog.Blocks.Count,
        residentBlocks = _cache.Count,
        selectedBlocks = _selected.Count,
        failedBlocks = _failed.Count,
        completeTerrainCover = _completeTerrainCover,
        completeObjectCover = _completeObjectCover,
        completeOrdinaryWaterSourceCover = _completeOrdinaryWaterCover,
        completeReflectiveWaterSourceCover = _completeReflectiveWaterCover,
        completeSourceDrawCover = _completeTerrainCover && _completeObjectCover &&
            _completeOrdinaryWaterCover && _completeReflectiveWaterCover,
        water = new
        {
            materialOwner = "unbound",
            admission = "unqualified",
            residentMissingOrdinaryGeometries = _cache.Values.Sum(value => value.MissingOrdinaryWaterGeometries),
            residentMissingReflectiveGeometries = _cache.Values.Sum(value => value.MissingReflectiveWaterGeometries)
        },
        detailGrid = new
        {
            imageMilliseconds = _detailImageMilliseconds,
            textureMilliseconds = _detailTextureMilliseconds,
            bindingMilliseconds = _detailBindingMilliseconds,
            boundMaterials = _detailBoundMaterials,
            textureReused = _detailTextureReused
        },
        standIns = _standIns?.State,
        residentBytes = _residentBytes,
        cacheBudgetBytes = CacheBudgetBytes,
        loading = _read is not null || _uploads is not null,
        pendingUploads = _uploads?.Count ?? 0,
        preparationWorkers = FalloutContentWorkers.Concurrency,
        preparedQueueLimit = FalloutContentWorkers.Concurrency * 2,
        errors = _errors.ToArray(),
        lastUploadMilliseconds = _uploadTiming.LastBatchMilliseconds,
        maximumUploadMilliseconds = _uploadTiming.MaximumBatchMilliseconds,
        maximumUploadSource = _uploadTiming.MaximumStepSource,
        lastUploadBatchMilliseconds = _uploadTiming.LastBatchMilliseconds,
        maximumUploadBatchMilliseconds = _uploadTiming.MaximumBatchMilliseconds,
        lastUploadStepMilliseconds = _uploadTiming.LastStepMilliseconds,
        lastUploadStepSource = _uploadTiming.LastStepSource,
        maximumUploadStepMilliseconds = _uploadTiming.MaximumStepMilliseconds,
        maximumUploadStepSource = _uploadTiming.MaximumStepSource,
        uploadSteps = _uploadTiming.Steps,
        faultedUploadSteps = _uploadTiming.FaultedSteps,
        uploadBatches = _uploadTiming.Batches
    };
    private readonly NativePublicationTiming _uploadTiming = new();

    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutExteriorGridScene grid, float units,
        Func<FalloutPlacedReference, bool>? enabled = null)
    {
        _source = source; _units = units; _records = records; _world = grid.Scene.Cell.Worldspace ?? default;
        var worldName = FalloutExteriorLod.WorldName(records, grid.Scene.Cell.Worldspace ??
            throw new InvalidDataException("Exterior LOD has no worldspace."));
        var settings = FalloutInstallationSettings.Read(source);
        _catalog = new(worldName, source.ResourcePathsUnder($"meshes/landscape/lod/{worldName}"),
            settings.Number("TerrainManager", "fBlockLoadDistance"), settings.Number("TerrainManager", "fSplitDistanceMult"),
            settings.Number("TerrainManager", "fBlockMorphDistanceMult"));
        Name = "OwnedExteriorLod";
        SetMeta("opennv_source_lod_world", worldName);
        SetMeta("opennv_lod_parity", "unverified-ordinary-transitions-texture-blends-and-pixels");
        _farObjects = _catalog.Blocks.Any(block => block.Objects is not null);
        SetDetailGrid(grid);
        if (enabled is null) return;
        _standIns = new(); _standIns.Configure(records, source, _world, grid.PersistentCell, units, grid.Radius, _farObjects, enabled); AddChild(_standIns);
    }

    internal void SetDetailGrid(FalloutExteriorGridScene grid)
    {
        var started = Stopwatch.GetTimestamp();
        _detailRadius = grid.Radius;
        var cells = grid.Cells.Select(cell => cell.Coordinates ?? throw new InvalidDataException("LOD near grid is not spatial.")).ToArray();
        var minX = cells.Min(cell => cell.X); var maxX = cells.Max(cell => cell.X);
        var minY = cells.Min(cell => cell.Y); var maxY = cells.Max(cell => cell.Y);
        using var image = Image.CreateEmpty(maxX - minX + 1, maxY - minY + 1, false, Image.Format.R8);
        image.Fill(Colors.Black);
        foreach (var cell in cells) image.SetPixel(cell.X - minX, maxY - cell.Y, Colors.White);
        var imageFinished = Stopwatch.GetTimestamp();
        var reuse = _mask is not null && GodotObject.IsInstanceValid(_mask) &&
            _mask.GetWidth() == image.GetWidth() && _mask.GetHeight() == image.GetHeight();
        if (reuse) _mask!.Update(image);
        else _mask = ImageTexture.CreateFromImage(image);
        var textureFinished = Stopwatch.GetTimestamp();
        _detailBounds = new(minX * 4096 * _units, -(maxY + 1) * 4096 * _units,
            (maxX + 1) * 4096 * _units, -minY * 4096 * _units);
        foreach (var resident in _cache.Values) BindDetail(resident.Materials, bindTexture: !reuse);
        _detailImageMilliseconds = Stopwatch.GetElapsedTime(started, imageFinished).TotalMilliseconds;
        _detailTextureMilliseconds = Stopwatch.GetElapsedTime(imageFinished, textureFinished).TotalMilliseconds;
        _detailBindingMilliseconds = Stopwatch.GetElapsedTime(textureFinished).TotalMilliseconds;
        _detailBoundMaterials = _cache.Values.Sum(resident => resident.Materials.Length);
        _detailTextureReused = reuse;
    }

    internal async Task PrepareInitialSelection(Vector3 viewPosition)
    {
        if (!GetTree().Paused || CanProcess() || !viewPosition.IsFinite())
            throw new InvalidOperationException("Initial distant-world preparation requires the loading pause and finite destination view.");
        // The ordinary process owner is paused with gameplay. Pump that same
        // bounded queue between loading frames before releasing player input.
        _updateTime = .05f;
        _loading = NativePublicationBudget.Loading = true;
        try
        {
            ProcessAt(viewPosition, 0);
            while (_read is not null || _uploads is not null || _standIns is { Busy: true })
            {
                _readCancellation.Token.ThrowIfCancellationRequested();
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                ProcessAt(viewPosition, 0);
            }
            ProcessAt(viewPosition, 0);
        }
        finally { _loading = NativePublicationBudget.Loading = false; }
        if (_selected.Count != 0 && _cache.Count == 0)
            throw new InvalidDataException("The selected distant world has no admitted geometry; see its source failures.");
        GD.Print($"OPENNV_NATIVE_LOD_PREPARED selected={_selected.Count} resident={_cache.Count} " +
            $"failed={_failed.Count} terrainCover={_completeTerrainCover} objectCover={_completeObjectCover} " +
            $"sourceFailures={_errors.Count} parity=unverified standIns={System.Text.Json.JsonSerializer.Serialize(_standIns?.State)}");
    }

    public override void _Process(double delta)
    {
        var camera = GetViewport().GetCamera3D();
        if (camera is null) return;
        camera.Far = Math.Max(camera.Far, ViewDistanceMeters);
        var direction = -camera.GlobalBasis.Z;
        _forward = new Vector2(direction.X, -direction.Z);
        ProcessAt(camera.GlobalPosition, delta);
    }

    private void ProcessAt(Vector3 position, double delta)
    {
        var edge = Math.Min(Math.Min(position.X - _detailBounds.X, _detailBounds.Z - position.X), Math.Min(position.Z - _detailBounds.Y, _detailBounds.W - position.Z));
        _reach.Publish(position, 4096 * _units, _detailRadius, edge, _completeTerrainCover, _completeObjectCover, _farObjects, (float)delta, _loading);
        var moving = false;
        foreach (var resident in _cache.Values)
            foreach (var fade in new[] { resident.Land, resident.Things })
                if (fade.Moving) { fade.Advance((float)delta / FadeSeconds); moving = true; }
        if (moving && !Fading) Commit();
        RenderingServer.GlobalShaderParameterSet("opennv_lod_camera_xz", new Vector2(position.X, position.Z));
        _updateTime += (float)delta;
        if (_updateTime >= .05f)
        {
            _updateTime = 0;
            if (position.DistanceSquaredTo(_lastSelection) >= 64)
            {
                _lastSelection = position;
                var selected = _catalog.Select(position.X / _units, -position.Z / _units);
                if (!_selected.SequenceEqual(selected))
                {
                    _selected = selected;
                    _selectionDirty = true;
                    // Stop obsolete preparation without waiting for it on the
                    // frame owner. Already admitted coverage remains usable.
                    _batchCancellation?.Cancel();
                    Commit();
                }
            }
        }
        if (_read is { IsCompleted: true } read)
        {
            _read = null;
            _batchCancellation?.Dispose(); _batchCancellation = null;
            try { read.GetAwaiter().GetResult(); }
            catch (Exception error) { Report("source-read", error); }
        }
        NativePublicationBudget.SetPending(true, _upload is not null || (_uploads?.Count ?? 0) != 0 || _standIns is { Uploading: true });
        if (_uploads is null || _uploads.Count == 0 && _upload is null || (Engine.GetProcessFrames() & 2) != 0) _standIns?.Advance(position, (float)delta, _loading);
        if (_uploads is { } uploads)
        {
            var started = Stopwatch.GetTimestamp();
            var changed = false;
            try
            {
                while ((_upload is not null || uploads.Count != 0) && NativePublicationBudget.TryBegin(true, out var operationStarted))
                {
                    if (_upload is null && uploads.TryRead(out var result) &&
                        _selected.Any(block => result.Block.Contains(block) || block.Contains(result.Block)))
                    {
                        _uploadSource = UploadSource(result);
                        _upload = Upload(result).GetEnumerator();
                    }
                    var faulted = true;
                    var advanced = false;
                    try
                    {
                        if (_upload is not null)
                        {
                            advanced = true;
                            if (!_upload.MoveNext()) { _upload.Dispose(); _upload = null; changed = true; }
                        }
                        faulted = false;
                    }
                    catch (Exception error)
                    { _upload?.Dispose(); _upload = null; Report("tile-publication", error); changed = true; }
                    finally
                    {
                        var elapsed = NativePublicationBudget.Complete(operationStarted);
                        if (advanced) _uploadTiming.RecordStep(_uploadSource!, elapsed, faulted);
                    }
                }
            }
            finally { _uploadTiming.RecordBatch(Stopwatch.GetElapsedTime(started).TotalMilliseconds); }
            if (changed) Commit();
            if (uploads.Count == 0 && _upload is null && _read is null) _uploads = null;
        }
        if (_read is not null || _uploads is not null || !_selectionDirty) return;
        _selectionDirty = false;
        var missing = _catalog.PreparationOrder(_selected, _cache.Keys.Concat(_failed).ToHashSet(), position.X / _units, -position.Z / _units, _forward.X, _forward.Y);
        if (missing.Count == 0) { Commit(); return; }
        // CPU reads/decompression stay off the render thread. Uploads retain
        // the preceding complete cover until the new selection is constructed.
        var output = Channel.CreateBounded<Payload>(new BoundedChannelOptions(FalloutContentWorkers.Concurrency * 2)
        { SingleReader = true, FullMode = BoundedChannelFullMode.Wait });
        _uploads = output.Reader;
        _batchCancellation = CancellationTokenSource.CreateLinkedTokenSource(_readCancellation.Token);
        var cancellation = _batchCancellation.Token;
        _read = Task.Run(async () =>
        {
            Tile Read(string? path)
            {
                if (path is null) return new(null, null, 0, null);
                byte[]? bytes = null;
                try
                {
                    if (!_source.TryRead(path, null, out bytes, out _)) throw new FileNotFoundException(path);
                    var nif = FalloutNifFile.Read(bytes);
                    RuntimeNativeNifMeshBuilder.PrepareStaticGeometry(nif, _units, cancellation);
                    foreach (var block in nif.Blocks)
                    {
                        cancellation.ThrowIfCancellationRequested();
                        if (block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
                        {
                            var geometry = nif.ReadGeometry(block.Index);
                            _ = nif.ReadMeshData(geometry.Data);
                        }
                        else if (block.TypeName == "BSShaderTextureSet")
                            foreach (var texture in ((FalloutNifShaderTextureSet)nif.ReadObject(block.Index)).Textures.Where(value => value.Length != 0))
                                _ = _source.TryRead(FalloutNifSurfaceInputs.TexturePath(texture), null, out _, out _);
                    }
                    return new(path, nif, bytes.Length, null);
                }
                catch (OperationCanceledException) when (cancellation.IsCancellationRequested) { throw; }
                catch (Exception error) { return new(path, null, bytes?.Length ?? 0, error); }
            }
            try
            {
                await Parallel.ForEachAsync(missing, new ParallelOptions
                { MaxDegreeOfParallelism = FalloutContentWorkers.Concurrency, CancellationToken = cancellation }, async (block, token) =>
                {
                    var result = await FalloutContentWorkers.Run(() => new Payload(block, Read(block.Terrain), Read(block.Objects)), token);
                    await output.Writer.WriteAsync(result, token);
                });
            }
            catch (OperationCanceledException) when (cancellation.IsCancellationRequested) { }
            finally { output.Writer.TryComplete(); }
        });
    }

    public override void _ExitTree()
    {
        NativePublicationBudget.SetPending(true, false);
        _reach.Leave();
        _readCancellation.Cancel();
        _upload?.Dispose(); _upload = null;
    }

    internal Task StopSourceReads()
    {
        NativePublicationBudget.SetPending(true, false);
        SetProcess(false);
        _readCancellation.Cancel(); _standIns?.Stop();
        _upload?.Dispose(); _upload = null;
        return _read ?? Task.CompletedTask;
    }

    private IEnumerable<bool> Upload(Payload payload)
    {
        var root = new Node3D { Name = $"LOD_{payload.Block.Level}_{payload.Block.X}_{payload.Block.Y}", Visible = false };
        var bytes = payload.Terrain.Bytes + payload.Objects.Bytes;
        var published = false;
        (Node3D? Root, bool Complete) terrain = (null, false), objects = (null, false);
        RuntimeNativeNifMeshBuilder.TerrainStreamCoverage? terrainCoverage = null;
        try
        {
            foreach (var (tile, isTerrain) in new[] { (payload.Terrain, true), (payload.Objects, false) })
            {
                if (tile.Error is { } failure) { Report(tile.Path!, failure); continue; }
                if (tile.Source is null) continue;
                var complete = true; var waters = new List<MeshInstance3D>();
                RuntimeNativeNifMeshBuilder.LodAssembly? assembly = null;
                try
                {
                    if (isTerrain) terrainCoverage = new(tile.Source);
                    Action<FalloutNifGeometry>? omitted = isTerrain ? geometry =>
                    {
                        if (FarWater(tile.Source, geometry) is { } sheet) { waters.Add(sheet); return; }
                        var coverage = terrainCoverage ?? throw new InvalidOperationException("Terrain source coverage is absent.");
                        var role = coverage.Omit(geometry.Block.Index);
                        complete = coverage.TerrainComplete;
                        Report($"{tile.Path}#geometry{geometry.Block.Index}",
                            new NotSupportedException($"Property-free LOD geometry role={role} requires its world material owner; this draw remains missing."));
                    }
                    : null;
                    assembly = new(tile.Source, _units, _source, omitted);
                }
                catch (Exception error) { Report(tile.Path!, error); }
                if (assembly is null) continue;
                using (assembly)
                {
                    var done = false;
                    var failed = false;
                    while (!done)
                    {
                        try { done = assembly.Advance(); }
                        catch (Exception error) { Report(tile.Path!, error); failed = true; break; }
                        yield return false;
                    }
                    if (failed) { foreach (var sheet in waters) sheet.Free(); continue; }
                    var model = assembly.Take();
                    if (model.Surfaces == 0 && waters.Count == 0) { model.Root.Free(); continue; }
                    foreach (var sheet in waters) model.Root.AddChild(sheet);
                    root.AddChild(model.Root); bytes += model.Vertices * 80L;
                    if (isTerrain) terrain = (model.Root, complete); else objects = (model.Root, complete);
                }
            }
            if (terrain.Root is null && objects.Root is null) { _failed.Add(payload.Block); yield break; }
            var meshes = root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().ToArray();
            var materials = meshes.SelectMany(mesh => Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(mesh.GetActiveMaterial))
                .OfType<ShaderMaterial>().Where(material => material.ResourceName is NativeNifLodMaterial.ResourceIdentity or NativeWaterMaterial.ResourceIdentity).Distinct().ToArray();
            foreach (var mesh in meshes) mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            var morphEnd = payload.Block.Level * 2 * 4096 * _catalog.SplitMultiplier * _units;
            foreach (var material in materials)
            {
                material.SetShaderParameter("morph_range", new Vector2(morphEnd * _catalog.MorphMultiplier, morphEnd));
                bytes += material.GetMeta("opennv_lod_texture_bytes", 0L).AsInt64();
            }
            BindDetail(materials);
            AddChild(root);
            GetParent().GetChildren().OfType<RuntimeNativeExteriorEnvironment>().SingleOrDefault()?.Register(root);
            _cache.Add(payload.Block, new(root, terrain.Root, objects.Root, materials, bytes, terrain.Complete, objects.Complete || payload.Block.Objects is null,
                terrain.Root is not null && terrainCoverage is { OrdinaryWaterComplete: true },
                terrain.Root is not null && terrainCoverage is { ReflectiveWaterComplete: true },
                terrainCoverage?.MissingOrdinaryWaterGeometries ?? 0, terrainCoverage?.MissingReflectiveWaterGeometries ?? 0));
            _residentBytes += bytes;
            published = true;
        }
        finally { if (!published) root.Free(); }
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

    private static string UploadSource(Payload payload) =>
        $"LOD:{payload.Block.Level}:{payload.Block.X}:{payload.Block.Y}:{payload.Terrain.Path}|{payload.Objects.Path}";

    private void BindDetail(IEnumerable<ShaderMaterial> materials, bool bindTexture = true)
    {
        foreach (var material in materials)
        {
            if (bindTexture) material.SetShaderParameter("detail_mask", _mask);
            material.SetShaderParameter("detail_bounds", _detailBounds);
            if (bindTexture) material.SetShaderParameter("detail_mask_enabled", true);
        }
    }

    private bool Fading => _cache.Values.Any(resident => resident.Land.Moving || resident.Things.Moving);

    private void Commit()
    {
        // One change of tiles is finished before the next begins; what is shown stays whole all the while.
        if (Fading) return;
        ++_generation;
        var completeTerrain = _cache.Where(pair => pair.Value.TerrainComplete).Select(pair => pair.Key).ToHashSet();
        var completeObjects = _cache.Where(pair => pair.Value.ObjectsComplete).Select(pair => pair.Key).ToHashSet();
        // A decoded root can still be missing source draws. Such a child must
        // not retire a complete ancestor. Retain partial source geometry where
        // no complete ancestor exists, with its original divergence still visible.
        var terrainCover = _catalog.ResidentCover(_selected, _cache.Where(pair => pair.Value.Terrain is not null &&
            (pair.Value.TerrainComplete || !completeTerrain.Any(parent => parent.Contains(pair.Key))))
            .Select(pair => pair.Key).ToHashSet()).ToHashSet();
        var objectCover = _catalog.ResidentCover(_selected, _cache.Where(pair => (pair.Value.Objects is not null || pair.Key.Objects is null) &&
            (pair.Value.ObjectsComplete || !completeObjects.Any(parent => parent.Contains(pair.Key))))
            .Select(pair => pair.Key).ToHashSet()).ToHashSet();
        _completeTerrainCover = _catalog.HasCompleteCover(_selected, completeTerrain);
        _completeObjectCover = _catalog.HasCompleteCover(_selected, completeObjects);
        // Water belongs to the source streams actually selected for terrain.
        // A cached coarse tile without water cannot certify a displayed finer
        // stream whose own water draw is still unbound.
        _completeOrdinaryWaterCover = _catalog.HasCompleteCover(_selected,
            terrainCover.Where(block => _cache[block].OrdinaryWaterComplete).ToHashSet());
        _completeReflectiveWaterCover = _catalog.HasCompleteCover(_selected,
            terrainCover.Where(block => _cache[block].ReflectiveWaterComplete).ToHashSet());
        foreach (var (block, resident) in _cache)
        {
            resident.Land.Want(terrainCover.Contains(block), _loading);
            resident.Things.Want(objectCover.Contains(block), _loading);
            resident.Root.Visible = resident.Land.Moving || resident.Things.Moving || terrainCover.Contains(block) || objectCover.Contains(block);
            if (resident.Root.Visible) resident.LastUse = _generation;
        }
        // A selected child is staged behind its coarse parent until every
        // sibling is available. Evicting that invisible child during the
        // upload batch starves refinement and can strand the coarse cover.
        var demanded = _selected.ToHashSet();
        foreach (var (block, resident) in _cache.Where(pair => !pair.Value.Root.Visible && !demanded.Contains(pair.Key))
            .OrderBy(pair => pair.Value.LastUse).ToArray())
        {
            if (_residentBytes <= CacheBudgetBytes) break;
            _cache.Remove(block); _residentBytes -= resident.Bytes; resident.Root.Free();
        }
        SetMeta("opennv_lod_resident_blocks", _cache.Count);
        SetMeta("opennv_lod_missing_blocks", _selected.Count(block => !_cache.ContainsKey(block)));
    }

    private void Report(string path, Exception error)
    {
        if (_errors.TryGetValue(path, out var prior) && prior == error.Message) return;
        _errors[path] = error.Message;
        GD.PushError($"OPENNV_LOD_DIVERGENCE source={path}: {error.Message}");
    }
}
