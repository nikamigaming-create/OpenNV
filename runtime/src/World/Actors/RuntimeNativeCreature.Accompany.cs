using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeCreature
{
    internal bool FollowsPackageTarget => _followPackage is not null;

    /// <summary>What this one is about just now.</summary>
    internal FalloutScriptPackage? Routine => _packageEvents?.Active;

    private bool StaysWhilePlayerIsNear => _aiPackage is not null && Routine?.ContinueIfPlayerNear == true && !_packageEvents!.Done &&
        _travelProgress?.Complete != true && Combat!.PackagePlayerInSameCell();

    internal bool PackageAllowsUnprovokedCombat(FalloutFormKey? attackedTarget) =>
        _followPackage?.AllowsUnprovokedCombat(attackedTarget) ?? Routine?.DefensiveCombat != true;

    internal static (Vector3 Destination, float Distance) AccompanyApproach(Vector3 actor, Vector3 leader,
        Vector3 goal, float distance) => NativeActorFollowTarget.AccompanyApproach(actor, leader, goal, distance);
}
