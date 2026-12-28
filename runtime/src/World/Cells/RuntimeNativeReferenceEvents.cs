using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

// Godot supplies contacts and aimed input. This adapter invokes the same C#
// event owner as the lab; no quest IDs or stage transitions belong here.
internal partial class RuntimeNativeReferenceEvents : Node
{
    private sealed record Binding(FalloutPlacedReference Reference, FalloutReferenceInstance Instance, string Signature,
        Node3D? Presentation, Area3D? Trigger, FalloutTriggerContacts Contacts)
    {
        internal bool Loaded;
        internal bool Attached;
        internal bool ReportedError;
        internal FalloutFormKey? PendingActivation;
        internal bool PendingPlayerInput;
        internal FalloutActivationRelayDelivery? PendingRelay;
        internal Node3D? Node = Presentation;
        internal bool ActorScriptStarted;

        private bool _crossed = true;
        private FalloutFormKey[] _inside = [];

        /// <summary>Who is in the trigger. The engine says when somebody goes in or out, and only then is it asked who is left.</summary>
        internal FalloutFormKey[] Inside(Func<Node, FalloutFormKey?> who)
        {
            if (!_crossed || Trigger is null) return _inside;
            _crossed = false;
            using var bodies = (Godot.Collections.Array)Trigger.GetOverlappingBodies();
            using var areas = (Godot.Collections.Array)Trigger.GetOverlappingAreas();
            return _inside = [.. bodies.Concat(areas).Select(node => who(node.As<Node>())).OfType<FalloutFormKey>().Distinct()];
        }

        internal void WatchTrigger()
        {
            if (Trigger is null) return;
            Trigger.BodyEntered += _ => _crossed = true;
            Trigger.BodyExited += _ => _crossed = true;
            Trigger.AreaEntered += _ => _crossed = true;
            Trigger.AreaExited += _ => _crossed = true;
        }
    }

    private FalloutPluginStack _records = null!;
    private FalloutQuestState _quests = null!;
    private FalloutReferenceWorld _world = null!;
    private RuntimeNativeReferencePresentation? _presentation;
    internal RuntimeNativePlayer? Player { get; set; }
    /// <summary>What a perk lets the player do with somebody.</summary>
    internal Func<FalloutFormKey, FalloutPerkAction?>? PerkActionOn { get; set; }
    /// <summary>Reaches into somebody's pockets instead of talking to them. False when the player does not mean to.</summary>
    internal Func<FalloutFormKey, bool>? PickPocket { get; set; }
    /// <summary>Asks somebody who travels with the player what they shall do. False when they are to be spoken to like anybody else.</summary>
    internal Func<FalloutFormKey, bool>? CommandCompanion { get; set; }
    internal Action<FalloutPlacedReference, Node3D?, string, FalloutFormKey>? Interact { get; set; }
    internal Action<FalloutFormKey>? ObservePlayerActivationBegin { get; set; }
    internal Action<FalloutFormKey, bool>? ObservePlayerActivationEnd { get; set; }
    internal Action<FalloutFormKey, bool>? ObservePlayerActivationFinished { get; set; }
    internal Action<string> ReportDivergence { get; set; } = message => GD.PushError(message);
    private FalloutReferenceScripts _scripts = null!;
    private FalloutReferenceScriptHost _host = null!;
    private IDisposable? _hitDispatcher;
    private readonly Dictionary<FalloutFormKey, Binding> _bindings = [];
    private readonly Dictionary<ulong, FalloutFormKey> _nodeReferences = [];
    private long _frames, _executedBlocks, _recoveredReadFaults, _recoveredCommandFaults;
    private readonly Dictionary<string, long> _completedEventBlocks = new(StringComparer.OrdinalIgnoreCase);
    internal long CompletedEventBlocks(string name) => _completedEventBlocks.GetValueOrDefault(FalloutReferencePackageEvents.CanonicalName(name));
    internal bool HasPendingActivations => _bindings.Values.Any(binding => binding.PendingActivation is not null || binding.PendingRelay is not null);
    private Func<FalloutPlacedReference, Transform3D> _transform = null!;
    private float _unitsToMeters;
    private uint _collisionMask;
    private readonly Dictionary<FalloutFormKey, string> _abilityErrors = [];
    private readonly HashSet<FalloutFormKey> _abilityActors = [];
    private FalloutAbilityModifiers? _abilities;
    internal IReadOnlyList<FalloutPlacedReference> BoundTriggers => _bindings.Values
        .Where(binding => binding.Trigger is { } trigger && GodotObject.IsInstanceValid(trigger) && trigger.IsInsideTree())
        .Select(binding => binding.Reference).ToArray();
    internal object State => new
    {
        frames = _frames,
        inventoryScriptBlocks = _inventoryScriptBlocks,
        inventoryScriptErrors = _inventoryScriptErrors.Select(value => new { container = value.Key.ToString(), error = value.Value }).ToArray(),
        executedBlocks = _executedBlocks,
        completedEventBlocks = _completedEventBlocks.Select(pair => new { name = pair.Key, blocks = pair.Value }).ToArray(),
        recoveredReadFaults = _recoveredReadFaults,
        recoveredCommandFaults = _recoveredCommandFaults,
        references = _bindings.Count,
        pendingPackageEvents = _world.PendingPackageEventCount,
        pendingPackageActors = _world.PackageEvents.PendingActors.Select(actor => actor.ToString()).ToArray(),
        pendingHitEvents = _world.PendingHitEventCount,
        pendingHitReferences = _world.HitEvents.PendingReferences.Select(reference => reference.ToString()).ToArray(),
        triggers = _bindings.Values.Count(value => value.Trigger is not null),
        activationRelays = _world.ActivationRelayState,
        activationParentIssues = _world.ActivationParentIssues.Select(value => new
        { child = value.Child.ToString(), parent = value.Parent.ToString(), error = value.Error }).ToArray(),
        activationRelayErrors = _activationRelayErrors.Select(value => new { reference = value.Key.ToString(), error = value.Value }).ToArray(),
        activationRelayBoundary = "source parent-shared delay/action/cold receipts; immediate activation uses the native frame queue; source sibling registration order and off-cell execution remain unbound",
        errors = _bindings.Values.Where(value => value.Instance.ScriptError is not null)
            .Select(value => new { reference = value.Reference.FormKey.ToString(), error = value.Instance.ScriptError }).ToArray(),
        abilityErrors = _abilityErrors.Select(value => new { reference = value.Key.ToString(), error = value.Value }).ToArray(),
        boundary = "source-events-from-native-contacts; full-collision-filter-order-and-retail-timing-unverified",
    };

    internal void Configure(FalloutPluginStack records, FalloutReferenceWorld world, FalloutQuestState quests,
        FalloutCellScene cell, Node3D root, FalloutReferenceScriptHost host,
        Func<FalloutPlacedReference, Transform3D> transform, float unitsToMeters, uint collisionMask)
    {
        if (_scripts is not null) throw new InvalidOperationException("Reference events were already configured.");
        if (!float.IsFinite(unitsToMeters) || unitsToMeters <= 0 || collisionMask == 0)
            throw new ArgumentOutOfRangeException(nameof(unitsToMeters));
        Name = "NativeReferenceEvents";
        _records = records;
        _world = world;
        _quests = quests;
        _host = host with { Sitting = host.Sitting ?? GetSitting };
        _scripts = new(records, world, quests, _host);
        _scripts.AnswerConditions();
        world.BindHandlers(_host.Events?.Handlers);
        _continueInventoryGameMode = () => IsProcessing() && !GetTree().Paused;
        _continueInventoryMenuEvents = () => IsProcessing() && GetTree().Paused;
        _transform = transform;
        _unitsToMeters = unitsToMeters;
        _collisionMask = collisionMask;
        SetResidency(cell, root);
        ActivateHitCallbacks();
        AddChild(new RuntimeNativeInventoryEventDriver(this));
    }

    /// <summary>What scripts here could ask for and nobody would answer. Only the holder of an item belongs to the scripts of items alone.</summary>
    internal string HostGaps => string.Join(',', typeof(FalloutReferenceScriptHost).GetProperties(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance)
        .Where(member => !member.Name.Contains("Inventory", StringComparison.Ordinal) && member.GetValue(_host) is null).Select(member => member.Name)) is { Length: > 0 } gaps ? gaps : "nothing";

    internal void ActivateHitCallbacks()
    {
        _hitDispatcher?.Dispose();
        _hitDispatcher = _host.Events is not null ? _world.BindHitDispatcher(DispatchHitCallbacks) : null;
    }

    private void DispatchHitCallbacks(FalloutFormKey actor)
    {
        foreach (var result in _scripts.DispatchHitCallbacks(actor, GetProcessDeltaTime()))
            if (result.Error is { } error)
                ReportDivergence($"OPENNV_NATIVE_HIT_CALLBACK_FAILED script={result.Script} actor={actor} {error}");
    }

    internal void SetResidency(FalloutCellScene cell, Node3D root)
    {
        var retained = cell.References.Select(reference => reference.FormKey).ToHashSet();
        foreach (var key in _bindings.Keys.Where(key => !retained.Contains(key)).ToArray()) Unbind(key);
        // A place has thousands of children, so its presentation is looked for among them only once.
        var presentation = _presentation?.GetParent() == root ? _presentation : root.GetChildren().OfType<RuntimeNativeReferencePresentation>().SingleOrDefault();
        // The presentation owner already indexes complete resident models and
        // excludes its inactive warm cache. Do not rediscover that same graph
        // through thousands of native metadata calls at every grid boundary.
        var nodes = presentation?.Nodes ?? IndexUnownedNodes(cell, root);
        _nodeReferences.Clear();
        foreach (var reference in cell.References) Bind(cell, reference, nodes.GetValueOrDefault(reference.FormKey), root);
        Attend(_bindings.Values);
        if (_presentation != presentation)
        {
            if (_presentation is not null) _presentation.Materialized -= BindMaterialized;
            _presentation = presentation;
            if (_presentation is not null) _presentation.Materialized += BindMaterialized;
        }
        CompleteRegion(cell);
    }

    /// <summary>Keeps up with the few that came, left or were put elsewhere. Everybody else keeps their binding and is not looked at.</summary>
    internal void FollowResidency(FalloutResidencyChange change, Node3D root)
    {
        foreach (var key in change.Left) Unbind(key);
        var arrived = new List<Binding>();
        foreach (var (key, reference) in change.Placed)
            if (Bind(change.Scene, reference, _presentation?.Nodes.GetValueOrDefault(key), root) is { } binding) arrived.Add(binding);
        if (change.Left.Count + arrived.Count != 0)
            Attend(_attended.Where(binding => !change.Left.Contains(binding.Reference.FormKey)).Concat(arrived));
        CompleteRegion(change.Scene);
    }

    // Volumes that wait to be entered come first.
    private void Attend(IEnumerable<Binding> bindings) =>
        _attended = [.. bindings.Where(NeedsAttention).OrderByDescending(binding => binding.Trigger is not null)];

    // All selected references now own their real persistent instance/VM
    // binding, whether or not their independently imported 3D is available.
    private void CompleteRegion(FalloutCellScene cell)
    {
        if (_world.RegionPublicationPending) _world.CompleteRegionActivation(cell.Cell.FormKey, _bindings.Keys.ToHashSet());
    }

    private void Unbind(FalloutFormKey key)
    {
        if (!_bindings.Remove(key, out var old)) return;
        _activated.Remove(key);
        if (old.Trigger is { } trigger)
        {
            GamebryoReferenceEnableRuntime.Apply(trigger, false);
            trigger.QueueFree();
        }
    }

    /// <summary>Ties a reference to its body, if it has one. The new binding, or nothing for whoever had one and keeps their OnLoad, contacts and clocks.</summary>
    private Binding? Bind(FalloutCellScene cell, FalloutPlacedReference reference, Node3D? node, Node3D root)
    {
        if (node is not null && node.IsQueuedForDeletion()) node = null;
        if (node is not null) _nodeReferences[node.GetInstanceId()] = reference.FormKey;
        if (_bindings.TryGetValue(reference.FormKey, out var existing))
        {
            existing.Node = node;
            return null;
        }
        var instance = _world.Get(reference.FormKey);
        Area3D? trigger = null;
        try
        {
            if (instance.Script is not null && FalloutReferencePrimitive.Read(_records.GetEffective(reference.FormKey)) is { } primitive)
            {
                trigger = CreateTrigger(primitive, _unitsToMeters, _collisionMask);
                trigger.Name = $"NativeTrigger_{reference.FormKey}";
                trigger.Transform = _transform(reference);
                root.AddChild(trigger);
                GamebryoReferenceEnableRuntime.Apply(trigger, _world.IsEnabled(reference.FormKey));
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            instance.ScriptError ??= "Contact binding: " + error.Message;
        }
        var binding = new Binding(reference, instance, cell.BaseObjects[reference.Base].Signature, node, trigger, new());
        binding.WatchTrigger();
        _bindings.Add(reference.FormKey, binding);
        return binding;
    }

    private static IReadOnlyDictionary<FalloutFormKey, Node3D> IndexUnownedNodes(FalloutCellScene cell, Node3D root)
    {
        // Standalone native audits can supply source models without a full
        // presentation owner. Ordinary gameplay uses its authoritative index.
        var identities = cell.References.ToDictionary(reference => reference.FormKey.ToString(), reference => reference.FormKey);
        var nodes = new Dictionary<FalloutFormKey, Node3D>();
        foreach (var node in root.GetChildren().OfType<Node3D>())
        {
            if (node.IsQueuedForDeletion()) continue;
            var key = node is RuntimeNativeNpc actor ? actor.Appearance.Reference :
                node.HasMeta("opennv_reference_form_key") && identities.TryGetValue(node.GetMeta("opennv_reference_form_key").AsString(), out var identity)
                    ? identity : (FalloutFormKey?)null;
            if (key is { } found && identities.ContainsKey(found.ToString())) nodes.Add(found, node);
        }
        return nodes;
    }

    /// <summary>Gives a resident reference the body that was put up for it after its place became resident.</summary>
    internal void BindArrival(FalloutFormKey reference, Node3D node) => BindMaterialized(reference, node);

    private void BindMaterialized(FalloutFormKey reference, Node3D node)
    {
        // Not known here yet: it will be found with all the others.
        if (!_bindings.TryGetValue(reference, out var binding)) return;
        binding.Node = node;
        _nodeReferences[node.GetInstanceId()] = reference;
    }

    public override void _ExitTree()
    {
        _hitDispatcher?.Dispose();
        _hitDispatcher = null;
        if (_presentation is not null) _presentation.Materialized -= BindMaterialized;
    }

    internal static Area3D CreateTrigger(FalloutReferencePrimitive primitive, float unitsToMeters, uint collisionMask)
    {
        if (!float.IsFinite(unitsToMeters) || unitsToMeters <= 0 || collisionMask == 0)
            throw new ArgumentOutOfRangeException(nameof(unitsToMeters));
        var size = new Vector3(primitive.X, primitive.Z, primitive.Y) * (2 * unitsToMeters);
        if (!size.IsFinite() || size.X <= 0 || size.Y <= 0 || size.Z <= 0)
            throw new InvalidDataException("Primitive dimensions cannot be represented by the physics owner.");
        // 12 is an ordinary trigger, 22 one that only minds people and beasts, which is all these ever notice. A few boxes with a
        // script on them are drawn in the layer of the sound rooms (21); they are trodden like the rest.
        if (primitive.CollisionLayer is not (null or 12 or 21 or 22))
            throw new NotSupportedException($"Script primitive collision layer {primitive.CollisionLayer} has no trigger filter owner.");
        Shape3D shape = primitive.Type switch
        {
            1 => NativeHold.Keep(new BoxShape3D { Size = size }),
            2 when primitive.X == primitive.Y && primitive.X == primitive.Z => NativeHold.Keep(new SphereShape3D { Radius = primitive.X * unitsToMeters }),
            _ => throw new NotSupportedException($"Script primitive shape {primitive.Type}/{primitive.X:R}/{primitive.Y:R}/{primitive.Z:R} has no contact owner."),
        };
        var area = new Area3D { CollisionLayer = 0, CollisionMask = collisionMask, Monitoring = true, Monitorable = false };
        area.AddChild(new CollisionShape3D { Shape = shape });
        return area;
    }

    internal bool TryActivate(Node collider)
    {
        for (Node? node = collider; node is not null; node = node.GetParent())
        {
            if (!_nodeReferences.TryGetValue(node.GetInstanceId(), out var reference)) continue;
            if (!_bindings.TryGetValue(reference, out var binding)) return false;
            if (!_world.CanActivate(reference)) return false;
            if (binding.Instance.Script is null && binding.Signature is "STAT" or "SCOL" or "TREE" or "GRAS" or "XPRM" or "LIGH" or "SOUN" or "ASPC" or "IDLM")
                return false;
            if (!_world.AllowsActivation(reference, _records.RuntimeFormKey(0x14)) || !_scripts.CanAdmitActivation(reference) || binding.PendingActivation is not null) return false;
            if (binding.Signature is "NPC_" or "CREA" && PerkActionOn?.Invoke(reference) is { } own)
            {
                GD.Print($"OPENNV_PERK_ACTION reference={reference} perk={own.Owner.FormKey} words={own.Words}");
                _scripts.ExecutePerkAction(own, reference);
                return true;
            }
            if (binding.Signature == "NPC_" && !binding.Instance.PlayerTeammate && PickPocket?.Invoke(reference) == true) return true;
            Activate(binding, _records.RuntimeFormKey(0x14));
            binding.PendingPlayerInput = true;
            GD.Print($"OPENNV_NATIVE_REFERENCE_ACTIVATE reference={reference} queued=true");
            return true;
        }
        return false;
    }

    internal Action<bool>? BindPlayerGrab(Node collider)
    {
        for (Node? node = collider; node is not null; node = node.GetParent())
        {
            if (!_nodeReferences.TryGetValue(node.GetInstanceId(), out var reference)) continue;
            if (!_bindings.ContainsKey(reference) || !_world.CanActivate(reference)) return null;
            if (RuntimeNativePlacedMine.Find(collider) is { State.Phase: not FalloutMinePhase.Disabled }) return null;
            // Capture the campaign owner, rather than this cell controller.
            // Release can retire the hold while a cell is being replaced.
            var world = _world;
            return grabbed => world.MarkPlayerGrab(reference, grabbed);
        }
        return null;
    }

    internal FalloutPlacedReference? AimedReference(Node collider)
    {
        for (Node? node = collider; node is not null; node = node.GetParent())
            if (_nodeReferences.TryGetValue(node.GetInstanceId(), out var reference) && _bindings.TryGetValue(reference, out var binding) &&
                _world.CanActivate(reference) && (RuntimeNativePlacedMine.Find(collider) is { CanInteract: true } ||
                binding.Instance.Script is not null || binding.Signature is "NPC_" or "CREA" or "TACT" or "DOOR" or "CONT" or "TERM" or "FURN" or "ACTI" || FalloutReferenceWorld.IsInventoryItem(binding.Signature)))
                return binding.Reference;
        return null;
    }

    internal Node3D? AimedPresentation(Node collider)
    {
        for (Node? node = collider; node is not null; node = node.GetParent())
            if (_nodeReferences.TryGetValue(node.GetInstanceId(), out var reference) && _bindings.TryGetValue(reference, out var binding))
                return binding.Node;
        return null;
    }

    internal void DefaultActivate(FalloutFormKey reference, FalloutFormKey? actionReference = null)
    {
        var actor = actionReference ?? _records.RuntimeFormKey(0x14);
        if (!_bindings.TryGetValue(reference, out var binding))
        {
            DefaultActivateElsewhere(reference, actor);
            return;
        }
        if (binding.Instance.Destroyed || binding.Instance.DeletePending) return;
        if (!_world.AllowsActivation(reference, actor)) return;
        if (actor != _records.RuntimeFormKey(0x14) && binding.Signature != "ACTI")
        {
            // Only a door does anything for somebody else than the player. The rest opens windows on the screen.
            if (binding.Signature != "DOOR")
            {
                GD.Print($"OPENNV_ACTIVATED_BY_OTHER reference={reference} kind={binding.Signature} actor={actor} effect=none");
                return;
            }
            if (binding.Reference.Teleport is null)
            {
                SwingByScript(reference, actor, binding.Node);
                _world.ArmActivationChildren(reference, actor);
                QueueActivationRelays(0);
                return;
            }
            RequireNpcDoor(binding, actor, portal: true);
        }
        _world.ArmActivationChildren(reference, actor);
        QueueActivationRelays(0);
        if (binding.Signature == "PROJ" && binding.Node is not null && RuntimeNativePlacedMine.Find(binding.Node) is { CanInteract: true } ||
            binding.Signature is "DOOR" or "CONT" or "TERM" || FalloutReferenceWorld.IsInventoryItem(binding.Signature) ||
            binding.Signature is "NPC_" or "CREA" && _world.IsDead(reference))
        {
            (Interact ?? throw new InvalidOperationException("Reference interaction owner is absent."))(binding.Reference, binding.Node, binding.Signature, actor);
            return;
        }
        var type = binding.Signature;
        if (type is "NPC_" or "CREA" && !_world.HearsPlayer(reference)) return;
        if (type is "NPC_" or "CREA" && binding.Instance.PlayerTeammate && CommandCompanion?.Invoke(reference) == true) return;
        if (type is "NPC_" or "CREA" or "TACT" && FalloutDialogueSpeaker.AllowsPlayerDialogue(_records, binding.Reference.Base, binding.Instance.Templates))
        {
            _host.Apply(new(FalloutReferenceEffectKind.Conversation, reference, reference, _records.RuntimeFormKey(0x14)));
            return;
        }
        if (type == "FURN")
        {
            if (Player is null || binding.Node is null) throw new NotSupportedException("Furniture activation has no resident player/presentation.");
            // A bench can have other enabled markers even while an NPC is seated.
            try { Player.ActivateFurniture(_records, _quests, binding.Reference, binding.Node.GlobalTransform, binding.Instance.Cell, _world); }
            // Some spots are for others only, such as a counter to lean on or a cross. The player has no movement for them.
            catch (Exception error) when (error is NotSupportedException or InvalidDataException)
            { GD.Print($"OPENNV_PLAYER_SEAT_NOT_FOR_PLAYER reference={reference} {error.Message}"); }
            return;
        }
        if (type == "ACTI")
        {
            if (actor == _records.RuntimeFormKey(0x14) && FalloutWaterDrink.From(_records, binding.Reference.Base) is not null) Interact?.Invoke(binding.Reference, binding.Node, type, actor);
            DefaultActivateAnimatedActivator(binding, actor);
            return;
        }
        if (type is "NPC_" or "CREA" or "TACT") return; // they have nothing to say to anybody
        throw new NotSupportedException($"Default activation for {type} {reference} has no runtime interaction owner.");
    }

    internal void ScriptActivate(FalloutFormKey reference, FalloutFormKey actor, bool runOnActivate)
    {
        if (!_bindings.TryGetValue(reference, out var binding))
        {
            ActivateElsewhere(reference, actor, runOnActivate);
            return;
        }
        if (binding.Instance.DeletePending || !_world.AllowsActivation(reference, actor)) return;
        if (!runOnActivate)
        {
            DefaultActivate(reference, actor);
            return;
        }
        if (binding.PendingActivation is not null) return; // told twice before it could answer once
        Activate(binding, actor);
    }

    internal bool IsCurrentFurniture(FalloutFormKey actor, FalloutFormKey furniture)
    {
        if (_records.RuntimeFormId(actor) == 0x14) return Player?.CurrentFurniture == furniture;
        return _bindings.GetValueOrDefault(actor)?.Node is RuntimeNativeNpc npc && npc.CurrentFurniture == furniture;
    }

    private int GetSitting(FalloutFormKey actor) => _records.RuntimeFormId(actor) == 0x14
        ? (Player ?? throw new NotSupportedException("Player GetSitting has no resident native owner.")).SittingState
        : _world.GetSitting(actor);

    private FalloutFormKey? Contact(Node body)
    {
        for (Node? node = body; node is not null; node = node.GetParent())
        {
            if (node is RuntimeNativePlayer) return _records.RuntimeFormKey(0x14);
            if (node is RuntimeNativeNpc actor) return actor.Appearance.Reference;
            if (body is RigidBody3D && _nodeReferences.TryGetValue(node.GetInstanceId(), out var reference)) return reference;
        }
        return null;
    }

    internal bool DispatchActorEvent(FalloutFormKey actor, string name, FalloutFormKey? topic = null)
    {
        if (!_bindings.TryGetValue(actor, out var binding)) return false;
        var result = _scripts.Dispatch(actor, name, topic: topic);
        Report(binding, [result]);
        if (name.Equals("SayToDone", StringComparison.OrdinalIgnoreCase) && result.Error is not null)
            throw new InvalidOperationException(result.Error);
        return true;
    }

    internal bool DispatchSpeechCompletion(FalloutFormKey actor, IReadOnlySet<FalloutFormKey> topics)
    {
        if (!_bindings.TryGetValue(actor, out var binding)) return false;
        var results = _scripts.DispatchFrame(actor, [new("SayToDone", Topics: topics)], 0);
        Report(binding, results);
        if (results.Single().Error is { } error) throw new InvalidOperationException(error);
        return true;
    }

    public override void _Process(double delta)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.ReferenceEvents);
        ++_frames;
        var tree = GetTree();
        if (!IsProcessing() || tree.Paused) return;
        AdvancePlayerInventoryScripts(delta, true);
        if (!IsProcessing() || tree.Paused) return;
        QueueActivationRelays((float)delta);
        // Only a script can unload this cell or open a menu, so the engine is asked again after one ran and not once for every object.
        _scriptRan = true;
        foreach (var binding in _attended.Concat(Eventful()))
        {
            if (!StillAdmitted(tree)) return;
            ProcessBinding(binding, tree, delta);
        }
    }

    // Nearly everything placed is a wall, a plant or a stone. Only these few need a look in every frame; the rest is looked at when something happens to it.
    private Binding[] _attended = [];
    private readonly HashSet<FalloutFormKey> _activated = [];

    private static bool NeedsAttention(Binding binding) =>
        binding.Trigger is not null || binding.Instance.Script is not null || binding.Signature is "NPC_" or "CREA" or "CONT";

    private Binding[] Eventful()
    {
        if (_activated.Count == 0 && _world.PendingHitEventCount == 0 && _world.PendingGrabs.Count == 0) return [];
        return _activated.Concat(_world.HitEvents.PendingReferences).Concat(_world.PendingGrabs).Distinct()
            .Select(reference => _bindings.GetValueOrDefault(reference)).OfType<Binding>()
            .Where(binding => !NeedsAttention(binding)).ToArray();
    }

    /// <summary>Somebody uses a thing. It is carried out in the next frame that gets to it, whoever they are and whether or not the thing has a script.</summary>
    private void Activate(Binding binding, FalloutFormKey actor)
    {
        binding.PendingActivation = actor;
        binding.PendingPlayerInput = false;
        _activated.Add(binding.Reference.FormKey);
    }

    private static readonly FalloutReferenceScriptEvent EveryFrame = new("GameMode");
    private bool _scriptRan;

    /// <summary>Has somebody carry out one line of script, for tools.</summary>
    internal void Say(FalloutFormKey who, string line)
    {
        // The player stands in no file; the person they are does.
        var record = _records.GetEffective(_records.RuntimeFormId(who) == 0x14 ? _records.RuntimeFormKey(7) : who);
        // Any script with a player of its own lends its names.
        var program = _records.EffectiveRecords("SCPT").First(row => row.ReadSubrecords().Any(field => field.Signature == "SCRO" && field.Data.Length == 4 && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span) == 0x14));
        _scripts.ExecutePiece(record, program, [.. program.ReadSubrecords()], line, who);
    }

    /// <summary>A frame with a menu open: the world stands still, and only what its scripts say about menus is carried out.</summary>
    internal void AdvanceMenu(double delta)
    {
        foreach (var binding in _bindings.Values.ToArray())
        {
            if (binding.Instance.Script is null || !_world.IsResident(binding.Reference.FormKey) || !_world.IsEnabled(binding.Reference.FormKey)) continue;
            bool watches;
            try
            {
                watches = _scripts.WatchesMenus(binding.Instance);
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException)
            {
                continue;
            }
            if (watches) Report(binding, _scripts.DispatchFrame(binding.Reference.FormKey, [new("MenuMode")], delta));
        }
    }

    private bool StillAdmitted(SceneTree tree)
    {
        if (!_scriptRan) return true;
        if (!IsProcessing() || tree.Paused) return false;
        _scriptRan = false;
        return true;
    }

    private void ProcessBinding(Binding binding, SceneTree tree, double delta)
    {
        // While the land moves on around the player a place can have left before its bindings do: nothing there happens any more, and what is pending waits.
        if (!_world.IsResident(binding.Reference.FormKey)) return;
        if (binding.Instance.Inventory is { } carried && !_scripts.CarriesNoScripts(binding.Reference.FormKey, carried.Contents) && _world.IsEnabled(binding.Reference.FormKey))
            AdvanceInventoryScripts(binding.Reference.FormKey, delta, true);
        var grabBatch = binding.Instance.GrabEvents is { HasPending: true } grabEvents ? grabEvents : null;
        var hasGrabEvents = grabBatch is not null;
        var packageBatch = binding.Signature is "NPC_" or "CREA" &&
            binding.Node is not RuntimeNativeNpc { PackageEventError: not null } &&
            _world.PackageEvents.HasPending(binding.Reference.FormKey)
            ? _world.PackageEvents.SnapshotPending(binding.Reference.FormKey) : null;
        var hasPackageEvents = packageBatch?.Count > 0;
        var hitBatch = _world.HitEvents.HasPending(binding.Reference.FormKey)
            ? _world.HitEvents.SnapshotPending(binding.Reference.FormKey) : null;
        var hasHitEvents = hitBatch?.Count > 0;
        var needsAbilities = binding.Signature is "NPC_" or "CREA" && binding.Node is not null &&
            !_abilityActors.Contains(binding.Reference.FormKey);
        if (!needsAbilities && !hasPackageEvents && !hasHitEvents && !hasGrabEvents && binding.Instance.Script is null && binding.PendingActivation is null && binding.Trigger is null) return;
        if (!StillAdmitted(tree)) return; // An effect can unload this cell or open a modal menu.
        _scriptRan = true;
        if (needsAbilities && _world.IsEnabled(binding.Reference.FormKey) &&
            _abilityActors.Add(binding.Reference.FormKey)) StartAbilityScripts(binding);
        if (!hasPackageEvents && !hasHitEvents && !hasGrabEvents && binding.Instance.Script is null && binding.PendingActivation is null && binding.Trigger is null) return;
        var enabled = _world.IsEnabled(binding.Reference.FormKey);
        binding.ActorScriptStarted |= enabled;
        if (binding.Signature is "NPC_" or "CREA" && !binding.ActorScriptStarted) return;
        if (binding.Trigger is { } volume && volume.Visible != enabled) GamebryoReferenceEnableRuntime.Apply(volume, enabled);
        if (!hasPackageEvents && !hasHitEvents && !hasGrabEvents && binding.Instance.Script is null && binding.PendingActivation is null) return;
        // Keep admitting real contact transitions after a script fault. The
        // C# owner decides whether a fresh event can retry its source block;
        // suppressing contact sampling here permanently poisoned saved triggers.
        var events = new List<FalloutReferenceScriptEvent>();
        var playerInput = false;
        var relay = binding.PendingRelay;
        var npcPortalActor = binding.Reference.Teleport is not null && binding.PendingActivation is { } portalActor &&
            portalActor != _records.RuntimeFormKey(0x14) && _bindings.GetValueOrDefault(portalActor)?.Node is INativeActorPortal portalNpc
            ? portalNpc : null;
        if (binding.PendingActivation is { } actor)
        {
            events.Add(new("OnActivate", actor));
            binding.PendingActivation = null;
            binding.PendingRelay = null;
            _activated.Remove(binding.Reference.FormKey);
            playerInput = binding.PendingPlayerInput;
            binding.PendingPlayerInput = false;
        }
        // A thing that is switched off learns that its place is there just the same: the ballast of the sunken bomber waits for this to switch itself on.
        if (!binding.Attached && !enabled && !binding.Loaded && binding.Signature is not ("NPC_" or "CREA"))
        {
            binding.Attached = true;
            events.Add(new("OnLoad"));
        }
        if (!binding.Loaded && enabled && (binding.Node is not null || binding.Trigger is not null))
        {
            events.Add(new("OnLoad"));
            binding.Loaded = true;
        }
        if (binding.Instance.Injury is { DeathEventPending: true } injury &&
            _world.AdvanceDeathEvent(binding.Reference.FormKey, delta,
                FalloutGameSettingFloats.Read(_records, "fDyingTimer"),
                _host.IsTalking?.Invoke(binding.Reference.FormKey) == true))
            events.Add(new("OnDeath", injury.Killer));
        if (enabled && binding.Trigger is not null && binding.Inside(Contact) is var inside && (inside.Length != 0 || !binding.Contacts.Empty))
            events.AddRange(binding.Contacts.Advance(inside));
        if (hasPackageEvents) events.AddRange(packageBatch!.Events);
        if (hasHitEvents) events.AddRange(hitBatch!.Events);
        if (grabBatch?.Grab > 0) events.Add(new("OnGrab", _records.RuntimeFormKey(0x14)));
        if (grabBatch?.Release > 0) events.Add(new("OnRelease", _records.RuntimeFormKey(0x14)));
        events.AddRange(binding.Instance.TakeHappenings());
        if (events.Count == 0 && relay is null && !hasPackageEvents && !hasHitEvents && !hasGrabEvents && !_scripts.RunsEveryFrame(binding.Instance)) return;
        events.Add(EveryFrame);
        IReadOnlyList<FalloutReferenceScriptEventResult> results;
        if (relay is not null) _dispatchingActivationRelays.Add(binding.Reference.FormKey);
        try
        {
            results = playerInput ? DispatchPlayerInputFrame(binding, events, delta)
                : _scripts.DispatchFrame(binding.Reference.FormKey, events, delta);
        }
        finally
        {
            if (relay is not null) _dispatchingActivationRelays.Remove(binding.Reference.FormKey);
        }
        if (relay is not null) _world.ConsumeActivationRelay(relay);
        if (playerInput) ObservePlayerActivationFinished?.Invoke(binding.Reference.FormKey,
            results.Single(result => result.Event.Equals("OnActivate", StringComparison.OrdinalIgnoreCase)).Error is null);
        npcPortalActor?.FinishPortalAttempt(binding.Reference.FormKey,
            results.Single(result => result.Event.Equals("OnActivate", StringComparison.OrdinalIgnoreCase)).Error);
        // Source faults retain their executed prefix on the actual instance.
        // Consume this admission once while preserving marks produced by it.
        if (hasPackageEvents) _world.PackageEvents.Consume(packageBatch!);
        if (hasHitEvents) _world.HitEvents.Consume(hitBatch!);
        if (grabBatch is not null) _world.ConsumeGrabEvents(binding.Reference.FormKey, grabBatch);
        Report(binding, results);
    }

    // Capturing a binding belongs only to admitted player input. Keeping these
    // callbacks out of ProcessBinding avoids allocating a closure before its
    // no-work guards for every ordinary resident reference on every frame.
    private IReadOnlyList<FalloutReferenceScriptEventResult> DispatchPlayerInputFrame(Binding binding,
        IReadOnlyList<FalloutReferenceScriptEvent> events, double delta) =>
        _scripts.DispatchFrame(binding.Reference.FormKey, events, delta,
            () => ObservePlayerActivationBegin?.Invoke(binding.Reference.FormKey),
            () => ObservePlayerActivationEnd?.Invoke(binding.Reference.FormKey, true));

    private void Report(Binding binding, IReadOnlyList<FalloutReferenceScriptEventResult> results)
    {
        _executedBlocks += results.Sum(result => result.Blocks);
        foreach (var result in results.Where(result => result.Blocks > 0))
        {
            var name = FalloutReferencePackageEvents.CanonicalName(result.Event);
            _completedEventBlocks[name] = checked(_completedEventBlocks.GetValueOrDefault(name) + result.Blocks);
        }
        if (results.FirstOrDefault(result => result.RecoveredError is not null)?.RecoveredError is { } recovered)
        {
            var commandRecovery = recovered.Contains(" command ", StringComparison.Ordinal);
            if (commandRecovery) _recoveredCommandFaults++; else _recoveredReadFaults++;
            binding.ReportedError = false;
            GD.Print($"OPENNV_NATIVE_REFERENCE_SCRIPT_RECOVERED reference={binding.Reference.FormKey} previous={recovered} policy={(commandRecovery ? "first-command-before-mutation" : "read-before-mutation")}");
        }
        // A fresh default-action failure remains visible beside the unrelated
        // stopped invocation even after that historical fault was reported.
        if (binding.Instance.ScriptError is { } stopped && results.FirstOrDefault(result =>
            result.Event.Equals("OnActivate", StringComparison.OrdinalIgnoreCase) && result.Error is not null && result.Error != stopped)?.Error is { } activationError)
            ReportDivergence($"OPENNV_NATIVE_REFERENCE_EVENT_DIVERGENCE reference={binding.Reference.FormKey}: {activationError}");
        var error = binding.Instance.ScriptError ?? results.FirstOrDefault(result => result.Error is not null)?.Error;
        if (error is null || binding.ReportedError) return;
        binding.ReportedError = binding.Instance.ScriptError is not null;
        ReportDivergence($"OPENNV_NATIVE_REFERENCE_EVENT_DIVERGENCE reference={binding.Reference.FormKey}: {error}");
    }

    // A place is about to be left: whoever was struck there a moment ago still answers for it, or the blow would wait, and keep the game from being saved, until somebody comes back.
    internal void SettleHits()
    {
        foreach (var reference in _world.HitEvents.PendingReferences)
        {
            if (!_world.IsResident(reference)) continue;
            var batch = _world.HitEvents.SnapshotPending(reference);
            if (batch.Count == 0) continue;
            foreach (var result in _scripts.DispatchFrame(reference, batch.Events, 0))
                if (result.Error is { } error) ReportDivergence($"OPENNV_NATIVE_REFERENCE_EVENT_DIVERGENCE reference={reference}: {error}");
            _world.HitEvents.Consume(batch);
        }
    }

    private void StartAbilityScripts(Binding binding)
    {
        try
        {
            _abilities ??= new(_records);
            var source = FalloutActorTemplateOwner.Resolve(_records, _records.GetEffective(binding.Reference.Base), 8, binding.Instance.Templates);
            foreach (var field in source.ReadSubrecords().Where(field => field.Signature == "SPLO"))
            {
                if (field.Data.Length != 4) throw new InvalidDataException("Actor ability identity extent is invalid.");
                if (source.Plugin.AdjustOptionalFormId(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) is not { } form || !_abilities.Lasts(form)) continue;
                foreach (var effect in _abilities.Scripts(form))
                {
                    if (effect.Conditions.Count != 0) throw new NotSupportedException("Script ability conditions require their lifecycle owner.");
                    var script = _records.GetEffective(effect.Script);
                    if (FalloutScriptLocals.Read(script).Count != 0)
                    {
                        (_world.KeepAbility ?? throw new NotSupportedException("Ability script local persistence is unbound."))(binding.Reference.FormKey, form);
                        break;
                    }
                    var text = FalloutDialogueTopic.ScriptText(script.ReadSubrecords().Single(row => row.Signature == "SCTX").Data.Span);
                    foreach (var block in FalloutGameModeProgram.ReadEvents(text).Where(block => block.Event.Equals("ScriptEffectStart", StringComparison.OrdinalIgnoreCase)))
                        _scripts.ExecuteProgram(_records.GetEffective(binding.Reference.FormKey), script, block.Program, 0);
                }
            }
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or KeyNotFoundException)
        {
            _abilityErrors[binding.Reference.FormKey] = error.Message;
            ReportDivergence($"OPENNV_NATIVE_ABILITY_UNBOUND reference={binding.Reference.FormKey}: {error.Message}");
        }
    }
}
