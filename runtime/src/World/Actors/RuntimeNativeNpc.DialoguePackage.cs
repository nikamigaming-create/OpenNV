using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private FalloutDialoguePackage? _dialoguePackage;
    private bool _dialoguePackageRequested;
    private bool _dialogueWaitReached;
    private bool _dialogueNativeMovement;
    private Vector3 _dialogueWaitPosition;
    private bool _dialogueWaitPositionPending;
    private (Vector3 Authored, Vector3 Floor)? _dialogueTargetDestination;
    private Vector3? _dialogueWaitFloor;
    /// <summary>Begins the conversation, or says no while somebody it needs is still talking.</summary>
    internal Func<FalloutDialoguePackage, Action, bool>? BeginPackageDialogue { get; set; }
    internal Func<FalloutFormKey, Node3D?>? ResolveDialogueTarget { get; set; }
    internal Func<bool>? PackageSpeechBusy { get; set; }
    internal Func<bool>? NpcDialogueActive { get; set; }

    private void ConfigureSeatedDialogue(FalloutDialoguePackage dialogue, bool completed)
    {
        _dialoguePackage = dialogue;
        _dialoguePackageRequested = completed;
        _dialogueWaitReached = _sitting == 1;
        _dialogueNativeMovement = false;
        _dialogueWaitPositionPending = !IsInsideTree();
        if (!_dialogueWaitPositionPending) _dialogueWaitPosition = GlobalPosition;
        _dialogueWaitFloor = null;
        _dialogueTargetDestination = null;
    }

    private void BeginDialoguePackage(FalloutPluginRecord package, FalloutPlacedReference? wait, bool initializing)
    {
        if (wait is not null && _aiStack!.GetEffective(wait.Base).Signature == "FURN")
        {
            var seated = FalloutDialoguePackage.ReadSeated(package, _packageIdleSource!, wait.FormKey);
            ConfigureSeatedDialogue(seated, false);
            try
            {
                if (!TryBeginFurniturePackage(package, wait, _aiStack.GetEffective(wait.Base), initializing: false))
                    throw new NotSupportedException("Dialogue waiting furniture has no available source seat.");
            }
            catch
            {
                ClearDialoguePackage();
                throw;
            }
            return;
        }
        var dialogue = FalloutDialoguePackage.Read(package);
        if (dialogue.TriggerLocation is not null && _aiStack!.RuntimeFormId(dialogue.Target) != 0x14 && dialogue.ControlsTargetMovement)
            FalloutPackageParts.Report(package.FormKey, "leading the listener to where they meet");
        var motion = _aiWorld?.Get(Appearance.Reference!.Value).PackageMotion;
        var restored = initializing && motion?.Package == package.FormKey && motion.DialogueCompleted;
        if (restored && wait is not null)
            throw new InvalidDataException("Saved dialogue completion differs from its supported source procedure.");
        // An unowned furniture/object waiting location cannot publish a running
        // dialogue procedure before its movement owner is admitted. The failed
        // source selection still retains its explicit pre-begin continuation.
        if (wait is not null) RequireTravelMarker(package, wait);
        _dialoguePackage = dialogue;
        _dialoguePackageRequested = restored;
        _dialogueNativeMovement = wait is null;
        _dialogueWaitReached = restored || wait is null && _packageIdleSource!.LocationType != 3;
        _dialogueWaitPositionPending = !IsInsideTree() || !ResolveDialogueWaitPosition();
        _dialogueWaitFloor = null;
        _dialogueTargetDestination = null;
        _aiPackage = package;
        if (_aiWorld is { } world)
        {
            var state = world.Get(Appearance.Reference!.Value);
            state.ProcedureCaptureBlocker = restored ? null : FalloutActorDialogueContinuation.CaptureBlocker;
            if (!restored && motion?.Package == package.FormKey) state.PackageMotion = motion with { DialogueCompleted = false };
        }
        if (wait is not null) StartTravel(package, wait);
        if (restored) _packageEvents!.Restore(_packageIdleSource!, true);
        else _packageEvents!.Change(_packageIdleSource);
        CompletePendingTravel();
    }

    private void ClearDialoguePackage()
    {
        if (_dialoguePackage is not null && _aiWorld is { } world)
        {
            var state = world.Get(Appearance.Reference!.Value);
            state.DialogueContinuation = null;
            if (state.ProcedureCaptureBlocker == FalloutActorDialogueContinuation.CaptureBlocker) state.ProcedureCaptureBlocker = null;
        }
        _dialoguePackage = null;
        _dialoguePackageRequested = false;
        _dialogueNativeMovement = false;
        _dialogueTargetDestination = null;
        _dialogueWaitFloor = null;
    }

    /// <summary>Finds where they are to wait; false while that place lies beyond a door.</summary>
    private bool ResolveDialogueWaitPosition()
    {
        if (_packageIdleSource!.LocationType != 3)
        {
            _dialogueWaitPosition = GlobalPosition;
            return true;
        }
        var world = _aiWorld ?? throw new NotSupportedException("Dialogue editor wait has no reference placement owner.");
        var placement = world.EditorPlacement(Appearance.Reference!.Value);
        if (!world.SameTravelRegion(placement.Cell, _aiCell!.Cell.FormKey)) return false;
        _dialogueWaitPosition = GetParent<Node3D>().ToGlobal(new Vector3(placement.Position[0], placement.Position[2],
            -placement.Position[1]) * Skeleton.UnitsToMetres);
        return true;
    }

    private void AdvanceDialogueTarget(double delta)
    {
        try { AdvanceDialoguePackage(delta); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        {
            Combat?.StopPackageMotion();
            _aiError = error.Message;
            _failedPackage = _aiPackage?.FormKey;
            GD.PushError($"OPENNV_NATIVE_DIALOGUE_PACKAGE_DIVERGENCE reference={Appearance.Reference}: {_aiError}");
        }
    }

    private void AdvanceDialoguePackage(double delta = 0)
    {
        if (_dialoguePackage is not { } dialogue || _dialoguePackageRequested || _aiError is not null) return;
        if (_seat is not null && (_furnitureApproaching || _sitting != 1)) return;
        if (_dialogueWaitPositionPending)
        {
            if (!ResolveDialogueWaitPosition())
            {
                if (Combat is null || Combat.OwnsPose || !Combat.PackageMovementReady || _conversationTarget is not null) return;
                _ = AdvancePackagePortal(_aiWorld!.EditorPlacement(Appearance.Reference!.Value).Cell, dialogue.Running, delta);
                return;
            }
            _dialogueWaitPositionPending = false;
        }
        if (PackageSpeechBusy?.Invoke() == true)
        {
            Combat?.StopPackageMotion();
            return;
        }
        if (!_dialogueWaitReached)
        {
            if (_dialogueNativeMovement)
            {
                if (Combat is null || Combat.OwnsPose || !Combat.PackageMovementReady || _conversationTarget is not null) return;
                var floor = _dialogueWaitFloor ??= Combat.ProjectPackageDestination(_dialogueWaitPosition);
                var radius = Math.Max(SafeMargin * 8, _packageIdleSource!.LocationRadius * Skeleton.UnitsToMetres);
                Combat.AdvancePackageMotion(_aiPackage!, floor, radius, dialogue.Running, delta,
                    dialogue.WeaponDrawn, requireArrivalHeight: true);
                if (!IsOnFloor() || GlobalPosition.DistanceTo(floor) > radius) return;
                Combat.StopPackageMotion();
            }
            else if (_travelActive) return;
            _dialogueWaitReached = true;
        }
        if (_dialogueNativeMovement && (Combat is null || Combat.OwnsPose || !Combat.PackageMovementReady || _conversationTarget is not null)) return;
        var playerTarget = _aiStack!.RuntimeFormId(dialogue.Target) == 0x14;
        if (playerTarget && Combat?.PackagePlayerCell is { } playerCell &&
            !_aiWorld!.SameTravelRegion(playerCell, _aiCell!.Cell.FormKey)) return;
        if (!playerTarget && _aiWorld?.IsEnabled(dialogue.Target) == false) return;
        var targetNode = ResolveDialogueTarget is { } resolve ? resolve(dialogue.Target) : playerTarget ?
            Combat?.PackagePlayer ?? GetTree().Root.FindChildren("*", "", true, false).OfType<RuntimeNativePlayer>()
                .SingleOrDefault(player => player.CollisionResident) :
            GetTree().Root.FindChildren("*", "", true, false).OfType<Node3D>().SingleOrDefault(actor =>
                actor is RuntimeNativeNpc npc && npc.Appearance.Reference == dialogue.Target ||
                actor is RuntimeNativeCreature creature && creature.Appearance.Reference == dialogue.Target);
        if (targetNode is null)
        {
            if (!playerTarget && _aiWorld?.Get(dialogue.Target).Cell == _aiCell!.Cell.FormKey)
                throw new NotSupportedException($"Resident dialogue target {dialogue.Target} has no source presentation owner.");
            return;
        }
        if (!targetNode.IsVisibleInTree()) return;
        // A zero-radius furniture trigger refers to occupancy. The authored
        // marker offsets put seated bodies away from the furniture pivot.
        if (_seat is not null && dialogue.TriggerLocation is { Type: 0, Reference: { } seatTarget, Radius: 0 } &&
            _aiStack!.GetEffective(_aiWorld!.Get(seatTarget).Base).Signature == "FURN" &&
            (targetNode is not RuntimeNativeNpc other || other.CurrentFurniture != seatTarget || other.SittingState != 3)) return;
        var target = targetNode.GlobalPosition;
        var talkingActivator = !playerTarget && _aiWorld!.IsTalkingActivator(dialogue.Target);
        var approach = target;
        if (talkingActivator && _dialogueNativeMovement)
        {
            if (_dialogueTargetDestination is not { } previous || !previous.Authored.IsEqualApprox(target))
                _dialogueTargetDestination = (target, Combat!.ProjectPackageDestination(target));
            approach = _dialogueTargetDestination.Value.Floor;
        }
        var distance = dialogue.ActivationDistance * Skeleton.UnitsToMetres;
        // The chair fixes the speaker pose even when the package has no
        // listener marker (PLD2). Use its ordinary activation distance then.
        var waitForTarget = _seat is not null || dialogue.WaitsForTarget(_packageIdleSource!);
        if (dialogue.RequiresTriggerRegion(_packageIdleSource!) &&
            !DialogueTriggerContains(dialogue.TriggerLocation!, target)) return;
        if (waitForTarget && GlobalPosition.DistanceTo(target) > distance) return;
        if (_dialogueNativeMovement)
        {
            Combat!.AdvancePackageMotion(_aiPackage!, waitForTarget ? _dialogueWaitPosition : approach,
                waitForTarget ? 0 : distance, dialogue.Running, delta, dialogue.WeaponDrawn, requireArrivalHeight: true);
            if (!IsOnFloor()) return;
        }
        var origin = GlobalPosition;
        if (talkingActivator)
        {
            origin = HeadTargetPoint ?? throw new NotSupportedException("Talking activator reach has no source head pose.");
        }
        if (origin.DistanceTo(target) > distance)
        {
            if (!waitForTarget && !_dialogueNativeMovement && !_travelActive)
            {
                StartTravelTo(_aiPackage!, dialogue.Target, new(Basis, GetParent<Node3D>().ToLocal(target)), "dialogue-target");
                CompletePendingTravel();
            }
            return;
        }
        if (Combat?.PackagePlayer?.ModalInput == true || PackageSpeechBusy?.Invoke() == true) return;
        _travelProgress?.Cancel();
        if (_seat is null) PlayLocomotion(false);
        _dialoguePackageRequested = true;
        var begun = (BeginPackageDialogue ?? throw new NotSupportedException("Dialogue package has no conversation owner."))(dialogue, () =>
        {
            // The same Form can be selected again after another package. Its
            // previous audio/conversation must not complete that newer owner.
            if (!IsInstanceValid(this) || !IsInsideTree() || !ReferenceEquals(_dialoguePackage, dialogue) ||
                CurrentPackage != dialogue.Form) return;
            if (_dialogueNativeMovement) Combat!.CompleteDialoguePackage();
            _packageEvents!.Complete();
            if (ReferenceEquals(_dialoguePackage, dialogue) && _dialogueNativeMovement && _aiWorld is { } world)
                world.Get(Appearance.Reference!.Value).ProcedureCaptureBlocker = null;
        });
        if (!begun) _dialoguePackageRequested = false;
    }

    private bool DialogueTriggerContains(FalloutDialogueTriggerLocation trigger, Vector3 target)
    {
        // A place without a size is where two people stand talking.
        var reach = (trigger.Radius > 0 ? trigger.Radius : FalloutPackageParts.SpeakingDistance) * Skeleton.UnitsToMetres;
        if (trigger.Type == 2) return target.DistanceTo(_dialogueWaitPosition) <= reach;
        var world = _aiWorld ?? throw new NotSupportedException("Dialogue trigger has no shared placement owner.");
        var placement = trigger.Type == 3 ? world.EditorPlacement(Appearance.Reference!.Value) :
            world.PlacementNow(world.PackagePlace(Appearance.Reference!.Value, trigger.Type, trigger.Reference)!.Value);
        if (!world.SameTravelRegion(placement.Cell, _aiCell!.Cell.FormKey)) return false;
        var point = GetParent<Node3D>().ToGlobal(new Vector3(placement.Position[0], placement.Position[2], -placement.Position[1]) * Skeleton.UnitsToMetres);
        return target.DistanceTo(point) <= reach;
    }
}
