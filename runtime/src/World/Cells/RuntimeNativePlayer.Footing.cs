using OpenNV.Runtime.SceneGraph;
using Godot;

namespace OpenNV.Runtime.World.Cells;

// Keeps the player in the world: whoever drops out of it, with no ground left below, is put back where they last stood.
internal sealed partial class RuntimeNativePlayer
{
    private const float LostFallMetres = 12, GroundSearchMetres = 1500;
    private const double FootingSeconds = .5;
    private (Vector3 Older, Vector3 Newer)? _footing;
    private double _footingAge;
    private Vector3 _lastPlace;

    private void KeepFooting(double delta)
    {
        // Carried somewhere else, the player has not stood there yet.
        if (_lastPlace.DistanceTo(GlobalPosition) > 4 + Velocity.Length() * (float)delta * 2) _footing = null;
        _lastPlace = GlobalPosition;
        if (IsOnFloor())
        {
            if (_footing is not { } known)
            {
                _footing = (GlobalPosition, GlobalPosition);
                _footingAge = 0;
            }
            else if ((_footingAge += delta) >= FootingSeconds)
            {
                _footing = (known.Newer, GlobalPosition);
                _footingAge = 0;
            }
            return;
        }
        if (_footing is not { } last || Activity.Swimming || last.Newer.Y - GlobalPosition.Y < LostFallMetres) return;
        using var below = NativeRays.Between(GlobalPosition, GlobalPosition + Vector3.Down * GroundSearchMetres, CollisionMask);
        below.Exclude = [GetRid()];
        if (GetWorld3D().DirectSpaceState.IntersectRay(below).Count != 0) return;
        GD.PushWarning($"OPENNV_PLAYER_LEFT_THE_WORLD at={GlobalPosition} stood={last.Older}");
        GlobalPosition = _lastPlace = last.Older;
        Velocity = Vector3.Zero;
        ResetPhysicsInterpolation();
    }
}
