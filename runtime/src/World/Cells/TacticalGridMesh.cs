using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.World.Cells;

// Filled hex geometry with a pixel-filtered border. Instance color identifies
// the tile role, independently of brightness in the installed room textures.
internal static class TacticalGridMesh
{
    internal static MultiMeshInstance3D Create(string name)
    {
        var vertices = new Vector3[7];
        var indices = new int[18];
        for (int i = 0; i < 6; i++)
        {
            vertices[i + 1] = Fo1HexMath.CornerOffset(i, 1f);
            indices[i * 3 + 1] = i + 1;
            indices[i * 3 + 2] = (i + 1) % 6 + 1;
        }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices;
        arrays[(int)Mesh.ArrayType.Index] = indices;
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        var shader = new Shader { Code = """
            shader_type spatial;
            render_mode unshaded, cull_disabled, depth_draw_never, fog_disabled;
            varying vec2 tile;
            varying vec4 tone;
            void vertex() {
                tile = VERTEX.xz;
                tone = COLOR;
            }
            void fragment() {
                vec2 p = abs(tile);
                float d = max(p.y, dot(p, vec2(0.8660254, 0.5)));
                float px = max(fwidth(d), 0.0002);
                float selected = smoothstep(0.53, 0.84, tone.a);
                float width = mix(0.004, 0.021, selected);
                float edge = 1.0 - smoothstep(width, width + px, 0.5 - d);
                float priority = mix(0.018, 0.15, selected);
                vec3 ink = tone.rgb;
                ALBEDO = ink * mix(0.74, 1.25, edge);
                ALPHA = mix(priority, 1.0, edge) * tone.a;
            }
            """ };
        return new MultiMeshInstance3D
        {
            Name = name,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            Multimesh = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, Mesh = mesh
            },
            MaterialOverride = new ShaderMaterial { Shader = shader }
        };
    }

    internal static void Capacity(MultiMesh mesh, int count)
    {
        if (mesh.InstanceCount < count) mesh.InstanceCount = checked((int)System.Numerics.BitOperations.RoundUpToPowerOf2((uint)count));
        mesh.VisibleInstanceCount = count;
    }

    internal static void Set(MultiMesh mesh, int index, Vector3 ground, Vector3 normal, Color tint, float spacing = 1f)
    {
        // Shear the local plane along Y rather than turning the hex sideways.
        // This leaves adjoining XZ coordinates and ray selection coincident.
        var plane = new Basis(new(1, -normal.X / normal.Y, 0), Vector3.Up, new(0, -normal.Z / normal.Y, 1));
        mesh.SetInstanceTransform(index, new(plane.Scaled(Vector3.One * spacing), ground + Vector3.Up * .024f));
        mesh.SetInstanceColor(index, tint);
    }
}
