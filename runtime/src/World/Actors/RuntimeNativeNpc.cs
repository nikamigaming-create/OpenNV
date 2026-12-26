using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>One source NPC reference and its directly decoded, shared skeleton.</summary>
internal partial class RuntimeNativeNpc : CharacterBody3D
{
    internal FalloutNpcAppearance Appearance { get; private set; } = null!;
    internal RuntimeNativeNifSkeleton Skeleton { get; private set; } = null!;
    internal IReadOnlyList<RuntimeNativeNifScene> Parts { get; private set; } = [];
    internal RuntimeNativeActorCombat? Combat { get; set; }
    private RuntimeNativeNifAnimation? _animation;
    private RuntimeNativeNifAnimation? _baseAnimation;
    private float _baseAnimationSeconds;
    private float _animationSeconds;
    private FalloutFormKey? _idleForm;
    private string? _idleOwner;
    private bool _responseIdleActive;
    private long _idleRevision;
    private FalloutIdleAnimationData? _idleData;
    private FalloutIdleAnimationPlayback? _idlePlayback;
    private readonly FalloutIdleReplayState _idleReplays = new();
    private readonly System.Runtime.CompilerServices.ConditionalWeakTable<RuntimeNativeNifAnimation, FalloutIdleGroupTextKeys> _idleGroupKeys = new();
    private readonly List<object> _idleTextKeyEvents = [];
    private readonly List<Node3D> _animationObjects = [];
    private IReadOnlyList<FalloutActorIdleObjectBinding>? _idleObjectBindings = [];
    private NativeOwnedAnimationSoundPlayer? _animationSounds;
    internal event Action? PosePublished;
    internal float BaseSourceSeconds => _baseAnimationSeconds;
    internal string? AnimationError { get; private set; }
    internal FalloutFormKey? ActiveIdle => _idleForm;
    internal string? ActiveIdleOwner => _idleOwner;
    internal object AnimationState => new
    {
        sequence = _animation?.Sequence.Name,
        idle = _idleForm?.ToString(),
        idleOwner = _idleOwner,
        idleRevision = _idleRevision,
        responseIdleActive = _responseIdleActive,
        baseSequence = _baseAnimation?.Sequence.Name,
        baseSourceSeconds = _baseAnimationSeconds,
        ai = AiState,
        face = FaceState,
        sourceSeconds = _animationSeconds,
        idleTiming = _idleData is null ? null : new
        {
            source = _idleData,
            additionalLoops = _idlePlayback?.AdditionalLoops,
            completedRepeats = _idlePlayback?.CompletedRepeats,
            loopStart = _idlePlayback?.LoopStart,
            loopEnd = _idlePlayback?.LoopEnd,
        },
        replayCooldowns = _idleReplays.Remaining.Select(value => new { idle = value.Key.ToString(), seconds = value.Value }).ToArray(),
        textKeyCrossings = _idleTextKeyEvents.ToArray(),
        animationSounds = _animationSounds?.State,
        sourceFloatProperties = Skeleton.FloatExtraData.Values.Select(value => new
        {
            node = value.Node,
            name = value.Name,
            value = value.Value,
        }).ToArray(),
        headTracking = HeadTrackingState,
        visualChannels = Skeleton.VisualChannelState,
        absentBaseTargets = _baseAnimation?.AbsentSourceTargets.Select(link => new { node = link.NodeName, controller = link.ControllerType }).ToArray(),
        absentIdleTargets = _animation?.AbsentSourceTargets.Select(link => new { node = link.NodeName, controller = link.ControllerType }).ToArray(),
        error = AnimationError,
        failedIdleRequest = _failedIdleRequest,
        combat = Combat?.Observation,
        appearance = new { race = Appearance.Race.ToString(), _appearanceRevision, error = AppearanceError },
    };

    internal void PlayBaseSequence(FalloutNifFile source, FalloutNifControllerSequence sequence, string owner)
    {
        RestoreAuthoredHeadPose();
        var animation = new RuntimeNativeNifAnimation(source, sequence, Skeleton);
        if (sequence.ControlledBlocks.Any(link => link.NodeName == sequence.TargetName && link.ControllerType == "NiTransformController"))
            throw new NotSupportedException("Base animation accumulation requires a root-motion owner.");
        Skeleton.Node.SetBonePose(Skeleton.BoneIndex(sequence.TargetName), Transform3D.Identity);
        animation.ApplySourceTime(sequence.StartTime);
        _baseAnimation = animation;
        _baseAnimationSeconds = sequence.StartTime;
        _baseElapsedSeconds = 0;
        BindBaseClock(source, owner, ambient: sequence.CycleType == 0);
        SetMeta("opennv_base_animation_source", owner);
    }

    internal void PlayIdle(FalloutPluginStack stack, string editorId)
        => PlayIdle(stack, FalloutDialogueTopic.Find(stack, "IDLE", editorId).FormKey, "script");

    internal void BeginResponseAnimation(FalloutPluginStack stack, FalloutFormKey? animation)
    {
        _responseIdleActive = animation is not null;
        if (animation is not { } idle) return;
        // A result script can start the same IDLE before its response begins.
        // Keep that live instance and its authored phase instead of replaying
        // its first frame at the voice boundary.
        if (_idleForm != idle || _animation is null) PlayIdle(stack, idle, "dialogue-response");
        else _idleOwner = "dialogue-response";
    }

    internal void EndResponseAnimation() => _responseIdleActive = false;

    private void ActivateIdleRequest(FalloutPluginStack stack, FalloutFormKey form, string owner,
        IdleRequest request, FalloutActorPackageIdleAnimation? saved, bool restoreCompletePose)
    {
        var record = stack.GetEffective(form);
        var idle = FalloutActorIdleSource.Resolve(stack, record);
        if (saved is not null) FalloutActorIdleObjectBinding.ValidateSources(stack, idle, saved.Objects);
        var timing = FalloutIdleAnimationData.Read(record);
        var path = idle.AnimationPath;
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned source is absent.");
        var source = NativeAnimationResources.For(content).Read(path, out var identity);
        if (saved is not null && (!source.Sha256.Equals(saved.Sha256, StringComparison.OrdinalIgnoreCase) ||
            !path.Equals(saved.Resource, StringComparison.OrdinalIgnoreCase) || !timing.AdmitsAdditionalLoops(saved.Clock.SelectedAdditionalLoops)))
            throw new InvalidDataException("Saved collection KF or chosen repetitions differ from the winning source.");
        var sequence = FalloutKfSequenceSource.Primary(source);
        if (!float.IsFinite(sequence.Frequency) || sequence.Frequency <= 0 ||
            !float.IsFinite(sequence.StartTime) || !float.IsFinite(sequence.StopTime) ||
            sequence.StopTime <= sequence.StartTime)
            throw new InvalidDataException($"IDLE {idle.Form} has an invalid source clock.");
        var created = new List<Node3D>();
        var objectBindings = new List<FalloutActorIdleObjectBinding>();
        var staticObjects = true;
        var controlledNodes = sequence.ControlledBlocks
            .Where(link => link.ControllerType is "NiTransformController" or "NiVisController" && link.PropertyType.Length == 0 &&
                link.Variable1.Length == 0 && link.Variable2.Length == 0)
            .Select(link => link.NodeName).ToHashSet(StringComparer.Ordinal);
        var snapshotTargets = new List<(FalloutNifControllerLink Link, Node3D Target)>();
        try
        {
            foreach (var item in idle.Objects)
            {
                if (!content.TryRead(item.ModelPath, null, out var model, out _))
                    throw new FileNotFoundException($"Source ANIO model is absent: {item.ModelPath}");
                var objectSource = FalloutNifFile.Read(model);
                var binding = new FalloutActorIdleObjectBinding(item.Form,
                    FalloutActorFurnitureContinuation.RecordHash(stack.GetEffective(item.Form)), item.ModelPath, objectSource.Sha256);
                staticObjects &= FalloutActorIdleObjectBinding.IsStatic(objectSource);
                if (saved is not null) saved.Objects![objectBindings.Count].ValidateModel(objectSource);
                objectBindings.Add(binding);
                var part = NativeNifMeshBuilder.AddActorPart(objectSource, Skeleton, externalTransformTargets: controlledNodes);
                part.Root.Visible = false;
                part.Root.SetMeta("opennv_source_model", item.ModelPath);
                part.Root.SetMeta("opennv_source_form", item.Form.ToString());
                part.Root.SetMeta("opennv_animation_object_form", item.Form.ToString());
                created.Add(part.Root);
            }
            var weapon = Combat?.AnimationWeapon;
            var objectNodes = created.SelectMany(root => root.FindChildren("*", "", true, false).OfType<Node3D>().Prepend(root)).ToArray();
            var externalTargets = (weapon?.Targets ?? Enumerable.Empty<string>()).Concat(objectNodes.Select(node => node.Name.ToString())).ToHashSet(StringComparer.Ordinal);
            Action<float>? BindObject(FalloutNifControllerLink link)
            {
                if (link.ControllerType is not ("NiTransformController" or "NiVisController") || link.PropertyType.Length != 0 ||
                    link.Variable1.Length != 0 || link.Variable2.Length != 0) return null;
                var matches = objectNodes
                    .Where(node => node.Name.ToString().Equals(link.NodeName, StringComparison.Ordinal)).ToArray();
                if (matches.Length == 0)
                {
                    if (link.ControllerType == "NiTransformController" && weapon?.Target(link) is { } held) snapshotTargets.Add((link, held));
                    return weapon?.Bind(source, link);
                }
                if (matches.Length != 1) return null;
                if (link.ControllerType == "NiVisController") return null; // Typed owner below.
                var sampler = new FalloutNifAnimationSampler(source, link.Interpolator);
                snapshotTargets.Add((link, matches[0]));
                return time =>
                {
                    var sample = sampler.Sample(time);
                    if (sample.Translation is { } translation)
                        matches[0].Position = GamebryoCoordinate.ConvertVector(new(translation.X, translation.Y, translation.Z)) * Skeleton.UnitsToMetres;
                    if (sample.Rotation is { } rotation)
                        matches[0].Quaternion = new Quaternion(rotation.X, rotation.Z, -rotation.Y, rotation.W).Normalized();
                    if (sample.Scale is { } scale) matches[0].Scale = Vector3.One * scale;
                };
            }
            RuntimeNifScalarBinding? BindScalar(FalloutNifControllerLink link)
            {
                if (link.ControllerType != "NiVisController") return null;
                var matches = objectNodes.Where(node => node.Name.ToString().Equals(link.NodeName, StringComparison.Ordinal)).ToArray();
                if (matches.Length == 0) return null;
                if (matches.Length != 1) throw new InvalidDataException("Animation-object visibility has no unique target.");
                var target = matches[0];
                void RequireLive()
                {
                    if (!GodotObject.IsInstanceValid(target) || target.IsQueuedForDeletion())
                        throw new InvalidOperationException("Animated visibility target was retired.");
                }
                return RuntimeNifScalarBinding.Visibility(source, link,
                    () =>
                    {
                        RequireLive();
                        return target.Visible;
                    }, value =>
                    {
                        RequireLive();
                        target.Visible = value;
                    });
            }
            var selected = new RuntimeNativeNifAnimation(source, sequence, Skeleton, BindObject,
                externalObjectTargets: externalTargets, bindScalarChannel: BindScalar);
            selected.MissUnbound();
            foreach (var target in snapshotTargets) selected.RegisterSnapshotTransformTarget(target.Link, target.Target);
            var clock = new FalloutIdleAnimationPlayback(selected.Sequence.StartTime, selected.Sequence.StopTime,
                selected.Sequence.Frequency, selected.Sequence.CycleType,
                selected.TextKeys.Select(key => (key.Time, key.Value)).ToArray(),
                saved?.Clock.SelectedAdditionalLoops ?? timing.SelectAdditionalLoops(owner == "ambient" ? FalloutSharedUnsignedRandom.Process.NextBounded : _aiRandom.NextBounded), selected.Sequence.Name);
            if (saved is not null) clock.Restore(saved.Clock);
            var snapshot = !restoreCompletePose && _animation is null && _outgoingIdles.Count == 0 && BeginIdleSnapshot(selected, timing);
            RetainOutgoingIdle(selected);
            if (saved is not null && !restoreCompletePose) RestoreFurnitureResidualPose(saved.ResidualPose!, selected);
            if (_outgoingIdles.Count == 0 && !restoreCompletePose && !snapshot)
            {
                RestoreAuthoredHeadPose();
                if (_baseAnimation is null) selected.ApplySourceTime(clock.SourceSeconds);
                else RuntimeNativeNifAnimation.ApplyLayers((_baseAnimation, _baseAnimationSeconds), (selected, clock.SourceSeconds));
            }
            foreach (var old in _animationObjects) old.Free();
            _animationObjects.Clear();
            _animationObjects.AddRange(created);
            _idleObjectBindings = staticObjects ? objectBindings.ToArray() : null;
            foreach (var item in created) item.Visible = true;
            _animation = selected;
            _idleData = timing;
            _idlePlayback = clock;
            _animationSeconds = clock.SourceSeconds;
            _idleAnimationResource = path;
            _idleAnimationSha256 = source.Sha256;
            _idleForm = idle.Form;
            _idleOwner = owner;
            request.Activate(selected, path);
            if (_idleEaseIn is not null) request.EaseIn();
            if (snapshot) request.SnapshotBlend();
            _currentIdleRequest = request;
            _queuedIdleRequest = null;
            if (saved is null)
            {
                _idleRevision++;
                _idleReplays.Started(idle.Form, timing.ReplayDelaySeconds);
            }
            else _idleRevision = saved.Revision;
            if (_animationSounds is null)
            {
                _animationSounds = new(stack, content, this, Skeleton.UnitsToMetres, _aiRandom, _aiReferenceState?.AnimationSoundEvents);
                AddChild(_animationSounds);
            }
            AnimationError = null;
            SetMeta("opennv_selected_idle", idle.Form.ToString());
            SetMeta("opennv_selected_animation", identity);
            _idleNaturalEndPending = false;
            if (!restoreCompletePose && snapshot) PublishIdleSnapshot();
            else if (!restoreCompletePose && (_outgoingIdles.Count != 0 || _idleEaseIn is not null)) PublishIdleRequestLayers();
        }
        catch
        {
            foreach (var item in created) item.Free();
            throw;
        }
    }

    public override void _Process(double delta)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.NpcAnimation);
        _idleTextKeyEvents.Clear();
        if (Combat?.Dead == true || Combat?.OwnsPose == true || Combat?.Restrained == true)
        {
            InterruptSandboxFurniture();
            InterruptSleepFurniture();
            InterruptEatFurniture();
            InterruptSandboxMarker();
            if (_currentIdleRequest is { State: 2 } || _queuedIdleRequest is not null) RequestIdleRetirement();
            ConsumeIdleRetirement();
            AdvanceOutgoingIdles(delta);
            if (!AdvanceIdleSnapshot(delta)) AdvanceInterruptedMarkerIdle(delta);
            return;
        }
        RestoreAuthoredHeadPose();
        if (_conversationTarget is null) AdvanceAi(delta: delta);
        ConsumeIdleRetirement();
        ProcessQueuedIdle();
        AdvanceOutgoingIdles(delta);
        AdvanceConversationFacing((float)delta);
        if (_conversationTarget is null && _sitting == 0) Combat?.AdvanceBodyLook(delta);
        if ((_animation is null && _baseAnimation is null && _headTargets is null) || AnimationError is not null) return;
        try
        {
            _idleReplays.Advance((float)delta);
            AdvanceAutomaticIdle(delta);
            float Advance(RuntimeNativeNifAnimation animation, double elapsed)
            {
                var sequence = animation.Sequence;
                var duration = sequence.StopTime - sequence.StartTime;
                var next = elapsed * sequence.Frequency;
                return sequence.CycleType switch
                {
                    0 when duration > 0 => sequence.StartTime + (float)(next % duration),
                    2 => sequence.StartTime + (float)Math.Min(next, duration),
                    _ => throw new NotSupportedException($"Source animation cycle {sequence.CycleType} has no clock owner."),
                };
            }
            if (_baseAnimation is not null)
            {
                if (Combat?.PackageOwnsPose != true && _packageBaseAdoptFrame != Engine.GetProcessFrames())
                    _baseClock.Advance(delta);
                _baseElapsedSeconds = _baseClock.ElapsedSeconds;
                _baseAnimationSeconds = Advance(_baseAnimation, _baseElapsedSeconds);
            }
            var snapshotHeld = AdvanceIdleSnapshot(delta);
            var idleDelta = snapshotHeld ? 0 : PreparePackageIdle(delta);
            // Expiring the collection wait can start a new snapshot after
            // this tick's transition pass. Its remainder belongs to the
            // blend, never to the held incoming KF or its next text key.
            if (idleDelta > 0 && IdleSnapshotActive && AdvanceIdleSnapshot(idleDelta))
                idleDelta = 0;
            while (_animation is { } idle && idleDelta > 0)
            {
                var clock = _idlePlayback ?? throw new InvalidOperationException("The active IDLE has no source playback clock.");
                idleDelta = clock.Advance(idleDelta, interval => PublishIdleTextKeys(idle, interval),
                    processGroup: _currentIdleRequest?.SequenceState == 1);
                _animationSeconds = clock.SourceSeconds;
                if (_idleNaturalEndPending || clock.HasGroupTiming && clock.Complete) BeginCurrentIdleDeactivation();
                if (_animation is null) break;
                if (!clock.Complete) break;
                // End-group handling, not the raw KF endpoint, owns stop.
                // A clamped source clock alone cannot make the request ready.
                break;
            }
            Skeleton.ResetMorphPublication();
            if (IdleSnapshotActive) PublishIdleSnapshot();
            else if (_outgoingIdles.Count != 0 || _idleEaseIn is not null || _currentIdleEaseOut is not null) PublishIdleRequestLayers();
            // The package owns Idle0 and its movement layer even without a special idle.
            // Recompose those layers after the render-side morph reset; applying
            // the adopted Idle0 alone would erase the physics-published gait.
            else if (Combat?.PackageOwnsPose == true) PublishIdleRequestLayers();
            else if (_baseAnimation is not null && _animation is not null)
                RuntimeNativeNifAnimation.ApplyLayers((_baseAnimation, _baseAnimationSeconds), (_animation, _animationSeconds));
            else if (_baseAnimation is not null) _baseAnimation.ApplySourceTime(_baseAnimationSeconds);
            else _animation?.ApplySourceTime(_animationSeconds);
            // Getting on or off ends with one round of its picture, also of one that would go on for ever, and at once where there is none.
            if (_sitting is 2 or 4 && _baseAnimation is { Sequence: var getting } && _queuedIdleRequest is not { Procedure: "furniture" } &&
                (_furnitureClip?.Standing == true || _baseElapsedSeconds * getting.Frequency >= getting.StopTime - getting.StartTime))
            {
                if (_sitting == 2) CompleteFurnitureEntry();
                else if (_sitting == 4) CompleteFurnitureExit();
            }
            CompletePendingTravel();
            if (!_dialogueNativeMovement) AdvanceDialoguePackage();
            AdvanceHeadTracking((float)delta);
            AdvanceFaceAnimation(delta);
            PosePublished?.Invoke();
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or ArgumentOutOfRangeException or InvalidOperationException or KeyNotFoundException)
        {
            AnimationError = error.Message;
            GD.PushError($"OPENNV_NATIVE_ANIMATION_DIVERGENCE reference={Appearance.Reference}: {error.Message}");
        }
    }

    private void CompleteCurrentIdle(bool publishBasePose = true)
    {
        if (_animation is null) return;
        var completed = _idleForm;
        var owner = _idleOwner;
        _currentIdleRequest?.Inactivate();
        _idleEaseIn = null;
        _currentIdleEaseOut = null;
        _idleNaturalEndPending = false;
        ClearIdleSnapshot();
        _animation = null;
        _idleData = null;
        _idlePlayback = null;
        _idleForm = null;
        _idleOwner = null;
        _idleAnimationResource = null;
        _idleAnimationSha256 = null;
        foreach (var item in _animationObjects) item.Free();
        _animationObjects.Clear();
        _idleObjectBindings = [];
        if (owner == "package-idle")
            (_currentIdleRequest?.Collection ?? throw new InvalidOperationException("Package idle lost its selection owner.")).Finish();
        // Finished one-shots release their bone and ANIO ownership. The base
        // procedure continues on its existing clock on the next publication.
        if (publishBasePose && _baseAnimation is not null) _baseAnimation.ApplySourceTime(_baseAnimationSeconds);
        GD.Print($"OPENNV_NATIVE_IDLE_END reference={Appearance.Reference} idle={completed} owner={owner} sourceSeconds={_animationSeconds:R}");
    }

    private void CancelIdle()
    {
        _currentIdleRequest?.Inactivate();
        _queuedIdleRequest = null;
        _idleEaseIn = null;
        _currentIdleEaseOut = null;
        _idleNaturalEndPending = false;
        ClearIdleSnapshot();
        _animation = null;
        _idleData = null;
        _idlePlayback = null;
        _idleForm = null;
        _idleOwner = null;
        _idleAnimationResource = null;
        _idleAnimationSha256 = null;
        foreach (var item in _animationObjects) item.Free();
        _animationObjects.Clear();
        _idleObjectBindings = [];
    }

    private void PublishIdleTextKeys(RuntimeNativeNifAnimation animation, FalloutIdleAnimationInterval interval,
        FalloutFormKey? requestIdle = null, FalloutIdleAnimationPlayback? requestClock = null)
    {
        var declarations = _idleGroupKeys.GetValue(animation, static source => FalloutIdleGroupTextKeys.Read(source.Sequence.Name, source.TextKeys));
        for (var ordinal = 0; ordinal < animation.TextKeys.Count; ++ordinal)
        {
            var key = animation.TextKeys[ordinal];
            if (key.Time > interval.To || !(key.Time > interval.From || interval.IncludeFrom && key.Time == interval.From)) continue;
            var values = key.Value.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries);
            for (var segment = 0; segment < values.Length; ++segment)
            {
                var value = values[segment].Trim();
                if (ReferenceEquals(animation, _animation) && value.Equals("End", StringComparison.OrdinalIgnoreCase) &&
                    _idlePlayback is { HasGroupTiming: false, AdditionalLoops: 0 })
                    _idleNaturalEndPending = true;
                var structural = declarations.Kind(ordinal, segment) is FalloutIdleGroupKeyKind.GroupMarker or
                    FalloutIdleGroupKeyKind.NonmatchingGroupMarker || value.Equals("start", StringComparison.OrdinalIgnoreCase) ||
                    value.Equals("end", StringComparison.OrdinalIgnoreCase) ||
                    value.Equals("StartLoop", StringComparison.OrdinalIgnoreCase) ||
                    value.Equals("EndLoop", StringComparison.OrdinalIgnoreCase);
                _idleTextKeyEvents.Add(new
                {
                    idle = (requestIdle ?? _idleForm)?.ToString(),
                    sourceSeconds = key.Time,
                    key = value,
                    repeat = (requestClock ?? _idlePlayback)!.CompletedRepeats,
                    disposition = structural ? "source-phase-owner" :
                        _animationSounds?.Dispatch(value) ?? "unbound-runtime-event",
                });
            }
        }
    }

    internal static RuntimeNativeNpc Create(
        FalloutPluginStack stack,
        RuntimeLiveContentSource source,
        FalloutPlacedReference reference,
        float unitsToMetres,
        Func<FalloutNpcAppearance, FalloutNpcAppearancePart, FalloutNifFile, FalloutNifGeometry, Material?>? materialOwner = null,
        IReadOnlyList<FalloutFormKey>? equippedArmor = null, FalloutActorTemplateSelection? selection = null,
        FalloutActorAppearanceState? appearanceState = null, IFalloutFormLists? formLists = null)
    {
        var actor = Create(FalloutNpcAppearanceResolver.Resolve(stack, reference.Base, reference.FormKey, equippedArmor, appearanceState, selection, formLists), source,
            unitsToMetres, materialOwner);
        try
        {
            actor.BindSourceBehavior(stack, selection);
            return actor;
        }
        catch
        {
            actor.Free();
            throw;
        }
    }

    internal static RuntimeNativeNpc Create(FalloutNpcAppearance appearance, RuntimeLiveContentSource source,
        float unitsToMetres,
        Func<FalloutNpcAppearance, FalloutNpcAppearancePart, FalloutNifFile, FalloutNifGeometry, Material?>? materialOwner = null, bool toddler = false)
    {
        var prepared = FalloutNpcPreparedGeometry.Read(appearance, source);
        if (toddler) prepared = FalloutToddlerFace.Fit(prepared);
        return Build(prepared, source, unitsToMetres, materialOwner);
    }
}
