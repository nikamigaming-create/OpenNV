using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativeReferenceEvents
{
    /// <summary>
    /// Where somebody at this height stands in the middle of a trigger that is here and enabled; nothing if there is none.
    /// A trigger has no model, so nobody finds it among the things that can be seen.
    /// </summary>
    internal Vector3? StandingPoint(FalloutFormKey reference, Vector3 feet)
    {
        if (_bindings.GetValueOrDefault(reference)?.Trigger is not { } trigger || !GodotObject.IsInstanceValid(trigger) ||
            !trigger.IsInsideTree() || !trigger.IsVisibleInTree()) return null;
        var reach = trigger.GetChild<CollisionShape3D>(0).Shape switch
        {
            BoxShape3D box => box.Size.Y / 2,
            SphereShape3D sphere => sphere.Radius,
            var shape => throw new NotSupportedException($"Trigger {reference} has a shape without a height: {shape.GetType().Name}."),
        };
        var height = Math.Clamp(trigger.ToLocal(feet).Y, -reach, reach);
        return trigger.ToGlobal(new Vector3(0, height, 0));
    }
}
