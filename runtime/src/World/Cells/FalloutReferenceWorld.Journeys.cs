using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>
/// What people do with nobody there to see it. They walk to where their routine takes them, as fast as they would in full view and through the
/// same doors; once there they are done with it, its scripts run, and they go on to what is due next.
/// </summary>
internal sealed partial class FalloutReferenceWorld
{
    // A place around the player. While it is still being put together nobody looks, and everyone in it can be set down anywhere.
    private sealed record Around(FalloutCellScene Scene, IReadOnlyList<FalloutCellDefinition>? Cells, IReadOnlyList<float>? Player);
    private enum Stride { Walking, There, InSight }

    private const int RoutinesInARow = 8;
    private readonly Dictionary<FalloutFormKey, FalloutUnseenWay> _ways = [];
    private readonly Dictionary<FalloutFormKey, double> _lastLooked = [];
    private readonly HashSet<FalloutFormKey> _called = [], _led = [];
    private int _strideTurn;
    private readonly Dictionary<FalloutFormKey, bool> _listens = [];

    private double UnseenNow => HoursPassed?.Invoke() ?? 0;

    /// <summary>Somebody goes out of sight: from here on their time is counted by the clock.</summary>
    internal void LeaveSight(FalloutFormKey actor) => _lastLooked[actor] = UnseenNow;

    /// <summary>A script wants somebody out of sight to think again about what they are at. Starting over also forgets what stopped them.</summary>
    internal void EvaluateUnseen(FalloutFormKey actor, bool reset)
    {
        if (IsResident(actor)) return;
        var state = Get(actor);
        if (reset && state is { DialogueContinuation: null, Engagement: null, Investigation: null }) LeaveOff(actor);
        if (!Roused(state)) _lastLooked[actor] = UnseenNow;
        _called.Add(actor);
    }

    private void ForgetWay(FalloutFormKey actor)
    {
        Get(actor).Journey = null;
        _ways.Remove(actor);
    }

    private FalloutReferenceInstance[] Travellers() => [.. _actorInstances.Where(actor => actor.Journey is not null)];

    // Whoever is being taken along goes where they are led and nowhere else.
    private void FindLed(FalloutReferenceInstance[] travellers)
    {
        _led.Clear();
        foreach (var guide in travellers) if (guide.Journey is { Leading: true } && Charge(guide.Reference, records.GetEffective(guide.Journey.Package)) is { } led) _led.Add(led);
    }

    /// <summary>One more step for everybody who is on the road. Returns the first who came into sight.</summary>
    private FalloutFormKey? MoveTravellers(Around around)
    {
        FalloutFormKey? came = null;
        var travellers = Travellers();
        FindLed(travellers);
        _strideTurn = (_strideTurn + 1) % 10;
        for (var turn = 0; turn < travellers.Length; turn++)
        {
            var actor = travellers[turn].Reference;
            try
            {
                if (IsResident(actor))
                {
                    ForgetWay(actor);
                    continue;
                }
                var state = Get(actor);
                var now = UnseenNow;
                if (state.Journey is not { } journey) continue;
                // Whoever walks on the far side of the world is moved on less often, by longer strides.
                if (turn % 10 != _strideTurn && TravelRegion(Placement(actor).Cell) != TravelRegion(around.Scene.Cell.FormKey)) continue;
                if (!RoutineFree(actor))
                {
                    state.Journey = journey with { Hour = now };
                    continue;
                }
                if (UnloadedPackages!.Assigned(actor) is var (busy, over) && (busy != journey.Package || over))
                {
                    ForgetWay(actor);
                    _called.Add(actor);
                    continue;
                }
                if (!PortalsRead) continue;
                var stride = Step(actor, around, false, out var spare);
                if (stride == Stride.There)
                {
                    Conclude(actor, records.GetEffective(journey.Package), now, spare, journey.Leading);
                    if (LiveOn(actor, around, spare)) came ??= actor;
                }
                else if (stride == Stride.InSight) came ??= actor;
            }
            catch (Exception error) when (RoutineFault(error)) { }
        }
        return came;
    }

    /// <summary>Has one person out of sight do whatever is due, several routines in a row if they are short. True when it brought them into sight.</summary>
    private bool LiveOn(FalloutFormKey actor, Around around, double? spare = null)
    {
        var packages = UnloadedPackages!;
        var now = UnseenNow;
        var called = _called.Remove(actor);
        try
        {
            CoolDown(actor);
            for (var turn = 0; turn < RoutinesInARow; turn++)
            {
                if (IsResident(actor) || !RoutineFree(actor) || _led.Contains(actor)) return false;
                var state = Get(actor);
                var (active, done) = packages.Assigned(actor);
                var record = !called && !done && active is { } held && KeepsTo(actor, held) ? records.GetEffective(held) : packages.Due(actor, settle: true);
                called = false;
                if (state.Journey is { } former && former.Package != record?.FormKey) ForgetWay(actor);
                if (record is null)
                {
                    if (active is not null && Matters(state, active, null))
                    {
                        LeaveOff(actor);
                        packages.TakeUp(actor, null);
                    }
                    return false;
                }
                var fresh = active != record.FormKey;
                if (!fresh && done) return false;
                var ending = FalloutPackageEnding.OnArrival(records, record);
                var goal = UnseenGoal(actor, record, state.Journey?.Leading == true, ref ending);
                var stays = goal is null || state.Journey is null && Near(actor, record, goal);
                if (stays)
                {
                    // In a place about to be shown, and in sight of the player, they do it themselves.
                    if (Within(around, PlacementOf(actor)) || goal is not null && around.Player is not null && Within(around, goal)) return false;
                    if (!ending && !(fresh && Matters(state, active, record))) return false;
                }
                if (fresh || Occupied(state))
                {
                    LeaveOff(actor);
                    if (fresh) packages.TakeUp(actor, record);
                    // The script of a new routine may have moved them or given them something else to do.
                    if (_called.Contains(actor))
                    {
                        called = _called.Remove(actor);
                        continue;
                    }
                    if (!RoutineFree(actor)) return false;
                }
                if (stays)
                {
                    if (!ending) return false;
                    if (goal is not null) Put(actor, goal, around);
                    Conclude(actor, record, now, spare ?? 0, led: false);
                    continue;
                }
                var atOnce = false;
                if (state.Journey is { } journey)
                {
                    if (TravelRegion(journey.Goal.Cell) != TravelRegion(goal!.Cell) || Apart(journey.Goal, goal) > RoutineNear / 4)
                    {
                        state.Journey = journey with { Goal = goal };
                        _ways.Remove(actor);
                    }
                }
                else
                {
                    var hours = HoursUnderway(actor, record, fresh ? active : null, now, spare);
                    atOnce = double.IsInfinity(hours) || HoursPassed is null; // with no clock nobody is ever on the road
                    state.Journey = new(record.FormKey, goal!, atOnce ? now : now - hours);
                }
                var leading = state.Journey.Leading;
                var stride = Step(actor, around, atOnce, out var left);
                if (stride != Stride.There) return stride == Stride.InSight;
                Conclude(actor, record, now, left, leading);
                spare = left;
                if (!ending) return false;
            }
            return false;
        }
        finally { _lastLooked[actor] = now; }
    }

    // What must be seen through is not dropped for something else, unless a script says so.
    internal bool KeepsTo(FalloutFormKey actor, FalloutFormKey package)
    {
        var state = Get(actor);
        var record = records.GetEffective(package);
        return FalloutPackageEnding.IsSeenThrough(record) && FalloutPackageEnding.OnArrival(records, record) &&
            (state.ScriptPackage is null || (state.ScriptPackage == package) != state.ScriptPackageOver);
    }

    // Whether anything in the game would notice that somebody goes from one routine to another without leaving the spot.
    private bool Matters(FalloutReferenceInstance state, FalloutFormKey? former, FalloutPluginRecord? next) =>
        next is not null && FalloutPackageEnding.HasScripts(next) || former is { } before && FalloutPackageEnding.HasScripts(records.GetEffective(before)) ||
        state.Script is { } script && Listens(records, script.Record, _listens);

    internal static bool Listens(FalloutPluginStack records, FalloutPluginRecord script, Dictionary<FalloutFormKey, bool> known)
    {
        if (known.TryGetValue(script.FormKey, out var listens)) return listens;
        var source = script.ReadSubrecords().FirstOrDefault(field => field.Signature == "SCTX").Data;
        return known[script.FormKey] = !source.IsEmpty && FalloutDialogueTopic.ScriptText(source.Span).Contains("OnPackage", StringComparison.OrdinalIgnoreCase);
    }

    private static bool Occupied(FalloutReferenceInstance state) => state is not
    { PackageMotion: null, FurnitureContinuation: null, SandboxMarker: null, PackageIdle: null, DeferredPackageContinuation: null, ProcedureCaptureBlocker: null };

    // Somebody who was never looked at has kept to their hours all the same. Whoever was, cannot have set out before that.
    private double HoursUnderway(FalloutFormKey actor, FalloutPluginRecord record, FalloutFormKey? former, double now, double? spare)
    {
        var since = spare ?? (_lastLooked.TryGetValue(actor, out var looked) ? Math.Max(0, now - looked) : double.PositiveInfinity);
        var due = UnloadedPackages!.Hour is { } hour ? FalloutPackageEnding.HoursUnderway(record, former is { } before ? records.GetEffective(before) : null, hour) : null;
        return due is { } hours ? Math.Min(since, hours) : double.IsInfinity(since) && former is not null ? 0 : since;
    }

    /// <summary>
    /// Lets go of everything somebody was at when they went out of sight: they stand where their body was, get up from their seat and
    /// leave what they had in use to the next. Whatever had stopped them is forgotten too.
    /// </summary>
    private void LeaveOff(FalloutFormKey actor)
    {
        if (IsResident(actor)) throw new InvalidOperationException("Whoever is in sight leaves their place themselves.");
        BeginAnew(actor);
    }

    /// <summary>Lets go of all that somebody was at, in sight or not. What they had chosen to do stays theirs; they set out on it anew from where they stand.</summary>
    internal void BeginAnew(FalloutFormKey actor)
    {
        var state = Get(actor);
        var here = WhereLeft(actor);
        RiseFromSeat(actor);
        if (state.SandboxMarker is { } marker)
        {
            if (OwnsIdleMarker(marker.Marker, 0, actor)) ReleaseIdleMarker(marker.Marker, 0, actor);
            state.SandboxMarker = null;
        }
        if (state.PackageMotion is not null) state.Placement = here;
        state.PackageMotion = null;
        state.PackageIdle = null;
        state.IdleRequests = null;
        state.DialogueContinuation = null;
        state.SandboxRescan = null;
        state.CreatureScriptIdle = null;
        state.PackageBindingFailure = null;
        state.SelectionFailure = null;
        state.PendingPackageSelection = null;
        state.PendingSandboxStart = null;
        state.SandboxAdmissionFailure = null;
        state.InterruptedSandboxAdmission = null;
        state.SandboxMotionFailure = null;
        state.DeferredPackageContinuation = null;
        if (state.HeadTrackingCaptureBlocker is null)
        {
            state.HeadTracking = null;
            state.HeadTrackingRequired = false;
        }
        state.Animation.Forget();
        UnloadedPackages?.Forget(actor);
        state.ProcedureCaptureBlocker = null;
    }

    /// <summary>Whether somebody still holds something of what they were at, be it only the beat of their step.</summary>
    internal bool LeftOver(FalloutFormKey actor) => Get(actor) is var state && (Occupied(state) || state.Animation.Resource.Length != 0 || state is not
    {
        IdleRequests: null, DialogueContinuation: null, CreatureScriptIdle: null, PackageBindingFailure: null, SelectionFailure: null, PendingPackageSelection: null,
        PendingSandboxStart: null, SandboxAdmissionFailure: null, InterruptedSandboxAdmission: null, SandboxMotionFailure: null
    });

    /// <summary>
    /// Somebody's body goes. What they were at is kept as it is where it can be; where it cannot, they begin it anew from where they stand,
    /// and why is told. The dead have nothing to begin.
    /// </summary>
    internal string? PutAway(FalloutFormKey actor, string? lost)
    {
        var state = Get(actor);
        // Nobody is left to take the first step that would lift this, and the fight may end while they are out of sight.
        if (state.UnbegunGuardCaptureReady) state.ProcedureCaptureBlocker = null;
        if (state.Injury?.Dead == true || state.Ragdoll is not null) return lost;
        if (lost is null && PendingProcedureCapture(state) && state.DeferredPackageContinuation?.CanCapture(state) != true) lost = state.ProcedureCaptureBlocker ?? "a gesture in mid-course";
        if (lost is null) return null;
        BeginAnew(actor);
        LeaveSight(actor);
        return lost;
    }

    /// <summary>
    /// Where the routine somebody has takes them. Nothing when it means where they are, or when whoever it is about cannot be found. The one a
    /// routine follows, leads or wants to talk to is looked for wherever they are now, the player included.
    /// </summary>
    private FalloutReferencePlacement? UnseenGoal(FalloutFormKey actor, FalloutPluginRecord record, bool leading, ref bool ending)
    {
        // A seat is kept for as long as the routine it belongs to lasts.
        if (Get(actor).FurnitureContinuation is { } seated && seated.Assignment.Package == record.FormKey) return null;
        var procedure = FalloutPackageData.Read(record).Procedure;
        var location = FalloutPackageLocation.Read(record);
        FalloutFormKey? place = null;
        var radius = location?.Radius ?? 0;
        switch (procedure)
        {
            case 1 or 7 or 2 when !leading:
                if ((procedure == 2 ? Charge(actor, record) ?? (FalloutPackageTarget.Read(record) is { Type: 0, Form: { } led } && records.RuntimeFormId(led) == 0x14 ? records.RuntimeFormKey(0x14) : null) : Leader(actor, record)) is not { } one)
                {
                    if (procedure != 2) return null;
                    break;
                }
                place = one;
                radius = Math.Min(FalloutPackageTarget.Read(record).CountOrDistance, (int)RoutineNear);
                break;
            case 15 when location is null:
                place = FalloutPackageTarget.Read(record).Form;
                break;
            case 0 when !FalloutFindPackage.SeeksFurniture(records, record):
                try { place = FindTarget(actor, record.FormKey); }
                catch (Exception error) when (RoutineFault(error)) { ending = false; } // they look around where they were told to
                break;
            case 8 when location is null:
                place = UsedThing(actor, record);
                break;
            case 13 when ending: return UnseenBeat(actor, record) is { } beat ? Standing(beat.Circular ? beat.Points[0].Reference : beat.Points[^1].Reference) : null;
        }
        if (place is null)
        {
            if (location is null) return procedure == 6 ? EditorPlacement(actor) : null;
            if (location.Type == 2) return null;
            if (location.Type == 3) return EditorPlacement(actor);
            if (location.Type == 1 && TravelRegion(Placement(actor).Cell) == TravelRegion(location.Form!.Value)) return null;
            place = PackagePlace(actor, location.Type, location.Form);
        }
        if (place is not { } target || target == actor) return null;
        if (Standing(target, alive: procedure is 1 or 2 or 7 or 15) is not { } goal)
        {
            ending = false;
            return null;
        } // nothing to go to: they wait for it
        // Nobody stands in another's shoes: each takes a spot of their own around it.
        var angle = actor.ObjectId * 2.399963f;
        var reach = Math.Clamp(radius * .5f, 56, 320) * (.5f + actor.ObjectId % 7 / 14f);
        return goal with { Position = [goal.Position[0] + MathF.Cos(angle) * reach, goal.Position[1] + MathF.Sin(angle) * reach, goal.Position[2]] };
    }

    private FalloutReferencePlacement? Standing(FalloutFormKey one, bool alive = false)
    {
        if (records.RuntimeFormId(one) == 0x14) return LivePlayer?.Invoke()?.Copy();
        var person = records.GetEffective(one).Signature != "REFR";
        var state = Get(one);
        return state.Deleted || person && (!IsEnabled(one) || alive && state.Injury?.Dead == true) ? null : PlacementOf(one);
    }

    // Where somebody's body is, or where it was left when they went out of sight.
    private FalloutReferencePlacement PlacementOf(FalloutFormKey one) => Get(one).QuerySpatialPlacement is not null ? PlacementNow(one) :
        Get(one) is { PackageMotion: null, Engagement: null, Investigation: null } ? Placement(one) : SpatialPlacement(one, null, UnloadedPackages?.UnitsToMetres ?? 1);

    private FalloutFormKey? Leader(FalloutFormKey actor, FalloutPluginRecord record)
    {
        if (!record.ReadSubrecords().Any(field => field.Signature == "PTDT")) return null;
        var target = FalloutPackageTarget.Read(record);
        try { return target.Type switch { 0 => target.Form, 1 => PackagePlace(actor, 4, target.Form), 3 => GetLinkedRef(actor), _ => null }; }
        catch (NotSupportedException) { return null; } // nobody of the kind is near
    }

    // The one somebody is to take along, as long as that is not the player and they can come.
    private FalloutFormKey? Charge(FalloutFormKey actor, FalloutPluginRecord record) =>
        FalloutPackageData.Read(record).Procedure == 2 && Leader(actor, record) is { } charge && charge != actor && records.RuntimeFormId(charge) != 0x14 &&
        records.GetEffective(charge).Signature is "ACHR" or "ACRE" && IsEnabled(charge) && Get(charge) is { Deleted: false } one && one.Injury?.Dead != true ? charge : null;

    private FalloutFormKey? UsedThing(FalloutFormKey actor, FalloutPluginRecord record)
    {
        try { return Leader(actor, record); }
        catch (Exception error) when (RoutineFault(error)) { return null; }
    }

    private FalloutPatrolRoute? UnseenBeat(FalloutFormKey actor, FalloutPluginRecord record)
    {
        try { return FalloutPatrolRoute.Read(records, record, actor) is { Points.Count: > 0 } beat ? beat : null; }
        catch (Exception error) when (RoutineFault(error)) { return null; }
    }

    private bool Near(FalloutFormKey actor, FalloutPluginRecord record, FalloutReferencePlacement goal)
    {
        var here = PlacementOf(actor);
        // As near as anyone can walk may still be far from the spot itself.
        return TravelRegion(here.Cell) == TravelRegion(goal.Cell) && ((FalloutCellSceneReader.ReadDefinition(records, here.Cell).Flags & 1) != 0 ||
            Apart(here, goal) <= (FalloutPackageLocation.Read(record)?.Radius ?? 0) + RoutineNear || Apart(RoutineStand(actor, goal), here) < RoutineNear);
    }

    /// <summary>Moves one traveller along to where they are by now. What is left of the time once they are there is told in hours.</summary>
    private Stride Step(FalloutFormKey actor, Around around, bool atOnce, out double spare)
    {
        var state = Get(actor);
        var journey = state.Journey!;
        var now = UnseenNow;
        var record = records.GetEffective(journey.Package);
        spare = 0;
        var charge = journey.Leading ? Charge(actor, record) : null;
        if (!atOnce && !_ways.ContainsKey(actor) && PlanWay(actor, record, journey) is { } planned) _ways.Add(actor, planned);
        if (!atOnce && _ways.TryGetValue(actor, out var way))
        {
            var speed = UnloadedPackages!.Speed(actor, FalloutPackageEnding.Runs(record));
            var (leg, along) = (way.Leg, way.Along);
            var left = way.Walk(Math.Max(0, now - journey.Hour) * speed);
            var at = OnLand(way.Here);
            if (around.Player is { } player && Within(around, at))
            {
                if (Entrance(actor, way, around, player) is not { } entrance)
                {
                    // They would appear out of nothing in full view: they wait for a better moment.
                    way.Return(leg, along);
                    state.Journey = journey with { Hour = now };
                    return Stride.Walking;
                }
                ForgetWay(actor);
                Put(actor, entrance, around);
                if (charge is { } beside && !IsResident(beside)) Put(beside, Aside(entrance), around);
                return Stride.InSight;
            }
            if (left is null)
            {
                state.Journey = journey with { Hour = now };
                Put(actor, at, around);
                if (charge is { } led && !IsResident(led)) Put(led, Aside(at), around);
                return Stride.Walking;
            }
            spare = speed > 0 ? left.Value / speed : 0;
        }
        else
        {
            // The other end of the land has no door to come through: such a one is only ever set down where nobody looks.
            if (around.Player is { } player && Within(around, journey.Goal))
            {
                if (From(journey.Goal, player) <= RoutineUnseen)
                {
                    state.Journey = journey with { Hour = now };
                    return Stride.Walking;
                }
                ForgetWay(actor);
                Put(actor, journey.Goal, around);
                return Stride.InSight;
            }
            spare = atOnce ? double.PositiveInfinity : Math.Max(0, now - journey.Hour);
        }
        ForgetWay(actor);
        Put(actor, journey.Goal, around);
        if (charge is { } companion && !IsResident(companion)) Put(companion, Aside(journey.Goal), around);
        return Stride.There;
    }

    private static FalloutReferencePlacement Aside(FalloutReferencePlacement at) => at with { Position = [at.Position[0] + 64, at.Position[1] + 64, at.Position[2]] };

    private static float From(FalloutReferencePlacement at, IReadOnlyList<float> player) =>
        MathF.Sqrt(Enumerable.Range(0, 3).Sum(axis => MathF.Pow(at.Position[axis] - player[axis], 2)));

    // The door they came through, or else the last spot of their way that is too far off to be noticed.
    private FalloutReferencePlacement? Entrance(FalloutFormKey actor, FalloutUnseenWay way, Around around, IReadOnlyList<float> player)
    {
        var interior = (around.Scene.Cell.Flags & 1) != 0;
        if (!interior && From(way.Here, player) > RoutineUnseen) return OnLand(way.Here);
        if (way.Current.Arrival is { } door && Within(around, door)) return door;
        for (var along = way.Along - 256; !interior && along > 0; along -= 256)
        {
            var at = OnLand(way.Current.At(along));
            if (!Within(around, at)) break;
            if (From(at, player) > RoutineUnseen) return at;
        }
        return null;
    }

    /// <summary>
    /// The way there: from door to door by the linked pairs, along the walking map of a stretch where it has been read already and straight over
    /// the ground elsewhere. Nothing when no open door leads there.
    /// </summary>
    private FalloutUnseenWay? PlanWay(FalloutFormKey actor, FalloutPluginRecord record, FalloutActorJourney journey)
    {
        var legs = new List<FalloutUnseenLeg>();
        var here = Placement(actor);
        FalloutReferencePlacement? arrival = null;
        var goal = journey.Goal;
        FalloutUnseenLeg Leg(float[] to, float turn) => new(here.Cell, Path(here.Cell, here.Position, to), turn, arrival);
        var beat = FalloutPackageData.Read(record).Procedure == 13 && FalloutPackageEnding.OnArrival(records, record) ? UnseenBeat(actor, record) : null;
        if (beat is not null) goal = Placement(beat.Points[0].Reference);
        if (TravelRegion(here.Cell) != TravelRegion(goal.Cell))
        {
            if (!PortalsRead) return null;
            IReadOnlyList<FalloutFormKey> doors;
            try { doors = TravelRoute(actor, here.Cell, goal.Cell); }
            catch (Exception error) when (RoutineFault(error)) { return null; }
            if (doors.Count == 0) return null;
            foreach (var door in doors)
            {
                legs.Add(Leg(Placement(door).Position, 0));
                here = arrival = TravelPortalArrival(door, out _);
            }
        }
        legs.Add(Leg(goal.Position, goal.RotationRadians[2]));
        if (beat is not null && beat.Points.Count > 1)
        {
            var points = beat.Points.Select(point => point.Position);
            if (beat.Circular) points = points.Append(beat.Points[0].Position);
            legs.Add(new(goal.Cell, [.. points], journey.Goal.RotationRadians[2], null));
        }
        return new(legs);
    }

    private IReadOnlyList<float[]> Path(FalloutFormKey cell, float[] from, float[] to)
    {
        if (_travelNavigation.TryGetValue(TravelRegion(cell), out var map) && FalloutUnseenLeg.Apart(from, to) < 4 * 4096)
            try
            {
                return [from, .. map.FindPath(new(from[0], from[1], from[2]), new Vector3(to[0], to[1], to[2])).Select(point => new[] { point.X, point.Y, point.Z }), to];
            }
            catch (Exception error) when (RoutineFault(error)) { }
        return [from, to];
    }

    // Over the land one square follows another; each is a cell of its own.
    private FalloutReferencePlacement OnLand(FalloutReferencePlacement at)
    {
        var cell = FalloutCellSceneReader.ReadDefinition(records, at.Cell);
        if ((cell.Flags & 1) != 0 || cell.Worldspace is not { } world) return at;
        try { return at with { Cell = (_encounterGrid ??= new(records)).SpatialCell(world, at.Position[0], at.Position[1]) }; }
        catch (Exception error) when (RoutineFault(error)) { return at; } // beyond the land
    }

    // Around the player the place is told that somebody came or went; elsewhere nothing has to be put together anew.
    private void Put(FalloutFormKey actor, FalloutReferencePlacement at, Around around)
    {
        var state = Get(actor);
        at = OnLand(at);
        if (Within(around, at) || Within(around, Placement(actor)))
        {
            var journey = state.Journey;
            var way = _ways.GetValueOrDefault(actor);
            if (Occupied(state)) LeaveOff(actor);
            SetPlacement(actor, Within(around, at) ? RoutineStand(actor, at) : at);
            state.Journey = journey;
            if (way is not null) _ways[actor] = way;
            return;
        }
        if (_led.Contains(actor) && Occupied(state)) LeaveOff(actor);
        at.Validate();
        state.Placement = at.Copy();
        state.RegionCellAttached = false;
    }

    // They are there. Whoever fetches somebody first now leads them on; everyone else does what they came for.
    private void Conclude(FalloutFormKey actor, FalloutPluginRecord record, double now, double spare, bool led)
    {
        var state = Get(actor);
        var package = FalloutScriptPackage.Read(record);
        var ends = FalloutPackageEnding.OnArrival(records, record);
        switch (package.Procedure)
        {
            case 2 when ends && !led && Charge(actor, record) is { } charge && !IsResident(charge) && Apart(PlacementOf(charge), Placement(actor)) < RoutineNear / 2 &&
                    TravelRegion(PlacementOf(charge).Cell) == TravelRegion(Placement(actor).Cell):
                var last = true;
                if (UnseenGoal(actor, record, leading: true, ref last) is { } destination && RoutineFree(charge) && !_led.Contains(charge))
                {
                    LeaveOff(charge);
                    ForgetWay(charge);
                    _led.Add(charge);
                    state.Journey = new(record.FormKey, destination, double.IsFinite(spare) ? now - spare : now - 24 * 365, Leading: true);
                    return;
                }
                break;
            case 0 when ends:
                TakeFound(actor, record, UnloadedPackages!.Level, UnloadedPackages.Globals);
                break;
            case 8 when ends && UsedThing(actor, record) is { } thing:
                if (UnloadedPackages!.Use?.Invoke(actor, thing) != true) FalloutPackageParts.Report(record.FormKey, "using a thing with nobody there to see it");
                break;
            case 13 when ends:
                foreach (var point in UnseenBeat(actor, record)?.Points ?? []) if (point.Arrival is { } reached) UnloadedPackages!.Reach(actor, reached);
                break;
            case 15 when ends:
                FalloutPackageParts.Report(record.FormKey, "a talk that nobody was there to hear");
                break;
        }
        _ = RequirePackageDoorActions(actor, package, "PLDT");
        if (ends) UnloadedPackages!.Finish(actor);
    }
}
