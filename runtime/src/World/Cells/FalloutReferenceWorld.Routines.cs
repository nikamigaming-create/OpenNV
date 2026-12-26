using System.Diagnostics;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>One stretch of the world: a building, or one square of the land.</summary>
internal readonly record struct FalloutRoutineSquare(FalloutFormKey Region, int X, int Y);

/// <summary>
/// Whom each stretch of the world may see come, by all the routines of everybody the game places by name, and whose day moves something on
/// wherever they are: a script waits for one of their routines to end, or one of them brings them to the player. Thinkers are those whose
/// script has something to do from time to time.
/// </summary>
internal sealed record FalloutRoutineIndex(IReadOnlyDictionary<FalloutRoutineSquare, FalloutFormKey[]> Comers, IReadOnlyList<FalloutFormKey> Movers,
    IReadOnlyList<FalloutFormKey> Thinkers) : IFalloutSourceIndex
{
    internal static FalloutRoutineIndex Read(FalloutPluginStack records, CancellationToken cancellation)
    {
        var comers = new Dictionary<FalloutRoutineSquare, List<FalloutFormKey>>();
        var goals = new Dictionary<FalloutFormKey, FalloutRoutineSquare?>();
        var movers = new List<FalloutFormKey>();
        var moving = new Dictionary<FalloutFormKey, bool>();
        var listens = new Dictionary<FalloutFormKey, bool>();
        var thinkers = new List<FalloutFormKey>();
        var thinking = new Dictionary<FalloutFormKey, bool>();
        foreach (var kind in new[] { "ACHR", "ACRE" })
            foreach (var actor in records.EffectiveRecords(kind))
            {
                cancellation.ThrowIfCancellationRequested();
                try
                {
                    // Whoever is drawn from a list of strangers has no home to go to by name.
                    var owner = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(FalloutDialogueTopic.RequiredForm(actor, "NAME")), 32);
                    // Only those the game always keeps in mind are followed everywhere.
                    var lasting = (actor.Flags & 0x400) != 0;
                    var moves = false;
                    if (lasting && FalloutScriptLocals.AttachedScript(records, records.GetEffective(FalloutDialogueTopic.RequiredForm(actor, "NAME"))) is { } script)
                    {
                        moves = FalloutReferenceWorld.Listens(records, script, listens);
                        if (!thinking.TryGetValue(script.FormKey, out var thinks)) thinking.Add(script.FormKey, thinks = Thinks(script));
                        if (thinks) thinkers.Add(actor.FormKey);
                    }
                    foreach (var field in owner.ReadSubrecords().Where(field => field.Signature == "PKID" && field.Data.Length == 4))
                    {
                        var package = owner.Plugin.AdjustFormId(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
                        if (!goals.TryGetValue(package, out var goal)) goals.Add(package, goal = Goal(records, package));
                        if (lasting && !moves)
                        {
                            if (!moving.TryGetValue(package, out moves)) moving.Add(package, moves = Moves(records, package));
                        }
                        goal ??= FalloutPackageLocation.Read(records.GetEffective(package))?.Type == 3 ? Square(records, actor) : null;
                        if (goal is not { } square) continue;
                        if (!comers.TryGetValue(square, out var list)) comers.Add(square, list = []);
                        if (!list.Contains(actor.FormKey)) list.Add(actor.FormKey);
                    }
                    if (moves) movers.Add(actor.FormKey);
                }
                catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error)) { }
            }
        return new(comers.ToDictionary(pair => pair.Key, pair => pair.Value.ToArray()), movers, thinkers);
    }

    private static bool Thinks(FalloutPluginRecord script)
    {
        var source = script.ReadSubrecords().FirstOrDefault(field => field.Signature == "SCTX").Data;
        return !source.IsEmpty && FalloutDialogueTopic.ScriptText(source.Span).Split('\n').Any(line =>
            line.Trim().Split((char[]?)null, 3, StringSplitOptions.RemoveEmptyEntries) is [var begin, var what, ..] &&
            begin.Equals("begin", StringComparison.OrdinalIgnoreCase) && what.Split(';')[0].Equals("gamemode", StringComparison.OrdinalIgnoreCase));
    }

    private static bool Moves(FalloutPluginStack records, FalloutFormKey package)
    {
        try
        {
            var source = records.GetEffective(package);
            if (FalloutPackageEnding.HasScripts(source) && FalloutPackageEnding.OnArrival(records, source)) return true;
            return FalloutPackageLocation.Read(source) is { Type: 0, Form: { } place } && records.RuntimeFormId(place) == 0x14 ||
                source.ReadSubrecords().Any(field => field.Signature == "PTDT") && FalloutPackageTarget.Read(source) is { Type: 0, Form: { } one } && records.RuntimeFormId(one) == 0x14;
        }
        catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error)) { return false; }
    }

    private static FalloutRoutineSquare? Goal(FalloutPluginStack records, FalloutFormKey package)
    {
        try
        {
            return FalloutPackageLocation.Read(records.GetEffective(package)) switch
            {
                { Type: 0, Form: { } reference } when records.RuntimeFormId(reference) != 0x14 => Square(records, records.GetEffective(reference)),
                { Type: 1, Form: { } cell } => Square(records, cell, [0, 0]),
                _ => null
            };
        }
        catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error)) { return null; }
    }

    private static FalloutRoutineSquare? Square(FalloutPluginStack records, FalloutPluginRecord placed)
    {
        if (FalloutCellSceneReader.ParentCell(placed) is not { } cell) return null;
        var data = placed.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data;
        if (data.Length < 12) return null;
        return Square(records, cell, [BitConverter.ToSingle(data.Span), BitConverter.ToSingle(data.Span[4..])]);
    }

    internal static FalloutRoutineSquare Square(FalloutPluginStack records, FalloutFormKey cell, IReadOnlyList<float> position)
    {
        var definition = FalloutCellSceneReader.ReadDefinition(records, cell);
        return (definition.Flags & 1) != 0 || definition.Worldspace is not { } world ? new(cell, 0, 0)
            : new(world, (int)MathF.Floor(position[0] / 4096), (int)MathF.Floor(position[1] / 4096));
    }
}

/// <summary>
/// People keep to their routines while nobody is there to see it. Whoever ought to be in the place about to be entered is there, whoever
/// ought to be somewhere else has left it, and whoever is due while the player is around comes in by the door.
/// </summary>
internal sealed partial class FalloutReferenceWorld
{
    private const float RoutineNear = 2048, RoutineUnseen = 4200;
    private readonly Dictionary<FalloutFormKey, long> _routineLooked = [];
    private Queue<FalloutFormKey> _routineTurn = new();
    private long _routineFilled = -1000;
    private Task<FalloutRoutineIndex>? _routines;

    internal static bool RoutineFault(Exception error) => error is InvalidDataException or NotSupportedException or InvalidOperationException
        or KeyNotFoundException or FileNotFoundException or OverflowException or ArgumentException;

    /// <summary>Finds out, on another thread, who may turn up where.</summary>
    internal void ReadRoutinesAhead() => _routines ??= Task.Run(() => records.ReadSourceIndex<FalloutRoutineIndex>(FalloutRoutineIndex.Read));

    internal bool RoutinesRead => _routines?.IsCompletedSuccessfully == true;

    private IReadOnlyList<FalloutFormKey> RoutineComers(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells)
    {
        ReadRoutinesAhead();
        if (!_routines!.IsCompletedSuccessfully) return [];
        // Whoever a script sent off may turn up anywhere.
        var sent = _actorInstances.Where(actor => actor is { ScriptPackage: not null, ScriptPackageOver: false }).Select(actor => actor.Reference).ToArray();
        var index = _routines.Result;
        var found = new List<FalloutFormKey>(sent);
        if (scene.Cell.Worldspace is not { } world || (scene.Cell.Flags & 1) != 0) return [.. sent, .. index.Comers.GetValueOrDefault(new(scene.Cell.FormKey, 0, 0)) ?? []];
        foreach (var cell in cells ?? [scene.Cell])
            if (cell.Coordinates is { } at && index.Comers.TryGetValue(new(world, at.X, at.Y), out var here)) found.AddRange(here);
        return found;
    }

    /// <summary>Whether somebody is out of sight and free to go about their day, not held by a fight, a talk or a script.</summary>
    private bool RoutineFree(FalloutFormKey actor)
    {
        if (IsResident(actor) || !IsEnabled(actor)) return false;
        var state = Get(actor);
        return state is
        {
            QueryCurrentPackage: null, // a body on its way out still decides for itself
            Deleted: false, DeletePending: false, Restrained: false, Unconscious: false, PlayerTeammate: false, Engagement: null, Investigation: null, Ragdoll: null, DialogueContinuation: null
        } && state.Templates?.Absent != true && state.Injury?.Dead != true;
    }

    private static float Apart(FalloutReferencePlacement first, FalloutReferencePlacement second) =>
        MathF.Sqrt(Enumerable.Range(0, 3).Sum(axis => MathF.Pow(first.Position[axis] - second.Position[axis], 2)));

    // Somebody the game keeps switched off, and whom nothing has touched yet, needs no thought.
    private bool Dormant(FalloutFormKey actor) => !_instances.ContainsKey(actor) && records.GetEffective(actor) is var placed && (placed.Flags & 0x800) != 0 &&
        !placed.ReadSubrecords().Any(field => field.Signature == "XESP");

    /// <summary>Before a place is shown: brings in whoever is due there and lets go whoever is due elsewhere, unless they are still on their way.</summary>
    internal (int Came, int Left) SettleRoutines(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells)
    {
        if (UnloadedPackages is null) return default;
        var around = new Around(scene, cells, null);
        int came = 0, left = 0;
        bool Here(FalloutFormKey actor)
        {
            try { return Within(around, PlacementOf(actor)); }
            catch (Exception error) when (RoutineFault(error)) { return false; }
        }
        var before = Travellers().ToDictionary(traveller => traveller.Reference, traveller => Here(traveller.Reference));
        _ = MoveTravellers(around);
        foreach (var actor in RoutineComers(scene, cells).Concat(scene.References.Where(reference => scene.BaseObjects[reference.Base].Signature is "NPC_" or "CREA").Select(reference => reference.FormKey))
            .Concat(_actorInstances.Where(Roused).Select(actor => actor.Reference)).Distinct().ToArray())
        {
            if (Dormant(actor)) continue;
            before.TryAdd(actor, Here(actor));
            Look(actor, around);
        }
        foreach (var (actor, was) in before)
            if (Here(actor) is var now && now != was) _ = now ? ++came : ++left;
        return (came, left);
    }

    private bool Look(FalloutFormKey actor, Around around)
    {
        try { return LiveOn(actor, around); }
        catch (Exception error) when (RoutineFault(error)) { return false; }
    }

    // Whoever sat, ate or slept there gets up and leaves the place free for the next.
    private void RiseFromSeat(FalloutFormKey actor)
    {
        var state = Get(actor);
        if (state.FurnitureContinuation is not { } seated) return;
        if (seated is { Furniture: { } furniture, Seat: { } seat }) ReleaseFurnitureSeat(furniture, seat.Index, actor);
        state.FurnitureContinuation = null;
        if (state.ProcedureCaptureBlocker == FalloutActorFurnitureContinuation.CaptureBlocker) state.ProcedureCaptureBlocker = null;
    }

    private FalloutReferencePlacement RoutineStand(FalloutFormKey actor, FalloutReferencePlacement goal)
    {
        try { return ProjectMovedActor(Get(actor), goal); }
        catch (Exception error) when (RoutineFault(error)) { return goal; }
    }

    private bool Within(Around around, FalloutReferencePlacement at)
    {
        var (scene, cells) = (around.Scene, around.Cells);
        if (scene.Cell.Worldspace is not { } world || (scene.Cell.Flags & 1) != 0) return at.Cell == scene.Cell.FormKey;
        if (TravelRegion(at.Cell) != world) return false;
        var square = ((int)MathF.Floor(at.Position[0] / 4096), (int)MathF.Floor(at.Position[1] / 4096));
        return (cells ?? [scene.Cell]).Any(cell => cell.Coordinates == square);
    }

    private int? _hourThought;
    private long _thoughtAt;
    private readonly Queue<FalloutFormKey> _thinking = new();

    /// <summary>The game keeps everybody with a lasting place in mind: on every full hour each of them who is out of sight runs their own script once.</summary>
    private void ThinkAfar(long milliseconds)
    {
        // A turn lasts no longer than one picture, however rarely it comes.
        var seconds = Math.Clamp((milliseconds - _thoughtAt) / 1000d, 0, 1 / 30d);
        _thoughtAt = milliseconds;
        if (UnloadedPackages is not { Hour: { } clock, Thinks: { } think } || !RoutinesRead) return;
        var hour = (int)clock;
        if (_hourThought is { } before && before != hour)
        {
            _thinking.Clear();
            foreach (var actor in _routines!.Result.Thinkers) _thinking.Enqueue(actor);
        }
        _hourThought = hour;
        for (var began = Stopwatch.GetTimestamp(); Stopwatch.GetElapsedTime(began).TotalMilliseconds < 3 && _thinking.TryDequeue(out var actor);)
        {
            if (IsResident(actor) || Dormant(actor)) continue;
            try
            {
                if (IsEnabled(actor) && !IsDead(actor) && Get(actor) is { Deleted: false, DeletePending: false }) think(actor, seconds);
            }
            catch (Exception error) when (RoutineFault(error)) { }
        }
    }

    /// <summary>
    /// While the player is there: everyone out of sight walks on, some are looked at for what is due next, and whoever is due here comes in
    /// by the door. Returns somebody who came.
    /// </summary>
    internal FalloutFormKey? AdvanceRoutines(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells, IReadOnlyList<float> player, long milliseconds)
    {
        if (UnloadedPackages is null || !PortalsRead) return null;
        var around = new Around(scene, cells, player);
        var began = Stopwatch.GetTimestamp();
        var came = MoveTravellers(around);
        ThinkAfar(milliseconds);
        foreach (var actor in _called.ToArray()) if (Look(actor, around)) came ??= actor;
        if (_routineTurn.Count == 0 && milliseconds - _routineFilled >= 1000)
        {
            _routineFilled = milliseconds;
            _routineTurn = new(RoutineComers(scene, cells).Concat(RoutinesRead ? _routines!.Result.Movers : [])
                .Concat(_actorInstances.Where(actor => (actor.PackageAssignment is not null || Roused(actor)) && !IsResident(actor.Reference)).Select(actor => actor.Reference)).Distinct());
        }
        // One at least, and as many more as go into a small part of a frame.
        while (_routineTurn.TryDequeue(out var actor))
        {
            if (_routineLooked.TryGetValue(actor, out var looked) && milliseconds - looked < 15000 || IsResident(actor) || Dormant(actor)) continue;
            _routineLooked[actor] = milliseconds;
            if (Look(actor, around)) came ??= actor;
            if (Stopwatch.GetElapsedTime(began).TotalMilliseconds > 2) break;
        }
        return came;
    }
}
