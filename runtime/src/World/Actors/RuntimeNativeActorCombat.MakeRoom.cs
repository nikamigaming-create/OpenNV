using Godot;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private const float RoomMetres = 3, WallMetres = .6f;

    /// <summary>Whether this is somebody who walks behind the player and can step out of their way.</summary>
    internal bool CanMakeRoom => !Dead && !OwnsPose && !_state.Unconscious && _actor is RuntimeNativeNpc { FollowingPlayer: true } or RuntimeNativeCreature { FollowingPlayer: true };

    /// <summary>Steps away from a point, straight back where there is room and to the side where there is not.</summary>
    internal void MakeRoom(Vector3 from)
    {
        if (!CanMakeRoom) return;
        var away = _actor.GlobalPosition - from; away.Y = 0;
        away = away.LengthSquared() > .0001f ? away.Normalized() : _actor.GlobalBasis.Orthonormalized().Z;
        var eye = _actor.GlobalPosition + Vector3.Up * .6f; var best = away * WallMetres; var most = 0f;
        foreach (var turn in new[] { 0f, .7f, -.7f, 1.4f, -1.4f })
        {
            var way = away.Rotated(Vector3.Up, turn);
            using var query = PhysicsRayQueryParameters3D.Create(eye, eye + way * (RoomMetres + WallMetres), (_actor as CollisionObject3D)?.CollisionMask ?? uint.MaxValue);
            query.Exclude = [.. _actor.FindChildren("*", "", true, false).Prepend(_actor).OfType<CollisionObject3D>().Select(body => body.GetRid())];
            using var hit = _actor.GetWorld3D().DirectSpaceState.IntersectRay(query);
            var room = (hit.Count == 0 ? RoomMetres + WallMetres : eye.DistanceTo((Vector3)hit["position"])) - WallMetres;
            // To the side only where that gives clearly more room.
            if (room <= most + .5f) continue;
            most = room; best = way * room;
        }
        var spot = _actor.GlobalPosition + best;
        if (_actor is RuntimeNativeNpc person) person.StepBack(spot); else if (_actor is RuntimeNativeCreature creature) creature.StepBack(spot);
    }
}
