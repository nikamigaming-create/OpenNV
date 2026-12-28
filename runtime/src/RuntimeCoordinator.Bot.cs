using System.Globalization;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Diagnostics.Parity;
using OpenNV.Runtime.Gameplay.Bots;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private CellNavigationGraph? _botNavigation;
    private string? _botNavigationIdentity;
    private Node3D? _botBoundsOwner;
    private Aabb _botLocalBounds;
    private RuntimeSimulatorBotInput? _botSimulatorInput;
    private readonly BotInteractionEvidence _botInteractions = new();
    private ulong _lastBotAidUseMsec;

    private bool NativeBotLoading(FalloutReferenceWorld world) =>
        _nativeDoorLoading || _nativeSessionTransitioning || _retiringNativeSession || world.PlayerMoves.Pending ||
        _nativeLoadingLayer is not null || _loadingScreen is not null;

    private RuntimeNativeDoorPortal? NativeBotPortal(FalloutFormKey reference)
    {
        var node = _nativeReferencePresentation?.Nodes.GetValueOrDefault(reference);
        return node is not null && GodotObject.IsInstanceValid(node) && node.IsInsideTree()
            ? node.GetChildren().OfType<RuntimeNativeDoorPortal>().SingleOrDefault() : null;
    }

    private void BeginNativeBotActivation(FalloutFormKey reference)
    {
        try
        {
            _botInteractions.Begin(reference.ToString(), NativeBotInteractionSnapshot(reference));
        }
        catch (Exception error)
        {
            _botInteractions.Forget(reference.ToString());
            GD.PushError($"OPENNV_BOT_INTERACTION_OBSERVATION_UNBOUND reference={reference}: {error.Message}");
        }
    }

    private void EndNativeBotActivation(FalloutFormKey reference, bool successful)
    {
        try { _botInteractions.End(reference.ToString(), NativeBotInteractionSnapshot(reference), successful); }
        catch (Exception error)
        {
            _botInteractions.Forget(reference.ToString());
            GD.PushError($"OPENNV_BOT_INTERACTION_OBSERVATION_UNBOUND reference={reference}: {error.Message}");
        }
    }

    private BotInteractionSnapshot NativeBotInteractionSnapshot(FalloutFormKey reference)
    {
        var world = _nativeReferences ?? throw new InvalidOperationException("Reference world is not active.");
        var state = world.Get(reference);
        var furniture = _nativePlayer?.ObserveFurnitureInteraction();
        var linked = world.GetLinkedRef(reference);
        var target = BotInteractionSourceState.StableEffects(NativeBotSourceState(state),
            linked is { } linkedReference ? NativeBotSourceState(world.Get(linkedReference)) : null);
        var portal = _botInteractions.ObservePortal(reference.ToString(), _nativeActiveCell?.Cell.FormKey.ToString(),
            NativeBotLoading(world), _nativePlayer?.CollisionResident == true);
        var settledPortal = portal?.Settled == true;
        string? outcome = _nativeContainerLayer is not null && _nativeContainerReference == reference ? "container" :
            _nativeTerminalLayer is not null && _nativeTerminalReference == reference && _nativeTerminalMenu?.Error is null ? "terminal" :
            _nativeOpeningStageDriver?.PresentedConversationSpeaker == reference ? "conversation" :
            _nativePlayer?.CurrentFurniture == reference ? "furniture" :
            settledPortal ? "portal:" + portal!.Destination : null;
        var requested = _nativeOpeningStageDriver?.PendingConversationSpeaker == reference ? "conversation" :
            furniture?.Reference == reference ? "furniture" :
            portal is not null ? "portal:" + portal.Destination : null;
        return new(target, outcome, _nativeOpeningStageDriver?.ActiveMenus().Order().ToArray() ?? [], requested,
            requested == "furniture" ? furniture!.Ordinal :
                requested?.StartsWith("portal:", StringComparison.Ordinal) == true ? portal!.Ordinal : 0,
            outcome == "furniture" ? BotInteractionOutcomeKind.Furniture :
                settledPortal && outcome == "portal:" + portal!.Destination ? BotInteractionOutcomeKind.Portal : BotInteractionOutcomeKind.Other,
            requested == "furniture" ? BotInteractionOutcomeKind.Furniture :
                requested?.StartsWith("portal:", StringComparison.Ordinal) == true ? BotInteractionOutcomeKind.Portal : BotInteractionOutcomeKind.Other,
            requested == "furniture" && furniture!.Pending, outcome == "furniture" ? furniture!.Ordinal :
                settledPortal && outcome == "portal:" + portal!.Destination ? portal.Ordinal : 0,
            ProgressRevision: _nativeQuestState?.ProgressRevision ?? 0);
    }

    internal static BotInteractionSourceState NativeBotSourceState(FalloutReferenceInstance state) =>
        new(state.Reference.ToString(), state.Taken, state.DoorOpen, state.Deleted, state.Destroyed,
            (state.CaptureObjectAnimations?.Invoke() ?? state.ObjectAnimations ?? [])
                .Select(animation => new BotInteractionAnimationState(animation.Controller, animation.Sha256,
                    animation.Sequence, animation.ElapsedSeconds, animation.StartPending, animation.PendingSequence)).ToArray());

    private bool ApplyNativeBotSimulatorInput(SteeringIntent intent, bool activate)
    {
        if (_nativeXr is null) return false;
        // An unsupported physical XR goal reports its error without injecting
        // desktop keys into a headset session during input release.
        if (RuntimeSimulatorBotInput.DirectoryPath is null) return true;
        _botSimulatorInput ??= new(_nativeXr);
        _botSimulatorInput.Submit(intent, activate);
        return true;
    }

    private BotObservation ObserveNativeBot(string identity)
    {
        CheckNativeBotHealing();
        var combat = ObserveNativeBotCombat();
        if (identity == ReactiveReferenceBot.CombatObservationIdentity) return NativeBotCombatControlObservation(combat);
        try { return ObserveNativeBotGoal(identity, combat); }
        catch (Exception error) when ((error is InvalidOperationException or InvalidDataException or NotSupportedException or KeyNotFoundException) &&
            !combat.Paused && !combat.Loading && !combat.ModalInput && ReactiveCombatSkill.SelectThreat(combat) is not null)
        {
            // A nonresident/faulted travel goal cannot suppress a genuine local
            // threat. Its failure is still re-observed before navigation resumes.
            return NativeBotCombatControlObservation(combat) with { ExecutionFault = "Gameplay execution stopped: " + error.Message };
        }
    }

    private void CheckNativeBotHealing()
    {
        if (_nativeOpeningStageDriver is null || _nativeReferences is null || NativeBotLoading(_nativeReferences) || GetTree().Paused) return;
        var vitals = _nativeOpeningStageDriver.Vitals;
        if (vitals.HitPoints <= 0 || vitals.MaximumHitPoints <= 0 || vitals.HitPoints >= vitals.MaximumHitPoints * 0.65f) return;
        var now = Time.GetTicksMsec();
        if (now - _lastBotAidUseMsec < 2000) return;
        var aid = _nativeInventory.Items.FirstOrDefault(item => item.RecordType == "ALCH" && item.Count > 0 &&
            (item.EditorId == "Stimpak" || item.EditorId == "NVSuperStimpak"));
        if (aid is not null)
        {
            _lastBotAidUseMsec = now;
            _nativeOpeningStageDriver.UseAid(aid.FormKey);
        }
    }

    private BotObservation ObserveNativeBotGoal(string identity, BotCombatObservation combatObservation)
    {
        var player = _nativePlayer ?? throw new InvalidOperationException("Player is not active.");
        if (_nativeDeathPresented || player.IsDefeated?.Invoke() == true)
            return new(_nativeActiveCell!.Cell.FormKey.ToString(),
                new(player.GlobalPosition.X, player.GlobalPosition.Y, player.GlobalPosition.Z),
                Vector3ToNumeric(player.Camera.GlobalPosition), Vector3ToNumeric(-player.Camera.GlobalBasis.Z),
                System.Numerics.Vector3.Zero, System.Numerics.Vector3.Zero, null, GetTree().Paused,
                false, false, false, null, "0", Defeated: true, Combat: combatObservation);
        if (_nativeXr is not null && RuntimeSimulatorBotInput.DirectoryPath is null)
            throw new NotSupportedException("Physical headset bot control is unbound; use the simulator input adapter.");
        var separator = identity.LastIndexOf(':');
        if (separator <= 0 || !uint.TryParse(identity.AsSpan(separator + 1), NumberStyles.HexNumber,
            CultureInfo.InvariantCulture, out var objectId)) throw new ArgumentException("Expected plugin:hex source reference.");
        var key = new FalloutFormKey(identity[..separator], objectId);
        var world = _nativeReferences ?? throw new InvalidOperationException("Reference world is not active.");
        var referenceState = world.Get(key);
        var actorTarget = _nativePluginStack!.GetEffective(referenceState.Base).Signature is "NPC_" or "CREA";
        var targetFault = _nativeReferenceEvents?.CanAdmitIndependentDefaultInteraction(key) == true ? null :
            referenceState.ScriptError ?? referenceState.SelectionFailure?.Error ?? referenceState.PackageBindingFailure?.Error;
        var executionFault = _nativeOpeningStageDriver?.BlockingExecutionFault ?? _nativeQuestScripts?.StartupError ??
            world.PlayerMoves.Error ?? _nativeReferencePresentation?.Error ?? targetFault;
        if (executionFault is not null)
            throw new InvalidOperationException("Gameplay execution stopped: " + executionFault);
        var loading = NativeBotLoading(world);
        // Observe the activation-owned destination before touching a model
        // that can belong to the retiring source cell. A settled source portal
        // still requires its genuine request and collision-ready destination.
        var interaction = _botInteractions.ObserveInteraction(key.ToString(), NativeBotInteractionSnapshot(key));
        var geometryRequired = interaction.RequiresNativeGeometry(loading);
        var node = _nativeReferencePresentation?.Nodes.GetValueOrDefault(key);
        var seen = node is not null && GodotObject.IsInstanceValid(node) && node.IsInsideTree() && node.IsVisibleInTree();
        var standing = seen ? null : _nativeReferenceEvents?.StandingPoint(key, player.GlobalPosition);
        var resident = seen || standing is not null;
        var sourcePoint = seen && node!.GetMeta("opennv_internal_static", false).AsBool() &&
            _nativePluginStack!.GetEffective(key).Signature == "REFR" &&
            _nativePluginStack.GetEffective(referenceState.Base).Signature == "STAT";
        var target = seen ? node!.GlobalPosition : standing ?? Vector3.Zero;
        var travelReady = false;
        if (!resident && _nativeActiveCell?.Cell.Worldspace is { } worldspace)
        {
            var targetPlacement = actorTarget
                ? world.SpatialPlacement(key, null, _configuration.World.GameUnitsToMeters)
                : world.Placement(key);
            if (FalloutCellSceneReader.ParentWorldspace(_nativePluginStack!.GetEffective(targetPlacement.Cell)) == worldspace)
            {
                target = new Vector3(targetPlacement.Position[0], targetPlacement.Position[2], -targetPlacement.Position[1]) * _configuration.World.GameUnitsToMeters;
                travelReady = !loading && player.CollisionResident;
            }
        }
        var aim = target;
        var activationOrigin = player.ActivationOrigin;
        var clearShot = false;
        string? standingFault = null;
        if (seen && geometryRequired && !sourcePoint)
        {
            if (RuntimeNativeActorCombat.Find(node) is { Dead: true } combat)
            {
                var points = combat.CorpseAimPoints.ToArray();
                if (points.Length == 0) throw new NotSupportedException("Corpse has no live physical pose for aiming.");
                aim = points[0];
                using var query = NativeRays.Between(activationOrigin, aim, player.CollisionMask | player.CollisionLayer);
                query.CollideWithAreas = true;
                query.HitBackFaces = false;
                query.Exclude = NativeHold.Keep(new Godot.Collections.Array<Rid>(player.CombatCollisionRids));
                foreach (var point in points)
                {
                    query.To = point;
                    using var hit = player.GetWorld3D().DirectSpaceState.IntersectRay(query);
                    if (!hit.TryGetValue("collider", out var value) || value.AsGodotObject() is not Node contact ||
                        _nativeReferenceEvents?.AimedReference(contact)?.FormKey != key) continue;
                    aim = point;
                    break;
                }
            }
            else if (node is RuntimeNativeNpc actor)
                aim = actor.Skeleton.Node.GlobalTransform * actor.Skeleton.Node.GetBoneGlobalPose(actor.Skeleton.BoneIndex("Bip01 Head")).Origin;
            else if (_nativePluginStack!.GetEffective(referenceState.Base).Signature == "DOOR")
                aim = NativeReferenceGeometryTarget.ObserveSurface(node!, player, activationOrigin,
                    player.CombatCollisionRids, contact => _nativeReferenceEvents?.CollisionReference(contact.GetInstanceId()) == key,
                    NativeCollisionResident).Aim;
            else if (node is not RuntimeNativeCreature)
            {
                var surface = NativeReferenceGeometryTarget.ObserveSurface(node!, player, activationOrigin,
                    player.CombatCollisionRids, contact => _nativeReferenceEvents?.CollisionReference(contact.GetInstanceId()) == key,
                    NativeCollisionResident);
                aim = surface.Aim;
                var camera = player.Camera.GlobalPosition;
                clearShot = combatObservation.Weapon is { RangeMeters: var range } && camera.DistanceTo(aim) < range &&
                    NativeBotCombatRay(player, camera, aim + (aim - camera).Normalized() * .01f).Reference == key.ToString();
                try
                {
                    target = NativeReferenceGeometryTarget.ObserveFloor(surface, node!, player, player.CombatCollisionRids,
                        NativeCollisionResident, (_configuration.Player.ActivationDistanceMeters +
                            _configuration.Player.CapsuleHeightMeters + _configuration.Player.StepHeightMeters) * player.GlobalBasis.Y.Length()).Target;
                }
                catch (NotSupportedException error) { standingFault = error.Message; }
            }
            else
            {
                if (_botBoundsOwner != node)
                {
                    var meshes = node!.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().ToArray();
                    if (meshes.Length == 0) throw new NotSupportedException("Target has no observed geometry for aiming.");
                    var inverse = node.GlobalTransform.AffineInverse();
                    _botLocalBounds = meshes.Select(mesh => (inverse * mesh.GlobalTransform) * mesh.GetAabb()).Aggregate((a, b) => a.Merge(b));
                    _botBoundsOwner = node;
                }
                aim = node!.GlobalTransform * _botLocalBounds.GetCenter();
            }
        }
        var aimed = geometryRequired && player.ActivationObject() is { } collider
            ? _nativeReferenceEvents?.AimedReference(collider)?.FormKey.ToString() : null;
        BotDoorObservation? door = null;
        if (geometryRequired && _nativePluginStack!.GetEffective(referenceState.Base).Signature == "DOOR")
        {
            var observedDoor = _nativeReferenceEvents?.PlayerRouteDoor(key) ??
                throw new InvalidOperationException("Source route door has no reference event owner.");
            door = new(observedDoor.Open, observedDoor.Moving, observedDoor.Pending, observedDoor.Error);
        }
        static System.Numerics.Vector3 Numeric(Vector3 value) => new(value.X, value.Y, value.Z);
        var controls = player.SourceControls;
        var controlMask = (controls.Movement ? 1 : 0) | (controls.PipBoy ? 2 : 0) | (controls.Fighting ? 4 : 0) |
            (controls.PointOfView ? 8 : 0) | (controls.Looking ? 16 : 0) | (controls.RolloverText ? 32 : 0) | (controls.Sneaking ? 64 : 0);
        var menus = string.Join(',', (NativeActiveMenus() ?? []).Order());
        if (_nativeOpeningStageDriver?.PresentedConversationSpeaker is { } speaker) menus += "|conversation:" + speaker;
        var targetHit = referenceState.Deleted || referenceState.Taken || referenceState.DeathCount > 0 ||
            !actorTarget && referenceState.Variables.Values.Any(v => v != 0) ||
            RuntimeNativeActorCombat.Find(node) is { Dead: true };
        return new(_nativeActiveCell!.Cell.FormKey.ToString(), Numeric(player.GlobalPosition), Numeric(player.Camera.GlobalPosition),
            Numeric(-player.Camera.GlobalBasis.Z), Numeric(target), Numeric(aim), aimed, GetTree().Paused,
            player.GetMeta("opennv_source_movement_enabled", false).AsBool() && !player.FurnitureActive,
            player.GetMeta("opennv_source_looking_enabled", false).AsBool(), resident && player.CollisionResident,
            player.BlockingShape, interaction.Revision.ToString(CultureInfo.InvariantCulture), travelReady, door,
            _nativeQuestState?.ProgressRevision ?? 0, menus, controlMask, player.ModalInput, loading, Combat: combatObservation,
            InteractionPending: interaction.PendingFurniture, SpeechActive: _nativeOpeningStageDriver?.PeopleTalking == true,
            FurnitureActive: player.FurnitureActive, FurniturePhase: player.FurniturePhase, TargetHit: targetHit,
            ClearShot: clearShot, StandingFault: standingFault);
    }

    private static System.Numerics.Vector3 Vector3ToNumeric(Vector3 value) => new(value.X, value.Y, value.Z);

    private BotNavigationRoute FindNativeNavigationRoute(System.Numerics.Vector3 start, System.Numerics.Vector3 end, float projectionRadius)
        => FindNativeNavigationRoute(start, end, true, projectionRadius);

    private IReadOnlyList<System.Numerics.Vector3> FindNativeNavigationRoute(System.Numerics.Vector3 start, System.Numerics.Vector3 end, bool refinePlayer)
        => FindNativeNavigationRoute(start, end, refinePlayer, 2).Waypoints;

    private string EnsureNativeBotNavigation()
    {
        var scene = _nativeActiveCell ?? throw new InvalidOperationException("No active navigation scene.");
        var identity = (scene.Cell.Worldspace ?? scene.Cell.FormKey).ToString();
        if (_botNavigationIdentity != identity)
        {
            var reused = FalloutNavigationSources.TryScope(_nativePluginStack!, scene.Cell.Worldspace ?? scene.Cell.FormKey, out var source);
            if (reused) _botNavigation = source;
            else
            {
                var cells = scene.Cell.Worldspace is not { } worldspace ? new HashSet<FalloutFormKey> { scene.Cell.FormKey } :
                    _nativePluginStack!.EffectiveRecords("CELL").Where(record => FalloutCellSceneReader.ParentWorldspace(record) == worldspace)
                        .Select(record => record.FormKey).ToHashSet();
                _botNavigation = CellNavigationGraph.LoadOwned(_nativePluginStack!, cells,
                    (mesh, error) => GD.PushError($"OPENNV_BOT_NAVIGATION_UNAVAILABLE mesh={mesh} {error.Message}"));
            }
            GD.Print($"OPENNV_NATIVE_NAVIGATION_SOURCE owner=combat-and-bot scope={identity} completeReused={reused} sourceSha256={_botNavigation!.SourceSha256}");
            _botNavigationIdentity = identity;
        }
        return identity;
    }

    private BotNavigationRoute FindNativeNavigationRoute(System.Numerics.Vector3 start, System.Numerics.Vector3 end, bool refinePlayer, float projectionRadius,
        System.Numerics.Vector3? approachTarget = null, float approachRadius = 0)
    {
        var identity = EnsureNativeBotNavigation();
        var units = _configuration.World.GameUnitsToMeters;
        Vector3 Source(System.Numerics.Vector3 point) => new Vector3(point.X, -point.Z, point.Y) / units;
        Vector3 World(Vector3 point) => new Vector3(point.X, point.Z, -point.Y) * units;
        static System.Numerics.Vector3 Numeric(Vector3 point) => new(point.X, point.Y, point.Z);
        if (!refinePlayer)
        {
            var actorPath = _botNavigation!.FindPath(Source(start), Source(end)).Select(World).Select(Numeric).ToArray();
            return new(actorPath, end, actorPath[^1], true, identity);
        }
        var origin = new Vector3(start.X, start.Y, start.Z);
        var now = Time.GetTicksMsec();
        IReadOnlyList<Vector3> path;
        try
        {
            path = _botNavigation!.FindPath(Source(start), Source(end), destinationRadiusGameUnits: projectionRadius / units);
        }
        catch (InvalidOperationException) when (projectionRadius > 0 || approachRadius > 0)
        {
            path = _botNavigation!.FindPath(Source(start), Source(end));
        }
        var worldPath = path.Select(World).ToArray();
        var intent = NativeCapsuleNavigation.Intent(origin, worldPath, approachTarget is { } referenceTarget ?
            new(referenceTarget.X, referenceTarget.Y, referenceTarget.Z) : null, approachRadius,
            projection: projectionRadius > 0 ? new(new(end.X, end.Y, end.Z), worldPath[^1], projectionRadius) : null);
        IReadOnlyList<Vector3> corridor = intent.ReferenceApproach ? [intent.Target] : intent.Corridor;
        Func<ulong, FalloutFormKey?>? source = _nativeReferenceEvents is { } events ? events.CollisionReference : null;
        var probe = new NativeNavigationProbe(NativeCapsuleNavigation.FirstCorridorContact(_nativePlayer!, origin, corridor),
            source);
        var scope = intent.ReferenceApproach ? "reference-approach" : intent.Projection is not null ? "source-projection-region" : "source-corridor";
        Func<Vector3, bool>? arrival = null;
        if (intent.Projection is not null)
        {
            var region = _botNavigation!.ArrivalRegion(Source(start), Source(end), path[^1], projectionRadius / units,
                _nativePlayer!.SafeMargin * 8 / units, NativeCapsuleNavigation.SourceHeightTolerance / units);
            arrival = point => region(new Vector3(point.X, -point.Z, point.Y) / units);
        }
        try
        {
            var spacing = Math.Max(.3f, _configuration.Player.CapsuleRadiusMeters);
            var refinedSpacing = NativeCapsuleNavigation.RefinementSpacing(spacing,
                _configuration.Player.CapsuleRadiusMeters, _nativePlayer!.GlobalBasis.X.Length());
            var local = NativeCapsuleNavigation.FindRefined(_nativePlayer, origin, intent.Target,
                _configuration.Player.StepHeightMeters, spacing, refinedSpacing, NativeCollisionResident,
                targetRadius: intent.ArrivalRadius, probe: probe, corridor: intent.Corridor, arrival: arrival);
            GD.Print($"OPENNV_BOT_CAPSULE_ROUTE from={origin} to={intent.Target} sourceWaypoint={intent.Resume} " +
                $"requested={end} projected={worldPath[^1]} projectionRadius={projectionRadius} accepted={local.Path[^1]} scope={scope} " +
                $"reachesProjected={intent.Resume == worldPath.Length} sourceExclusions=0 " +
                $"arrivalRadius={intent.ArrivalRadius} sourceSha256={_botNavigation.SourceSha256} " +
                $"spacing={local.Spacing} coarseError={local.CoarseError ?? "none"} ms={Time.GetTicksMsec() - now}");
            var accepted = intent.Projection is null ? worldPath[^1] : World(_botNavigation.FindNearestPoint(Source(Numeric(local.Path[^1]))));
            BotNavigationProjection? projection = intent.Projection is { } sourceProjection ?
                new(Numeric(sourceProjection.Requested), Numeric(sourceProjection.Selected), sourceProjection.Radius, Numeric(accepted)) : null;
            return new(local.Path.Select(Numeric).ToArray(), end, Numeric(accepted), intent.Resume == worldPath.Length, identity, projectionRadius,
                Refinement: new(scope, Numeric(intent.Target), intent.ArrivalRadius, _botNavigation.SourceSha256, projection));
        }
        catch (InvalidOperationException error)
        {
            throw new InvalidOperationException($"No capsule-supported {scope}; source portals were not excluded. {error.Message}", error);
        }
    }
}
