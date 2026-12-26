using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private FalloutGuardPackage? _guardPackage;
    private FalloutTravelProgress? _guardProgress;
    internal (FalloutGuardPackage Source, FalloutTravelProgress Progress)? GuardCombatSource =>
        _guardPackage is { ContinueCombat: true } source && _guardProgress is { } progress ? (source, progress) : null;

    private void BeginGuard(FalloutPluginRecord package, bool initializing)
    {
        var source = FalloutGuardPackage.Read(package);
        var world = _aiWorld ?? throw new NotSupportedException("Guard has no reference-world owner.");
        var actor = Appearance.Reference!.Value;
        var retained = initializing && world.Get(actor).PackageMotion?.Package == package.FormKey
            ? world.Get(actor).PackageMotion!.Guard : null;
        var progress = retained ?? source.Start(_aiStack!, world, actor);
        source.Validate(_aiStack!, world, actor, progress);
        // A post behind a door is walked to first. The door hands them on in the middle of that walk, so it is also where it is taken up again.
        if (!world.SameTravelRegion(world.Placement(actor).Cell, progress.Cell) ||
            initializing && retained is null && world.Get(actor).PackageMotion is { Travel: not null } walk && walk.Package == package.FormKey)
        {
            BeginMarkerTravel(package, initializing, new(new(source.Form, source.Flags, source.LocationType, source.Reference, 0), Post: true));
            return;
        }
        _guardPackage = source;
        _guardProgress = progress;
        _aiPackage = package;
        _travelProgress?.Cancel();
        world.Get(actor).ProcedureCaptureBlocker = retained is null
            ? "Guard approach has no first native motion observation." : null;
        if (retained is null) _packageEvents!.Change(_packageIdleSource);
        else _packageEvents!.Restore(_packageIdleSource!, false);
    }

    /// <summary>The last door to the post is behind them: from here on they go to it and stand there.</summary>
    private void EnterGuardRegion()
    {
        var world = _aiWorld!;
        var actor = Appearance.Reference!.Value;
        var package = _aiPackage ?? throw new InvalidDataException("The way to a post has no retained package.");
        var source = FalloutGuardPackage.Read(package);
        Combat!.RetirePackageMotionNavigation(package.FormKey);
        if (world.Get(actor).PackageMotion is { } motion) world.Get(actor).PackageMotion = motion with { Travel = null };
        _nativeMarkerTravel = null;
        _nativeMarkerTravelProgress = null;
        _nativeMarkerTravelDestination = null;
        _nativeMarkerTravelRestored = false;
        _guardPackage = source;
        _guardProgress = source.Start(_aiStack!, world, actor);
        world.Get(actor).ProcedureCaptureBlocker = "Guard approach has no first native motion observation.";
        Godot.GD.Print($"OPENNV_GUARD_REACHES_REGION reference={actor} package={package.FormKey}");
    }

    private void AdvanceGuard(double delta)
    {
        if (_guardPackage is not { } source || Combat is null || _aiError is not null || Combat.OwnsPose ||
            !Combat.PackageMovementReady || _conversationTarget is not null) return;
        try { _guardProgress = Combat.AdvanceGuard(_aiPackage!, source, _guardProgress!, delta); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        {
            _guardProgress = Combat.PackageMotion?.Guard ?? _guardProgress;
            Combat.StopPackageMotion();
            _aiError = error.Message;
            _failedPackage = _aiPackage?.FormKey;
            Godot.GD.PushError($"OPENNV_NATIVE_GUARD_DIVERGENCE reference={Appearance.Reference}: {_aiError}");
        }
    }
}
