using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

// What the script extensions ask of bodies and loose things.
public partial class RuntimeCoordinator
{
    // Kinds of movement are numbered in thousands here, with the movement itself behind.
    private const int AttackMovement = 3000, HeavyBlow = 23;

    private double NativeMovementShown(FalloutFormKey who, int movement)
    {
        if (movement / 1000 * 1000 != AttackMovement) return 0;
        if (who != NativePlayerReference) return movement % 1000 == 0 && NativeScriptActor(who)?.ScriptAnimationAction == 2 ? 1 : 0;
        return movement % 1000 switch { 0 => _nativePlayer?.ScriptAnimationAction == 2 ? 1 : 0, HeavyBlow => _nativePlayer?.StrikesHeavily == true ? 1 : 0, _ => 0 };
    }

    // The force is the one a shot's record names, along the line from a point; less than nothing draws the thing there.
    private void PushNativeObject(FalloutFormKey target, FalloutFormKey? origin, IReadOnlyList<double> numbers)
    {
        var units = _configuration.World.GameUnitsToMeters;
        var force = (float)numbers[3];
        if (NativeScriptNode(target) is not { } node || !NativeScriptSceneHolds(target) || force == 0) return;
        var from = NativeScriptPoint(origin ?? target) + new Vector3((float)numbers[0], (float)numbers[2], -(float)numbers[1]) * units;
        if (NativeScriptActor(target) is { } actor)
        {
            if (force > 0) actor.ShoveAway(from, force * units);
            return;
        }
        foreach (var body in node.FindChildren("*", "", true, false).Prepend(node).OfType<RigidBody3D>().Where(body => !body.Freeze))
        {
            var way = body.GlobalPosition - from;
            if (way.IsZeroApprox()) way = Vector3.Up;
            // As for a shot that strikes it, by the same record of how heavy things give way.
            var strength = body.HasMeta("opennv_collision_havok_layer")
                ? FalloutGameplayImpulse.Resolve(_nativePluginStack!, Math.Abs(force), body.Mass, body.GetMeta("opennv_collision_havok_layer").AsInt32()) : Math.Abs(force);
            body.Sleeping = false;
            body.ApplyCentralImpulse(way.Normalized() * Math.Sign(force) * strength * 7 * units);
        }
    }
}
