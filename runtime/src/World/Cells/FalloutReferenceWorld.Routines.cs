using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>One stretch of the world: a building, or one square of the land.</summary>
internal readonly record struct FalloutRoutineSquare(FalloutFormKey Region, int X, int Y);

/// <summary>Whom each stretch of the world may see come, by all the routines of everybody the game places by name.</summary>
internal sealed record FalloutRoutineIndex(IReadOnlyDictionary<FalloutRoutineSquare, FalloutFormKey[]> Comers) : IFalloutSourceIndex
{
    internal static FalloutRoutineIndex Read(FalloutPluginStack records, CancellationToken cancellation)
    {
        var comers = new Dictionary<FalloutRoutineSquare, List<FalloutFormKey>>();
        var goals = new Dictionary<FalloutFormKey, FalloutRoutineSquare?>();
        foreach (var kind in new[] { "ACHR", "ACRE" })
            foreach (var actor in records.EffectiveRecords(kind))
            {
                cancellation.ThrowIfCancellationRequested();
                try
                {
                    // Whoever is drawn from a list of strangers has no home to go to by name.
                    var owner = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(FalloutDialogueTopic.RequiredForm(actor, "NAME")), 32);
                    foreach (var field in owner.ReadSubrecords().Where(field => field.Signature == "PKID" && field.Data.Length == 4))
                    {
                        var package = owner.Plugin.AdjustFormId(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
                        if (!goals.TryGetValue(package, out var goal)) goals.Add(package, goal = Goal(records, package));
                        goal ??= FalloutPackageLocation.Read(records.GetEffective(package))?.Type == 3 ? Square(records, actor) : null;
                        if (goal is not { } square) continue;
                        if (!comers.TryGetValue(square, out var list)) comers.Add(square, list = []);
                        if (!list.Contains(actor.FormKey)) list.Add(actor.FormKey);
                    }
                }
                catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error)) { }
            }
        return new(comers.ToDictionary(pair => pair.Key, pair => pair.Value.ToArray()));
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
        var sent = _instances.Values.Where(actor => actor is { ScriptPackage: not null, ScriptPackageOver: false }).Select(actor => actor.Reference).ToArray();
        var index = _routines.Result; var found = new List<FalloutFormKey>(sent);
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
            Deleted: false, DeletePending: false, Restrained: false, Unconscious: false, PlayerTeammate: false, Engagement: null, Ragdoll: null, ScriptError: null,
            DialogueContinuation: null, SandboxMarker: null, SandboxMotionFailure: null, PendingSandboxStart: null
        } && state.Templates?.Absent != true && state.Injury?.Dead != true;
    }

    /// <summary>Where the routine somebody has at this hour takes them, or nothing when they are there already or are to stay.</summary>
    private FalloutReferencePlacement? RoutineGoal(FalloutFormKey actor)
    {
        if (UnloadedPackages?.Due(actor) is not { } record || FalloutPackageLocation.Read(record) is not { } location) return null;
        // A seat is kept for as long as the routine it belongs to lasts.
        if (Get(actor).FurnitureContinuation is { } seated && seated.Assignment.Package == record.FormKey) return null;
        // Those who follow or lead somebody go where that one goes.
        if (FalloutPackageData.Read(record).Procedure is 1 or 2) return null;
        var here = Placement(actor);
        FalloutReferencePlacement goal;
        if (location.Type == 3) goal = EditorPlacement(actor);
        else
        {
            if (location.Type == 1 && TravelRegion(here.Cell) == TravelRegion(location.Form!.Value)) return null;
            if (PackagePlace(actor, location.Type, location.Form) is not { } place || records.RuntimeFormId(place) == 0x14 || place == actor) return null;
            goal = Placement(place);
            // Nobody stands in another's shoes: each takes a spot of their own around it.
            var angle = actor.ObjectId * 2.399963f; var reach = Math.Clamp(location.Radius * .5f, 56, 320) * (.5f + actor.ObjectId % 7 / 14f);
            goal = goal with { Position = [goal.Position[0] + MathF.Cos(angle) * reach, goal.Position[1] + MathF.Sin(angle) * reach, goal.Position[2]] };
        }
        if (TravelRegion(here.Cell) == TravelRegion(goal.Cell) &&
            ((FalloutCellSceneReader.ReadDefinition(records, here.Cell).Flags & 1) != 0 || Apart(here, goal) <= location.Radius + RoutineNear)) return null;
        return goal;
    }

    private static float Apart(FalloutReferencePlacement first, FalloutReferencePlacement second) =>
        MathF.Sqrt(Enumerable.Range(0, 3).Sum(axis => MathF.Pow(first.Position[axis] - second.Position[axis], 2)));

    /// <summary>Before a place is shown: brings in whoever is due there and lets go whoever is due elsewhere.</summary>
    internal (int Came, int Left) SettleRoutines(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells)
    {
        if (UnloadedPackages is null) return default;
        int came = 0, left = 0;
        var coming = RoutineComers(scene, cells).ToHashSet();
        foreach (var actor in coming.Concat(scene.References.Where(reference => scene.BaseObjects[reference.Base].Signature is "NPC_" or "CREA").Select(reference => reference.FormKey)).Distinct().ToArray())
            try
            {
                if (!RoutineFree(actor) || RoutineGoal(actor) is not { } goal) continue;
                // As near as anyone can walk may still be far from the spot itself.
                var stand = RoutineStand(actor, goal);
                if (TravelRegion(stand.Cell) == TravelRegion(Placement(actor).Cell) && Apart(stand, Placement(actor)) < RoutineNear) continue;
                RiseFromSeat(actor); SetPlacement(actor, stand);
                if (Within(scene, cells, goal)) ++came; else ++left;
            }
            catch (Exception error) when (RoutineFault(error)) { }
        return (came, left);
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

    private static bool Within(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells, FalloutReferencePlacement at)
    {
        if (scene.Cell.Worldspace is null || (scene.Cell.Flags & 1) != 0) return at.Cell == scene.Cell.FormKey;
        var square = ((int)MathF.Floor(at.Position[0] / 4096), (int)MathF.Floor(at.Position[1] / 4096));
        return (cells ?? [scene.Cell]).Any(cell => cell.Coordinates == square);
    }

    /// <summary>While the player is there: looks at one person's routine at a time, and has whoever is due come in by the door.</summary>
    internal FalloutFormKey? AdvanceRoutines(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells, IReadOnlyList<float> player, long milliseconds)
    {
        if (UnloadedPackages is null || !PortalsRead) return null;
        if (_routineTurn.Count == 0) _routineTurn = new(RoutineComers(scene, cells));
        for (var skipped = 0; skipped < 64 && _routineTurn.TryDequeue(out var actor); skipped++)
        {
            if (_routineLooked.TryGetValue(actor, out var looked) && milliseconds - looked < 15000) continue;
            _routineLooked[actor] = milliseconds;
            try
            {
                if (!RoutineFree(actor) || RoutineGoal(actor) is not { } goal || !Within(scene, cells, goal)) return null;
                float From(FalloutReferencePlacement at) => MathF.Sqrt(Enumerable.Range(0, 3).Sum(axis => MathF.Pow(at.Position[axis] - player[axis], 2)));
                var here = Placement(actor);
                FalloutReferencePlacement? arrival = null;
                if (TravelRegion(here.Cell) != TravelRegion(goal.Cell) && TravelRoute(actor, here.Cell, goal.Cell) is { Count: > 0 } route)
                    arrival = TravelPortalArrival(route[^1], out _);
                // The other end of the land has no door to come through: such a one is only ever set down where nobody looks.
                if (arrival is null || !Within(scene, cells, arrival)) arrival = From(goal) > RoutineUnseen ? RoutineStand(actor, goal) : null;
                if (arrival is null) return null;
                RiseFromSeat(actor); SetPlacement(actor, arrival);
                return actor;
            }
            catch (Exception error) when (RoutineFault(error)) { return null; }
        }
        return null;
    }
}
