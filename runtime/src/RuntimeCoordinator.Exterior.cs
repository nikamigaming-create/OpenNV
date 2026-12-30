using Godot;
using OpenNV.Runtime.Diagnostics;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private FalloutExteriorGrid? _nativeExteriorGrid;
    private Node3D? _nativeStreamRoot;
    private sealed record PreparedExteriorGrid(FalloutExteriorGridScene Grid, IReadOnlyDictionary<FalloutFormKey, FalloutLandscapeTransport?> Landscapes,
        IReadOnlyDictionary<string, PreparedModel> Models);
    private Task<PreparedExteriorGrid>? _nativeGridRead;
    private readonly List<Task> _retiredGridReads = [];
    private CancellationTokenSource? _nativeGridReadCancellation;
    private FalloutExteriorGridScene? _nativeGridPending;
    private Queue<(string Source, Func<bool> Upload)>? _nativeGridUploads;
    private readonly List<RuntimeNativeLandscapeTransport> _nativeGridStagedLand = [];
    private readonly List<RuntimeNativeLandscapeTransportBuilder.Assembly> _nativeLandPreparations = [];
    private NativePlaceBuilds? _nativeGridBuilds;
    private readonly Dictionary<FalloutFormKey, Node3D> _nativeGridModels = [];
    private readonly Dictionary<FalloutFormKey, RuntimeNativeNpc> _nativeGridNpcModels = [];
    private readonly Dictionary<FalloutFormKey, RuntimeNativeCreature.Body> _nativeGridCreatureModels = [];
    private (int X, int Y)? _nativeGridFailed;
    private ulong _nativeGridProgressMilliseconds;
    private readonly NativePublicationTiming _nativeGridUploadTiming = new();
    private readonly NativePublicationTiming _nativePrototypeRetirementTiming = new();
    private double _nativeGridCommitMilliseconds;
    private IReadOnlyDictionary<string, double>? _nativeGridCommitPhases;
    private (int X, int Y)? _nativeGridTarget;
    private string? _nativeGridError;
    private readonly HashSet<(int X, int Y)> _nativeWalkableGrid = [];
    // Accepted source CELL residency belongs to the scene root, including CELLs
    // which intentionally have no LAND mesh. Pending roots/grids cannot replace it.
    private readonly ConditionalWeakTable<Node3D, FalloutCellDefinition[]> _nativeExteriorCells = new();
    private IReadOnlyList<FalloutCellDefinition> NativeExteriorCells(Node3D root) =>
        _nativeExteriorCells.TryGetValue(root, out var cells) ? cells :
            throw new InvalidOperationException("Exterior root has no accepted source CELL grid.");
    private void PublishNativeExteriorCells(SceneGraph.NativeCellRoot root, FalloutExteriorGridScene grid)
    {
        var cells = grid.Cells.ToArray();
        if (cells.Any(cell => cell.Coordinates is null || cell.Worldspace != grid.Scene.Cell.Worldspace))
            throw new InvalidDataException("Exterior residency has invalid source CELL identities.");
        _nativeExteriorCells.Remove(root);
        _nativeExteriorCells.Add(root, cells);
        RuntimeNativeWater.Lay(root, _nativePluginStack!, RuntimeLiveContentSource.Current!, cells, _configuration.World.GameUnitsToMeters);
    }
    private readonly Dictionary<FalloutFormKey, ulong> _nativeLandLastUse = [];
    private readonly Queue<HashSet<string>> _nativeRecentModelSets = [];
    private readonly NativePrototypeRetirement<RuntimeNativeNifPrototype> _nativePrototypeRetirements = new();
    private ulong _nativePrototypeRetirementFrame = ulong.MaxValue;
    private ulong _nativeGridGeneration;
    private (int X, int Y) NativeCellAt(Vector3 position)
    {
        var width = 4096 * _configuration.World.GameUnitsToMeters;
        return ((int)MathF.Floor(position.X / width), (int)MathF.Floor(-position.Z / width));
    }

    private bool NativeCollisionResident(Vector3 position)
    {
        if (_nativeDoorLoading || _nativeActiveCell is null || _nativeCurrentCellRoot is null) return false;
        if (_nativeActiveCell.Cell.Worldspace is null) return true;
        var width = 4096 * _configuration.World.GameUnitsToMeters;
        var radius = _nativePlayer?.PhysicalRadius ?? _configuration.Player.CapsuleRadiusMeters;
        for (var x = (int)MathF.Floor((position.X - radius) / width); x <= (int)MathF.Floor((position.X + radius) / width); x++)
            for (var y = (int)MathF.Floor((-position.Z - radius) / width); y <= (int)MathF.Floor((-position.Z + radius) / width); y++)
                if (!_nativeWalkableGrid.Contains((x, y))) return false;
        return true;
    }
    private object CaptureNativeStreamingState(Node[] cellNodes) => new
    {
        reading = _nativeGridRead is not null,
        uploadsRemaining = _nativeGridUploads?.Count ?? 0,
        residentCells = _nativeWalkableGrid.Count,
        warmReferences = _nativeReferencePresentation?.WarmNodeCount ?? 0,
        terrainCacheCells = cellNodes.Count(node => node is RuntimeNativeLandscapeTransport),
        target = _nativeGridTarget is { } target ? new[] { target.X, target.Y } : null,
        preparedAhead = _nativeGridUploads?.Count == 0 && _nativeGridPending is not null,
        lastUploadMilliseconds = _nativeGridUploadTiming.LastBatchMilliseconds,
        maximumUploadMilliseconds = _nativeGridUploadTiming.MaximumBatchMilliseconds,
        maximumUploadSource = _nativeGridUploadTiming.MaximumStepSource,
        lastUploadBatchMilliseconds = _nativeGridUploadTiming.LastBatchMilliseconds,
        maximumUploadBatchMilliseconds = _nativeGridUploadTiming.MaximumBatchMilliseconds,
        lastUploadStepMilliseconds = _nativeGridUploadTiming.LastStepMilliseconds,
        lastUploadStepSource = _nativeGridUploadTiming.LastStepSource,
        maximumUploadStepMilliseconds = _nativeGridUploadTiming.MaximumStepMilliseconds,
        maximumUploadStepSource = _nativeGridUploadTiming.MaximumStepSource,
        uploadSteps = _nativeGridUploadTiming.Steps,
        faultedUploadSteps = _nativeGridUploadTiming.FaultedSteps,
        uploadBatches = _nativeGridUploadTiming.Batches,
        preparedNpcBodies = _nativeGridNpcModels.Count,
        preparedCreatureBodies = _nativeGridCreatureModels.Count,
        pendingPrototypeRetirements = _nativePrototypeRetirements.Count,
        prototypeRetirementSteps = _nativePrototypeRetirementTiming.Steps,
        prototypeRetirementFaults = _nativePrototypeRetirementTiming.FaultedSteps,
        maximumPrototypeRetirementMilliseconds = _nativePrototypeRetirementTiming.MaximumStepMilliseconds,
        maximumPrototypeRetirementSource = _nativePrototypeRetirementTiming.MaximumStepSource,
        lastCommitMilliseconds = _nativeGridCommitMilliseconds,
        lastCommitPhasesMilliseconds = _nativeGridCommitPhases,
        error = _nativeGridError
    };

    // What the land coming in costs the frame it comes in on, by kind of thing; said once with each grid.
    private readonly Dictionary<string, (int Steps, double Milliseconds, double Longest)> _nativeUploadCosts = [];
    private void NoteUploadCost(string source, double milliseconds)
    {
        var kind = "land";
        if (_nativeGridPending is { } grid && _nativeGridBases.TryGetValue(source, out var form)) kind = form;
        var past = _nativeUploadCosts.GetValueOrDefault(kind);
        _nativeUploadCosts[kind] = (past.Steps + 1, past.Milliseconds + milliseconds, Math.Max(past.Longest, milliseconds));
    }
    private readonly Dictionary<string, string> _nativeGridBases = [];
    private ulong _nativeGridStagedAt, _nativeGridAskedAt;

    private void AdvanceNativeExteriorStreaming(double delta)
    {
        NativePublicationBudget.SetPending(false, false);
        if (_nativeStreamRoot is not null && _nativeStreamRoot != _nativeCurrentCellRoot)
        {
            RetireNativeGridPreparation();
            _nativeStreamRoot = null;
            _nativeGridFailed = null;
            _nativeLandLastUse.Clear();
            _nativeRecentModelSets.Clear();
        }
        if (_nativePlayer is not { } player || _nativeActiveCell?.Cell.Worldspace is not { } world ||
            _nativeDoorLoading || GetTree().Paused) return;
        AdmitNativeArrivals(Presentation.FreeFlight.Settling ? null : NativeArrivalBudget);
        _nativeReferencePresentation?.PutAway(Presentation.FreeFlight.Active ? NativeArrivalBudget : NativeArrivalBudget / 4);
        var units = _configuration.World.GameUnitsToMeters;
        // The world is loaded around whoever looks at it: the player, or the camera that flew off.
        var position = Presentation.FreeFlight.Eye?.Origin ?? player.GlobalPosition;
        var flying = Presentation.FreeFlight.Active;
        var speed = flying ? Presentation.FreeFlight.Speed : player.Velocity;
        var motion = Presentation.FreeFlight.LatestVelocity;
        if (flying && !FalloutExteriorStreamTarget.Steady(speed.X, speed.Z, motion.X, motion.Z)) speed = Vector3.Zero;
        var coordinates = NativeCellAt(position);
        // The camera may fly out over the edge of a small land. There is nothing to load there; what is loaded stays.
        if (flying && _nativeGridRead is null && _nativeGridUploads is null && coordinates != _nativeActiveCell.Cell.Coordinates &&
            FalloutExteriorGrid.CellAt(_nativePluginStack!, world, coordinates) is null) return;
        try
        {
            // Preparation may lead the player, but CELL/gameplay ownership may
            // change only after ordinary movement reaches the requested cell.
            if (_nativeGridTarget is { } requested && coordinates != requested && coordinates != _nativeActiveCell.Cell.Coordinates &&
                !FalloutExteriorStreamTarget.WorthFinishing(requested, coordinates, _nativeGridUploads?.Count, flying))
            {
                GD.Print($"OPENNV_EXTERIOR_STREAM_ABANDONED target={requested} at={coordinates} uploads={_nativeGridUploads?.Count} ready={_nativeGridModels.Count} seconds={(Time.GetTicksMsec() - _nativeGridStagedAt) / 1000.0:F1}");
                Retarget();
            }
            if (_nativeGridRead is { IsCompleted: true } read && _nativeArrivalOrder.Count == 0)
            {
                _nativeGridRead = null;
                StageNativeExteriorGrid(read.GetAwaiter().GetResult());
            }
            if (_nativeGridUploads is null) AdvanceNativePrototypeRetirement();
            if (_nativeGridUploads is { } uploads)
            {
                NativePublicationBudget.SetPending(false, uploads.Count != 0);
                var started = Stopwatch.GetTimestamp();
                // A pending decode or partial body yields. Visit each queued
                // item at most once this frame, without waiting on a worker.
                try
                {
                    using var frameWork = RuntimeFrameWork.Measure(RuntimeFrameWork.Owner.LandUploads);
                    var initialCount = uploads.Count;
                    var remaining = initialCount;
                    while (remaining-- > 0 && NativePublicationBudget.TryBegin(false, out var operationStarted) && uploads.TryDequeue(out var upload))
                    {
                        var faulted = true;
                        try
                        {
                            if (!upload.Upload()) uploads.Enqueue(upload);
                            faulted = false;
                        }
                        finally
                        {
                            var cost = NativePublicationBudget.Complete(operationStarted);
                            _nativeGridUploadTiming.RecordStep(upload.Source, cost, faulted);
                            NoteUploadCost(upload.Source, cost);
                        }
                    }
                    // Retrying an incomplete upload alone is not forward progress.
                    if (uploads.Count < initialCount) _nativeGridProgressMilliseconds = Time.GetTicksMsec();
                }
                finally { _nativeGridUploadTiming.RecordBatch(Stopwatch.GetElapsedTime(started).TotalMilliseconds); }
                // Give ready uploads first use of the allowance. A pending
                // worker can leave spare time for detached prototype cleanup.
                AdvanceNativePrototypeRetirement();
                if (uploads.Count == 0 && (flying || coordinates == _nativeGridPending!.Scene.Cell.Coordinates)) CommitNativeExteriorGrid();
                return;
            }
            if (_nativeGridRead is not null) return;
            var target = coordinates;
            if (flying || coordinates == _nativeActiveCell.Cell.Coordinates)
            {
                var ahead = FalloutExteriorStreamTarget.Predict(position.X, -position.Z, speed.X, -speed.Z, units);
                if (flying && _nativeActiveCell.Cell.Coordinates is { } center &&
                    _nativeWalkableGrid.Contains(coordinates) && _nativeWalkableGrid.Contains(ahead) &&
                    FalloutExteriorStreamTarget.CoveredInFlight(center, position.X, -position.Z, speed.X, -speed.Z, units))
                    return;
                target = flying
                    ? FalloutExteriorStreamTarget.FlightLead(position.X, -position.Z, speed.X, -speed.Z, units, _nativeWalkableGrid.Count >= 25)
                    : ahead;
                if (flying && target != coordinates && FalloutExteriorGrid.CellAt(_nativePluginStack!, world, target) is null)
                    target = ahead != target && FalloutExteriorGrid.CellAt(_nativePluginStack!, world, ahead) is not null ? ahead : coordinates;
            }
            if (target == _nativeActiveCell.Cell.Coordinates || target == _nativeGridFailed) return;
            var currentRoot = _nativeCurrentCellRoot ?? throw new InvalidOperationException("Exterior stream has no current CELL root.");
            _nativeStreamRoot = currentRoot;
            _nativeGridTarget = target;
            _nativeGridError = null;
            var resident = _nativeWalkableGrid.ToHashSet();
            var residentLand = currentRoot.Landscapes
                .Select(land => land.Source.ActiveCell).ToHashSet();
            var residentModels = _nativeNifPrototypes.Keys.ToHashSet(StringComparer.OrdinalIgnoreCase);
            var content = RuntimeLiveContentSource.Current!;
            _nativeGridReadCancellation = new();
            _nativeGridAskedAt = Time.GetTicksMsec();
            var cancellation = _nativeGridReadCancellation.Token;
            _nativeGridRead = Task.Run(async () =>
            {
                var grid = await FalloutContentWorkers.Run(() =>
                    ResolveExterior(world, [(target.Item1 + .5f) * 4096, (target.Item2 + .5f) * 4096, position.Y / units]), cancellation);
                // Decode independent LANDs on the same bounded pool as models. Do not
                // hold a worker slot while waiting for other slots or a cancelled read.
                var incoming = grid.Cells.Where(cell => !resident.Contains(cell.Coordinates!.Value) || !residentLand.Contains(cell.FormKey));
                var decoded = await Task.WhenAll(incoming.Select(cell => FalloutContentWorkers.Run(() =>
                {
                    var land = FalloutLandscapeTransportResolver.ResolveCell(_nativePluginStack!, cell, grid.PersistentCell);
                    cancellation.ThrowIfCancellationRequested();
                    if (land is not null) RuntimeNativeLandscapeTransportBuilder.Prepare(land, units);
                    return (cell.FormKey, Land: land);
                }, cancellation)));
                var lands = decoded.ToDictionary(row => row.FormKey, row => row.Land);
                var models = await PrepareModels(grid.Scene, content, residentModels, units, cancellation);
                return new PreparedExteriorGrid(grid, lands, models);
            });
        }
        catch (Exception error)
        {
            _nativeGridError = error.Message;
            _nativeGridFailed = _nativeGridTarget ?? coordinates;
            RetireNativeGridPreparation();
            GD.PushError($"OPENNV_EXTERIOR_STREAM_FAIL cell={coordinates}: {error.Message}");
        }
    }

    private void CancelNativeGridRead()
    {
        NativePublicationBudget.SetPending(false, false);
        foreach (var preparation in _nativeLandPreparations) preparation.Dispose();
        _nativeLandPreparations.Clear();
        _retiredGridReads.RemoveAll(task => task.IsCompleted);
        if (_nativeGridBuilds is { } builds)
        {
            _retiredGridReads.Add(builds.Discard());
            _nativeGridBuilds = null;
        }
        foreach (var geometry in _nativeGridCreatureModels.Values) geometry.Dispose();
        _nativeGridCreatureModels.Clear();
        _nativeGridReadCancellation?.Cancel();
        _nativeGridReadCancellation?.Dispose();
        _nativeGridReadCancellation = null;
        if (_nativeGridRead is { } abandoned)
        {
            _retiredGridReads.Add(abandoned.ContinueWith(task =>
            {
                if (task.IsCompletedSuccessfully) FreePrototypes(task.Result.Models); else _ = task.Exception;
            }, CancellationToken.None, TaskContinuationOptions.ExecuteSynchronously, TaskScheduler.Default));
        }
        _nativeGridRead = null;
    }

    // Goes for other land, and keeps whatever stands ready: most of it is wanted there as well.
    private void Retarget()
    {
        var ready = _nativeGridCreatureModels.ToArray();
        _nativeGridCreatureModels.Clear();
        CancelNativeGridRead();
        foreach (var (key, geometry) in ready) _nativeGridCreatureModels.Add(key, geometry);
        _nativeGridUploads = null;
        _nativeGridPending = null;
        _nativeGridTarget = null;
    }

    private bool Carried(FalloutFormKey key) =>
        _nativeGridModels.ContainsKey(key) || _nativeGridNpcModels.ContainsKey(key) || _nativeGridCreatureModels.ContainsKey(key);

    // What stood ready for land no longer wanted, or for things that came in or were put away meanwhile, goes.
    private void DropUnwanted(IReadOnlySet<FalloutFormKey> wanted)
    {
        foreach (var (key, node) in _nativeGridModels.Where(row => !wanted.Contains(row.Key)).ToArray())
        {
            _nativeGridModels.Remove(key);
            FreeNativeScenery(node);
        }
        foreach (var (key, actor) in _nativeGridNpcModels.Where(row => !wanted.Contains(row.Key)).ToArray())
        {
            _nativeGridNpcModels.Remove(key);
            actor.Free();
        }
        foreach (var (key, geometry) in _nativeGridCreatureModels.Where(row => !wanted.Contains(row.Key)).ToArray())
        {
            _nativeGridCreatureModels.Remove(key);
            geometry.Dispose();
        }
    }

    private void RetireNativeGridPreparation()
    {
        CancelNativeGridRead();
        // Prepared models already own native callbacks, but are not yet in
        // the resident presentation index. Retire them before a replacement
        // CELL can bind the same references; deferred deletion is too late.
        foreach (var land in _nativeGridStagedLand.Where(GodotObject.IsInstanceValid)) land.Free();
        _nativeGridStagedLand.Clear();
        foreach (var node in _nativeGridModels.Values.Where(GodotObject.IsInstanceValid)) FreeNativeScenery(node);
        _nativeGridModels.Clear();
        foreach (var actor in _nativeGridNpcModels.Values.Where(GodotObject.IsInstanceValid)) actor.Free();
        _nativeGridNpcModels.Clear();
        AdmitNativeArrivals();
        _nativeGridUploads = null;
        _nativeGridPending = null;
        _nativeGridTarget = null;
    }

    public override void _ExitTree()
    {
        _titleSession?.Retire();
        if (_retiringNativeSession) GD.Print("OPENNV_NATIVE_SESSION_RETIRE phase=enter");
        CancelNativeManualSave("Native session retired before the pending manual save could commit.");
        DetachNativeCloseRequest();
        CancelNativeLauncherEntry();
        CancelNativeGridRead();
        if (!_retiringNativeSession) return;
        _nativeDroppedItems?.RetireAll();
        // Session retirement has drained source workers. Detached prototypes are outside
        // the scene tree and must be released with the retired record owners.
        var retired = 0;
        foreach (var (path, prototype) in _nativeNifPrototypes)
        {
            if (_options.ContainsKey("live-harness") && retired % 16 == 0)
                GD.Print($"OPENNV_NATIVE_SESSION_RETIRE phase=prototype index={retired} source={path}");
            prototype.Scene.Root.Free();
            retired++;
        }
        GD.Print($"OPENNV_NATIVE_SESSION_RETIRE phase=prototypes-freed count={retired}");
        _nativeNifPrototypes.Clear();
        _nativePrototypeRetirements.Drain(prototype => prototype.Scene.Root.Free());
        _nativePrewarmedInitialCellRoot?.Free();
        _nativePrewarmedInitialCellRoot = null;
        _nativeReferences?.Dispose();
        _nativePluginStack?.Dispose();
        _nativeIndexCancellation.Dispose();
        GD.Print("OPENNV_NATIVE_SESSION_RETIRE phase=session-source-views-disposed immutableData=owned-content-lifetime");
    }

    private void StageNativeExteriorGrid(PreparedExteriorGrid prepared)
    {
        AdoptPrototypes(prepared.Models);
        SettleNativeRoutines(prepared.Grid.Scene, prepared.Grid.Cells);
        var grid = prepared.Grid with { Scene = _nativeReferences!.ComposeResidency(prepared.Grid.Scene, _configuration.World.GameUnitsToMeters, prepared.Grid.Cells) };
        var root = _nativeCurrentCellRoot!;
        _nativeGridPending = grid;
        _nativeGridUploads = new();
        _nativeGridStagedAt = Time.GetTicksMsec();
        _nativeGridProgressMilliseconds = Time.GetTicksMsec();
        var oldLand = root.Landscapes.Select(land => land.Source.ActiveCell).ToHashSet();
        foreach (var cell in grid.Cells.Where(cell => !oldLand.Contains(cell.FormKey)))
        {
            if (prepared.Landscapes[cell.FormKey] is not { } source) continue;
            var preparation = new RuntimeNativeLandscapeTransportBuilder.Assembly(source,
                _configuration.World.GameUnitsToMeters);
            _nativeLandPreparations.Add(preparation);
            _nativeGridUploads.Enqueue((cell.FormKey.ToString(), () =>
            {
                while (!preparation.Advance()) if (!NativePublicationBudget.Room) return false;
                var land = preparation.Take();
                preparation.Dispose();
                _nativeLandPreparations.Remove(preparation);
                root.AddLandscape(land);
                GamebryoReferenceEnableRuntime.Apply(land, false);
                _nativeGridStagedLand.Add(land);
                return true;
            }
            ));
        }
        var previous = _nativeActiveCell!.References.Select(reference => reference.FormKey).ToHashSet();
        var missing = grid.Scene.References.Where(reference => !previous.Contains(reference.FormKey) &&
            _nativeReferencePresentation?.HasPrepared(reference.FormKey) != true).ToArray();
        // Only of the few that stand ready is it asked whether they are enabled. The question brings a reference to life, and
        // for all the others that can wait for their turn.
        DropUnwanted(missing.Select(reference => reference.FormKey).Where(key => Carried(key) && _nativeReferences!.IsEnabled(key)).ToHashSet());
        // What is nearest the eye comes first, and the big things before the small.
        var eye = (Presentation.FreeFlight.Eye?.Origin ?? _nativePlayer!.GlobalPosition) / _configuration.World.GameUnitsToMeters;
        var builds = _nativeGridBuilds = new();
        foreach (var reference in missing.Where(reference => !Carried(reference.FormKey))
            .OrderBy(reference => new Vector2(reference.Position[0] - eye.X, reference.Position[1] + eye.Z).LengthSquared()))
        {
            var key = reference.FormKey;
            var signature = grid.Scene.BaseObjects[reference.Base].Signature;
            var begun = false;
            _nativeGridBases[key.ToString()] = signature;
            _nativeGridUploads.Enqueue((key.ToString(), () =>
            {
                if (!begun)
                {
                    BeginBuild(builds, grid.Scene, reference);
                    begun = true;
                }
                if (!builds.Made(key).IsCompleted) return false;
                try { StageNativeReference(builds, grid.Scene, reference, prepared.Models); }
                catch (Exception error) when (SourceFault(error))
                {
                    _nativeReferenceDivergences[key.ToString()] = error.Message;
                    if (signature == "NPC_") _nativeActorDivergences[key.ToString()] = error.Message;
                    GD.PushError($"OPENNV_NATIVE_REFERENCE_DIVERGENCE reference={key}: {error.Message}");
                }
                return true;
            }
            ));
        }
    }

    // Everything stays out of the scene until its land is entered: ready callbacks can start sounds and scripts, and those belong to land that
    // is there. People and creatures wait as bodies only and are bound to their behaviour when they come in.
    private void StageNativeReference(NativePlaceBuilds builds, FalloutCellScene scene, FalloutPlacedReference reference,
        IReadOnlyDictionary<string, PreparedModel> models)
    {
        var key = reference.FormKey;
        if (builds.People.Take(key) is { } person)
        {
            _nativeGridNpcModels.Add(key, person);
            return;
        }
        if (builds.Creatures.Take(key) is { } creature)
        {
            _nativeGridCreatureModels.Add(key, creature);
            return;
        }
        var copy = builds.Scenery.Take(key);
        var staged = new Node3D();
        try
        {
            PlaceNativeReference(staged, scene, reference, observe: false, preparedStaticRoot: copy,
                preparedModel: scene.BaseObjects[reference.Base].ModelPath is { } path ? models.GetValueOrDefault(path)?.Source : null);
            var placed = Enumerable.Range(0, staged.GetChildCount()).Select(index => staged.GetChild(index)).OfType<Node3D>().ToArray();
            if (placed.Length > 1) throw new InvalidDataException("A source reference must have one presentation root.");
            foreach (var node in placed)
            {
                staged.RemoveChild(node);
                _nativeGridModels.Add(key, node);
                if (node == copy) copy = null;
            }
        }
        finally
        {
            staged.Free();
            FreeUnplaced(copy);
        }
    }

    private void CommitNativeExteriorGrid()
    {
        using var frameWork = RuntimeFrameWork.Measure(RuntimeFrameWork.Owner.LandCommit);
        var started = Stopwatch.GetTimestamp();
        var phases = new Dictionary<string, double>();
        _nativeGridCommitPhases = phases;
        var phaseStarted = started;
        void Mark(string phase)
        {
            var now = Stopwatch.GetTimestamp();
            phases.Add(phase, Stopwatch.GetElapsedTime(phaseStarted, now).TotalMilliseconds);
            phaseStarted = now;
        }
        var root = _nativeCurrentCellRoot!;
        var grid = _nativeGridPending!;
        var previous = _nativeActiveCell!.Cell.FormKey;
        var retained = grid.Cells.Select(cell => cell.FormKey).ToHashSet();
        ++_nativeGridGeneration;
        var position = _nativePlayer!.GlobalPosition / _configuration.World.GameUnitsToMeters;
        using var regionEntry = _nativeReferences!.BeginRegionCellEntry(grid.Scene.Cell, [position.X, -position.Z, position.Y]);
        _nativeReferenceEvents?.SettleHits();
        var skyBefore = _nativeSkyLighting!.Capture();
        try
        {
            _nativeSkyLighting.EnterCell(grid.Scene.Cell, _nativeGlobals, [position.X, -position.Z, position.Y]);
            grid = grid with { Scene = _nativeReferences.ComposeResidency(grid.Scene, _configuration.World.GameUnitsToMeters, grid.Cells) };
            _nativeReferences.ExchangeCell(previous, grid.Scene);
            _nativeActiveCell = grid.Scene;
            regionEntry.Commit();
            _nativeOpeningStageDriver?.EnterWorldCell(grid.Scene.Cell.FormKey);
        }
        catch
        {
            _nativeSkyLighting.Restore(skyBefore);
            throw;
        }
        EnterNativeImposterCell(_nativeReferencePresentation!, root, grid.Scene, [position.X, -position.Z, position.Y]);
        Mark("world-and-weather");
        var center = grid.Scene.Cell.Coordinates!.Value;
        DiscoverNativeCellReferences(grid.Scene);
        Mark("source-discovery");
        root.DistantLand?.LeaveDetailGrid(grid);
        _nativeReferencePresentation!.SetResidency(grid.Scene.References, reference => MaterializeNativeReference(root, grid.Scene, reference),
            reference => Math.Abs((int)MathF.Floor(reference.Position[0] / 4096) - center.X) <= grid.Radius + 1 &&
                Math.Abs((int)MathF.Floor(reference.Position[1] / 4096) - center.Y) <= grid.Radius + 1, phases, gradually: true);
        Mark("reference-residency");
        var references = grid.Scene.References.ToDictionary(reference => reference.FormKey);
        // Putting up everything at once was the longest hitch on the road, so it follows in the next frames.
        foreach (var key in _nativeReferencePresentation.Returning) _nativeArrivalOrder.Enqueue(key);
        foreach (var (key, model) in _nativeGridModels) ExpectNativeArrival(new(references[key], Scenery: model));
        ExpectNativeLand(grid);
        foreach (var (key, actor) in _nativeGridNpcModels) ExpectNativeArrival(new(references[key], Npc: actor));
        foreach (var (key, geometry) in _nativeGridCreatureModels) ExpectNativeArrival(new(references[key], Creature: geometry));
        _nativeGridModels.Clear();
        _nativeGridNpcModels.Clear();
        _nativeGridCreatureModels.Clear();
        Mark("reference-publication");
        foreach (var land in root.Landscapes)
        {
            var active = retained.Contains(land.Source.ActiveCell);
            // Most of the land was here before and stays, or was put away before and stays away.
            if (land.Visible != active) GamebryoReferenceEnableRuntime.Apply(land, active);
            if (active) _nativeLandLastUse[land.Source.ActiveCell] = _nativeGridGeneration;
        }
        // Keep a bounded inactive terrain fringe for boundary reversals. It has
        // no collision or gameplay residency until the normal commit enables it.
        var terrain = root.Landscapes.ToArray();
        foreach (var land in terrain.Where(land => !retained.Contains(land.Source.ActiveCell))
            .OrderBy(land => _nativeLandLastUse.GetValueOrDefault(land.Source.ActiveCell))
            .Take(Math.Max(0, terrain.Length - Math.Max(96, retained.Count * 2))))
        {
            _nativeLandLastUse.Remove(land.Source.ActiveCell);
            land.QueueFree();
        }
        Mark("terrain-residency");
        _nativeReferenceEvents!.SetResidency(grid.Scene, root);
        _nativeReferencePresentation!.PublishImposterRegions();
        Mark("reference-events");
        ObserveNativeResidentReferences(grid.Scene);
        Mark("runtime-observation");
        foreach (var actor in _nativeReferencePresentation.Actors) actor.UpdateResidentScene(grid.Scene);
        PublishNativeExteriorCells(root, grid);
        StandInNativeCells(grid.Scene, grid.Cells);
        _nativeWalkableGrid.Clear();
        foreach (var cell in grid.Cells) _nativeWalkableGrid.Add(cell.Coordinates!.Value);
        _nativeGridUploads = null;
        _nativeGridPending = null;
        _nativeGridBuilds = null;
        _nativeGridStagedLand.Clear();
        _nativeGridFailed = null;
        _nativeGridTarget = null;
        _nativeGridReadCancellation?.Dispose();
        _nativeGridReadCancellation = null;
        Mark("actor-residency");
        var models = grid.Scene.References.Select(reference => grid.Scene.BaseObjects[reference.Base])
            .Where(value => value.ModelPath is not null).Select(value => value.ModelPath!).ToHashSet(StringComparer.OrdinalIgnoreCase);
        _nativeRecentModelSets.Enqueue(models);
        while (_nativeRecentModelSets.Count > 3) _nativeRecentModelSets.Dequeue();
        var warmModels = _nativeRecentModelSets.SelectMany(set => set).ToHashSet(StringComparer.OrdinalIgnoreCase);
        _nativePrototypeRetirements.EnqueueCold(_nativeNifPrototypes, warmModels);
        Mark("prototype-eviction");
        _nativeGridCommitMilliseconds = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
        GD.Print($"OPENNV_EXTERIOR_STREAM_READY previous={previous} active={grid.Scene.Cell.FormKey} cells={grid.Cells.Count} overlap=retained commitMs={_nativeGridCommitMilliseconds:F3} " +
            $"phases={string.Join(',', phases.OrderByDescending(row => row.Value).Take(9).Select(row => $"{row.Key}:{row.Value:F0}"))} " +
            $"seconds={(Time.GetTicksMsec() - _nativeGridStagedAt) / 1000.0:F1} read={(_nativeGridStagedAt - _nativeGridAskedAt) / 1000.0:F1} cost={string.Join(',', _nativeUploadCosts.OrderByDescending(row => row.Value.Milliseconds).Take(6).Select(row => $"{row.Key}:{row.Value.Steps}x{row.Value.Milliseconds:F0}ms/{row.Value.Longest:F0}"))}");
        _nativeUploadCosts.Clear();
        _nativeGridBases.Clear();
    }

    private void AdvanceNativePrototypeRetirement()
    {
        var frame = Engine.GetProcessFrames();
        // A worker that still finishes a copy for land no longer wanted reads its prototype.
        if (_nativePrototypeRetirements.Count == 0 || _nativePrototypeRetirementFrame == frame || _retiredGridReads.Exists(read => !read.IsCompleted) ||
            !NativePublicationBudget.TryBegin(false, out var started)) return;
        _nativePrototypeRetirementFrame = frame;
        var source = _nativePrototypeRetirements.NextSource!;
        var faulted = true;
        try
        {
            _nativePrototypeRetirements.RetireNext(prototype => prototype.Scene.Root.Free());
            faulted = false;
        }
        finally { _nativePrototypeRetirementTiming.RecordStep(source, NativePublicationBudget.Complete(started), faulted); }
    }

    private static readonly StringName ReferenceKeyMeta = "opennv_reference_form_key";

    private Node3D? MaterializeNativeReference(SceneGraph.NativeCellRoot root, FalloutCellScene cell, FalloutPlacedReference reference, bool observe = true)
    {
        if (TakeNativeArrival(reference.FormKey) is { } arrival) return PlaceNativeArrival(arrival);
        var key = reference.FormKey.ToString();
        bool Represents(Node3D node) => !node.IsQueuedForDeletion() &&
            (node is RuntimeNativeNpc actor ? actor.Appearance.Reference == reference.FormKey : node.GetMeta(ReferenceKeyMeta, "").AsString() == key);
        if (_nativeReferencePresentation?.Nodes.GetValueOrDefault(reference.FormKey) is { } existing && Represents(existing)) return existing;
        var before = root.GetChildCount();
        try
        {
            PlaceNativeReference(root, cell, reference, materializeDisabled: true, observe: observe);
            var materialized = Enumerable.Range(before, root.GetChildCount() - before).Select(index => root.GetChild(index))
                .OfType<Node3D>().SingleOrDefault(Represents);
            return materialized;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            while (root.GetChildCount() > before) root.GetChild(before).Free();
            _nativeReferenceDivergences[reference.FormKey.ToString()] = error.Message;
            GD.PushError($"OPENNV_NATIVE_REFERENCE_DIVERGENCE reference={reference.FormKey} base={reference.Base}: {error.Message}");
            return null;
        }
    }
    private FalloutExteriorGridScene ResolveExterior(FalloutFormKey world, float[] position)
    {
        _nativeExteriorGrid ??= new(_nativePluginStack!);
        var settings = FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!);
        var diameter = checked((int)settings.Unsigned("General", "uGridsToLoad"));
        return _nativeExteriorGrid.Resolve(world, _nativeExteriorGrid.PersistentCell(world),
            position[0], position[1], diameter);
    }

    private void AddExteriorLandscape(SceneGraph.NativeCellRoot root, FalloutExteriorGridScene grid)
    {
        foreach (var cell in grid.Cells)
            if (FalloutLandscapeTransportResolver.ResolveCell(_nativePluginStack!, cell, grid.PersistentCell) is { } source)
                root.AddLandscape(RuntimeNativeLandscapeTransportBuilder.Build(source,
                    _configuration.World.GameUnitsToMeters));
        CompleteExteriorLandscape(root, grid);
    }

    private void CompleteExteriorLandscape(SceneGraph.NativeCellRoot root, FalloutExteriorGridScene grid)
    {
        AttachDistantLand(root, grid);
        PublishNativeExteriorCells(root, grid);
    }

    private void AddExteriorEnvironment(SceneGraph.NativeCellRoot root, FalloutCellDefinition cell)
    {
        var sky = new RuntimeNativeExteriorEnvironment { Name = "ExteriorSkyOwner", Rays = root.Rays };
        var imageSpace = NativeScriptedImageSpace(cell.FormKey) ?? FalloutImageSpaceReader.ForCell(_nativePluginStack!, cell.FormKey) ??
            FalloutImageSpaceReader.ForWorld(_nativePluginStack!, cell.Worldspace ??
                throw new InvalidDataException("Exterior environment has no worldspace."));
        sky.Compositor = AddNativeImageSpace(root, imageSpace,
            () => _nativeSkyLighting!.ImageSpaceModifiers(_nativeGameTime!.ClockHour), sunlightDimmer: sky.BindSunlightDimmer, skyScale: sky.BindSkyScale);
        sky.ImageSpace = imageSpace;
        var diameter = checked((int)FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!).Unsigned("General", "uGridsToLoad"));
        // Cover the complete resident square, including its diagonal when the
        // player crosses an anchor boundary. Engine defaults cut this at 100m.
        var shadowDistance = (diameter / 2 + 1) * 4096 * _configuration.World.GameUnitsToMeters * MathF.Sqrt(2);
        sky.Configure(_nativePluginStack!, _nativeSkyLighting!, () => _nativeGameTime!.ClockHour, _configuration.World.GameUnitsToMeters, this, shadowDistance);
        root.AddChild(sky);
        root.Environment = sky;
        if (root.DistantLand is { } land) land.Grass.Environment = sky;
        var wind = new RuntimeNativeWind { Name = "ExteriorWindOwner" };
        FalloutFormKey? windWeather = null;
        float windSpeed = 0;
        wind.Configure(() =>
        {
            var weather = _nativeSkyLighting!.ActiveWeather.Form;
            if (windWeather != weather)
            {
                windSpeed = FalloutWeatherMotion.Read(_nativePluginStack!.GetEffective(weather),
                    FalloutGameSettingFloats.ReadRetained(_nativePluginStack, "fWeatherCloudSpeedMax", nameof(RuntimeNativeWind))).WindSpeed;
                windWeather = weather;
            }
            return (windSpeed, FalloutWindForce.InitialHeading);
        }, _configuration.World.GameUnitsToMeters);
        root.AddChild(wind);
    }

    private Color NativeAmbient(FalloutCellDefinition cell)
    {
        if (cell.Lighting is { } lighting) return ByteColor(lighting.AmbientRgb);
        var sky = _nativeSkyLighting ?? throw new InvalidOperationException("Exterior ambient has no sky owner.");
        var weather = sky.ActiveWeather;
        var weights = FalloutWeatherTimeWeights.Sample(sky.Climate, _nativeGameTime!.ClockHour, sky.DaytimeExtension, weather.TimeSamples);
        var rgb = weather.Sample(weights, 3);
        return new(rgb[0], rgb[1], rgb[2]);
    }
}
