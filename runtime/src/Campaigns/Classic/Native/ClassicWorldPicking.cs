using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicWorldPick(int? Serial = null, string? ItemId = null);

/// <summary>Resolve visible static item geometry to its original MAP object, without donor physics.</summary>
internal static class ClassicWorldPicking
{
    internal static ClassicWorldPick? Actor(ClassicWorldPreview world, ClassicPlayerSession player, Vector2 point) =>
        Actor(world, player, world.Camera.ProjectRayOrigin(point), world.Camera.ProjectRayNormal(point));

    internal static ClassicWorldPick? Actor(ClassicWorldPreview world, ClassicPlayerSession player, Vector3 origin, Vector3 direction)
    {
        // A tile, box or metadata hit never stands in for what is drawn: models
        // answer with their triangles and original art with its painted pixels.
        var seen = world.ObjectMask;
        var eligible = player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 &&
            row.Elevation == player.Elevation && (row.Flags & 1) == 0 && player.Combat.IsLivingTarget(row.Serial))
            .Select(row => row.Serial).ToHashSet();
        var nearest = float.PositiveInfinity;
        Node3D? selectedRoot = null;
        int? selected = null;
        foreach (var root in world.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("source_serial") && node.IsVisibleInTree()))
        {
            var serial = root.GetMeta("source_serial").AsInt32();
            if (!eligible.Contains(serial)) continue;
            foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).Prepend(root).OfType<MeshInstance3D>())
            {
                if (Hit(mesh, seen, origin, direction, nearest, posed: true) is not { } distance) continue;
                nearest = distance;
                selected = serial;
                selectedRoot = root;
            }
            if (Painted(root, world, seen, origin, direction, nearest) is { } painted)
            {
                nearest = painted;
                selected = serial;
                selectedRoot = root;
            }
        }
        if (selected is null) return null;
        foreach (var mesh in world.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            Node? parent = mesh;
            while (parent is not null && parent != world && !parent.HasMeta("source_serial")) parent = parent.GetParent();
            if (parent == selectedRoot) continue;
            if (Hit(mesh, seen, origin, direction, nearest - .001f, posed: true) is not null) return null;
        }
        return new(Serial: selected);
    }

    internal static ClassicWorldPick? Item(ClassicWorldPreview world, ClassicPlayerSession player, Vector2 point) =>
        Item(world, player, world.Camera.ProjectRayOrigin(point), world.Camera.ProjectRayNormal(point));

    internal static ClassicWorldPick? Item(ClassicWorldPreview world, ClassicPlayerSession player, Vector3 origin, Vector3 direction, bool examine = false)
    {
        var seen = world.ObjectMask;
        var eligible = player.Level.Objects.TopLevelObjects.Where(row => (ClassicInventory.IsLootHost(row) || player.Combat.Dead(row.Serial) || ClassicDoorWorld.IsDoor(row) || player.Animations.Interactive(row.Serial, examine)) &&
            row.Elevation == player.Elevation && (row.Flags & 1) == 0 && !player.Inventory.Taken(player.MapPath, row.Serial))
            .Select(row => row.Serial).ToHashSet();
        var ground = player.Inventory.GroundItems.Select(row => row.Id).ToHashSet();
        var nearest = float.PositiveInfinity;
        ClassicWorldPick? selected = null;
        Node3D? selectedRoot = null;
        foreach (var root in world.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("source_serial")))
        {
            var serial = root.GetMeta("source_serial").AsInt32();
            var itemId = root.HasMeta("source_item_id") ? root.GetMeta("source_item_id").AsString() : null;
            if (!(itemId is null ? eligible.Contains(serial) : ground.Contains(itemId)) || !root.IsVisibleInTree()) continue;
            foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).Prepend(root).OfType<MeshInstance3D>())
            {
                if (Hit(mesh, seen, origin, direction, nearest) is not { } distance) continue;
                nearest = distance;
                selected = new(itemId is null ? serial : null, itemId);
                selectedRoot = root;
            }
            if (Painted(root, world, seen, origin, direction, nearest) is { } painted)
            {
                nearest = painted;
                selected = new(itemId is null ? serial : null, itemId);
                selectedRoot = root;
            }
        }
        if (selected is null) return null;
        // Joined walls do not have individual source serials. Include them in
        // visibility rejection; a ray through a wall cannot select hidden loot.
        foreach (var mesh in world.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            Node? parent = mesh;
            while (parent is not null && parent != world && !parent.HasMeta("source_serial")) parent = parent.GetParent();
            if (parent == selectedRoot) continue;
            if (Hit(mesh, seen, origin, direction, nearest - 0.001f) is not null) return null;
        }
        return selected;
    }

    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Texture2D, Image> Pixels = [];

    /// <summary>Where a ray meets the painted part of original art, which always turns to face the camera.</summary>
    private static float? Painted(Node3D root, ClassicWorldPreview world, uint seen, Vector3 origin, Vector3 direction, float nearest)
    {
        float? result = null;
        foreach (var sprite in root.FindChildren("*", "Sprite3D", true, false).Prepend(root).OfType<Sprite3D>())
        {
            if (!sprite.IsVisibleInTree() || (sprite.Layers & seen) == 0 || sprite.Texture is not { } texture) continue;
            var facing = world.Camera.GlobalBasis.Orthonormalized();
            var slope = direction.Dot(facing.Z);
            if (Math.Abs(slope) < 0.0000001f) continue;
            var distance = (sprite.GlobalPosition - origin).Dot(facing.Z) / slope;
            if (distance < 0 || distance >= nearest) continue;
            var from = origin + direction * distance - sprite.GlobalPosition;
            var size = texture.GetSize();
            var scale = sprite.PixelSize * sprite.GlobalBasis.Scale;
            var x = Mathf.FloorToInt(from.Dot(facing.X) / scale.X - sprite.Offset.X + size.X / 2);
            var y = Mathf.FloorToInt(size.Y / 2 + sprite.Offset.Y - from.Dot(facing.Y) / scale.Y);
            if (x < 0 || y < 0 || x >= size.X || y >= size.Y) continue;
            if (Pixels.GetValue(texture, static row => row.GetImage()).GetPixel(x, y).A < .5f) continue;
            nearest = distance;
            result = distance;
        }
        return result;
    }

    private static float? Hit(MeshInstance3D mesh, uint seen, Vector3 origin, Vector3 direction, float nearest, bool posed = false)
    {
        if (!mesh.IsVisibleInTree() || (mesh.Layers & seen) == 0 ||
            mesh.Mesh is null || mesh.Skin is not null && !posed) return null;
        var inverse = mesh.GlobalTransform.AffineInverse();
        var localOrigin = inverse * origin;
        var localDirection = inverse.Basis * direction;
        if (posed && Enumerable.Range(0, mesh.GetBlendShapeCount()).Any(index => Math.Abs(mesh.GetBlendShapeValue(index)) > .00001f))
            throw new NotSupportedException("Actor/occluder picking requires its active blend-shape geometry.");
        using var posedMesh = posed && mesh.Skin is not null ? mesh.BakeMeshFromCurrentSkeletonPose() : null;
        if (posed && mesh.Skin is not null && posedMesh is null)
            throw new NotSupportedException("Actor skeleton pose is unavailable for picking.");
        var geometry = posedMesh ?? mesh.Mesh;
        if (!Intersects(geometry.GetAabb(), localOrigin, localDirection, nearest)) return null;
        float? result = null;
        var faces = geometry.GetFaces();
        for (var index = 0; index + 2 < faces.Length; index += 3)
        {
            var edge1 = faces[index + 1] - faces[index];
            var edge2 = faces[index + 2] - faces[index];
            var p = localDirection.Cross(edge2);
            var determinant = edge1.Dot(p);
            if (Math.Abs(determinant) < 0.0000001f) continue;
            var t = localOrigin - faces[index];
            var u = t.Dot(p) / determinant;
            if (u < 0 || u > 1) continue;
            var q = t.Cross(edge1);
            var v = localDirection.Dot(q) / determinant;
            if (v < 0 || u + v > 1) continue;
            var distance = edge2.Dot(q) / determinant;
            if (distance < 0 || distance >= nearest) continue;
            nearest = distance;
            result = distance;
        }
        return result;
    }

    private static bool Intersects(Aabb bounds, Vector3 origin, Vector3 direction, float limit)
    {
        var near = 0f;
        var far = limit;
        for (var axis = 0; axis < 3; axis++)
        {
            if (Math.Abs(direction[axis]) < 0.0000001f)
            {
                if (origin[axis] < bounds.Position[axis] || origin[axis] > bounds.End[axis]) return false;
                continue;
            }
            var first = (bounds.Position[axis] - origin[axis]) / direction[axis];
            var last = (bounds.End[axis] - origin[axis]) / direction[axis];
            near = Math.Max(near, Math.Min(first, last));
            far = Math.Min(far, Math.Max(first, last));
            if (near > far) return false;
        }
        return true;
    }
}
