using Godot;
using System.Text;

// Different WATR versions put the RGB triplets and the end of the underwater
// visibility range at different offsets. Preserve the cell's water type as well
// as its level. A worldspace plane misses lakes above sea level.
internal sealed record WaterSource(Vector3 Near, Vector3 Deep, Vector3 Mirror, float Range, string Noise, float Strength)
{
    internal static WaterSource? Decode(ReadOnlySpan<byte> fields)
    {
        ReadOnlySpan<byte> properties = default, legacy = default;
        string texture = "";
        while (!fields.IsEmpty)
        {
            if (fields.Length < 6) throw new InvalidDataException("Incomplete WATR header");
            var key = Encoding.ASCII.GetString(fields[..4]);
            int count = BitConverter.ToUInt16(fields[4..]);
            if (count > fields.Length - 6) throw new InvalidDataException("Incomplete WATR value");
            var value = fields.Slice(6, count);
            if (key == "DNAM") properties = value;
            if (key == "DATA") legacy = value;
            if (key is "NNAM" or "NAM2" && texture.Length == 0) texture = Encoding.Latin1.GetString(value).TrimEnd('\0');
            fields = fields[(count + 6)..];
        }
        if (properties.IsEmpty) properties = legacy;
        var (near, deep, mirror, distance) = properties.Length switch
        {
            102 => (44, 48, 52, 40),
            186 or 196 or 228 => (40, 44, 48, 36),
            201 => (4, 8, 36, 0),
            _ => (-1, -1, -1, -1)
        };
        if (near < 0) return null;
        static Vector3 Rgb(ReadOnlySpan<byte> c) => new Vector3(c[0], c[1], c[2]) / 255f;
        float range = BitConverter.ToSingle(properties[distance..]);
        if (!float.IsFinite(range) || range <= 0) return null;
        float strength = properties.Length == 196 ? BitConverter.ToSingle(properties[184..]) : .35f;
        if (!float.IsFinite(strength)) return null;
        return new(Rgb(properties[near..]), Rgb(properties[deep..]), Rgb(properties[mirror..]), range, texture, strength);
    }
}

public partial class Atlas
{
    private void WaterSheets(Landscape world, IEnumerable<(int X, int Y)> cells)
    {
        // Read water depth in the same coordinates as LAND, including when the
        // native simulation scales the camera and all terrain from cells to metres.
        var shader = new Shader { Code = """
            shader_type spatial;
            render_mode cull_disabled, depth_draw_always;
            uniform sampler2D scene_depth : hint_depth_texture, repeat_disable, filter_nearest;
            uniform sampler2D wave : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
            uniform vec3 shallow;
            uniform vec3 deep;
            uniform vec3 reflection;
            uniform float visibility;
            uniform float chop;
            varying vec2 location;
            void vertex() {
                location=VERTEX.xz;
            }
            void fragment() {
                float z=textureLod(scene_depth,SCREEN_UV,0.0).r;
                vec4 hit=INV_PROJECTION_MATRIX*vec4(SCREEN_UV*2.0-1.0,z,1.0);
                float depth=max(0.0,VERTEX.z-hit.z/hit.w);
                float density=clamp(depth/visibility,0.0,1.0);
                vec2 a=texture(wave,location*3.07+vec2(.021,.013)*TIME).rg*2.0-1.0;
                vec2 b=texture(wave,location.yx*8.63+vec2(-.012,.032)*TIME).gr*2.0-1.0;
                vec2 gradient=(a+.54*b)*min(1.8,max(chop,0.0))*.19;
                vec3 normal=normalize(mat3(VIEW_MATRIX)*vec3(gradient.x,1.0,gradient.y));
                NORMAL=FRONT_FACING?normal:-normal;
                float grazing=pow(1.0-clamp(dot(normal,VIEW),0.0,1.0),4.0);
                vec3 tint=mix(shallow,deep,smoothstep(0.0,1.0,density));
                ALBEDO=mix(tint,reflection,.075+.47*grazing);
                // Widen the highlight when the water normal varies inside a pixel.
                vec3 dx=dFdx(normal),dy=dFdy(normal);
                ROUGHNESS=clamp(sqrt(.1225+min(.24,dot(dx,dx)+dot(dy,dy))),.35,.62);
                SPECULAR=.19;
                ALPHA=mix(1.0-pow(1.0-density,3.0)*.85,1.0,grazing);
            }
            """ };
        var byType = new Dictionary<uint, List<Vector3>>();
        var unsupported = new HashSet<uint>();
        int count = 0;
        foreach (var key in cells)
        {
            var owner = world.CellForms.ContainsKey(key) ? world : world.Surroundings ?? world;
            if (!owner.WetCells.TryGetValue(key, out var wet) || (wet.Height ?? owner.Water) is not { } y) continue;
            uint type = wet.Type == 0 ? owner.WaterId : wet.Type;
            if (!world.Waters.ContainsKey(type)) { unsupported.Add(type); continue; }
            if (!byType.TryGetValue(type, out var points)) byType[type] = points = [];
            int x = key.X, z = -key.Y;
            var a = new Vector3(x, y, z);
            var b = new Vector3(x + 1, y, z);
            var c = new Vector3(x, y, z - 1);
            var d = new Vector3(x + 1, y, z - 1);
            points.AddRange([a, c, b, b, c, d]);
            count++;
        }
        foreach (var (id, points) in byType)
        {
            var src = world.Waters[id];
            var material = new ShaderMaterial { Shader = shader };
            material.SetShaderParameter("shallow", src.Near);
            material.SetShaderParameter("deep", src.Deep);
            material.SetShaderParameter("reflection", src.Mirror);
            material.SetShaderParameter("visibility", src.Range * mapScale / 4096);
            material.SetShaderParameter("chop", src.Strength);
            if (src.Noise.Length > 0 && library!.Texture(src.Noise) is { } map) material.SetShaderParameter("wave", map);
            var mesh = new ArrayMesh();
            using var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = points.ToArray();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            AddChild(new MeshInstance3D { Mesh = mesh, MaterialOverride = material, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        }
        GD.Print($"Water cells {count} types {byType.Count} unresolved {string.Join(", ", unsupported.Select(id => id.ToString("X8")))}");
    }
}
