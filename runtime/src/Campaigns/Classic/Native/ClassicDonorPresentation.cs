using Godot;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Formats.Gamebryo;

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
        foreach (var mesh in meshes)
        {
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not ShaderMaterial material) continue; if (!converted.Contains(material) && mesh.Skin is null && Sides(mesh.Mesh, surface) is { } sides) material.SetMeta(sides, true); if (!converted.Add(material)) continue;
                if (ClassicSurfaceLighting.Bind(material, plant)) { if (dye is { } colour) material.SetShaderParameter("leaf_dye", colour); continue; }
                if (!material.Shader.Code.Contains("instance uniform vec3 source_ambient", StringComparison.Ordinal)) continue;
                var code = Regex.Replace(material.Shader.Code,
                    @"instance uniform (\w+) ((?:source_\w+)|opennv_detail_kind|opennv_detail_arrive)\s*: instance_index\(\d+\)(\s*=\s*[^;]+)?;",
                    match => "uniform " + match.Groups[1].Value + " " + match.Groups[2].Value + match.Groups[3].Value + ";",
                    RegexOptions.CultureInvariant);
                material.Shader = new Shader { Code = code };
                // Classic world lighting/fog uses Godot. These reference-only
                // inputs retain their original zero/false shader defaults.
                material.SetShaderParameter("source_ambient", ambient);
                material.SetShaderParameter("source_exterior_environment", false);
            }
        }
    }

    // A door or a shed made to stand against something has no back, and here people walk round it. A leaf modelled twice, once
    // for either side, must not be drawn from behind as well: the two would fight.
    private static string? Sides(Mesh mesh, int surface)
    {
        if (mesh is ArrayMesh drawn && drawn.SurfaceGetPrimitiveType(surface) != Mesh.PrimitiveType.Triangles) return null;
        using var arrays = mesh.SurfaceGetArrays(surface); var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array(); var order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array(); var edges = new Dictionary<(Vector3I, Vector3I), int>(); var faces = new HashSet<(Vector3I, Vector3I, Vector3I)>(); int twins = 0, count = 0;
        for (var index = 0; index + 2 < order.Length; index += 3)
        {
            Vector3I a = Key(points[order[index]]), b = Key(points[order[index + 1]]), c = Key(points[order[index + 2]]); if (a == b || b == c || a == c) continue; count++; faces.Add((a, b, c)); if (faces.Contains((a, c, b)) || faces.Contains((c, b, a)) || faces.Contains((b, a, c))) twins++;
            foreach (var edge in new[] { (a, b), (b, c), (c, a) }) edges[edge] = edges.GetValueOrDefault(edge) + 1;
        }
        if (twins > count * .4f) return "classic_doubled";
        return edges.Any(edge => edge.Value > edges.GetValueOrDefault((edge.Key.Item2, edge.Key.Item1))) ? "classic_open_shell" : null;
        static Vector3I Key(Vector3 at) => (Vector3I)(at * 200).Round();
    }

    /// <summary>Our own models follow the same rule: what is open is drawn from both sides, and everything else from the front alone.</summary>
    internal static void OwnSides(Node3D root)
    {
        var made = new Dictionary<(Material, BaseMaterial3D.CullModeEnum), StandardMaterial3D>(); var meshes = root.FindChildren("*", "", true, false).OfType<MeshInstance3D>(); if (root is MeshInstance3D own) meshes = meshes.Prepend(own);
        foreach (var mesh in meshes.Where(mesh => mesh.Mesh is not null))
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not StandardMaterial3D plain) continue;
                var cull = Sides(mesh.Mesh, surface) == "classic_open_shell" ? BaseMaterial3D.CullModeEnum.Disabled : BaseMaterial3D.CullModeEnum.Back; if (plain.CullMode == cull) continue;
                if (!made.TryGetValue((plain, cull), out var turned)) { turned = (StandardMaterial3D)plain.Duplicate(); turned.CullMode = cull; made.Add((plain, cull), turned); }
                mesh.SetSurfaceOverrideMaterial(surface, turned);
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
            if (node is RuntimeNifControllerPlayer or RuntimeNifParticleSystem or MultiMeshInstance3D || node.Name.ToString().Contains("shadow", StringComparison.OrdinalIgnoreCase) && node is MeshInstance3D) { node.Free(); continue; }
            if (node is MeshInstance3D { Skin: not null } worn) { worn.Skin = null; worn.Skeleton = new NodePath(); }
        }
        // A flat card under a standing prop is its painted shadow. The real light throws one.
        var whole = ClassicSceneryPlacement.Bounds(root);
        if (whole.Size.Y > .3f)
            foreach (var mesh in root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null).ToArray())
            {
                var pose = Transform3D.Identity; for (Node? node = mesh; node is Node3D spatial && node != root.GetParent(); node = node.GetParent()) pose = spatial.Transform * pose;
                var box = pose * mesh.GetAabb(); if (box.Size.Y < .03f && box.End.Y < whole.Position.Y + .06f && box.Size.X * box.Size.Z > whole.Size.X * whole.Size.Z * .4f) mesh.Free();
            }
        foreach (var node in root.FindChildren("*", "", true, false).OfType<Node3D>().Reverse().ToArray())
        {
            if (node.GetType() == typeof(Node3D) || node.GetType() == typeof(MeshInstance3D) || node.GetParent() is not { } parent) continue;
            var plain = new Node3D { Transform = node.Transform, Visible = node.Visible }; parent.AddChild(plain);
            foreach (var child in node.GetChildren().ToArray()) { node.RemoveChild(child); if (child is Node3D) plain.AddChild(child); else child.Free(); }
            var name = node.Name; parent.RemoveChild(node); node.Free(); plain.Name = name;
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
        result.Transform = source.Transform; result.Visible = source.Visible;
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
        return result;
    }
}
