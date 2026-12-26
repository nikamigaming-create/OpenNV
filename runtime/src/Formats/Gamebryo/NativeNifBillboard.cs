using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

// The shader uses the camera of the current draw, including each submitted XR
// eye. Moving a world node toward a desktop camera would give both eyes one pose.
internal sealed partial class NativeNifBillboard : Node
{
    /// <summary>Turns something to whoever looks at it, in one of the ways that models know.</summary>
    internal const string FacingSource = """
        vec3 owned_billboard_minimal(vec3 value, vec3 from, vec3 to, vec3 opposite_axis) {
            float cosine = clamp(dot(from, to), -1.0, 1.0);
            if (cosine < -0.999999)
                return 2.0 * opposite_axis * dot(opposite_axis, value) - value;
            vec3 axis = cross(from, to);
            return value + cross(axis, value) + cross(axis, cross(axis, value)) / (1.0 + cosine);
        }
        mat4 owned_billboard_facing(mat4 root, mat4 camera, int mode) {
            vec3 normal = (mode == 3 || mode == 4) ? normalize(camera[3].xyz - root[3].xyz) : normalize(camera[2].xyz);
            if (mode == 0 || mode == 3) {
                // The minimized modes use the shortest rotation of the authored
                // frame, preserving its roll rather than imposing camera up.
                vec3 from = normalize(root[1].xyz);
                vec3 authored_right = normalize(root[0].xyz);
                vec3 right = owned_billboard_minimal(authored_right, from, normal, authored_right);
                vec3 up = owned_billboard_minimal(normalize(-root[2].xyz), from, normal, authored_right);
                mat4 facing = mat4(vec4(right * length(root[0].xyz), 0.0),
                    vec4(normal * length(root[1].xyz), 0.0),
                    vec4(-up * length(root[2].xyz), 0.0), root[3]);
                return facing;
            }
            vec3 up = mode == 1 ? normalize(-root[2].xyz) : normalize(camera[1].xyz);
            vec3 right = cross(up, normal);
            if (dot(right, right) < 0.000001) return root;
            right = normalize(right);
            if (mode == 1) normal = normalize(cross(right, up));
            else up = normalize(cross(normal, right));
            // NIF XY faces +Z; the shared (x,z,-y) mapping makes +Y
            // the normal and -Z the source up axis in model space.
            mat4 facing = mat4(vec4(right * length(root[0].xyz), 0.0),
                vec4(normal * length(root[1].xyz), 0.0),
                vec4(-up * length(root[2].xyz), 0.0), root[3]);
            return facing;
        }
        """;
    internal const string ShaderSource = FacingSource + "\n" + """
        uniform int source_billboard_mode = -1;
        uniform mat4 source_billboard_local = mat4(1.0);
        mat4 owned_billboard(mat4 model, mat4 camera) {
            return source_billboard_mode < 0 ? model : owned_billboard_facing(model * inverse(source_billboard_local), camera, source_billboard_mode) * source_billboard_local;
        }
        """;
    private static readonly StringName LocalParameter = "source_billboard_local";
    private static readonly StringName ModeParameter = "source_billboard_mode";
    /// <summary>One drawn surface, the nodes from it up to the billboard, and the pose its shader was last told.</summary>
    private readonly record struct Surface(Node3D[] Chain, ShaderMaterial Material, Transform3D Told);
    private readonly List<Surface> _surfaces = [];

    // Turning about the up axis is what mode 5 adds to mode 1 by name only.
    internal static ushort WayOf(ushort mode) => (mode & 7) == 5 ? (ushort)1 : (ushort)(mode & 7);

    internal void Configure(Node3D root, ushort mode)
    {
        mode = WayOf(mode);
        if (mode is not (0 or 1 or 2 or 3 or 4)) throw new NotSupportedException($"NIF billboard mode {mode} is unbound.");
        Name = "SourceBillboard";
        ProcessPriority = 2;
        foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            var chain = Chain(mesh, root);
            var local = Local(chain);
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not ShaderMaterial
                    {
                        ResourceName:
                        NativeNifEffectMaterial.ResourceIdentity or NativeNifRefractionMaterial.ResourceIdentity or NativeNifLightingMaterial.ResourceIdentity
                    } material)
                    throw new NotSupportedException("Billboard surface has no source shader owner.");
                material.SetShaderParameter(ModeParameter, (int)mode);
                material.SetShaderParameter(LocalParameter, local);
                mesh.ExtraCullMargin = Math.Max(mesh.ExtraCullMargin, mesh.GetAabb().Size.Length() * 2);
                _surfaces.Add(new(chain, material, local));
            }
        }
        root.SetMeta("opennv_nif_billboard_mode", (int)mode);
        if (_surfaces.Count == 0)
        {
            // The source has a real transform node with no drawable children.
            // Preserve its identity and authored pose for external animation.
            root.SetMeta("opennv_nif_billboard_disposition", "authored-empty");
            SetProcess(false);
        }
        else root.SetMeta("opennv_nif_billboard_disposition", "source-shader-surfaces");
    }

    private static Node3D[] Chain(Node3D node, Node3D root)
    {
        var chain = new List<Node3D>();
        for (; node != root; node = node.GetParent() as Node3D ?? throw new InvalidOperationException("Billboard surface has no such owner."))
            chain.Add(node);
        return [.. chain];
    }

    private static Transform3D Local(Node3D[] chain)
    {
        var value = Transform3D.Identity;
        foreach (var node in chain) value = node.Transform * value;
        return value;
    }

    public override void _Process(double delta)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.Billboard);
        for (var i = 0; i < _surfaces.Count; i++)
        {
            var surface = _surfaces[i];
            var local = Local(surface.Chain);
            if (local == surface.Told) continue;
            surface.Material.SetShaderParameter(LocalParameter, local);
            _surfaces[i] = surface with { Told = local };
        }
    }
}
