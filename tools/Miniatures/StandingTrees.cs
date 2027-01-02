extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Presentation.Rendering;

public partial class Atlas
{
    private readonly Dictionary<(uint Base, int Seed), ArrayMesh?> treeShapes = [];

    private void DrawTrees(Landscape world, List<Landscape.Placement> nearby, Basis axis, ref int shown, ref int failed)
    {
        var stack = records ?? throw new InvalidOperationException("Tree records unavailable");
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Tree resources unavailable");
        var rotation = axis.Orthonormalized();
        var inverse = rotation.Inverse();
        int drawn = 0, missing = 0;
        // Unlike a NIF the winning model alone does not identify a shape.
        // Group within a single paged cell and keep different seeds separate.
        var trees = nearby.Where(p => world.TreePaths.ContainsKey(p.Base) && world.Enabled(p.Reference) == true);
        foreach (var cell in trees.GroupBy(p => DrawCell(world, p)))
        {
            foreach (var group in cell.GroupBy(p => (p.Base, Seed: RuntimeNativeSpeedTree.SeedOf(stack,
                stack.RuntimeFormKey(p.Base), stack.RuntimeFormKey(p.Reference)))))
            {
                var key = group.Key;
                if (!treeShapes.TryGetValue(key, out var mesh))
                {
                    var tree = stack.GetEffective(stack.RuntimeFormKey(key.Base));
                    try
                    {
                        mesh = RuntimeNativeSpeedTree.Shape(tree, content, world.TreePaths[key.Base], key.Seed, Units);
                    }
                    catch (Exception ex) when (ex is IOException or InvalidDataException or ArgumentException or
                        KeyNotFoundException or NotSupportedException or OverflowException)
                    {
                        GD.Print($"Unsupported tree {tree.FormKey} seed {key.Seed} {ex.Message}");
                    }
                    treeShapes.Add(key, mesh);
                }
                if (mesh == null)
                {
                    missing += group.Count();
                    continue;
                }
                var batch = new MultiMesh
                {
                    TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                    Mesh = mesh,
                    InstanceCount = group.Count()
                };
                int index = 0;
                foreach (var place in group)
                {
                    var p = place.Position;
                    var r = place.Rotation;
                    // The runtime grows meshes in metres and Y-up. Placements
                    // are still Z-up game units. The map node scales cells to metres.
                    var facing = Basis.FromEuler(new(-r.X, -r.Y, -r.Z), EulerOrder.Xyz);
                    var basis = (rotation * facing * inverse).Scaled(Vector3.One * (place.Scale / mapScale));
                    var origin = axis * new Vector3(p.X, p.Y, p.Z);
                    batch.SetInstanceTransform(index++, new Transform3D(basis, origin));
                }
                chunks[cell.Key].AddChild(new MultiMeshInstance3D { Multimesh = batch });
                drawn += index;
            }
        }
        shown += drawn;
        failed += missing;
        if (drawn + missing != 0) GD.Print($"Trees drawn={drawn} unsupported={missing} cached={treeShapes.Count}");
    }
}
