using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    private FalloutBodyPartData? _combatBodyParts;
    private readonly Dictionary<string, byte> _combatHitParts = new(StringComparer.Ordinal);
    internal IReadOnlyList<Rid> CombatCollisionRids => SelfQueryBodies.ToArray();
    internal Vector3 DetectionOrigin
    {
        get
        {
            var actor = _firstPerson ?? throw new NotSupportedException("Player detection requires its source first-person skeleton.");
            var camera = actor.Skeleton.BoneIndex("Camera1st");
            if (camera < 0) throw new NotSupportedException("Player detection lacks its source eye-height node.");
            // Native caches the first-person Camera1st height at construction;
            // animated camera sway and the third-person view are separate.
            var eye = (actor.Skeleton.Node.Transform * actor.Skeleton.Node.GetBoneGlobalRest(camera).Origin).Y * _sourceScale;
            if (Activity.Sneaking) eye *= .57f;
            if (!float.IsFinite(eye) || eye <= 0) throw new InvalidDataException("Player source detection eye height is invalid.");
            return GlobalPosition + Vector3.Up * eye;
        }
    }

    private Vector3 SourceCombatTargetPoint()
    {
        // Before presentation exists the locomotion capsule is the only body.
        // Once bound, targeting must follow the same posed anatomy as damage,
        // including flat crouching and XR room-scale displacement.
        if (_thirdPerson is not { } actor)
            return GlobalPosition + Vector3.Up * _configuration.Player.SpawnCenterHeightMeters;
        var torso = BodyParts().Parts.Single(part => part.Type == 0);
        var name = string.IsNullOrEmpty(torso.Target) ? torso.Node : torso.Target;
        var bone = actor.Skeleton.BoneIndex(name);
        if (bone < 0) throw new NotSupportedException("Player combat target lacks its source torso bone.");
        return (actor.Skeleton.Node.GlobalTransform * actor.Skeleton.Node.GetBoneGlobalPose(bone)).Origin;
    }

    internal byte CombatHitPart(Node collider)
    {
        if (collider == this) return 0;
        var actor = _thirdPerson ?? throw new InvalidOperationException("Player combat body is absent.");
        if (!actor.IsAncestorOf(collider)) throw new InvalidOperationException("Combat hit does not belong to the player body.");
        if (!collider.HasMeta("opennv_nif_collision_bone")) throw new NotSupportedException("Player hit lacks a source collision bone.");
        var boneName = collider.GetMeta("opennv_nif_collision_bone").AsString();
        if (_combatHitParts.TryGetValue(boneName, out var cached)) return cached;
        var parts = BodyParts();
        for (var bone = actor.Skeleton.BoneIndex(boneName); bone >= 0; bone = actor.Skeleton.Node.GetBoneParent(bone))
        {
            var current = actor.Skeleton.Node.GetBoneName(bone).ToString();
            var part = parts.Parts.SingleOrDefault(value => value.Node == current);
            if (part is not null)
            {
                _combatHitParts.Add(boneName, part.Type);
                return part.Type;
            }
        }
        var torso = parts.Parts.Single(value => value.Type == 0).Type;
        _combatHitParts.Add(boneName, torso);
        return torso;
    }

    internal byte? CombatHitPartFrom(Vector3 origin, Node? attacker = null)
    {
        var actor = _thirdPerson ?? throw new InvalidOperationException("Player combat body is absent.");
        if (actor.BodyContacts.Count == 0) throw new NotSupportedException("Player has no source body-part hit volumes.");
        var target = CombatTargetPoint;
        if (!origin.IsFinite() || !target.IsFinite()) throw new InvalidDataException("Player combat ray is invalid.");
        var excluded = NativeHold.Keep(new Godot.Collections.Array<Rid> { GetRid() });
        if (attacker is CollisionObject3D source) excluded.Add(source.GetRid());
        if (attacker is not null)
            foreach (var body in attacker.FindChildren("*", "", true, false).OfType<CollisionObject3D>())
                excluded.Add(body.GetRid());
        using var query = NativeRays.Between(origin, target, _configuration.Player.CollisionLayer, excluded);
        query.CollideWithAreas = true;
        query.CollideWithBodies = false;
        // A source strike bone may already overlap the target anatomy at its
        // Hit key. That is contact, even with no intervening entry surface.
        query.HitFromInside = true;
        using var collision = GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (collision.Count == 0) return null;
        if (collision["collider"].AsGodotObject() is not Node collider) return null;
        if (collider != this && !actor.IsAncestorOf(collider)) return null;
        return CombatHitPart(collider);
    }

    private FalloutBodyPartData BodyParts() => _combatBodyParts ??= FalloutBodyPartData.Read(
        _presentationRecords!.GetEffective(_presentationRecords.RuntimeFormKey(0x1d)));
}
