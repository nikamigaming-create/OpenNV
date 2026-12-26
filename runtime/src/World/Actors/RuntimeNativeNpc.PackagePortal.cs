using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

// The way through a door to whoever they follow, to a point of their round, or to where they are to talk.
internal partial class RuntimeNativeNpc
{
    private NativeActorPackagePortal? _packagePortal;
    private FalloutFormKey? PortalPackage => _followPackage?.Form ?? _dialoguePackage?.Form ?? _patrol?.Package;
    private FalloutFormKey PortalCell => _followPackage is { } follow ? NativeActorFollowTarget.Cell(_aiStack!, _aiWorld!, Combat!, follow.Target)
        : _dialoguePackage is not null ? _aiWorld!.EditorPlacement(Appearance.Reference!.Value).Cell
        : _aiWorld!.Placement(_patrol!.Points[_patrolProgress!.Index].Reference).Cell;
    private bool PortalPackageActive => _aiError is null && PortalPackage is { } form && form == CurrentPackage &&
        _packageEvents?.Active?.Form == form && _requestedSelection is null && (_followPackage is not { } follow || _aiWorld!.IsEnabled(follow.Target));

    private NativeActorPackagePortal PackagePortal => _packagePortal ??= new(this, Combat!, _aiStack!, _aiWorld!,
        _aiReferenceState!, Skeleton.UnitsToMetres, () => _aiStack!.GetEffective(PortalPackage!.Value), () => PortalCell,
        () => PortalPackageActive, PortalPlaybackReady, error =>
        {
            _aiError = error;
            _failedPackage = _aiPackage?.FormKey;
            _aiReferenceState!.ProcedureCaptureBlocker = error;
            if (_followPackage is not null) _followOwnedBlocker = error;
        });

    /// <summary>One more stride towards a place beyond a door; false when the place is on this side.</summary>
    private bool AdvancePackagePortal(FalloutFormKey cell, bool running, double delta, Action? moved = null)
    {
        if (_aiWorld!.SameTravelRegion(_aiWorld.Placement(Appearance.Reference!.Value).Cell, cell)) return false;
        if (PortalPackageActive) PackagePortal.Advance(cell, running, sneaking: false, delta, moved);
        return true;
    }

    private void ClearPackagePortal()
    {
        _packagePortal?.Retire();
        _packagePortal = null;
    }
}
