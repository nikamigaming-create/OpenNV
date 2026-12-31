using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeCreature : IGamebryoReferenceEnableLifecycle
{
    /// <summary>A gesture is on this body or about to be, down to the last of it fading out.</summary>
    internal bool GestureShown => ScriptIdleActive || _eventIdleClock is not null;
    internal string? StandingMovement => _clock.Resource;
    internal bool ScriptIdlePlaying => _scriptIdleAnimation is not null;
    // One that is still easing in finishes that first, as an ordinary stop refuses it.
    internal void EndScriptIdle()
    {
        if (ScriptIdlePlaying && _scriptIdleDeactivation is null && _scriptIdleSequenceState != 5) BeginScriptIdleDeactivation();
    }
    private RuntimeNativeNifAnimation? _scriptIdleAnimation;
    private FalloutIdleAnimationPlayback? _scriptIdleClock;
    private FalloutIdleTransition? _scriptIdleTransition;
    private IReadOnlyList<FalloutNifAnimationSample>? _scriptIdleSnapshot;
    private IReadOnlyList<FalloutNifSnapshotScalar>? _scriptIdleSnapshotScalars;
    private IReadOnlyList<RuntimeNifSnapshotTransform>? _scriptIdleSnapshotTargets;
    private long _scriptIdleRevision;
    private bool _scriptIdlePosePublished;
    private bool _scriptIdleSourceCancelled;
    private Func<bool>? _scriptIdleReady;
    private Func<FalloutActorStoppedIdleAnimation?>? _scriptIdleCapture;
    private bool ScriptIdleActive => ScriptIdleSequenceActive || _queuedScriptIdle is not null || _outgoingScriptIdles.Count != 0;

    private bool _automaticIdleOwner;
    private bool AmbientIdleActive => ScriptIdleSequenceActive && _automaticIdleOwner;
    private bool EatIdleActive => ScriptIdleActive && _aiState?.CreatureScriptIdle?.Owner == "eat";

    internal void PlayIdle(FalloutPluginStack stack, string editorId)
        => RequestCreatureScriptIdle(stack, FalloutDialogueTopic.Find(stack, "IDLE", editorId));

    private void PlayCreatureIdle(FalloutPluginStack stack, FalloutPluginRecord record, string owner, bool promoted = false)
    {
        RequireCreatureIdleAdmission(stack, owner);
        if (!promoted && ScriptIdleActive)
            throw new InvalidOperationException("Automatic creature selection overlaps an existing request owner.");
        var state = _aiState!;
        var combat = Combat!;
        if (!promoted) state.RecordIdleRequest(stack, record.FormKey);
        var idle = FalloutActorIdleSource.Resolve(stack, record);
        var source = ReadIdle(idle, externalAccumulationRoot: owner == "ambient");
        var timing = FalloutIdleAnimationData.Read(record);
        var replacing = ScriptIdleSequenceActive || _outgoingScriptIdles.Count != 0;
        if (replacing && GroupKeys(source.Animation).HasSynchronization)
            throw new NotSupportedException("Creature synchronized idle replacement requires its source transition owner.");
        var transition = replacing || !source.Animation.CanStartFromSnapshot(_animation) ? null : PrepareScriptIdleTransition(source.Animation, timing);
        var snapshotPose = CaptureScriptIdlePose();
        var snapshotSamples = transition is null ? null : ReadScriptIdleSnapshot(snapshotPose);
        var snapshotScalars = transition is null ? null : source.Animation.CaptureSnapshotScalars();
        var snapshotTargets = transition is null ? null : source.Animation.CaptureSnapshotTransforms();
        var revision = checked(_scriptIdleRevision + 1);
        if (revision == long.MaxValue) throw new InvalidOperationException("Creature script idle revision overflowed.");
        var sequence = source.Animation.Sequence;
        var clock = new FalloutIdleAnimationPlayback(sequence.StartTime, sequence.StopTime, sequence.Frequency,
            sequence.CycleType, source.Animation.TextKeys.Select(key => (key.Time, key.Value)).ToArray(),
            timing.SelectAdditionalLoops(owner == "ambient" ? FalloutSharedUnsignedRandom.Process.NextBounded : state.SoundRandom.NextBounded), sequence.Name);
        RequireScriptIdleEnd(source.Animation, clock);
        if (owner != "ambient") combat.StopPackageMotion();
        else combat.RequireAutomaticIdleSlot(FalloutIdleTransition.ExecutionSlot.FromRecord(timing.Group).Index);
        if (replacing && _automaticIdleOwner &&
            FalloutIdleTransition.ExecutionSlot.FromRecord(timing.Group).Index != AutomaticExecutionSlot)
            throw new NotSupportedException("Creature request across active automatic execution slots requires its concurrent slot owner.");
        if (replacing) RetainOutgoingCreatureIdle(source.Animation,
            new(record.FormKey, Hash(record.ReadData()), idle.AnimationPath, source.Hash));
        var phase = transition is not null ? 5 : _scriptIdleEaseIn is not null ? 2 : 1;
        FalloutActorIdleSnapshotTransition? snapshot = transition is null ? null :
            new(transition.Capture(), ScriptIdleTransitionSettings(), snapshotPose, NativeIdleSnapshotTargets.Capture(snapshotTargets!), snapshotScalars);
        var saved = new FalloutActorStoppedIdleAnimation(owner, new(record.FormKey, Hash(record.ReadData()),
            idle.AnimationPath, source.Hash, clock.Capture(), revision, snapshotPose, []), snapshot,
            new(2, phase, AccumulationTime: source.Animation.AccumulationTime), CaptureCreatureIdleRequests());
        saved.Validate(stack);
        _scriptIdleAnimation = source.Animation;
        _scriptIdleClock = clock;
        _automaticIdleOwner = owner == "ambient";
        _automaticExecutionSlot = FalloutIdleTransition.ExecutionSlot.FromRecord(timing.Group).Index;
        _scriptIdleTransition = transition;
        _scriptIdleSnapshot = snapshotSamples;
        _scriptIdleSnapshotScalars = snapshotScalars;
        _scriptIdleSnapshotTargets = snapshotTargets;
        _scriptIdleRequestState = 2;
        _scriptIdleSequenceState = phase;
        _scriptIdleDeactivation = null;
        _scriptIdleDeactivationIncoming = null;
        _ambientIdleInterrupted = false;
        _scriptIdleEndPending = false;
        _scriptIdleRevision = revision;
        _scriptIdlePosePublished = false;
        state.CreatureScriptIdle = saved;
        PublishCurrentScriptIdlePose();
        _scriptIdlePosePublished = true;
        if (owner is "ambient" or "eat" or MarkerIdleOwner) (state.AmbientIdle ??= new()).Started(record, timing.ReplayDelaySeconds);
    }

    private void BindScriptIdleCapture()
    {
        _aiState!.CanCaptureCreatureScriptIdle = _scriptIdleReady = CanCaptureScriptIdle;
        _aiState.CaptureCreatureScriptIdle = _scriptIdleCapture = CaptureScriptIdle;
    }

    // This owns animation values, not complete audio capture. Exact retained
    // finite voices keep their separate global ledger/save wait admission.
    private bool CanCaptureScriptIdle() => ScriptIdleCaptureBlocker(retiring: false) is null;

    private string? ScriptIdleCaptureBlocker(bool retiring)
    {
        if (!ScriptIdleActive) return null;
        if (!IsInsideTree() || _sourceBindingsRetired || !_scriptIdlePosePublished) return "unpublished pose";
        if (_aiState is not { CreatureScriptIdle.Owner: "script" or "ambient" or "eat" or MarkerIdleOwner, ScriptError: null, Deleted: false } state ||
            !_aiWorld!.IsEnabled(state.Reference)) return _aiState?.ScriptError ?? "inactive reference";
        if (Error is not null) return Error;
        if (_eventIdleClock is not null || _conversationTarget is not null) return "independent event or conversation";
        if (Combat is not { Dead: false } || !AmbientIdleActive && !EatIdleActive && !MarkerIdleActive &&
            Combat is not { OwnsPose: false, PackageMoving: false, PackageOwnsPose: false, AnimationWeapon: null, StoppedAiPoseCaptureReady: true })
            return "independent combat or package pose";
        if (_scriptIdleAnimation is null || _scriptIdleClock is not { Complete: false } &&
            _scriptIdleDeactivation is not { Complete: false } && _outgoingScriptIdles.Count == 0 && _queuedScriptIdle is null)
            return "missing sequence clock";
        if (_scriptIdleSequenceState == 5 && (_scriptIdleTransition is null || _scriptIdleSnapshot is null ||
            _scriptIdleSnapshotScalars is null || _scriptIdleSnapshotTargets is null || state.CreatureScriptIdle.Transition is null))
            return "incomplete held transition";
        foreach (var sound in OpenNV.Runtime.SceneGraph.NodeTraversal.SelfAndDescendants<NativeOwnedAnimationSoundPlayer>(this))
            if ((retiring || !sound.CanCaptureSilent) && !sound.CanRetainFiniteForEmitterRetirement)
                return $"sound {sound.CaptureDiagnostic}";
        return null;
    }

    private FalloutActorStoppedIdleAnimation? CaptureScriptIdle() => CaptureScriptIdle(retiring: false);

    private FalloutActorStoppedIdleAnimation? CaptureScriptIdle(bool retiring)
    {
        if (ScriptIdleCaptureBlocker(retiring) is { } blocker) throw new NotSupportedException(
            $"Creature {_aiState?.Reference} idle retains an independent continuation owner. {blocker}");
        if (!ScriptIdleActive) return null;
        var saved = _aiState!.CreatureScriptIdle ?? throw new InvalidDataException("Creature script idle lost its source receipt.");
        var result = saved with
        {
            Animation = saved.Animation with
            { Clock = _scriptIdleClock!.Capture(), ResidualPose = CaptureScriptIdlePose() },
            Transition = saved.Transition is null ? null : saved.Transition with { Phase = _scriptIdleTransition!.Capture() },
            ScriptPhase = CaptureScriptIdlePhase(),
            Requests = CaptureCreatureIdleRequests()
        };
        result.Validate(_aiRecords!);
        return result.Copy();
    }

    private FalloutActorResidualPose CaptureScriptIdlePose()
    {
        var bones = new List<FalloutActorResidualBonePose>();
        for (var index = 0; index < Skeleton.Node.GetBoneCount(); ++index)
        {
            var p = Skeleton.Node.GetBonePosePosition(index);
            var q = Skeleton.Node.GetBonePoseRotation(index);
            var s = Skeleton.Node.GetBonePoseScale(index);
            bones.Add(new(index, Skeleton.Node.GetBoneName(index).ToString(),
                [p.X, p.Y, p.Z], [q.X, q.Y, q.Z, q.W], [s.X, s.Y, s.Z]));
        }
        return new(Appearance.SkeletonPath, Skeleton.Source.Sha256, bones);
    }

    private FalloutIdleTransition.Settings ScriptIdleTransitionSettings()
    {
        var settings = FalloutInstallationSettings.Read(_content);
        return new(settings.Number("General", "fAnimationDefaultBlend"), settings.Number("General", "fAnimationMult"));
    }

    private FalloutIdleTransition PrepareScriptIdleTransition(RuntimeNativeNifAnimation animation,
        FalloutIdleAnimationData timing, FalloutActorIdleSnapshotTransition? restore = null)
    {
        var keys = GroupKeys(animation);
        animation.RequireSnapshotTransitionOver(_animation);
        var slot = FalloutIdleTransition.ExecutionSlot.FromRecord(timing.Group);
        // The only other admitted native animation owner here is the base
        // slot. Active script/package-event owners are excluded by the caller.
        var admission = new FalloutIdleTransition.Admission(timing.Group, slot.Index == 0,
            keys.HasSynchronization, restore is null && GetTree().Paused, false, false);
        var settings = ScriptIdleTransitionSettings();
        if (restore is null) return FalloutIdleTransition.CreateSnapshot(admission, keys.Blend, null, settings);
        restore.Validate();
        if (restore.Settings != settings)
            throw new InvalidDataException("Saved script transition differs from its retained animation settings.");
        return FalloutIdleTransition.Restore(restore.Phase, admission, keys.Blend, null, settings);
    }

    private void ValidateScriptIdleSnapshotPose(FalloutActorResidualPose pose) =>
        pose.ValidateBinding(Appearance.SkeletonPath, Skeleton.Source.Sha256,
            Enumerable.Range(0, Skeleton.Node.GetBoneCount()).Select(index =>
                (Skeleton.Node.GetBoneName(index).ToString(), FalloutNifTransformComponents.None)).ToArray());

    private IReadOnlyList<FalloutNifAnimationSample> ReadScriptIdleSnapshot(FalloutActorResidualPose pose)
    {
        ValidateScriptIdleSnapshotPose(pose);
        var result = new FalloutNifAnimationSample[pose.Bones.Count];
        foreach (var bone in pose.Bones)
        {
            var p = bone.Position!;
            var q = bone.Rotation!;
            var s = bone.Scale!;
            if (s[0] != s[1] || s[0] != s[2])
                throw new NotSupportedException("Snapshot transition requires source-representable uniform local scale.");
            var units = Skeleton.UnitsToMetres;
            result[bone.Index] = new(new(p[0] / units, -p[2] / units, p[1] / units), new(q[3], q[0], -q[2], q[1]), s[0]);
        }
        return Array.AsReadOnly(result);
    }

    private void RestoreScriptIdle()
    {
        if (_aiState?.CreatureScriptIdle is not { } saved) return;
        saved.Validate(_aiRecords!);
        if (saved.Owner is not ("script" or "ambient" or "eat" or MarkerIdleOwner) || ScriptIdleActive || _eventIdleClock is not null || _conversationTarget is not null)
            throw new InvalidDataException("Creature script idle has a conflicting restoration owner.");
        var idle = FalloutActorIdleSource.Resolve(_aiRecords!, _aiRecords!.GetEffective(saved.Animation.Idle));
        var source = ReadIdle(idle, externalAccumulationRoot: saved.Owner == "ambient");
        if (!source.Hash.Equals(saved.Animation.Sha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Creature script idle differs from its winning KF.");
        ValidateScriptIdlePose(saved);
        if (saved.Transition is null && saved.ScriptPhase is null)
            throw new NotSupportedException("Saved creature idle has unknown transition history.");
        var snapshot = saved.Transition;
        if (snapshot is not null) ValidateScriptIdleSnapshotPose(snapshot.Pose);
        var restoredTransition = snapshot is null ? null : PrepareScriptIdleTransition(source.Animation,
            FalloutIdleAnimationData.Read(_aiRecords!.GetEffective(saved.Animation.Idle)), snapshot);
        var targets = snapshot is null ? null : NativeIdleSnapshotTargets.Restore(source.Animation, snapshot);
        var scalars = snapshot is null ? null : (snapshot.Scalars ?? []).ToArray();
        if (scalars is not null) source.Animation.ValidateSnapshotScalars(scalars);
        var sequence = source.Animation.Sequence;
        var clock = new FalloutIdleAnimationPlayback(sequence.StartTime, sequence.StopTime, sequence.Frequency,
            sequence.CycleType, source.Animation.TextKeys.Select(key => (key.Time, key.Value)).ToArray(),
            saved.Animation.Clock.SelectedAdditionalLoops, sequence.Name);
        clock.Restore(saved.Animation.Clock);
        RequireScriptIdleEnd(source.Animation, clock);
        _scriptIdleAnimation = source.Animation;
        _scriptIdleClock = clock;
        _automaticIdleOwner = saved.Owner == "ambient";
        _automaticExecutionSlot = FalloutIdleTransition.ExecutionSlot.FromRecord(
            FalloutIdleAnimationData.Read(_aiRecords!.GetEffective(saved.Animation.Idle)).Group).Index;
        _scriptIdleTransition = restoredTransition;
        _scriptIdleSnapshot = snapshot is null ? null : ReadScriptIdleSnapshot(snapshot.Pose);
        _scriptIdleSnapshotScalars = scalars;
        _scriptIdleSnapshotTargets = targets;
        _scriptIdleRevision = saved.Animation.Revision;
        RestoreScriptIdlePhase(saved);
        RestoreCreatureIdleRequests(saved);
        if (saved.Owner != "ambient") Combat?.StopPackageMotion();
        if (IsNodeReady()) PublishScriptIdlePose();
    }

    private void ValidateScriptIdlePose(FalloutActorStoppedIdleAnimation saved) =>
        saved.Animation.ResidualPose!.ValidateBinding(Appearance.SkeletonPath, Skeleton.Source.Sha256,
            Enumerable.Range(0, Skeleton.Node.GetBoneCount()).Select(index =>
                (Skeleton.Node.GetBoneName(index).ToString(), OpenNV.Runtime.Formats.Gamebryo.FalloutNifTransformComponents.None)).ToArray());

    private void PublishScriptIdlePose()
    {
        if (!ScriptIdleActive || _scriptIdlePosePublished || _aiState?.CreatureScriptIdle is not { } saved) return;
        ValidateScriptIdlePose(saved);
        PublishCurrentScriptIdlePose();
        foreach (var bone in saved.Animation.ResidualPose!.Bones)
        {
            var p = bone.Position!;
            var q = bone.Rotation!;
            var s = bone.Scale!;
            Skeleton.Node.SetBonePosePosition(bone.Index, new(p[0], p[1], p[2]));
            Skeleton.Node.SetBonePoseRotation(bone.Index, new(q[0], q[1], q[2], q[3]));
            Skeleton.Node.SetBonePoseScale(bone.Index, new(s[0], s[1], s[2]));
        }
        _scriptIdlePosePublished = true;
    }

    private bool AdvanceScriptIdle(double delta)
    {
        // Source disable/delete owns cancellation before any pending request
        // can bind a replacement or draw its selected-loop random value.
        if (ScriptIdleActive && CancelDisabledScriptIdle()) return true;
        ProcessQueuedCreatureIdle();
        if (!ScriptIdleActive) return false;
        if (CancelDisabledScriptIdle()) return true;
        var state = _aiState ?? throw new InvalidOperationException("Creature script idle has no reference owner.");
        var saved = state.CreatureScriptIdle ?? throw new InvalidDataException("Creature script idle lost its phase owner.");
        var animation = _scriptIdleAnimation ?? throw new InvalidDataException("Creature idle lost its source sequence.");
        var clock = _scriptIdleClock ?? throw new InvalidDataException("Creature idle lost its source clock.");
        try
        {
            AdvanceOutgoingCreatureIdles(delta);
            if (!AmbientIdleActive || Combat?.PackageOwnsPose != true) AdvanceBaseSource(delta);
            if (ScriptIdleSequenceActive)
            {
                if (_scriptIdleDeactivation is { } deactivation)
                {
                    deactivation.Advance(delta);
                    if (deactivation.Complete)
                    {
                        CompleteScriptIdle();
                        return true;
                    }
                    if (_scriptIdleDeactivationIncoming is not null || !_ambientIdleInterrupted || _scriptIdleTransition?.Capture().Complete == true)
                        clock.Advance(delta, interval => DispatchIdleInterval(animation, interval, saved.Animation.Idle), processGroup: false);
                }
                else
                {
                    var held = _scriptIdleSequenceState == 5 && _scriptIdleTransition!.Advance(delta);
                    if (held) clock.DispatchHeldBoundary(interval => DispatchIdleInterval(animation, interval, saved.Animation.Idle));
                    else
                    {
                        if (_scriptIdleSequenceState == 5) _scriptIdleSequenceState = 1;
                        clock.Advance(delta, interval => DispatchIdleInterval(animation, interval, saved.Animation.Idle),
                            processGroup: _scriptIdleSequenceState == 1);
                    }
                    if (_scriptIdleEndPending || clock.HasGroupTiming && clock.Complete)
                    {
                        if (held) throw new NotSupportedException("Creature idle End during a held snapshot requires its transition interruption owner.");
                        BeginScriptIdleDeactivation();
                        if (!ScriptIdleActive) return true;
                    }
                    if (clock.Complete && _scriptIdleDeactivation is null)
                        throw new NotSupportedException("Creature idle reached its KF endpoint without an authored final End event.");
                }
            }
            PublishCurrentScriptIdlePose();
            if (!ScriptIdleSequenceActive && _queuedScriptIdle is null && _outgoingScriptIdles.Count == 0)
                ClearScriptIdleOwner();
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            state.ScriptError ??= $"Script idle {saved.Animation.Idle}: {error.Message}";
            throw;
        }
        finally
        {
            if (ScriptIdleActive) state.CreatureScriptIdle = saved with
            {
                Animation = saved.Animation with { Clock = clock.Capture() },
                Transition = saved.Transition is null ? null : saved.Transition with { Phase = _scriptIdleTransition!.Capture() },
                ScriptPhase = CaptureScriptIdlePhase(),
                Requests = CaptureCreatureIdleRequests()
            };
        }
        return true;
    }

    void IGamebryoReferenceEnableLifecycle.BeforeReferenceDisabled()
    {
        try
        {
            // Apply(false) is also used for source staging. Only the existing
            // authoritative Disabled/Deleted gate may cancel a source phase.
            CancelDisabledScriptIdle();
        }
        catch (Exception error)
        {
            if (_aiState is { } state)
                state.ScriptError ??= $"Script idle disable cancellation: {error.Message}";
            throw;
        }
    }

    private bool CancelDisabledScriptIdle()
    {
        if (!ScriptIdleActive || _aiState is not { } state || _aiWorld!.IsEnabled(state.Reference) && !state.Deleted) return false;
        var saved = state.CreatureScriptIdle ?? throw new InvalidDataException("Disabled creature script idle lost its receipt.");
        // This is an authoritative disable/delete, not an animation fallback.
        // Source sound generations retain their normal cancellation history.
        _sounds.RetirePlayback();
        GD.Print($"OPENNV_CREATURE_SCRIPT_IDLE_CANCEL reference={state.Reference} idle={saved.Animation.Idle} " +
            $"revision={saved.Animation.Revision} sourceSeconds={_scriptIdleClock!.SourceSeconds:R} owner=reference-disabled-or-deleted");
        _scriptIdleSourceCancelled = true;
        ClearScriptIdleOwner();
        return true;
    }

    private void RetireScriptIdleCapture()
    {
        if (_aiState is not { } state || !ReferenceEquals(state.CaptureCreatureScriptIdle, _scriptIdleCapture)) return;
        var retained = false;
        try
        {
            if ((AmbientIdleActive || MarkerIdleActive) && state.Injury?.Dead == true) ClearScriptIdleOwner();
            CancelDisabledScriptIdle();
            if (ScriptIdleCaptureBlocker(retiring: true) is { } blocker)
            {
                // A gesture that cannot be put away as it stands ends with the creature's leaving; it takes up its routine anew on return.
                GD.PushWarning($"OPENNV_CREATURE_IDLE_ENDED_BY_UNLOAD reference={state.Reference} {blocker}");
                state.CreatureScriptIdle = null;
            }
            else state.CreatureScriptIdle = CaptureScriptIdle(retiring: true);
            retained = true;
        }
        finally
        {
            state.CaptureCreatureScriptIdle = null;
            if (ReferenceEquals(state.CanCaptureCreatureScriptIdle, _scriptIdleReady))
                state.CanCaptureCreatureScriptIdle = retained ? null : static () => false;
        }
    }
}
