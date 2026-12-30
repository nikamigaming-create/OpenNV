using Godot;

public partial class Atlas
{
    private readonly Dictionary<int, Shader> blends = [];

    private Shader Blend(int count)
    {
        if (blends.TryGetValue(count, out var shader)) return shader;
        string declarations = "shader_type spatial;\n";
        string body = "vec3 c = texture(base_map, UV).rgb;\n";
        for (int i = 0; i < count; i++)
        {
            if (i % 4 == 0) declarations += $"uniform sampler2D weights{i / 4} : filter_linear, repeat_disable;\n";
            declarations += $"uniform sampler2D paint{i} : source_color, filter_linear_mipmap_anisotropic, repeat_enable;\n";
            body += $"c = mix(c, texture(paint{i}, UV).rgb, texture(weights{i / 4}, UV2).{"rgba"[i % 4]});\n";
        }
        return blends[count] = new Shader
        {
            Code = declarations +
            "uniform sampler2D base_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;\nvoid fragment(){\n" +
            body + "ALBEDO = c; ROUGHNESS = 1.0; }"
        };
    }

    private void PaintTown(Landscape world, Archives archive, (float X, float Y) target)
    {
        int applied = 0, missing = 0;
        Texture2D? Resolve(uint id)
        {
            var set = world.LandSets.GetValueOrDefault(id, id);
            if (world.Diffuse.TryGetValue(set, out var path) && archive.Texture(path) is { } texture) return texture;
            missing++;
            return null;
        }
        var terrain = new Dictionary<(int X, int Y), float[]>(world.Tiles);
        if (world.Surroundings != null)
            foreach (var (key, value) in world.Surroundings.Tiles)
                if (Math.Abs(key.X - target.X) < 5 && Math.Abs(key.Y - target.Y) < 5) terrain.TryAdd(key, value);
        foreach (var ((x, y), heights) in terrain)
        {
            var owner = world.Tiles.ContainsKey((x, y)) ? world : world.Surroundings!;
            if (Math.Abs(x + .5f - target.X) > 4 || Math.Abs(y + .5f - target.Y) > 4 ||
                !owner.BaseLayers.TryGetValue((x, y), out var layers)) continue;
            if (!painted.Add((x, y))) continue;
            var mesh = new ArrayMesh();
            for (int q = 0; q < 4; q++)
            {
                var list = (owner.Overlays.GetValueOrDefault((x, y)) ?? []).Where(p => p.Quarter == q)
                    .OrderBy(p => p.Order).Select(p => (p.Alpha, Map: Resolve(p.Id))).Where(p => p.Map != null).ToList();
                var background = Resolve(layers[q]);
                Material material = new StandardMaterial3D { AlbedoColor = new Color("84775c") };
                if (list.Count > 11) throw new InvalidDataException("Too many LAND textures for GL");
                if (background != null || list.Count > 0)
                {
                    var shader = new ShaderMaterial { Shader = Blend(list.Count) };
                    if (background != null) shader.SetShaderParameter("base_map", background);
                    else
                    {
                        using var blank = Image.CreateEmpty(1, 1, false, Image.Format.Rgb8);
                        blank.Fill(new Color("84775c"));
                        shader.SetShaderParameter("base_map", ImageTexture.CreateFromImage(blank));
                    }
                    for (int i = 0; i < list.Count; i += 4)
                    {
                        var bytes = new byte[289 * 4];
                        for (int j = i; j < Math.Min(i + 4, list.Count); j++)
                        {
                            shader.SetShaderParameter($"paint{j}", list[j].Map!);
                            for (int k = 0; k < 289; k++) bytes[k * 4 + j - i] = (byte)MathF.Round(255 * list[j].Alpha[k]);
                        }
                        using var mask = Image.CreateFromData(17, 17, false, Image.Format.Rgba8, bytes);
                        shader.SetShaderParameter($"weights{i / 4}", ImageTexture.CreateFromImage(mask));
                    }
                    material = shader;
                    applied += list.Count;
                }
                using var surface = new SurfaceTool();
                surface.Begin(Mesh.PrimitiveType.Triangles);
                surface.SetMaterial(material);
                for (int b = 0; b <= 16; b++)
                    for (int a = 0; a <= 16; a++)
                    {
                        int u = a + q % 2 * 16, v = b + q / 2 * 16, k = v * 33 + u;
                        surface.SetUV(new Vector2(u, -v) / 4);
                        surface.SetUV2(new Vector2(a + .5f, b + .5f) / 17);
                        surface.SetNormal(new Vector3(heights[u == 0 ? k : k - 1] - heights[u == 32 ? k : k + 1], 2f / 32,
                            heights[v == 32 ? k : k + 33] - heights[v == 0 ? k : k - 33]).Normalized());
                        surface.AddVertex(new(x + u / 32f, heights[k], -y - v / 32f));
                        if (a == 16 || b == 16) continue;
                        int n = b * 17 + a;
                        surface.AddIndex(n); surface.AddIndex(n + 17); surface.AddIndex(n + 1);
                        surface.AddIndex(n + 1); surface.AddIndex(n + 17); surface.AddIndex(n + 18);
                    }
                surface.Commit(mesh);
            }
            var ground = new MeshInstance3D { Mesh = mesh };
            AddChild(ground);
            if (population != null) ground.CreateTrimeshCollision();
        }
        GD.Print($"Ground tiles {painted.Count}, overlays {applied}, unresolved layers {missing}, water {world.Water}");
    }
}
