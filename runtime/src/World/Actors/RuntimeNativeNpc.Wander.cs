using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private FalloutWanderPackage? _wanderPackage;
    private bool _captureWanderOrigin;
    private const string WanderBlocker = "Wander continuation: ";

    private void BeginWander(FalloutPluginRecord package, bool initializing)
    {
        var source = FalloutWanderPackage.Read(package);
        var motion = initializing && Combat!.PackageMotion?.Package == source.Form ? Combat.PackageMotion : null;
        if (motion != null)
        {
            if (motion.Wander == null || motion.Sandbox != null || motion.EatPackage != null || motion.FindFood != null)
                throw new InvalidDataException("Stored movement belongs to a different Wander procedure.");
            _ = source.Origin(_aiWorld!, Appearance.Reference!.Value);
            _aiWorld!.ValidatePackageWander(Appearance.Reference.Value, motion.Wander);
            _packageEvents!.Restore(_packageIdleSource!, false);
        }
        else _packageEvents!.Change(_packageIdleSource);
        _captureWanderOrigin = motion == null && source.Area.Type == 2;
        _wanderPackage = source;
        _aiPackage = package;
        _packageIdles = null;
        if (motion == null)
            _aiReferenceState!.ProcedureCaptureBlocker = WanderBlocker + "waiting for a live motion request.";
    }

    private void EndWander()
    {
        if (_wanderPackage is null) return;
        if (_aiReferenceState?.ProcedureCaptureBlocker?.StartsWith(WanderBlocker, StringComparison.Ordinal) == true)
            _aiReferenceState.ProcedureCaptureBlocker = null;
        if (_aiReferenceState?.PackageMotion?.Package == _wanderPackage.Form)
            _aiReferenceState.PackageMotion = null;
        _captureWanderOrigin = false;
        _wanderPackage = null;
    }

    private void AdvanceWander(double delta)
    {
        if (Combat is null || _aiError is not null || Combat.OwnsPose ||
            !Combat.PackageMovementReady || _conversationTarget != null) return;
        try
        {
            if (_captureWanderOrigin)
            {
                _aiWorld!.CaptureActorPackageStartLocation(Appearance.Reference!.Value, Skeleton.UnitsToMetres);
                _captureWanderOrigin = false;
            }
            if (Combat.AdvanceWander(_aiPackage!, _wanderPackage!, delta) &&
                _aiReferenceState!.ProcedureCaptureBlocker?.StartsWith(WanderBlocker, StringComparison.Ordinal) == true)
                _aiReferenceState.ProcedureCaptureBlocker = null;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        {
            Combat.StopPackageMotion();
            _aiError = error.Message;
            _failedPackage = _aiPackage!.FormKey;
            _aiReferenceState!.ProcedureCaptureBlocker = WanderBlocker + error.Message;
            GD.PushError($"OPENNV_NATIVE_WANDER_DIVERGENCE reference={Appearance.Reference}: {_aiError}");
        }
    }
}

internal sealed partial class RuntimeNativeActorCombat
{
    internal bool AdvanceWander(FalloutPluginRecord package, FalloutWanderPackage source, double delta)
    {
        var context = _context ?? throw new NotSupportedException("Wander has no gameplay context.");
        var busy = context.DialogueBusy ?? throw new NotSupportedException("Wander has no dialogue participant owner.");
        if (busy(_state.Reference)) return false;
        var request = _state.PackageMotion?.Package == package.FormKey ? _state.PackageMotion.Wander : null;
        if (request is null || request.Arrived)
        {
            var center = source.Origin(_world, _state.Reference);
            if (!_world.SameTravelRegion(center.Cell, _world.Placement(_state.Reference).Cell))
                throw new NotSupportedException("Wander location requires another travel region.");
            request = _world.BeginPackageWander(_state.Reference,
                new Vector3(center.Position[0], center.Position[1], center.Position[2]), source.Area.Radius,
                _records.NumericSettings, context.Globals, _skeleton.UnitsToMetres);
        }
        AdvancePackageWander(package, request, source.Running, source.WeaponDrawn, delta);
        return true;
    }
}
