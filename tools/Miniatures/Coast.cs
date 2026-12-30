using Godot;
using System.Runtime.InteropServices;

// Water is measured against the rendered depth. In the tabletop view a distance
// field around dry LAND defines the edge of the sea and the cut face of the map.
internal sealed class Coast
{
    private const int Density = 14;
    private const int Padding = 5;
    private const float Edge = 1.72f;
    private readonly int width, height;
    private readonly Vector2 origin;
    private readonly float[] field;
    private readonly ImageTexture mask;
    private readonly Vector2 size;
    private readonly bool onBoard;
    private readonly float water;
    public Vector3 Center => new(origin.X + size.X / 2, water, origin.Y + size.Y / 2);
    public Vector2 MapSpan => size - Vector2.One * 2 * (Padding - Edge);

    public Coast(Landscape map, bool bound)
    {
        water = map.Water ?? 0;
        onBoard = bound;
        var keys = map.Tiles.Keys;
        int left = keys.Min(p => p.X) - Padding, top = -keys.Max(p => p.Y) - 1 - Padding;
        origin = new(left, top);
        width = (keys.Max(p => p.X) + 1 + Padding - left) * Density + 1;
        height = (-keys.Min(p => p.Y) + Padding - top) * Density + 1;
        size = new Vector2(width, height) / Density;
        field = new float[checked(width * height)];
        Array.Fill(field, Padding * 2);
        int n = map.Side - 1;
        foreach (var ((x, y), land) in map.Tiles)
            for (int v = 0; v <= n; v++)
                for (int u = 0; u <= n; u++)
                {
                    if (land[v * map.Side + u] < water) continue;
                    int a = (x - left) * Density + Mathf.RoundToInt(u * Density / (float)n);
                    int b = (-y - top) * Density - Mathf.RoundToInt(v * Density / (float)n);
                    field[b * width + a] = 0;
                }
        for (int pass = 0; pass < 2; pass++)
        {
            int dir = pass == 0 ? 1 : -1;
            for (int row = 1; row < height - 1; row++)
                for (int col = 1; col < width - 1; col++)
                {
                    int x = pass == 0 ? col : width - col - 1, y = pass == 0 ? row : height - row - 1, k = y * width + x;
                    int above = k - width * dir;
                    float near = Math.Min(field[k - dir], field[above]) + 1f / Density;
                    float diag = Math.Min(field[above - 1], field[above + 1]) + Mathf.Sqrt(2) / Density;
                    field[k] = Math.Min(field[k], Math.Min(near, diag));
                }
        }
        using var image = Image.CreateFromData(width, height, false, Image.Format.Rf, MemoryMarshal.AsBytes(field.AsSpan()).ToArray());
        mask = ImageTexture.CreateFromImage(image);
    }

    internal const string MapUniforms = """
        uniform sampler2D coast : filter_linear, repeat_disable;
        uniform bool tabletop;
        uniform vec4 coast_uv;
        uniform float edge;
        varying vec2 location;
        float from_land(vec2 point) { return texture(coast, (point-coast_uv.xy)*coast_uv.zw).r; }
        void vertex() { location=VERTEX.xz; }

        """;
    internal void Bind(ShaderMaterial shader)
    {
        shader.SetShaderParameter("coast", mask);
        shader.SetShaderParameter("tabletop", onBoard);
        shader.SetShaderParameter("edge", Edge);
        shader.SetShaderParameter("coast_uv", new Vector4(origin.X - .5f / Density, origin.Y - .5f / Density, 1 / size.X, 1 / size.Y));
    }

    internal void AddWater(Node3D parent)
    {
        var material = new ShaderMaterial { Shader = new Shader { Code = """
            shader_type spatial;
            render_mode unshaded,cull_disabled,depth_draw_always;
            uniform sampler2D depth_buffer : hint_depth_texture, repeat_disable, filter_nearest;
            uniform float scale;
            """ + "\n" + MapUniforms + """
            void fragment() {
                float d = from_land(location);
                if(tabletop && d>edge) discard;
                float z = textureLod(depth_buffer, SCREEN_UV, 0.0).r;
                vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV*2.0-1.0,z,1.0);
                float depth=max(0.0,(VERTEX.z-p.z/p.w)/scale);
                float shoal=exp(-31.0*depth);
                float ripple=0.005*sin(location.x*133.0+sin(location.y*75.0))*sin(location.y*114.0);
                ALBEDO=mix(vec3(0.050,0.147,0.235),vec3(0.145,0.30,0.315),shoal)+ripple*shoal;
                ALPHA=1.0-0.88*exp(-44.0*depth);
            }
            """ } };
        Bind(material);
        material.SetShaderParameter("scale", parent.Scale.X);
        parent.AddChild(new MeshInstance3D { Mesh = new PlaneMesh { Size = size, CenterOffset = Center }, MaterialOverride = material });
        if (!onBoard) return;
        var shade = new ShaderMaterial { Shader = new Shader { Code = """
            shader_type spatial;
            render_mode unshaded,cull_disabled;
            """ + "\n" + MapUniforms + """
            void fragment(){
                float d=from_land(location-vec2(0.32,0.17));
                float shadow=1.0-smoothstep(edge-0.32,edge+0.84,d);
                ALBEDO=mix(vec3(0.87,0.825,0.738),vec3(0.32,0.25,0.185),shadow);
            }
            """ } };
        Bind(shade);
        parent.AddChild(new MeshInstance3D { Mesh = new PlaneMesh { Size = size, CenterOffset = Center - Vector3.Up * .78f }, MaterialOverride = shade });
        AddRim(parent);
    }

    private void AddRim(Node3D parent)
    {
        using var rim = new SurfaceTool();
        rim.Begin(Mesh.PrimitiveType.Triangles);
        var hits = new Vector3[4];
        int[] offsets = [0, 1, width + 1, width, 0];
        Vector2[] dirs = [Vector2.Zero, Vector2.Right, Vector2.One, Vector2.Down, Vector2.Zero];
        for (int y = 0; y < height - 1; y++)
            for (int x = 0; x < width - 1; x++)
            {
                int count = 0, k = y * width + x;
                for (int side = 0; side < 4; side++)
                {
                    float a = field[k + offsets[side]], b = field[k + offsets[side + 1]];
                    if ((a < Edge) == (b < Edge)) continue;
                    var p = origin + (new Vector2(x, y) + dirs[side].Lerp(dirs[side + 1], (Edge - a) / (b - a))) / Density;
                    hits[count++] = new(p.X, water, p.Y);
                }
                for (int i = 0; i < count; i += 2)
                {
                    Vector3 a = hits[i], b = hits[i + 1], down = Vector3.Down * .78f;
                    if (a.IsEqualApprox(b)) continue;
                    rim.AddVertex(a); rim.AddVertex(b); rim.AddVertex(a + down);
                    rim.AddVertex(a + down); rim.AddVertex(b); rim.AddVertex(b + down);
                }
            }
        rim.GenerateNormals();
        var veneer = new ShaderMaterial { Shader = new Shader { Code = """
            shader_type spatial;
            render_mode cull_disabled,unshaded;
            varying vec3 p;
            void vertex(){p=VERTEX;}
            void fragment(){
                float grain=0.035*sin(76.0*p.y+1.3*sin(1.5*p.x+0.8*p.z)+sin(5.0*p.x-3.0*p.z));
                vec3 wood=mix(vec3(0.16,0.065,0.021),vec3(0.60,0.34,0.127),smoothstep(-0.78,0.0,p.y));
                ALBEDO=mix(wood+grain,vec3(0.034,0.084,0.12),smoothstep(-0.08,-0.03,p.y));
            }
            """ } };
        parent.AddChild(new MeshInstance3D { Mesh = rim.Commit(), MaterialOverride = veneer });
    }
}
