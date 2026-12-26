using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicSceneryPlacement
{
    internal static Aabb MeshBounds(MeshInstance3D mesh, Transform3D? placement = null)
    {
        var transform = placement ?? Transform3D.Identity;
        if (mesh.Skin is not { } skin) return transform * mesh.GetAabb();
        var skeleton = mesh.GetNode<Skeleton3D>(mesh.Skeleton);
        var palette = Enumerable.Range(0, skin.GetBindCount())
            .Select(bind => skeleton.GetBoneGlobalPose(Bone(bind)) * skin.GetBindPose(bind)).ToArray();
        // A skin names its bones or numbers them.
        int Bone(int bind) => skin.GetBindBone(bind) is >= 0 and var number ? number : skeleton.FindBone(skin.GetBindName(bind));
        Aabb? bounds = null;
        for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
        {
            var arrays = mesh.Mesh.SurfaceGetArrays(surface);
            var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var bones = arrays[(int)Mesh.ArrayType.Bones].AsInt32Array();
            var weights = arrays[(int)Mesh.ArrayType.Weights].AsFloat32Array();
            var influences = bones.Length / vertices.Length;
            for (var vertex = 0; vertex < vertices.Length; vertex++)
            {
                var point = Vector3.Zero;
                for (var influence = 0; influence < influences; influence++)
                {
                    var offset = vertex * influences + influence;
                    point += (palette[bones[offset]] * vertices[vertex]) * weights[offset];
                }
                point = transform * point;
                bounds = bounds?.Expand(point) ?? new Aabb(point, Vector3.Zero);
            }
        }
        return bounds ?? throw new InvalidDataException("Classic skin has no posed geometry.");
    }

    internal static Aabb Bounds(Node3D root) => Extent(root) ?? throw new InvalidDataException($"Classic scenery model {root.Name} has no mesh bounds.");

    /// <summary>The room a model takes up, or nothing for a slice whose neighbour's model covers it.</summary>
    internal static Aabb? Extent(Node3D root)
    {
        Aabb? result = null;
        void Visit(Node3D node, Transform3D transform)
        {
            if (!node.Visible) return;
            transform *= node.Transform;
            if (node is MeshInstance3D { Layers: not 0, Mesh: not null } mesh)
            {
                var bounds = transform * MeshBounds(mesh);
                result = result is null ? bounds : result.Value.Merge(bounds);
            }
            foreach (var child in node.GetChildren().OfType<Node3D>()) Visit(child, transform);
        }
        Visit(root, Transform3D.Identity);
        return result;
    }

    // Reading a mesh back from the graphics card is slow, and a town asks for the same few hundred again and again.
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Mesh, Vector3[]> Corners = [];
    /// <summary>Every different point the triangles of a still mesh stand on.</summary>
    internal static Vector3[] Points(Mesh mesh) => Corners.GetValue(mesh, static mesh =>
    {
        var points = new HashSet<Vector3>();
        for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
        {
            var arrays = mesh.SurfaceGetArrays(surface);
            var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (indices.Length == 0) points.UnionWith(vertices); else foreach (var index in indices) points.Add(vertices[index]);
        }
        return [.. points];
    });

    internal static Vector3 ScreenX => new(16 * MathF.Sqrt(3), 0, 16);
    internal static Vector3 ScreenY(float pixelsPerMeter) => new(-4 * MathF.Sqrt(3), -pixelsPerMeter, 12);

    internal static Rect2 Project(Aabb bounds, float pixelsPerMeter, Transform3D? transform = null)
    {
        Vector2 ProjectPoint(Vector3 point)
        {
            point = (transform ?? Transform3D.Identity) * point;
            return new(ScreenX.Dot(point), ScreenY(pixelsPerMeter).Dot(point));
        }
        var result = new Rect2(ProjectPoint(bounds.GetEndpoint(0)), Vector2.Zero);
        for (var corner = 1; corner < 8; corner++) result = result.Expand(ProjectPoint(bounds.GetEndpoint(corner)));
        return result;
    }

    internal static Rect2 Project(Node3D root, float pixelsPerMeter, Transform3D? transform = null)
    {
        Rect2? result = null;
        void Visit(Node3D node, Transform3D parent)
        {
            if (!node.Visible) return;
            var placed = parent * node.Transform;
            if (node is MeshInstance3D { Layers: not 0, Mesh: not null } mesh)
            {
                if (mesh.Skin is not null)
                {
                    var rectangle = Project(MeshBounds(mesh), pixelsPerMeter, placed);
                    result = result?.Merge(rectangle) ?? rectangle;
                }
                else
                {
                    // A mesh's box includes corners outside the geometry.
                    // Project the actual static surfaces so irregular furniture
                    // fits and anchors to the FRM without artificial shrinkage.
                    var across = placed.Basis.Transposed() * ScreenX;
                    var down = placed.Basis.Transposed() * ScreenY(pixelsPerMeter);
                    var start = new Vector2(ScreenX.Dot(placed.Origin), ScreenY(pixelsPerMeter).Dot(placed.Origin));
                    var least = new Vector2(float.MaxValue, float.MaxValue);
                    var most = -least;
                    var points = Points(mesh.Mesh);
                    foreach (var point in points)
                    {
                        var x = across.X * point.X + across.Y * point.Y + across.Z * point.Z;
                        var y = down.X * point.X + down.Y * point.Y + down.Z * point.Z;
                        if (x < least.X) least.X = x;
                        if (x > most.X) most.X = x;
                        if (y < least.Y) least.Y = y;
                        if (y > most.Y) most.Y = y;
                    }
                    if (points.Length > 0)
                    {
                        var seen = new Rect2(start + least, most - least);
                        if (!seen.IsFinite()) throw new InvalidDataException("Classic scenery has nonfinite geometry.");
                        result = result?.Merge(seen) ?? seen;
                    }
                }
            }
            foreach (var child in node.GetChildren().OfType<Node3D>()) Visit(child, placed);
        }
        Visit(root, transform ?? Transform3D.Identity);
        return result ?? throw new InvalidDataException("Classic scenery has no projected mesh bounds.");
    }

    // Narrow stalks and broad clumps can be the same height. Measure the
    // actual projected crown and soil line once per static source shape.
    // Preserve X/Z proportions and keep the root on the ground plane.
    internal static (Vector3 Scale, Vector2 Center) FitPlant(Node3D root, Aabb bounds,
        Fallout1NativeFrmFrame frame, float pixelsPerMeter, Transform3D orientation)
    {
        var offset = -bounds.GetCenter();
        offset.Y = -bounds.Position.Y;
        Rect2 Measure(Vector3 size) => Project(root, pixelsPerMeter,
            orientation * new Transform3D(Basis.Identity.Scaled(size), offset * size));
        var measure = Measure(Vector3.One);
        var horizontal = frame.Width / measure.Size.X;
        var height = frame.Height / (bounds.Size.Y * pixelsPerMeter);
        if (!float.IsFinite(horizontal + height) || horizontal <= 0 || height <= 0)
            throw new InvalidDataException("Plant footprint has no finite projection.");
        // The ground footprint itself projects onto the vertical image axis.
        // Solve for stem height after horizontal coverage has been fixed.
        var low = .1f * height;
        var high = height * 1.7f;
        var scale = Vector3.One;
        for (var step = 0; step < 10; step++)
        {
            var guess = (low + high) * .5f;
            scale = new(horizontal, guess, horizontal);
            measure = Measure(scale);
            if (measure.Size.Y < frame.Height) low = guess;
            else high = guess;
        }
        if (Math.Abs(measure.Size.Y - frame.Height) > .5f || Math.Abs(measure.Size.X - frame.Width) > .5f)
            throw new InvalidDataException("Canopy or stem does not fit the source frame.");
        return (scale, measure.GetCenter());
    }

    /// <summary>The part of a picture that shows something, in pixels from the spot it stands on.</summary>
    internal static Rect2 Shown(Fallout1NativeFrmFrame frame)
    {
        int left = frame.Width, right = -1, top = frame.Height, bottom = -1;
        for (var y = 0; y < frame.Height; y++)
            for (var x = 0; x < frame.Width; x++)
                if (frame.PaletteIndexes[y * frame.Width + x] != 0)
                {
                    left = Math.Min(left, x);
                    right = Math.Max(right, x);
                    top = Math.Min(top, y);
                    bottom = Math.Max(bottom, y);
                }
        if (right < 0) return default;
        return new(-frame.Width / 2f + frame.DirectionX + frame.FrameX + left, -frame.Height + 1 + frame.DirectionY + frame.FrameY + top, right - left + 1, bottom - top + 1);
    }

    /// <summary>
    /// Brings what stands on the floor to the size and place of its picture, so that changing between the two views
    /// moves nothing. <c>part</c> is a child of the node that stands on the source spot.
    /// </summary>
    internal static void Match(Node3D root, Node3D part, Fallout1NativeFrmFrame frame, float pixelsPerMeter)
    {
        var picture = Shown(frame);
        var into = root.Transform.AffineInverse();
        if (picture.Size.X < 4 || picture.Size.Y < 4) return;
        var bounds = into * Bounds(root);
        if (bounds.Position.Y > .17f || bounds.Size.Y < .05f) return;
        var seen = Project(root, pixelsPerMeter, into);
        var broad = Math.Clamp(picture.Size.X / seen.Size.X, .72f, 1.4f);
        if (Math.Abs(broad - 1) < .06f) broad = 1;
        // The ground it covers takes up part of the picture's height, and the rest is its own.
        var own = bounds.Size.Y * pixelsPerMeter;
        var floor = Math.Max(0, seen.Size.Y - own) * broad;
        var tall = Math.Clamp((picture.Size.Y - floor) / own, .6f, 1.5f);
        if (Math.Abs(tall - 1) < .06f) tall = 1;
        part.Transform = new Transform3D(Basis.FromScale(new(broad, tall, broad)), Vector3.Zero) * part.Transform;
        seen = Project(root, pixelsPerMeter, into);
        var aside = picture.GetCenter().X - seen.GetCenter().X;
        var down = picture.End.Y - seen.End.Y;
        if (Math.Abs(aside) > 40 || Math.Abs(down) > 32) return;
        var level = ScreenY(0);
        part.Position += ScreenX * (aside / ScreenX.LengthSquared()) + level * (down / level.LengthSquared());
    }

    /// <summary>
    /// Brings what is fixed to a wall or to something else to the place of its picture, along that wall and up or down.
    /// What stands against a wall also gets its picture's height.
    /// </summary>
    internal static void Align(Node3D root, Node3D part, Fallout1NativeFrmFrame frame, float pixelsPerMeter, bool held)
    {
        var picture = Shown(frame);
        var into = root.Transform.AffineInverse();
        if (picture.Size.X < 2 || picture.Size.Y < 2) return;
        var bounds = into * Bounds(root);
        var seen = Project(root, pixelsPerMeter, into);
        var stands = bounds.Position.Y < .17f;
        if (stands && !held) return;
        if (stands)
        {
            var own = bounds.Size.Y * pixelsPerMeter;
            var tall = Math.Clamp((picture.Size.Y - Math.Max(0, seen.Size.Y - own)) / own, .6f, 1.5f);
            if (Math.Abs(tall - 1) >= .06f)
            {
                part.Transform = new Transform3D(Basis.FromScale(new(1, tall, 1)), Vector3.Zero) * part.Transform;
                seen = Project(root, pixelsPerMeter, into);
            }
        }
        var along = part.Transform.Basis.X with { Y = 0 };
        if (along.LengthSquared() < 1e-6f) return;
        along = along.Normalized();
        var across = ScreenX.Dot(along);
        if (Math.Abs(across) < 8) return;
        var aside = Math.Clamp((picture.GetCenter().X - seen.GetCenter().X) / across, -1.2f, 1.2f);
        var up = stands ? 0 : Math.Clamp((picture.GetCenter().Y - seen.GetCenter().Y - ScreenY(pixelsPerMeter).Dot(along) * aside) / -pixelsPerMeter, -1.2f, 1.2f);
        if (bounds.Position.Y + up < 0) up = -bounds.Position.Y;
        part.Position += along * aside + Vector3.Up * up;
    }

    internal static Vector3 ArtOffset(Node3D prop, Fallout1NativeFrmFrame frame, float pixelsPerMeter)
    {
        // A physical item is already bottom-centered on its authoritative hex.
        // Its pickup FRM is an icon, not a second ground-placement transform.
        if (prop.HasMeta("matched_prop")) return Vector3.Zero;
        if (prop.HasMeta("physical_item_anchor") && prop.GetMeta("physical_item_anchor").AsBool()) return Vector3.Zero;
        // The original art rectangle is centered at DirectionX, with its
        // bottom at DirectionY. A model centered blindly on the hex drops
        // these offsets (bed5 alone has X=-35), moving the entire prop.
        var center = prop.HasMeta("authored_reference_center_px")
            ? prop.GetMeta("authored_reference_center_px").AsVector2() : Project(prop, pixelsPerMeter).GetCenter();
        if (!center.IsFinite()) throw new InvalidDataException("Classic scenery reference center is nonfinite.");
        var desiredCenter = new Vector2(frame.DirectionX + frame.FrameX,
            frame.DirectionY + frame.FrameY - frame.Height / 2f);
        var delta = desiredCenter - center;
        var world = ClassicMapProjection.World(4816 + delta.X, 11 + delta.Y);
        return new((float)world.X, 0, (float)world.Z);
    }
}
