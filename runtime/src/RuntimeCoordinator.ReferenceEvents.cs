using Godot;
using OpenNV.Runtime.Campaigns.NewVegas.Opening;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private RuntimeNativeReferencePresentation? _nativeReferencePresentation;
    private long _nativePlacementRevision;

    private double _nativeRoutineWait;

    /// <summary>Before a place is put together: whoever is due there at this hour is there, and whoever is due elsewhere has gone.</summary>
    private void SettleNativeRoutines(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells)
    {
        _nativeReferences!.HoursPassed ??= () => (_nativeGameTime?.DaysPassed ?? 0) * 24d;
        var (places, returned, refilled, gone) = _nativeReferences.ResetDue(cells?.Select(cell => cell.FormKey) ?? [scene.Cell.FormKey]);
        if (places > 0) GD.Print($"OPENNV_PLACES_RESET places={places} returned={returned} refilled={refilled} gone={gone}");
        var (came, left) = _nativeReferences!.SettleRoutines(scene, cells);
        if (came + left > 0) GD.Print($"OPENNV_ROUTINES_SETTLED cell={scene.Cell.EditorId ?? scene.Cell.FormKey.ToString()} came={came} left={left}");
    }

    private void StandInNativeCells(FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition> cells)
    {
        if (_nativeReferences is not { } world) return;
        world.HoursPassed ??= () => (_nativeGameTime?.DaysPassed ?? 0) * 24d;
        world.StandIn(cells.Count == 0 ? [scene.Cell.FormKey] : cells.Select(cell => cell.FormKey));
    }

    private double _nativeRoutineClock = 60;
    private void AdvanceNativeRoutines(double delta)
    {
        _nativeRoutineClock += delta;
        if ((_nativeRoutineWait -= delta) > 0 || _nativeReferences is not { } world || _nativeActiveCell is not { } scene || _nativeCurrentCellRoot is not { } root ||
            _nativePlayer is not { } player || _nativeDoorLoading || _nativeGridPending is not null) return;
        _nativeRoutineWait = .2;
        var units = _configuration.World.GameUnitsToMeters; var at = player.GlobalPosition / units;
        if (world.AdvanceRoutines(scene, scene.Cell.Worldspace is null ? null : NativeExteriorCells(root).ToArray(), [at.X, -at.Z, at.Y], (long)(_nativeRoutineClock * 1000)) is { } came)
            GD.Print($"OPENNV_ROUTINE_ARRIVES actor={came}");
    }

    public override void _Process(double delta)
    {
        if (GetTree().Paused) return;
        AdvanceNativePipBoyWorld(delta);
        AdvanceNativePlayerMoves(); AdvanceHighlights();
        AdvanceNativeDeath();
        if (_nativeDeathPresented) return;
        AdvanceNativeExteriorStreaming(delta);
        AdvanceNativeRoutines(delta);
        if (_nativeReferences is { } world && world.PlacementRevision != _nativePlacementRevision &&
            _nativeCurrentCellRoot is { } root && _nativeActiveCell is { } scene && !_nativeDoorLoading)
        {
            var committing = world.PlacementRevision;
            var moved = world.MovedSince(_nativePlacementRevision);
            var cells = scene.Cell.Worldspace is null ? [] : NativeExteriorCells(root).ToArray();
            var updated = world.ComposeResidency(scene, _configuration.World.GameUnitsToMeters,
                cells.Length == 0 ? null : cells, _nativePlacementRevision);
            world.ReplaceResidentCell(updated);
            _nativeActiveCell = updated;
            DiscoverNativeCellReferences(updated);
            _nativeReferencePresentation!.SetResidency(updated.References, reference => MaterializeNativeReference(root, updated, reference));
            _nativeReferenceEvents!.SetResidency(updated, root);
            foreach (var instance in moved.Where(instance => world.IsResident(instance.Reference)))
            {
                var reference = updated.References.FirstOrDefault(value => value.FormKey == instance.Reference);
                if (reference is null) continue;
                if (_nativeReferencePresentation.Nodes.GetValueOrDefault(instance.Reference) is { } node ||
                    world.IsEnabled(instance.Reference) && (node = _nativeReferencePresentation.Resolve(instance.Reference)) is not null)
                {
                    var pendingSandboxPlacement = instance.SandboxAdmissionFailure is { SourcePlacement: not null } pending ? pending : null;
                    var previous = node.Position;
                    node.Transform = ReferenceTransform(reference);
                    GD.Print($"OPENNV_NATIVE_PLACEMENT reference={instance.Reference} revision={instance.PlacementRevision} " +
                        $"previous={previous} applied={node.Position} package={instance.PackageMotion?.Package}");
                    if (pendingSandboxPlacement is not null && node is RuntimeNativeNpc npc)
                        npc.AcknowledgeSandboxPlacement(pendingSandboxPlacement);
                    if (node is CharacterBody3D body) body.Velocity = Vector3.Zero;
                }
            }
            ObserveNativeResidentReferences(updated);
            foreach (var actor in _nativeReferencePresentation.Actors) actor.UpdateResidentScene(updated);
            _nativePlacementRevision = committing;
        }
        if (_nativeReferenceEvents?.IsProcessing() != true || GetTree().Paused) return;
        _nativeReferences?.AdvanceDetection(checked((float)delta));
        AdvanceNativePursuers(delta);
        if (_nativeReferencePresentation is not { } presentation || presentation.Error is not null) return;
        try
        {
            presentation.Advance(delta);
        }
        catch (Exception error) { GD.PushError($"OPENNV_NATIVE_REFERENCE_PRESENTATION_DIVERGENCE {error}"); }
    }

    private void BindNativeReferenceEvents(Node3D root, FalloutCellScene cell)
    {
        foreach (var actor in root.GetChildren().OfType<RuntimeNativeNpc>())
        {
            actor.PackageSpeechBusy = () => (_nativeOpeningStageDriver ??
                throw new NotSupportedException("Package speech has no gameplay owner.")).IsDialogueBusy(actor.Appearance.Reference!.Value);
            actor.NpcDialogueActive = () => (_nativeOpeningStageDriver ??
                throw new NotSupportedException("Package speech has no gameplay owner.")).IsNpcDialogueActive(actor.Appearance.Reference!.Value);
            actor.BeginPackageDialogue = (package, completed) => (_nativeOpeningStageDriver ??
                throw new NotSupportedException("Package dialogue has no gameplay owner."))
                .RequestPackageDialogue(actor.Appearance.Reference!.Value, package, completed);
            actor.ExecutePackageEvent = (program, caller) => (_nativeOpeningStageDriver ??
                throw new NotSupportedException("Package results have no gameplay owner."))
                .ExecutePackageEvent(program, caller);
        }
        foreach (var actor in root.GetChildren().OfType<RuntimeNativeCreature>())
            actor.ExecutePackageEvent = (program, caller) => (_nativeOpeningStageDriver ??
                throw new NotSupportedException("Creature package results have no gameplay owner."))
                .ExecutePackageEvent(program, caller);
        _nativeReferencePresentation = root.GetChildren().OfType<RuntimeNativeReferencePresentation>().Single();
        _nativeReferencePresentation.SynchronizeActorAppearance = actor => SynchronizeNativeNpcAppearance(actor, _nativeActiveCell!);
        if (root.GetChildren().OfType<RuntimeNativeReferenceEvents>().SingleOrDefault() is { } existing)
        {
            _nativeReferenceEvents = existing;
            existing.Player = _nativePlayer;
            if (_nativePlayer is { } player) player.BindGrabEvents = BindNativePlayerGrab;
            existing.SetResidency(cell, root);
            existing.ActivateHitCallbacks();
            existing.SetProcess(true);
            return;
        }
        var events = new RuntimeNativeReferenceEvents
        {
            Player = _nativePlayer,
            Interact = ActivateNativeObject,
            PickPocket = TryPickPocket,
            CommandCompanion = who => _nativeOpeningStageDriver?.OpenCompanionWheel(who, NativeScriptActor(who), () => OpenNativeInventory(who)) == true,
            PerkActionOn = reference => _nativeOpeningStageDriver?.PerkActionOn(reference),
            ObservePlayerActivationBegin = BeginNativeBotActivation,
            ObservePlayerActivationEnd = EndNativeBotActivation,
            ObservePlayerActivationFinished = (reference, successful) => _botInteractions.Finish(reference.ToString(), successful)
        };
        events.Configure(_nativePluginStack!, _nativeReferences!, _nativeQuestState!, cell, root,
            CreateNativeReferenceEventHost(new((actor, furniture) =>
            {
                if (_nativePluginStack!.RuntimeFormId(actor) == 0x14 && _nativePlayer is null)
                    throw new NotSupportedException("Player furniture query requires an actual resident player.");
                return events.IsCurrentFurniture(actor, furniture);
            }, effect =>
            {
                if (effect.Kind != FalloutReferenceEffectKind.DefaultActivate)
                    throw new NotSupportedException("Native event effect has no gameplay host.");
                events.DefaultActivate(effect.Target ?? effect.Source, effect.Argument);
            }, Globals: _nativeGlobals, Events: _nativeQuestScripts?.Scripts.Events,
                PlayGroup: (reference, group, initialization) => _nativeReferencePresentation!.PlayGroup(reference, group, initialization),
                IsAnimPlaying: (reference, group) => _nativeReferencePresentation!.IsAnimPlaying(reference, group),
                GameTime: _nativeGameTime), _nativeOpeningStageDriver, _nativeQuestScripts?.Scripts.Challenges),
            ReferenceTransform, _configuration.World.GameUnitsToMeters, _configuration.Player.CollisionLayer);
        root.AddChild(events);
        _nativeReferenceEvents = events;
        if (_nativePlayer is { } playerOwner) playerOwner.BindGrabEvents = BindNativePlayerGrab;
        foreach (var reference in events.BoundTriggers)
            _parityObservations.Observe("world/active-cell", $"{cell.Cell.FormKey}/{reference.FormKey}",
                NativeReferenceState(reference, cell.BaseObjects[reference.Base], "source-primitive-contact-owner"));
        GD.Print($"OPENNV_NATIVE_REFERENCE_EVENTS_READY cell={cell.Cell.FormKey} source=winning-reference-scripts without={events.HostGaps}");
    }

    // Reference/world/clock/presentation owners do not require a player. Reached
    // gameplay operations still require their real owner; absence is a source fault.
    internal static FalloutReferenceScriptHost CreateNativeReferenceEventHost(FalloutReferenceScriptHost source,
        RuntimeNativeOpeningStageDriver? driver, FalloutChallenges? challenges = null)
    {
        RuntimeNativeOpeningStageDriver Gameplay() => driver ??
            throw new NotSupportedException("Native reference command requires an actual gameplay/player host.");
        return source with
        {
            Apply = effect =>
            {
                if (effect.Kind == FalloutReferenceEffectKind.DefaultActivate)
                {
                    _ = Gameplay();
                    source.Apply(effect);
                }
                else Gameplay().ApplyReferenceEffect(effect);
            },
            GetButtonPressed = caller => Gameplay().TakeMessageButton(caller),
            IsTalking = actor => Gameplay().IsTalking(actor),
            ActorValue = (actor, name) => Gameplay().ActorValue(actor, name),
            IsPlayerTagSkill = name => Gameplay().IsPlayerTagSkill(name),
            Command = (caller, bindings, command, arguments) => Gameplay().ApplyNativeSourceCommand(caller, bindings, command, arguments),
            IsInCombat = actor => Gameplay().IsInCombat(actor),
            IsInSameCell = (caller, target) => Gameplay().IsInSameCell(caller, target),
            Distance = (caller, target) => Gameplay().ReferenceDistance(caller, target),
            IsInInterior = actor => Gameplay().IsInInterior(actor),
            PlayerLevel = () => Gameplay().Vitals.Level,
            ReadActorValue = (actor, name, kind) => Gameplay().ReadActorValue(actor, name, kind),
            ChangeActorValue = (actor, name, operation, value) => Gameplay().ChangeActorValue(actor, name, operation, value),
            Inventory = driver?.InventoryCommands,
            Challenges = driver is null ? null : challenges,
            HeadingAngle = (caller, target) => Gameplay().ReferenceHeadingAngle(caller, target),
            TagSkills = driver?.PlayerTagSkills,
            // What stands in the world has the same game to turn to as a quest or a conversation.
            ResetPlayerHealth = driver?.GameplayHost?.ResetPlayerHealth,
            CurrentPackage = driver?.GameplayHost?.CurrentPackage,
            IsInCell = driver?.GameplayHost?.IsInCell,
            IsHardcore = driver?.GameplayHost?.IsHardcore,
            RewardXp = driver?.GameplayHost?.RewardXp,
            RewardKarma = driver?.GameplayHost?.RewardKarma,
            IsDead = driver?.GameplayHost?.IsDead,
            HealthPercentage = driver?.GameplayHost?.HealthPercentage,
            MiscStatistic = driver?.GameplayHost?.MiscStatistic,
            CountStatistic = driver?.GameplayHost?.CountStatistic,
            IsSneaking = driver?.GameplayHost?.IsSneaking,
            GetOpenState = driver?.GameplayHost?.GetOpenState,
            LocationSpecificLoadScreensOnly = driver?.GameplayHost?.LocationSpecificLoadScreensOnly,
            InCharGen = driver?.GameplayHost?.InCharGen,
            PlayerPlacement = driver?.GameplayHost?.PlayerPlacement,
            UnitsToMetres = driver?.GameplayHost?.UnitsToMetres,
            Engine = driver?.GameplayHost?.Engine,
        };
    }

    private void DiscoverNativeCellReferences(FalloutCellScene cell) =>
        _parityObservations.ReplaceScope("world/active-cell", cell.References.Select(reference =>
            ($"{cell.Cell.FormKey}/{reference.FormKey}", ParityCategoryFor(cell.BaseObjects[reference.Base].Signature),
                NativeReferenceState(reference, cell.BaseObjects[reference.Base], "source"))));

    private void ObserveNativeResidentReferences(FalloutCellScene cell)
    {
        foreach (var reference in cell.References)
        {
            var enabled = _nativeReferences!.IsEnabled(reference.FormKey);
            if (!enabled || _nativeReferencePresentation!.Nodes.ContainsKey(reference.FormKey))
                _parityObservations.Observe("world/active-cell", $"{cell.Cell.FormKey}/{reference.FormKey}",
                    NativeReferenceState(reference, cell.BaseObjects[reference.Base], enabled ? "resident-presentation" : "disabled"));
        }
        foreach (var reference in _nativeReferenceEvents!.BoundTriggers)
            _parityObservations.Observe("world/active-cell", $"{cell.Cell.FormKey}/{reference.FormKey}",
                NativeReferenceState(reference, cell.BaseObjects[reference.Base], "source-primitive-contact-owner"));
    }
}
