using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A corbelled vault follows covered MAP squares and measured supports. The
/// rise between neighbours is less than the backing depth, including at a
/// re-entrant corner. No placement or collision data is added to the map.
/// </summary>
internal static class ClassicStoneCeiling
{
    private const float Step = .32f;
    private const int Courses = 5;

    internal static Dictionary<int, int> Span(IReadOnlySet<int> covered, IReadOnlyCollection<Aabb> supports)
    {
        var depth = new Dictionary<int, int>(covered.Count);
        var pending = new Queue<int>();
        foreach (var index in covered)
        {
            var center = Fo1HexMath.FloorPatchCenter(index);
            var bearing = supports.Any(box => box.End.Y > 2 &&
                center.X >= box.Position.X - Fo1HexMath.ColumnSpacingMeters - .04f &&
                center.X <= box.End.X + Fo1HexMath.ColumnSpacingMeters + .04f &&
                center.Z >= box.Position.Z - 1.04f && center.Z <= box.End.Z + 1.04f);
            var boundary = index % 100 is 0 or 99 || !covered.Contains(index - 1) || !covered.Contains(index + 1)
                || !covered.Contains(index - 100) || !covered.Contains(index + 100);
            depth.Add(index, bearing || boundary ? 0 : Courses);
            if (bearing || boundary) pending.Enqueue(index);
        }
        while (pending.TryDequeue(out var square))
        {
            foreach (var delta in new int[] { -1, 1, -100, 100 })
            {
                var other = square + delta;
                if (!depth.TryGetValue(other, out var current) || current <= depth[square] + 1) continue;
                depth[other] = depth[square] + 1;
                pending.Enqueue(other);
            }
        }
        return depth;
    }

    internal static float Build(Node3D parent, Dictionary<int, float> covered, IReadOnlyCollection<Aabb> supports,
        Func<string, Node3D> load)
    {
        if (covered.Count == 0) return 0;
        var courses = Span(covered.Keys.ToHashSet(), supports);
        var highest = 0f;
        var shell = new Node3D { Name = "MasonryCeiling" };
        parent.AddChild(shell);
        foreach (var group in courses.GroupBy(pair => (pair.Key % 100 + pair.Key / 100) % 2))
        {
            var module = load("masonry_soffit_" + (group.Key + 1));
            try
            {
                var shape = module.FindChildren("*", "MeshInstance3D", true, false).Prepend(module).OfType<MeshInstance3D>().Single();
                if (!shape.Transform.IsEqualApprox(Transform3D.Identity) || shape.Mesh is not ArrayMesh source)
                    throw new InvalidDataException("Ceiling modules must be exported in the floor basis.");
                var mesh = (ArrayMesh)source.Duplicate();
                for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
                    mesh.SurfaceSetMaterial(surface, shape.GetActiveMaterial(surface));
                var box = mesh.GetAabb();
                if (box.Size.X < 2 * Fo1HexMath.ColumnSpacingMeters || box.Size.Z < 2 ||
                    box.End.Y < Step + .07f || box.Position.Y < -.10f)
                    throw new InvalidDataException("A roof module cannot span one projected floor square and one course.");
                var batch = NativeHold.Keep(new MultiMesh
                {
                    TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                    Mesh = NativeHold.Keep(mesh),
                    InstanceCount = group.Count()
                });
                var i = 0;
                foreach (var (index, course) in group)
                {
                    var height = covered[index] + course * Step;
                    var at = Fo1HexMath.FloorPatchCenter(index) + height * Vector3.Up;
                    var basis = (index % 7) < 3 ? Basis.Identity : new Basis(Vector3.Up, Mathf.Pi);
                    batch.SetInstanceTransform(i++, new Transform3D(basis, at));
                    highest = Math.Max(highest, height);
                }
                shell.AddChild(new MultiMeshInstance3D
                {
                    Multimesh = batch,
                    Layers = ClassicWorldPreview.CaveCeilingLayer,
                    CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
                });
            }
            finally { module.Free(); }
        }
        parent.SetMeta("ceiling_stone_squares", courses.Count);
        parent.SetMeta("ceiling_rise", courses.Values.Max() * Step);
        return highest;
    }
}
