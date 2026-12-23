using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeCreature
{
    internal bool FollowsPackageTarget => _followPackage is not null;

    internal bool PackageAllowsUnprovokedCombat(FalloutFormKey? attackedTarget) =>
        _sandboxPackage?.DefensiveCombat != true && _followPackage?.AllowsUnprovokedCombat(attackedTarget) != false;

    internal static (Vector3 Destination, float Distance) AccompanyApproach(Vector3 actor, Vector3 leader,
        Vector3 goal, float distance) => NativeActorFollowTarget.AccompanyApproach(actor, leader, goal, distance);
}
