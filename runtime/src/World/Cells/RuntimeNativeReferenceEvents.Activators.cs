using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativeReferenceEvents
{
    // A script opens a door in somebody's name, a switch's, or the door's own. Who that is makes no difference, but a lock holds.
    private void SwingByScript(FalloutFormKey reference, FalloutFormKey actor, Node3D? node)
    {
        if (_world.GetLocked(reference) != 0 && !(_records.GetEffective(_world.Get(actor).Base).Signature is "NPC_" or "CREA" && _world.CanNpcOpenDoor(reference, actor)))
        {
            GD.Print($"OPENNV_SCRIPT_DOOR_LOCKED reference={reference} actor={actor}");
            return;
        }
        var instance = _world.Get(reference);
        var motion = node is not null && GodotObject.IsInstanceValid(node) ? node.GetChildren().OfType<RuntimeNativeDoorMotion>().SingleOrDefault() : null;
        if (motion is not null) motion.Activate();
        else if (!_world.SwingUnseen(reference, !instance.DoorOpen))
        {
            GD.Print($"OPENNV_SCRIPT_DOOR_STILL reference={reference}");
            return;
        }
        GD.Print($"OPENNV_SCRIPT_DOOR reference={reference} actor={actor} open={instance.DoorOpen} seen={motion is not null}");
    }

    // Something in another place is told to go off: its script runs, and a door there swings.
    private void ActivateElsewhere(FalloutFormKey reference, FalloutFormKey actor, bool runOnActivate)
    {
        if (_world.Get(reference) is { Destroyed: true } or { DeletePending: true } or { Deleted: true } || !_world.AllowsActivation(reference, actor)) return;
        if (runOnActivate && _world.Get(reference).Script is not null)
        {
            // What was left out of sight still does what its script says when it is set off, as in the original.
            if (_world.IsResident(reference)) _ = _scripts.Activate(reference, actor);
            else if (!_scripts.UseUnseen(actor, reference)) GD.PushError($"OPENNV_ACTIVATED_ELSEWHERE_DIVERGENCE reference={reference} actor={actor}");
            return;
        }
        DefaultActivateElsewhere(reference, actor);
    }

    private void DefaultActivateElsewhere(FalloutFormKey reference, FalloutFormKey actor)
    {
        var kind = _records.GetEffective(_world.Get(reference).Base).Signature;
        var leads = _records.GetEffective(reference).ReadSubrecords().Any(field => field.Signature == "XTEL");
        if (kind == "DOOR" && !leads) SwingByScript(reference, actor, null);
        else if (kind == "ACTI")
        {
            if (_world.Get(reference).DoorMotion is not null) _ = _world.SwingUnseen(reference, _world.Get(reference).DoorOpen);
            _world.DefaultActivateUnanimatedActivator(reference);
        }
        else GD.Print($"OPENNV_ACTIVATED_ELSEWHERE reference={reference} kind={kind} actor={actor} effect=none");
    }

    private void DefaultActivateAnimatedActivator(Binding binding, FalloutFormKey actor)
    {
        var reference = binding.Reference.FormKey;
        var node = binding.Node;
        if (node is null || !GodotObject.IsInstanceValid(node) || !node.IsInsideTree())
        {
            if (binding.Instance.DoorMotion is not null) _ = _world.SwingUnseen(reference, binding.Instance.DoorOpen);
            _world.DefaultActivateUnanimatedActivator(reference); // nothing to see, but switched all the same
            return;
        }
        var motions = node.GetChildren().OfType<RuntimeNativeDoorMotion>().ToArray();
        if (motions.Length == 0 && _presentation is { } presentation && !presentation.DeclaresOpenClose(reference))
        {
            _world.DefaultActivateUnanimatedActivator(reference);
            GD.Print($"OPENNV_NATIVE_ACTIVATOR_DEFAULT reference={reference} actor={actor} source=owned-logical-open-state");
            return;
        }
        if (motions.Length != 1 || !GodotObject.IsInstanceValid(motions[0]) || !motions[0].IsInsideTree())
            throw new NotSupportedException($"Default activation of ACTI {reference} has no unique admitted source Open/Close motion owner.");
        // This is reached only by the shared source event's default action.
        // Authored suppression, action identity and consumed failures stay in
        // that event owner; the existing source clock owns pose and collision.
        motions[0].Activate();
        GD.Print($"OPENNV_NATIVE_ACTIVATOR_DEFAULT reference={reference} actor={actor} source=owned-Open-Close-motion");
    }
}
