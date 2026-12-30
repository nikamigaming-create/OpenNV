using Godot;

public partial class Atlas
{
    private Camera3D camera = null!;
    private Label caption = null!;
    private Vector3 center, focus;
    private float extent, seconds, yaw, zoom = 1;
    private bool paused, ready;

    private readonly HashSet<(int, int)> painted = new();

    private void PaintGround(Landscape world, MorrowindArt art, (float X, float Y) point)
    {
        var surfaces = new Dictionary<(int, int, int, int), SurfaceTool>();
        var shader = new Shader { Code = """
            shader_type spatial;
            uniform sampler2D sw : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
            uniform sampler2D se : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
            uniform sampler2D nw : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
            uniform sampler2D ne : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
            void fragment() {
                vec2 w = smoothstep(vec2(0.12),vec2(0.88),UV2);
                ALBEDO = mix(mix(texture(sw,UV).rgb,texture(se,UV).rgb,w.x),
                             mix(texture(nw,UV).rgb,texture(ne,UV).rgb,w.x), w.y);
                ROUGHNESS = 1.0;
            }
            """ };
        Texture2D Resolve(int id) => art.Texture(id == 0 ? "_land_default.dds" : world.Ground[id]) ?? throw new InvalidDataException($"Missing terrain texture {id}");
        foreach (var ((x, y), ids) in world.Paint)
        {
            int stride = stops.Any(stop => Math.Abs(x + .5f - stop.Value.X) <= 3 && Math.Abs(y + .5f - stop.Value.Y) <= 3) ? 1 : 4;
            var heights = world.Tiles[(x, y)];
            painted.Add((x, y));
            for (int j = 0; j < 64; j += stride)
                for (int i = 0; i < 64; i += stride)
                {
                    // VTEX groups 16x16 samples into sixteen 4x4 blocks.
                    int Sample(int a, int b)
                    {
                        if (!world.Paint.TryGetValue((x + (a >> 4), y + (b >> 4)), out var tile)) return 0;
                        a &= 15;
                        b &= 15;
                        return tile[(b / 4 * 4 + a / 4) * 16 + b % 4 * 4 + a % 4];
                    }
                    int left = (i - 2) >> 2, bottom = (j - 2) >> 2;
                    int first = Sample(i / 4, j / 4);
                    var id = stride == 1 ? (Sample(left, bottom), Sample(left + 1, bottom), Sample(left, bottom + 1), Sample(left + 1, bottom + 1))
                        : (first, first, first, first);
                    if (!surfaces.TryGetValue(id, out var surface))
                    {
                        surfaces[id] = surface = new SurfaceTool();
                        surface.Begin(Mesh.PrimitiveType.Triangles);
                        var material = new ShaderMaterial { Shader = shader };
                        material.SetShaderParameter("sw", Resolve(id.Item1));
                        material.SetShaderParameter("se", Resolve(id.Item2));
                        material.SetShaderParameter("nw", Resolve(id.Item3));
                        material.SetShaderParameter("ne", Resolve(id.Item4));
                        surface.SetMaterial(material);
                    }
                    void Vertex(int u, int v)
                    {
                        surface.SetUV(new Vector2(u, -v) / 4);
                        surface.SetUV2(new Vector2(u - 2 - left * 4, v - 2 - bottom * 4) / 4);
                        surface.AddVertex(new(x + u / 64f, heights[v * 65 + u], -y - v / 64f));
                    }
                    Vertex(i, j);
                    Vertex(i, j + stride);
                    Vertex(i + stride, j);
                    Vertex(i + stride, j);
                    Vertex(i, j + stride);
                    Vertex(i + stride, j + stride);
                }
        }
        foreach (var surface in surfaces.Values)
        {
            surface.GenerateNormals();
            surface.Index();
            AddChild(new MeshInstance3D { Mesh = surface.Commit() });
            surface.Dispose();
        }
    }

    private void Build(Landscape world, string title, (float X, float Y) target)
    {
        var terrain = world.Surroundings?.Tiles.Count > world.Tiles.Count
            ? new Dictionary<(int X, int Y), float[]>(world.Surroundings.Tiles) : world.Tiles;
        if (terrain != world.Tiles)
            foreach (var (key, data) in world.Tiles) terrain[key] = data;
        float left = terrain.Keys.Min(p => p.X), right = terrain.Keys.Max(p => p.X) + 1;
        float south = terrain.Keys.Min(p => p.Y), north = terrain.Keys.Max(p => p.Y) + 1;
        extent = Math.Max(right - left, north - south);
        center = new((right + left) / 2, 0, -(north + south) / 2);
        focus = new(target.X, 0, -target.Y);
        int side = world.Side, last = side - 1;
        int tx = Mathf.FloorToInt(target.X), ty = Mathf.FloorToInt(target.Y);
        if (world.Tiles.TryGetValue((tx, ty), out var tile))
            focus.Y = tile[Mathf.RoundToInt((target.Y - ty) * last) * side + Mathf.RoundToInt((target.X - tx) * last)];
        else throw new InvalidDataException($"No terrain at {title}");
        if (side == 65) focus.Y = Math.Max(0, focus.Y);

        var vertices = new List<Vector3>();
        var normals = new List<Vector3>();
        var colors = new List<Color>();
        var triangles = new List<int>();
        var material = new StandardMaterial3D { VertexColorUseAsAlbedo = true, Roughness = 1 };
        void Flush()
        {
            if (vertices.Count == 0) return;
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = vertices.ToArray();
            arrays[(int)Mesh.ArrayType.Normal] = normals.ToArray();
            arrays[(int)Mesh.ArrayType.Color] = colors.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = triangles.ToArray();
            var mesh = new ArrayMesh();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            AddChild(new MeshInstance3D { Mesh = mesh, MaterialOverride = material });
            vertices.Clear();
            colors.Clear();
            normals.Clear();
            triangles.Clear();
        }
        var sand = new Color("bfa67e");
        var grass = new Color("81805b");
        var rock = new Color("76665a");
        foreach (var ((x, y), h) in terrain)
        {
            if (painted.Contains((x, y))) continue;
            int step = Math.Max(Math.Abs(x - tx), Math.Abs(y - ty)) <= 3 ? 1 : side == 65 ? 2 : 4;
            int width = last / step + 1;
            for (int j = 0; j <= last; j += step)
                for (int i = 0; i <= last; i += step)
                {
                    int k = j * side + i;
                    int a = vertices.Count;
                    vertices.Add(new(x + (float)i / last, h[k], -y - (float)j / last));
                    var normal = new Vector3(h[i == 0 ? k : k - 1] - h[i == last ? k : k + 1], 2f / last,
                        h[j == last ? k : k + side] - h[j == 0 ? k : k - side]).Normalized();
                    normals.Add(normal);
                    var color = sand.Lerp(grass, Mathf.SmoothStep(.01f, .16f, h[k]));
                    color = color.Lerp(rock, Mathf.Clamp(3 * (1 - normal.Y) + h[k] * .45f, 0, 1));
                    colors.Add(color);
                    if (i == last || j == last) continue;
                    triangles.Add(a);
                    triangles.Add(a + width);
                    triangles.Add(a + 1);
                    triangles.Add(a + 1);
                    triangles.Add(a + width);
                    triangles.Add(a + width + 1);
                }
            if (vertices.Count > 200000) Flush();
        }
        Flush();
        if (side == 65 || world.Water.HasValue && world.Water > -10 && world.Water < 10)
            AddChild(new MeshInstance3D
            {
                Position = center + Vector3.Up * (world.Water ?? 0),
                Mesh = new PlaneMesh { Size = new(right - left, north - south) },
                MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("284e61"), Roughness = .6f }
            });
        AddChild(new WorldEnvironment
        {
            Environment = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Sky,
                Sky = new Sky
                {
                    SkyMaterial = new ProceduralSkyMaterial
                    {
                        SkyTopColor = new Color("527698"),
                        SkyHorizonColor = new Color("ded3ba"),
                        GroundHorizonColor = new Color("ded3ba"),
                        GroundBottomColor = new Color("b7a993"),
                        SunAngleMax = 0
                    }
                },
                AmbientLightSource = Godot.Environment.AmbientSource.Color,
                AmbientLightColor = new Color("e0edff"),
                AmbientLightEnergy = .58f
            }
        });
        AddChild(new DirectionalLight3D
        {
            RotationDegrees = new(-48, -32, 0),
            LightColor = new Color("ffedcc"),
            LightEnergy = .89f,
            ShadowEnabled = true,
            DirectionalShadowMaxDistance = 12 * mapScale,
            ShadowBias = .12f,
            ShadowNormalBias = 1.3f
        });
        camera = new() { Fov = 19, Near = .01f, Far = 3000 };
        caption = new() { Position = new(42, 30) };
        AddChild(camera);
        string display = System.Text.RegularExpressions.Regex.Replace(title, "(MapMarker(Ref)?|World|Ext)$", "");
        caption.Text = System.Text.RegularExpressions.Regex.Replace(display, "(?<=[a-z])(?=[A-Z])", " ").ToUpperInvariant();
        caption.AddThemeFontSizeOverride("font_size", 28);
        caption.AddThemeColorOverride("font_shadow_color", Colors.Black);
        caption.AddThemeConstantOverride("shadow_offset_y", 2);
        AddChild(caption);
        ready = true;
        Frame();
    }

    private void Frame()
    {
        float u = Mathf.SmoothStep(1, 10, seconds);
        float angle = yaw + seconds * .056f - 2.18f;
        float pitch = Mathf.Lerp(1.23f, .88f, u);
        float distance = Mathf.Exp(Mathf.Lerp(Mathf.Log(extent * 4.4f), Mathf.Log(4.7f), u)) * zoom;
        var aim = center.Lerp(focus, 1 - (1 - u) * (1 - u) * (1 - u));
        var direction = new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle)) * Mathf.Cos(pitch) + Vector3.Up * Mathf.Sin(pitch);
        camera.Near = distance * .1f * mapScale;
        camera.Far = (distance + Mathf.Lerp(extent * 2, 20, u) + 10) * mapScale;
        camera.LookAtFromPosition((aim + distance * direction) * mapScale, aim * mapScale);
        caption.Modulate = new Color(1, 1, 1, Mathf.SmoothStep(6, 9, seconds));
    }

    public override void _Process(double delta)
    {
        if (!ready || menu.Visible || testing) return;
        if (observing) { Observe((float)delta); return; }
        UpdateStatus(delta);
        if (subject != null || watchingIsland >= 0) { Follow(); return; }
        if (roaming) { Fly(delta); return; }
        if (!paused) seconds += (float)Math.Min(delta, .1);
        Frame();
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (!ready || menu.Visible) return;
        if (e is InputEventKey { Pressed: true, Echo: false } key)
        {

            if (key.Keycode == Key.T && clock != null) { clock.AdvanceFastTravel(1); return; }
            if (key.Keycode == Key.O) { BeginObservation([]); return; }
            if (observing) { observing = false; camera.Attributes = null; caption.Visible = true; EndFollow(); }
            if (key.Keycode == Key.N) { CycleResident(); return; }
            if ((subject != null || watchingIsland >= 0) && key.Keycode == Key.Escape) { EndFollow(); return; }
            if (key.Keycode is Key.F or Key.R or Key.End) EndFollow();
            if (key.Keycode == Key.F) SetRoaming(!roaming);
            if (key.Keycode is Key.End or Key.R) SetRoaming(false);
            if (key.Keycode == Key.Escape && roaming) { SetRoaming(false); return; }
            if (key.Keycode == Key.Space) paused = !paused;
            if (key.Keycode == Key.R) { seconds = yaw = 0; zoom = 1; paused = false; }
            if (key.Keycode == Key.End) seconds = 10;
            if (key.Keycode == Key.H) caption.Visible = !caption.Visible;
            if (key.Keycode == Key.Escape) GetTree().Quit();
        }
        if (roaming)
        {
            if (e is InputEventMouseMotion motion)
            {
                var angles = camera.Rotation;
                camera.Rotation = new(Mathf.Clamp(angles.X - motion.Relative.Y * .002f, -1.55f, 1.55f),
                    angles.Y - motion.Relative.X * .002f, 0);
            }
            if (e is InputEventMouseButton { Pressed: true } wheel)
            {
                if (wheel.ButtonIndex == MouseButton.WheelUp) speed = Math.Min(16, speed * 1.25f);
                if (wheel.ButtonIndex == MouseButton.WheelDown) speed = Math.Max(.04f, speed / 1.25f);
            }
            return;
        }
        if (e is InputEventMouseMotion { ButtonMask: MouseButtonMask.Left } move) yaw -= move.Relative.X * .005f;
        if (e is InputEventMouseButton { Pressed: true } mouse)
        {
            if (mouse.ButtonIndex == MouseButton.WheelUp) zoom = Math.Max(.3f, zoom * .88f);
            if (mouse.ButtonIndex == MouseButton.WheelDown) zoom = Math.Min(2, zoom / .88f);
        }
    }
}
