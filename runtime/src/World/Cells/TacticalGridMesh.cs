using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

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
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        var shader = NativeHold.Keep(new Shader { Code = """
            shader_type spatial;
            render_mode unshaded, cull_disabled, depth_draw_never, fog_disabled;
            varying vec2 tile;
            varying vec4 tone;
            void vertex() {
                tile = VERTEX.xz;
                if (VERTEX_ID >= 3 && VERTEX_ID <= 6) {
                    VERTEX.y += INSTANCE_CUSTOM[VERTEX_ID - 3];
                }
                tone = COLOR;
            }
            void fragment() {
                vec2 p = abs(tile);
                float d = max(p.y, dot(p, vec2(0.8660254, 0.5)));
                float px = max(fwidth(d), 0.0002);
                float selected = smoothstep(0.53, 0.84, tone.a);
                float width = mix(0.010, 0.022, selected);
                float edge = 1.0 - smoothstep(width, width + px, 0.5 - d);
                float rim = 1.0 - smoothstep(width + 0.012, width + 0.012 + px, 0.5 - d);
                float priority = mix(0.012, 0.15, selected);
                vec3 ink = mix(vec3(0.012, 0.022, 0.017), tone.rgb, max(1.0 - rim, edge));
                ALBEDO = ink * mix(0.74, 1.18, edge);
                ALPHA = mix(priority, 1.0, max(rim * 0.66, edge)) * tone.a;
            }
            """ });
        return new MultiMeshInstance3D
        {
            Name = name,
            ExtraCullMargin = 2f,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            Multimesh = NativeHold.Keep(new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                UseColors = true,
                UseCustomData = true,
                Mesh = mesh
            }),
            MaterialOverride = NativeHold.Keep(new ShaderMaterial { Shader = shader })
        };
    }

    internal static void Capacity(MultiMesh mesh, int count)
    {
        if (mesh.InstanceCount < count) mesh.InstanceCount = checked((int)System.Numerics.BitOperations.RoundUpToPowerOf2((uint)count));
        mesh.VisibleInstanceCount = count;
    }

    internal static (Transform3D Transform, Color Residual, Color Tint) Encode(Vector3 ground, ReadOnlySpan<float> lift, Color tint, float spacing)
    {
        // The two shear coefficients fit corners 0 and 1. The remaining four
        // offsets bend this fan to its shared corners in the vertex shader.
        // Keep the centre fixed and the entire board in one instanced draw.
        float x = lift[0] / Fo1HexMath.CircumradiusMeters;
        float z = 2 * lift[1] - lift[0];
        var plane = new Basis(new(1, x, 0), Vector3.Up, new(0, z, 1));
        return (new(plane.Scaled(Vector3.One * spacing), ground + Vector3.Up * .024f),
            new(lift[2] - lift[1] + lift[0], lift[3] + lift[0], lift[4] + lift[1], lift[5] - lift[0] + lift[1]), tint);
    }
}
