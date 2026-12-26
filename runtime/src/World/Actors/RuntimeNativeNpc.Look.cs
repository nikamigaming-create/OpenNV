using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private FalloutHeadTrackingState? _headTargets;
    private FalloutBodyPartLook? _headPart;
    private FalloutLookSettings? _headSettings;
    private Func<FalloutFormKey, Vector3?>? _headTargetPoint;
    private NativeHeadTrackingPose? _headPose;
    private string? _headOverrideName;
    private string? _headError;
    private Func<Vector3>? _conversationTarget;
    private float _conversationTurnSpeed;
    private Vector3 _conversationScale;
    private bool _conversationWasTraveling;
    private FalloutActorAnimationSnapshot? _conversationTravelClock;
    private GamebryoRootMotionTravel? _conversationTravelProgress;
    private bool PackageHeadTrackingEnabled => _aiPackage is null || _packageIdleSource?.HeadTrackingEnabled != false;

    internal void BeginConversationFacing(Func<Vector3> targetPoint, float turnDegreesPerSecond)
    {
        if (!float.IsFinite(turnDegreesPerSecond) || turnDegreesPerSecond <= 0)
            throw new InvalidDataException("Dialogue turn speed must be positive.");
        var entering = _conversationTarget is null;
        _conversationTarget = targetPoint;
        _conversationTurnSpeed = Mathf.DegToRad(turnDegreesPerSecond);
        _conversationScale = GlobalBasis.Scale;
        if (entering)
        {
            _conversationWasTraveling = _travelProgress?.Active == true;
            _conversationTravelProgress = _conversationWasTraveling ? _travelProgress : null;
            _conversationTravelClock = _conversationWasTraveling ? _baseClock.Capture() ??
                throw new InvalidOperationException("Suspended travel has no source walking clock.") : null;
            if (_conversationWasTraveling) PlayLocomotion(false);
        }
    }

    internal void EndConversationFacing()
    {
        _conversationTarget = null;
        if (_conversationWasTraveling && _travelActive && ReferenceEquals(_travelProgress, _conversationTravelProgress) && Combat?.Dead != true)
            PlayLocomotion(true, _conversationTravelClock ??
                throw new InvalidOperationException("Suspended travel lost its source walking clock."));
        _conversationWasTraveling = false;
        _conversationTravelClock = null;
        _conversationTravelProgress = null;
    }

    private void AdvanceConversationFacing(float delta)
    {
        // Furniture owns the body transform while seated or entering/exiting.
        // Its speaker still uses the ordinary bounded head pose below.
        if (_conversationTarget is null || _sitting != 0) return;
        var direction = _conversationTarget() - GlobalPosition;
        direction.Y = 0;
        if (direction.LengthSquared() < .000001f) return;
        var current = GlobalBasis.Orthonormalized().GetRotationQuaternion();
        var target = Basis.LookingAt(direction.Normalized(), Vector3.Up).GetRotationQuaternion();
        var angle = current.AngleTo(target);
        if (angle < .00001f) return;
        GlobalBasis = new Basis(current.Slerp(target, Math.Min(1, delta * _conversationTurnSpeed / angle))).Scaled(_conversationScale);
    }

    internal object HeadTrackingState => new
    {
        owner = _headTargets is null ? "unbound" : "source-script-target-and-head-pose",
        bodyPart = _headPart,
        settings = _headSettings,
        slots = _headTargets?.Slots.Select(value => new
        {
            value.Priority,
            target = value.Target?.ToString(),
            value.Enabled,
        }).ToArray(),
        selected = _headTargets?.SelectedTarget?.ToString(),
        cached = _headTargets?.CachedTarget?.ToString(),
        defaultHoldSeconds = _headTargets?.DefaultHoldSeconds,
        revision = _headTargets?.Revision,
        targetRevision = _headTargets?.TargetRevision,
        animationOverride = _headOverrideName,
        conversationFacing = _conversationTarget is not null,
        packageHeadTrackingEnabled = PackageHeadTrackingEnabled,
        pose = _headPose?.State,
        error = _headError,
        unbound = new[] { "automatic-default-acquisition", "combat-targets", "eye-aiming", "matched-native-pose-and-frame" },
    };

    internal void ConfigureHeadTracking(FalloutPluginStack records, RuntimeLiveContentSource source,
        Func<FalloutFormKey, Vector3?> targetPoint, FalloutReferenceInstance? referenceState = null)
    {
        // Ordinary NPCs use the engine's default humanoid body-part form. The
        // winning BPTD owns the actual node, flags and cone, including overrides.
        _headRecords = records;
        _headPart = FalloutBodyPartLook.Read(records.GetEffective(records.RuntimeFormKey(0x1d)));
        _headSettings = FalloutLookSettings.Read(FalloutInstallationSettings.Read(source));
        _headTargets = new(FalloutGameSettingFloats.ReadRetained(records, "fAIHoldDefaultHeadTrackTimer", nameof(FalloutHeadTrackingState)));
        _headTargetPoint = targetPoint;
        if (_headPart is null)
        {
            BindHeadTrackingPersistence(referenceState);
            return;
        }
        var bone = Skeleton.BoneIndex(_headPart.TargetNode);
        _headPose = new(Skeleton.Node, bone, _headPart, _headSettings, Skeleton.UnitsToMetres);
        var block = Skeleton.Node.GetBoneMeta(bone, "opennv_nif_block").AsInt32();
        var controllers = Skeleton.Source.Blocks.Where(value => value.TypeName == "NiFloatExtraDataController")
            .Select(value => (FalloutNifFloatExtraDataController)Skeleton.Source.ReadObject(value.Index))
            .Where(value => value.Time.Target == block).ToArray();
        if (controllers.Length > 1) throw new NotSupportedException("Head float-controller selection is ambiguous.");
        if (controllers.SingleOrDefault() is not { } controller)
        {
            BindHeadTrackingPersistence(referenceState);
            return;
        }
        _ = Skeleton.FloatExtraData.Get(_headPart.TargetNode, controller.ExtraDataName);
        _headOverrideName = controller.ExtraDataName;
        BindHeadTrackingPersistence(referenceState);
    }

    internal Vector3? HeadTargetPoint => _headPose?.WorldPosition;
    internal Vector3? HeadFacingDirection => _headPose?.WorldForward;

    // During package initialization the actor and its cell are not yet in
    // the scene tree. Use the same cell being assembled, never a retiring
    // scene or a duplicate actor from another viewport.
    internal Func<FalloutFormKey, RuntimeNativeNpc?>? ResolveBindingLookActor { get; set; }

    internal void ApplyBoundHeadTrackingCommand(FalloutBoundLookCommand command)
    {
        var actor = command.Actor == Appearance.Reference ? this :
            ResolveBindingLookActor is { } binding ? binding(command.Actor) :
            ResolvePackageTarget?.Invoke(command.Actor) as RuntimeNativeNpc;
        if (!IsInstanceValid(actor) || actor!.IsQueuedForDeletion()) actor = null;
        if (actor is null && _aiStack is not null && _aiCell is not null &&
            !FalloutHeadTrackingPrograms.RequiresProcess(_aiStack.GetEffective(command.Actor), _aiCell.Cell.FormKey, false))
        {
            GD.Print($"OPENNV_NATIVE_LOOK_RESULT actor={command.Actor} process=false");
            return;
        }
        if (actor is null) throw new NotSupportedException($"Look actor {command.Actor} has no loaded runtime owner.");
        // A package may make a second actor turn to its own caller. During
        // binding the caller has a skeleton but no global transform yet. Check
        // that real head owner and defer only the world-space sample to tick.
        RuntimeNativeNpc? bindingTarget = null;
        if (ResolveBindingLookActor is { } resolve && command.Target is { } target)
            bindingTarget = target == Appearance.Reference ? this : resolve(target);
        actor.ApplyHeadTrackingCommand(command.Target, bindingTarget);
        actor.Combat?.LookWithBody(command.Body ? command.Target : null);
        GD.Print($"OPENNV_NATIVE_LOOK actor={command.Actor} target={command.Target?.ToString() ?? "none"} sourceLine={command.Line} owner=script-head-tracking");
    }

    internal void ApplyHeadTrackingCommand(FalloutFormKey? target) => ApplyHeadTrackingCommand(target, null);

    private void ApplyHeadTrackingCommand(FalloutFormKey? target, RuntimeNativeNpc? bindingTarget)
    {
        if (_headTargets is null || _headTargetPoint is null || _headError is not null)
            throw new NotSupportedException(_headError ?? "Look command has no physical head-tracking owner.");
        if (target is { } reference)
        {
            // There is nothing to look at while the other one is not in the world. The rest of the script goes on.
            if (bindingTarget is null && _headTargetPoint(reference) is null)
            {
                GD.Print($"OPENNV_NATIVE_LOOK_RESULT actor={Appearance.Reference} target={reference} absent=true");
                return;
            }
            // Resolve through real loaded owners before admitting the command.
            if (bindingTarget is not null && (bindingTarget.Appearance.Reference != reference || bindingTarget._headPose is null || bindingTarget._headError is not null))
                throw new NotSupportedException($"Look target {reference} has no loaded target-point owner.");
            _headTargets.Look(reference);
        }
        else _headTargets.StopLook();
        // Mark the actual effect at application, rather than trying to infer
        // consumed Look instructions from another owner's yielded-step count.
        if ((_headReferenceState ?? _aiReferenceState) is { } state) state.HeadTrackingRequired = true;
    }

    internal void RequireSpeechActionLook(FalloutFormKey target)
    {
        if (_headTargets is null || _headTargetPoint is null || _headError is not null)
            throw new NotSupportedException(_headError ?? "Speech action look has no head-tracking process owner.");
        if (_headTargetPoint(target) is null)
            throw new NotSupportedException($"Speech look target {target} has no actual resident target-point owner.");
    }

    internal void BeginSpeechActionLook(object owner, FalloutFormKey target)
    {
        RequireSpeechActionLook(target);
        _headTargets!.BeginSpeechLook(owner, target);
        if ((_headReferenceState ?? _aiReferenceState) is { } state) state.HeadTrackingRequired = true;
    }

    internal void EndSpeechActionLook(object owner, bool reciprocalSelf = false)
        => _headTargets?.EndSpeechLook(owner, reciprocalSelf);

    internal void RestoreAuthoredHeadPose() => _headPose?.RestoreAuthoredPose();

    internal void PublishHeadTarget(Vector3? point)
    {
        var animationOverride = _headOverrideName is null ? 0 :
            Skeleton.FloatExtraData.Get(_headPart!.TargetNode, _headOverrideName);
        _headPose?.Publish(point, animationOverride);
    }

    private void AdvanceHeadTracking(float delta)
    {
        if (_headTargets is null) return;
        try
        {
            _headTargets.Advance(delta, target => _headTargetPoint!(target) is not null);
            var point = PackageHeadTrackingEnabled
                ? _conversationTarget is not null ? _conversationTarget() :
                    _headTargets.SelectedTarget is { } target ? _headTargetPoint!(target) : null
                : null;
            PublishHeadTarget(point);
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException)
        {
            _headError = error.Message;
            throw;
        }
    }
}
