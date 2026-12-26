using Godot;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Classic MAP/PRO state owns collision and movement, including held inventory.</summary>
internal static class ClassicDonorPresentation
{
    internal static void BindEnvironment(Node3D root, Vector3 ambient, bool plant = false, Vector3? dye = null)
    {
        // BuildState owns these material objects and its controller channels
        // retain their identity. Replace only their shared compiled shader;
        // material animation continues to address the same live uniforms.
        var converted = new HashSet<ShaderMaterial>();
        var meshes = root.FindChildren("*", "", true, false).OfType<MeshInstance3D>();
        if (root is MeshInstance3D own) meshes = meshes.Prepend(own);
        // One material may dress a closed box and an open lid: it is open as soon as one of them is.
        foreach (var worn in meshes.Where(mesh => mesh.Skin is null).SelectMany(mesh => Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(surface => (mesh, surface, Material: mesh.GetActiveMaterial(surface) as ShaderMaterial)))
            .Where(row => row.Material is not null).GroupBy(row => row.Material!))
        {
            var sides = worn.Select(row => Sides(row.mesh.Mesh, row.surface)).ToArray();
            if (sides.Contains("classic_open_shell")) worn.Key.SetMeta("classic_open_shell", true); else if (sides.All(side => side == "classic_doubled")) worn.Key.SetMeta("classic_doubled", true);
        }
        foreach (var mesh in meshes.Where(mesh => mesh.Skin is null)) Unfold(mesh);
        foreach (var mesh in meshes)
        {
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not ShaderMaterial material) continue;
                if (!converted.Add(material)) continue;
                if (ClassicSurfaceLighting.Bind(material, plant))
                {
                    if (dye is { } colour) material.SetShaderParameter("leaf_dye", colour);
                    continue;
                }
                if (!material.Shader.Code.Contains("instance uniform vec3 source_ambient", StringComparison.Ordinal)) continue;
                var code = Regex.Replace(material.Shader.Code,
                    @"instance uniform (\w+) ((?:source_\w+)|opennv_detail_kind|opennv_detail_arrive)\s*: instance_index\(\d+\)(\s*=\s*[^;]+)?;",
                    match => "uniform " + match.Groups[1].Value + " " + match.Groups[2].Value + match.Groups[3].Value + ";",
                    RegexOptions.CultureInvariant);
                material.Shader = NativeHold.Keep(new Shader { Code = code });
                // Classic world lighting/fog uses Godot. These reference-only
                // inputs retain their original zero/false shader defaults.
                material.SetShaderParameter("source_ambient", ambient);
                material.SetShaderParameter("source_exterior_environment", false);
            }
        }
    }

    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Mesh, Mesh> Unfolded = [];

    private const float Leaf = .006f;

    // What is drawn from both sides needs each leaf once. Modelled twice, front and back in one place, the two would fight.
    private static void Unfold(MeshInstance3D worn)
    {
        if (worn.Mesh is not ArrayMesh mesh || mesh.GetBlendShapeCount() != 0 || !Enumerable.Range(0, mesh.GetSurfaceCount()).Any(surface => worn.GetActiveMaterial(surface) is { } skin && (skin.HasMeta("classic_open_shell") || skin is BaseMaterial3D { CullMode: BaseMaterial3D.CullModeEnum.Disabled }))) return;
        worn.Mesh = Unfolded.GetValue(mesh, _ =>
        {
            var plain = NativeHold.Keep(new ArrayMesh());
            var fewer = false;
            for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
            {
                using var arrays = mesh.SurfaceGetArrays(surface);
                var kind = mesh.SurfaceGetPrimitiveType(surface);
                if (kind == Mesh.PrimitiveType.Triangles && arrays[(int)Mesh.ArrayType.Index].AsInt32Array() is { Length: > 0 } order)
                {
                    var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var seen = new Dictionary<Vector3I, List<(Vector3 Middle, Vector3 Way)>>();
                    var kept = new List<int>(order.Length);
                    for (var index = 0; index + 2 < order.Length; index += 3)
                    {
                        Vector3 a = points[order[index]], b = points[order[index + 1]], c = points[order[index + 2]], way = (b - a).Cross(c - a);
                        var middle = (a + b + c) / 3;
                        if (way.Length() is > 1e-8f and var size)
                        {
                            // The other side of a leaf may be modelled a hair away from it.
                            var cell = (Vector3I)(middle / Leaf).Floor();
                            var twin = false;
                            for (var near = 0; near < 27 && !twin; near++)
                                twin = seen.GetValueOrDefault(cell + new Vector3I(near % 3 - 1, near / 3 % 3 - 1, near / 9 - 1))?.Any(other => other.Middle.DistanceTo(middle) < Leaf && other.Way.Dot(way) < -.97f * size * other.Way.Length() && Math.Abs(other.Way.Length() / size - 1) < .1f) == true;
                            if (twin) continue;
                            if (!seen.TryGetValue(cell, out var list)) seen.Add(cell, list = []);
                            list.Add((middle, way));
                        }
                        kept.Add(order[index]);
                        kept.Add(order[index + 1]);
                        kept.Add(order[index + 2]);
                    }
                    if (kept.Count < order.Length && kept.Count > 0)
                    {
                        arrays[(int)Mesh.ArrayType.Index] = kept.ToArray();
                        fewer = true;
                    }
                }
                plain.Add(kind, arrays, mesh.SurfaceGetFormat(surface) & (Mesh.ArrayFormat)~((1L << (int)Mesh.ArrayType.Max) - 1));
                plain.SurfaceSetMaterial(surface, mesh.SurfaceGetMaterial(surface));
                plain.SurfaceSetName(surface, mesh.SurfaceGetName(surface));
            }
            if (!fewer)
            {
                plain.Dispose();
                return mesh;
            }
            plain.CustomAabb = mesh.CustomAabb;
            return plain;
        });
    }

    // A door or a shed made to stand against something has no back, and here people walk round it. A leaf modelled twice, once
    // for either side, must not be drawn from behind as well: the two would fight.
    // One model stands in many places and is looked at once.
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Mesh, string?[]> Shells = [];

    private static string? Sides(Mesh mesh, int surface) =>
        Shells.GetValue(mesh, static whole => [.. Enumerable.Range(0, whole.GetSurfaceCount()).Select(part => Shell(whole, part))])[surface];

    /// <summary>Whether a surface has an edge that no second face closes, or has most of its faces twice, front and back.</summary>
    private static string? Shell(Mesh mesh, int surface)
    {
        if (mesh is ArrayMesh drawn && drawn.SurfaceGetPrimitiveType(surface) != Mesh.PrimitiveType.Triangles) return null;
        using var arrays = mesh.SurfaceGetArrays(surface);
        var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
        // Points in the same place are one corner, whatever pictures or folds meet there.
        var places = new Dictionary<Vector3I, int>(points.Length);
        var corners = new int[points.Length];
        for (var point = 0; point < points.Length; point++)
        {
            ref var corner = ref System.Runtime.InteropServices.CollectionsMarshal.GetValueRefOrAddDefault(places, (Vector3I)(points[point] * 200).Round(), out var known);
            if (!known) corner = places.Count - 1;
            corners[point] = corner;
        }
        // How much more often an edge is walked one way than the other.
        var edges = new Dictionary<long, int>(order.Length / 2);
        var faces = new HashSet<(int, int, int)>(order.Length / 3);
        int twins = 0, count = 0;
        for (var index = 0; index + 2 < order.Length; index += 3)
        {
            var (a, b, c) = (corners[order[index]], corners[order[index + 1]], corners[order[index + 2]]);
            if (a == b || b == c || a == c) continue;
            count++;
            faces.Add(FromLeast(a, b, c));
            if (faces.Contains(FromLeast(a, c, b))) twins++;
            Walk(a, b);
            Walk(b, c);
            Walk(c, a);
        }
        if (twins > count * .4f) return "classic_doubled";
        return edges.Values.Any(more => more != 0) ? "classic_open_shell" : null;

        void Walk(int from, int to) =>
            System.Runtime.InteropServices.CollectionsMarshal.GetValueRefOrAddDefault(edges, (long)Math.Min(from, to) << 32 | (uint)Math.Max(from, to), out _) += from < to ? 1 : -1;

        // A face is the same from whichever corner it is told.
        static (int, int, int) FromLeast(int a, int b, int c) => a < b && a < c ? (a, b, c) : b < c ? (b, c, a) : (c, a, b);
    }

    /// <summary>Our own models follow the same rule: what is open is drawn from both sides, and everything else from the front alone.</summary>
    internal static void OwnSides(Node3D root)
    {
        var made = new Dictionary<(Material, BaseMaterial3D.CullModeEnum), StandardMaterial3D>();
        var meshes = root.FindChildren("*", "", true, false).OfType<MeshInstance3D>();
        if (root is MeshInstance3D own) meshes = meshes.Prepend(own);
        foreach (var mesh in meshes.Where(mesh => mesh.Mesh is not null))
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not StandardMaterial3D plain) continue;
                var cull = Sides(mesh.Mesh, surface) == "classic_open_shell" ? BaseMaterial3D.CullModeEnum.Disabled : BaseMaterial3D.CullModeEnum.Back;
                if (plain.CullMode == cull) continue;
                if (!made.TryGetValue((plain, cull), out var turned))
                {
                    turned = (StandardMaterial3D)plain.Duplicate();
                    turned.CullMode = cull;
                    made.Add((plain, cull), turned);
                }
                mesh.SetSurfaceOverrideMaterial(surface, NativeHold.Keep(turned));
            }
    }

    internal static bool CanShareStatic(Node3D root) =>
        (root.GetType() == typeof(Node3D) || root.GetType() == typeof(MeshInstance3D) && ((MeshInstance3D)root).Skin is null) &&
        root.GetChildren().All(child => child is Node3D spatial && CanShareStatic(spatial));

    /// <summary>Freezes a model as it first stands, for props that never open, smoke or swing. Smoke and shadow cards go, moving parts stay where they are.</summary>
    internal static void Still(Node3D root)
    {
        foreach (var node in root.FindChildren("*", "", true, false).ToArray())
        {
            if (!GodotObject.IsInstanceValid(node)) continue;
            if (node is RuntimeNifControllerPlayer or RuntimeNifParticleSystem or MultiMeshInstance3D || node.Name.ToString().Contains("shadow", StringComparison.OrdinalIgnoreCase) && node is MeshInstance3D)
            {
                node.Free();
                continue;
            }
            if (node is MeshInstance3D { Skin: not null } worn)
            {
                worn.Skin = null;
                worn.Skeleton = new NodePath();
            }
        }
        // A flat card under a standing prop is its painted shadow. The real light throws one.
        var whole = ClassicSceneryPlacement.Bounds(root);
        if (whole.Size.Y > .3f)
            foreach (var mesh in root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null).ToArray())
            {
                var pose = Transform3D.Identity;
                for (Node? node = mesh; node is Node3D spatial && node != root.GetParent(); node = node.GetParent()) pose = spatial.Transform * pose;
                var box = pose * mesh.GetAabb();
                if (box.Size.Y < .03f && box.End.Y < whole.Position.Y + .06f && box.Size.X * box.Size.Z > whole.Size.X * whole.Size.Z * .4f) mesh.Free();
            }
        foreach (var node in root.FindChildren("*", "", true, false).OfType<Node3D>().Reverse().ToArray())
        {
            if (node.GetType() == typeof(Node3D) || node.GetType() == typeof(MeshInstance3D) || node.GetParent() is not { } parent) continue;
            var plain = new Node3D { Transform = node.Transform, Visible = node.Visible };
            parent.AddChild(plain);
            foreach (var child in node.GetChildren().ToArray())
            {
                node.RemoveChild(child);
                if (child is Node3D) plain.AddChild(child); else child.Free();
            }
            var name = node.Name;
            parent.RemoveChild(node);
            node.Free();
            plain.Name = name;
        }
    }

    internal static Node3D CloneStatic(Node3D source)
    {
        if (!CanShareStatic(source)) throw new InvalidOperationException("Static appearance has a live node owner.");
        Node3D result;
        if (source is MeshInstance3D mesh)
        {
            var copy = new MeshInstance3D
            {
                Mesh = mesh.Mesh,
                Layers = mesh.Layers,
                CastShadow = mesh.CastShadow,
                GIMode = mesh.GIMode,
                LodBias = mesh.LodBias,
                ExtraCullMargin = mesh.ExtraCullMargin,
                CustomAabb = mesh.CustomAabb,
                IgnoreOcclusionCulling = mesh.IgnoreOcclusionCulling,
                Transparency = mesh.Transparency,
                MaterialOverride = mesh.MaterialOverride,
                MaterialOverlay = mesh.MaterialOverlay
            };
            for (var index = 0; index < mesh.Mesh.GetSurfaceCount(); index++) copy.SetSurfaceOverrideMaterial(index, mesh.GetSurfaceOverrideMaterial(index));
            result = copy;
        }
        else result = new Node3D();
        if (source.Name.ToString().Length != 0) result.Name = source.Name;
        result.Transform = source.Transform;
        result.Visible = source.Visible;
        foreach (var key in source.GetMetaList()) result.SetMeta(key, source.GetMeta(key));
        foreach (var child in source.GetChildren().OfType<Node3D>()) result.AddChild(CloneStatic(child));
        return result;
    }

    internal static void Prepare(Node3D root)
    {
        // A dropped donor item's Havok body otherwise publishes a world-space
        // physics pose back into the mesh and pulls it out of its hand socket.
        // Do this before tree entry; the original source metadata remains on
        // the visual owner, while no second simulation runs inside the classic map.
        var shapes = root.FindChildren("*", "", true, false).OfType<CollisionShape3D>()
            .Select(shape => shape.Shape).Where(shape => shape is not null).Distinct().ToArray();
        foreach (var body in root.FindChildren("*", "", true, false).OfType<CollisionObject3D>().ToArray())
            if (GodotObject.IsInstanceValid(body)) body.Free();
        // These shapes were just built for this prototype and have no visual
        // consumers. Release their managed resource references with the bodies.
        foreach (var shape in shapes) shape.Dispose();
        // Several loose weapon NIFs author their assembled visibility/pose at
        // negative time through zero. The direct clock has already published
        // its final frame during construction. Retire only that completed,
        // event-free initialization before cloning the reusable appearance.
        foreach (var controller in root.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().ToArray())
            if (controller.CompletedDirectInitialization) controller.Free();
        var opaque = new Dictionary<Material, Material>();
        var animated = root.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().Any();
        foreach (var mesh in root.FindChildren("*", "", true, false).OfType<MeshInstance3D>())
        {
            for (var surface = 0; !animated && surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                var material = mesh.Mesh.SurfaceGetMaterial(surface);
                if (!opaque.TryGetValue(material, out var replacement))
                    opaque.Add(material, replacement = OpaqueCoverage(material));
                if (replacement != material) mesh.SetSurfaceOverrideMaterial(surface, replacement);
            }
        }
        root.SetMeta("collision_owner", "classic-MAP-PRO-hex-state");
    }

    private static Material OpaqueCoverage(Material material)
    {
        // Some opaque metal/wood weapon meshes declare source-alpha blending.
        // Godot excludes every ALPHA-writing draw from its shadow pass, even
        // when all fragments have alpha 1. Preserve fractional coverage and
        // animation; only the proven constant-opaque case can use an opaque draw.
        if (material is not ShaderMaterial source || source.ResourceName != NativeNifLightingMaterial.ResourceIdentity ||
            !source.HasMeta("opennv_nif_alpha_flags") ||
            FalloutNifAlphaState.Read((ushort)source.GetMeta("opennv_nif_alpha_flags").AsInt32(), 0).Blend != FalloutNifBlendMode.SourceAlpha ||
            source.GetShaderParameter("base_factor").AsVector4().W != 1 || source.GetShaderParameter("use_vertex_alpha").AsBool()) return material;
        if (source.GetShaderParameter("use_base_map").AsBool())
        {
            using var image = ((Texture2D)source.GetShaderParameter("base_map").AsGodotObject()).GetImage();
            if (image.IsCompressed() && image.Decompress() != Error.Ok || image.DetectAlpha() != Image.AlphaMode.None) return material;
        }
        if (NativeSurfacePass.For(source.Shader)?.Blend != FalloutNifBlendMode.SourceAlpha) return material;
        var result = (ShaderMaterial)source.Duplicate();
        result.SetMeta("classic_opaque_coverage", "constant-material-alpha;opaque-texture;no-vertex-alpha-or-controller");
        return NativeHold.Keep(result);
    }
}
