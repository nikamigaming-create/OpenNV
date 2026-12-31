using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.SceneGraph;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativeReferencePresentation
{
    private readonly Dictionary<FalloutFormKey, RuntimeNifControllerPlayer[]> _objectControllers = [];
    private readonly Dictionary<FalloutFormKey, RuntimeNativeDoorMotion> _doorMotions = [];
    private readonly Dictionary<FalloutFormKey, FalloutReferenceInstance> _animationInstances = [];
    private readonly Dictionary<FalloutFormKey, Func<IReadOnlyList<FalloutObjectAnimationSnapshot>>> _animationCaptures = [];

    private void BindObjectAnimation(FalloutFormKey key, Node3D node)
    {
        if (node is RuntimeNativeNpc or RuntimeNativeCreature) return;
        // Physics and animation bind the same source hierarchy. Snapshot it
        // once in source child order before restoring either owner.
        var sourceNodes = NodeTraversal.SelfAndDescendants<Node>(node).ToArray();
        BindObjectPhysics(key, sourceNodes.OfType<RuntimeNifRigidBody>().Where(body => !body.Freeze).ToArray());
        var controllers = sourceNodes.OfType<RuntimeNifControllerPlayer>().ToArray();
        var managed = controllers.Where(controller => controller.SourceController >= 0).ToArray();
        if (managed.GroupBy(controller => (controller.SourceSha256, controller.SourceController)).Any(group => group.Count() != 1))
            throw new NotSupportedException($"Reference {key} has ambiguous source animation controllers.");
        var instance = _world.Get(key);
        var saved = instance.CaptureObjectAnimations?.Invoke() ?? instance.ObjectAnimations ?? [];
        if (managed.Any(controller => controller.HasTextKeys && controller.CaptureObjectState() is not null &&
                !saved.Any(state => state.Controller == controller.SourceController &&
                    state.Sha256.Equals(controller.SourceSha256, StringComparison.OrdinalIgnoreCase))) &&
            instance.AnimationSoundEvents.ActiveEvents.Any(entry => entry.Playback is not null))
            throw new InvalidDataException($"Reference {key} has saved audio without its source animation clock.");
        var restored = saved.Select(state =>
        {
            var controller = managed.SingleOrDefault(value => value.SourceController == state.Controller &&
                value.SourceSha256.Equals(state.Sha256, StringComparison.OrdinalIgnoreCase)) ??
                throw new NotSupportedException($"Reference {key} saved animation differs from its winning model.");
            controller.ValidateObjectState(state);
            return (Controller: controller, State: state);
        }).ToArray();
        foreach (var (controller, state) in restored) controller.RestoreObjectState(state);
        _objectControllers[key] = controllers;
        // Scenery that nothing moves is there for the rays; the rest casts into the shadow maps.
        if (controllers.Length == 0 && !sourceNodes.OfType<RuntimeNifRigidBody>().Any(body => !body.Freeze))
            NativeRayScene.Admit(node, NativeRayScene.Near, node.Visible);
        if (sourceNodes.OfType<RuntimeNativeDoorMotion>().SingleOrDefault() is { } motion) _doorMotions.Add(key, motion);
        _animationInstances[key] = instance;
        if (managed.Length != 0)
        {
            IReadOnlyList<FalloutObjectAnimationSnapshot> Capture() => managed.Select(controller => controller.CaptureObjectState())
                .OfType<FalloutObjectAnimationSnapshot>().ToArray();
            _animationCaptures.Add(key, Capture);
            instance.BindObjectAnimationCapture(Capture);
        }
    }

    private void UnbindObjectAnimation(FalloutFormKey key)
    {
        UnbindObjectPhysics(key);
        _doorMotions.Remove(key);
        if (!_objectControllers.Remove(key)) return;
        var instance = _animationInstances[key];
        _animationInstances.Remove(key);
        if (_animationCaptures.Remove(key, out var capture)) instance.UnbindObjectAnimationCapture(capture);
    }

    internal void RetireBindings()
    {
        Exception? failure = null;
        foreach (var key in _physicsBindings.Keys.ToArray())
            try { UnbindObjectPhysics(key); }
            catch (Exception error) { failure ??= error; }
        foreach (var key in _objectControllers.Keys.ToArray())
            try { UnbindObjectAnimation(key); }
            catch (Exception error) { failure ??= error; }
        if (failure is not null)
        {
            Error ??= failure.Message;
            throw new InvalidOperationException("Reference presentation retirement could not retain its continuation.", failure);
        }
    }

    public override void _ExitTree()
    {
        _world.PresentationChanged -= Changed;
        RetireBindings();
    }

    private RuntimeNifControllerPlayer[] ObjectControllers(FalloutFormKey key)
    {
        // People and creatures move by their skeleton and own no such movements, nor does what is not here or has no model.
        return Resolve(key) is null or RuntimeNativeNpc or RuntimeNativeCreature ? [] : _objectControllers[key];
    }

    internal void PlayGroup(FalloutFormKey key, string group, int initialization)
    {
        if (OutOfSight(key)) return;
        var matching = ObjectControllers(key).Where(controller => controller.SourceController >= 0 && controller.HasSequence(group)).ToArray();
        // A radio told to play what only a loudspeaker can: nothing happens.
        if (matching.Length == 0)
        {
            if (_unmoved.Add((key, group))) GD.Print($"OPENNV_PLAY_GROUP_ABSENT reference={key} group={group}");
            return;
        }
        if (matching.Length != 1) throw new NotSupportedException($"Reference {key} has no unique source animation group {group}.");
        var motion = _nodes[key].GetChildren().OfType<RuntimeNativeDoorMotion>().SingleOrDefault();
        motion?.RequireScriptSelection(matching[0]);
        matching[0].RequestSourceSequence(group, initialization);
        motion?.ScriptSelected(matching[0]);
    }

    private readonly HashSet<(FalloutFormKey, string)> _unmoved = [];
    // Put into the world a moment ago, or left behind in another place: not here to be seen moving.
    private bool OutOfSight(FalloutFormKey key) => !_nodes.ContainsKey(key) && !_referencesByKey.ContainsKey(key);

    internal bool IsAnimPlaying(FalloutFormKey key, string? group)
    {
        if (Resolve(key) is RuntimeNativeNpc or RuntimeNativeCreature) return RuntimeNativeActorCombat.Find(Resolve(key))?.Plays(group) == true;
        var controllers = ObjectControllers(key);
        if (group is null) return controllers.Any(controller => controller.Playing);
        // The optional group selects a sequence type, not an active clip name.
        // Object alternatives in one source manager share that type. Actor
        // upper/lower-body types and absent groups remain explicit boundaries.
        var matching = controllers.Where(controller => controller.SourceController >= 0 && controller.HasSequence(group)).ToArray();
        if (matching.Length == 0) return false;
        if (matching.Length != 1) throw new NotSupportedException($"Reference {key} has no unique animation type for group {group}.");
        return matching[0].Playing;
    }

    internal bool DeclaresOpenClose(FalloutFormKey key) => RuntimeNativeDoorMotion.HasOpenClose(ObjectControllers(key));

    internal int GetOpenState(FalloutFormKey key)
    {
        // Where nobody sees it, a door is simply open or shut.
        if (!_nodes.ContainsKey(key)) return _world.Get(key).DoorOpen ? 1 : 3;
        var controllers = ObjectControllers(key);
        var node = _nodes[key];
        if (node.GetChildren().OfType<RuntimeNativeDoorMotion>().SingleOrDefault() is { } motion) return motion.OpenState();
        if (RuntimeNativeDoorMotion.HasOpenClose(controllers))
            throw new NotSupportedException($"Reference {key} declares Open/Close animations without a bound motion owner.");
        return _world.LogicalActivatorOpenState(key) ?? 0;
    }
}
