using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal enum FalloutSandboxMarkerPhase { Approach, Readiness, Dispatch, Playback, Retiring }

internal sealed record FalloutActorSandboxMarkerContinuation(FalloutActorPackageAssignment Assignment,
    long EventRevision, string? LastEvent, FalloutFormKey? LastPackage, string? LastPackageSha256,
    ulong RandomState, double PollRemaining, FalloutScheduleTime? ScheduleTime, FalloutFormKey? SelectedPackage,
    FalloutActorActivitySnapshot Activity, FalloutFaceBlinkSnapshot? Blink,
    FalloutFormKey Marker, FalloutFormKey Source, string SourceSha256, FalloutSandboxMarkerPhase Phase,
    float[]? Floor, bool PendingSelectionAccepted = false, FalloutFormKey? PendingPackage = null, bool PendingSelectionForced = false,
    int? NativePhase = null)
{
    internal const string CaptureBlocker = "Sandbox marker approach, request and reservation continuation.";
    internal FalloutFormKey Package => Assignment.Package;
    internal string PackageSha256 => Assignment.Sha256;

    internal void Validate()
    {
        Assignment.Validate();
        Activity.Validate();
        Blink?.Validate();
        if (!FalloutActorFurnitureContinuation.ValidKey(Package) || !FalloutActorFurnitureContinuation.ValidKey(Marker) ||
            !FalloutActorFurnitureContinuation.ValidKey(Source) || !FalloutActorFurnitureContinuation.ValidHash(PackageSha256) ||
            !FalloutActorFurnitureContinuation.ValidHash(SourceSha256) || !Enum.IsDefined(Phase) ||
            NativePhase is not (null or 2 or 3) ||
            Phase is FalloutSandboxMarkerPhase.Approach or FalloutSandboxMarkerPhase.Retiring && NativePhase is not null ||
            Floor is not null && (Floor.Length != 3 || Floor.Any(value => !float.IsFinite(value))) ||
            PendingPackage is { } pending && !FalloutActorFurnitureContinuation.ValidKey(pending) ||
            !PendingSelectionAccepted && (PendingPackage is not null || PendingSelectionForced) ||
            PendingSelectionAccepted && Phase != FalloutSandboxMarkerPhase.Retiring || Assignment.Done ||
            !double.IsFinite(PollRemaining) || PollRemaining < 0 || EventRevision < 0 || EventRevision == long.MaxValue ||
            (EventRevision == 0 ? LastEvent is not null || LastPackage is not null || LastPackageSha256 is not null :
                LastEvent is not ("POBA" or "POCA" or "POEA") || LastPackage is null || !FalloutActorFurnitureContinuation.ValidHash(LastPackageSha256)) ||
            SelectedPackage is { } selected && !FalloutActorFurnitureContinuation.ValidKey(selected))
            throw new InvalidDataException("Saved Sandbox marker has invalid source, physical or selection state.");
    }

    internal void Validate(FalloutPluginStack records, FalloutReferenceWorld world, FalloutReferenceInstance actor, bool live = false)
    {
        // A restoring native owner has registered its callbacks before its
        // own event lifecycle is rebound. Only relocation uses a live clock.
        ValidateParent(records, world, actor, live);
        if (actor.PackageMotion is not { Sandbox: { Activity: FalloutSandboxActivity.IdleMarker } activity } motion ||
            motion.Package != Package || activity.Target != Marker)
            throw new InvalidDataException($"Saved Sandbox marker for {actor.Reference} has no matching approach.");
    }

    // A previous writer detached the route on MoveTo but could save the
    // disabled actor with its old approach reservation. A foreign CELL,
    // no motion and no issued request distinguish this from a live claim.
    internal bool DetachedOnLoad(FalloutPluginStack records, FalloutReferenceWorld world, FalloutReferenceInstance actor)
    {
        var marker = world.Get(Marker);
        if (Phase != FalloutSandboxMarkerPhase.Approach || actor.Enabled || actor.PackageMotion is not null ||
            actor.Placement is not { } target || target.Cell == actor.Cell || actor.IdleRequests is not null ||
            actor.DeletePending || actor.Deleted || actor.Taken || actor.Injury?.Dead == true ||
            target.Cell == (marker.Placement?.Cell ?? marker.Cell)) return false;
        ValidateParent(records, world, actor);
        return true;
    }

    private void ValidateParent(FalloutPluginStack records, FalloutReferenceWorld world, FalloutReferenceInstance actor, bool live = false)
    {
        Validate();
        var package = records.GetEffective(Package);
        var marker = world.Get(Marker);
        var source = records.GetEffective(Source);
        var kind = records.GetEffective(actor.Base).Signature;
        if (kind is not ("NPC_" or "CREA") || package.Signature != "PACK" || source.Signature != "IDLM" ||
            !FalloutActorFurnitureContinuation.RecordHash(package).Equals(PackageSha256, StringComparison.OrdinalIgnoreCase) ||
            !FalloutActorFurnitureContinuation.RecordHash(source).Equals(SourceSha256, StringComparison.OrdinalIgnoreCase) || marker.Base != Source ||
            (live ? actor.CurrentAssignment : actor.PackageAssignment) is not { Done: false } assignment || assignment.Package != Package ||
            !string.Equals(assignment.Sha256, PackageSha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException($"Saved Sandbox marker for {actor.Reference} disagrees with its source or parent package.");
        _ = FalloutSandboxPackage.Read(package);
        if (LastPackage is { } previous && !FalloutActorFurnitureContinuation.RecordHash(records.GetEffective(previous))
            .Equals(LastPackageSha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Saved Sandbox marker event package differs from its source.");
        if (Blink is not null && Blink.Settings != FalloutFaceBlinkSettings.Read(records))
            throw new InvalidDataException("Saved Sandbox marker blink settings differ from source.");
        if (NativePhase == 3 && (actor.SandboxIdleSelection?.SelectedIdle is not { } selectedIdle ||
            records.GetEffective(selectedIdle).Signature != "IDLE"))
            throw new InvalidDataException("Active Sandbox marker has no retained source IDLE selection.");
        if (kind == "CREA")
        {
            if (Blink is not null || PendingSelectionAccepted || Phase == FalloutSandboxMarkerPhase.Retiring ||
                SelectedPackage != Package || RandomState != actor.SoundRandom.State ||
                Phase == FalloutSandboxMarkerPhase.Playback &&
                (actor.CreatureScriptIdle is not { Owner: "sandbox-marker" } request ||
                 actor.SandboxIdleSelection?.SelectedIdle != request.Animation.Idle ||
                 !FalloutIdleCollection.Read(source).Idles.Contains(request.Animation.Idle)))
                throw new InvalidDataException("Creature IDLM continuation disagrees with its approach or issued source clip.");
        }
        else if (Phase == FalloutSandboxMarkerPhase.Playback && actor.IdleRequests is null)
            throw new InvalidDataException("Sandbox marker playback has no retained source request owner.");
    }

    internal FalloutActorSandboxMarkerContinuation Copy() => this with { Floor = Floor?.ToArray(), Blink = Blink?.Copy() };
}
