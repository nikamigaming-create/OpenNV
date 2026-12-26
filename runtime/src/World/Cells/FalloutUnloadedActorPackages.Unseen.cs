using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

// The routines of people out of sight that really begin and end: their scripts run and are heard as they are when somebody watches.
internal sealed partial class FalloutUnloadedActorPackages
{
    private bool _unseen;

    /// <summary>Lets the script of somebody out of sight hear which routines began, ended or changed.</summary>
    internal Action<FalloutFormKey>? Heard { get; init; }
    /// <summary>Has somebody's own script take its hourly turn, given the seconds that count for it.</summary>
    internal Action<FalloutFormKey, double>? Thinks { get; init; }
    /// <summary>Has somebody out of sight use a thing. False when nothing of it can be carried out.</summary>
    internal Func<FalloutFormKey, FalloutFormKey, bool>? Use { get; init; }

    internal double? Hour => clock?.Hour;
    internal float UnitsToMetres => unitsToMetres;
    internal int Level => playerLevel();
    internal FalloutGlobalState? Globals => globals;

    internal double Seconds(double hours) => hours * 3600 / Math.Max(1, clock?.TimeScale ?? 1);
    internal double Hours(double seconds) => seconds * Math.Max(1, clock?.TimeScale ?? 1) / 3600;

    internal double Speed(FalloutFormKey actor, bool runs)
    {
        double speed = FalloutGameSettingFloats.Read(records, "fMoveBaseSpeed");
        if (runs) speed *= FalloutGameSettingFloats.Read(records, "fMoveRunMult");
        try { speed *= Math.Max(0, world.ActorValue(actor, "speedmult")) / 100; }
        catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error)) { }
        return FalloutUnseenWay.UnitsPerHour(speed, clock?.TimeScale ?? 0);
    }

    internal (FalloutFormKey? Package, bool Done) Assigned(FalloutFormKey actor) => _actors.TryGetValue(actor, out var events)
        ? (events.Active?.Form, events.Done) : world.Get(actor).PackageAssignment is { } saved ? (saved.Package, saved.Done) : (null, false);

    /// <summary>Nothing of what somebody was at when they went out of sight has to be picked up again.</summary>
    internal void Forget(FalloutFormKey actor) => _deferred.Remove(actor);

    /// <summary>Somebody out of sight leaves what they did and starts on something else, or on nothing.</summary>
    internal void TakeUp(FalloutFormKey actor, FalloutPluginRecord? next) =>
        Publish(actor, events => events.Change(next is null ? null : FalloutScriptPackage.Read(next)));

    /// <summary>Somebody out of sight has done what they set out to do.</summary>
    internal void Finish(FalloutFormKey actor) => Publish(actor, events => events.Complete());

    /// <summary>What is to happen where a beat stops, as when its walker is seen stopping there.</summary>
    internal void Reach(FalloutFormKey actor, FalloutPackageEvent stop)
    {
        try { execute(stop, actor); }
        catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error))
        { FalloutPackageParts.Report(stop.Package.FormKey, $"what is left of the script of this stop for {actor}: {error.Message}"); }
    }

    private void Publish(FalloutFormKey actor, Action<FalloutPackageEvents> step)
    {
        if (world.IsResident(actor)) throw new InvalidOperationException("Whoever is in sight ends their routines themselves.");
        var events = Lifecycle(actor);
        var before = events.Revision;
        var outer = _unseen;
        _unseen = true;
        try { step(events); }
        finally { _unseen = outer; }
        if (!_actors.TryGetValue(actor, out var now) || now != events) return;
        // Nothing of a body is left behind that would have to be picked up again: whoever sees them next sees them at it.
        _deferred.Remove(actor);
        var state = world.Get(actor);
        state.PackageAssignment = FalloutActorPackageAssignment.Capture(records, events);
        state.DeferredPackageContinuation = null;
        if (state.ProcedureCaptureBlocker == ContinuationBlocker) state.ProcedureCaptureBlocker = null;
        if (events.Revision != before) Heard?.Invoke(actor);
    }

    private FalloutPackageEvents Lifecycle(FalloutFormKey actor)
    {
        if (_actors.TryGetValue(actor, out var events) && events.Error is null) return events;
        var state = world.Get(actor);
        var broken = events;
        events = new((package, kind) => Dispatch(actor, package, kind));
        if (broken is not null)
        {
            // A script that failed once is no reason to stand still for good.
            if (broken.Active is { } at) events.Restore(at, broken.Done);
            events.RestoreHistory(broken.Revision, broken.LastEvent, broken.LastPackage);
        }
        else if (state.DeferredPackageContinuation is { } deferred)
        {
            deferred.Assignment.Bind(records, events);
            events.RestoreHistory(deferred.Revision, "POBA", deferred.Assignment.Package);
        }
        else state.PackageAssignment?.Bind(records, events);
        return _actors[actor] = events;
    }
}
