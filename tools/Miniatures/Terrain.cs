extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Content;
using System.Text;

public partial class Atlas
{
    // A batch references a small palette of actual textures. Its masks store vertex weights,
    // never a baked screenshot. The renderer interpolates them across the same triangles as
    // physics. Distant cells share textures and mip chains with the active grid.
    private sealed record Patch(int X, int Y, int Q, float[] Heights, byte[]? Colors, byte[]? Normals, Texture2D[] Maps, float[][] Weights);
    private sealed class Batch
    {
        internal readonly List<Texture2D> Palette = [];
        internal readonly List<Patch> Patches = [];
    }
    private readonly Dictionary<int, Shader> blends = [];
    private readonly Dictionary<(int, int), float[]> groundHeights = [];
    private float tiling = 4f;
    private int badNormals;

    private Shader Blend(int count)
    {
        if (blends.TryGetValue(count, out var existing)) return existing;
        var declarations = new StringBuilder("""
            shader_type spatial;
            render_mode cull_back, specular_disabled;
            uniform sampler2D mask_map : filter_nearest, repeat_disable;
            uniform float tiling;
            global uniform vec2 opennv_flight_center;
            varying vec2 land_uv;
            void vertex(){
                land_uv=vec2(VERTEX.x,-VERTEX.z)*32.0*tiling;
                float distance_cells=distance(VERTEX.xz,opennv_flight_center);
                VERTEX.y=mix(VERTEX.y,UV.x,smoothstep(7.0,12.0,distance_cells));
            }
            // Shift neighbouring repeats of the same source map on a triangular
            // lattice. These phases live in world space, so they survive a cell
            // boundary, terrain LOD switch and camera motion without swimming.
            vec2 phase(vec2 site){
                vec3 p=fract(vec3(site.xyx)*vec3(0.1031,0.1030,0.0973));
                p+=dot(p,p.yzx+33.33);
                return fract((p.xx+p.yz)*p.zy);
            }
            vec4 weights(int pack, int row, int lower, vec4 factors){
                ivec2 point=ivec2(lower,row+pack);
                return factors.x*texelFetch(mask_map,point,0)+
                       factors.y*texelFetch(mask_map,point+ivec2(1,0),0)+
                       factors.z*texelFetch(mask_map,point+ivec2(17,0),0)+
                       factors.w*texelFetch(mask_map,point+ivec2(18,0),0);
            }

            """);
        var fragment = new StringBuilder("""
            void fragment() {
                vec3 color=vec3(0.0);
                float total=0.0;
                // Read the original mask at every pixel, even on the reduced
                // mesh. Diagonal choice agrees with Floor and ground contact.
                float patch_no=floor((UV2.y+0.5)/20.0);
                vec2 p=clamp(UV2-vec2(0.0,20.0*patch_no),vec2(0.0),vec2(16.0));
                ivec2 start=ivec2(min(p,vec2(15.0)));
                vec2 f=p-vec2(start);
                float opposite=((start.x+start.y)&1)==0 ? min(f.x,f.y) : max(0.0,f.x+f.y-1.0);
                vec4 factors=vec4(1.0-f.x-f.y+opposite,f.x-opposite,f.y-opposite,opposite);
                int lower=start.x+17*start.y;
                vec2 sample_uv=land_uv;
                vec2 dx=dFdx(sample_uv),dy=dFdy(sample_uv);
                // Keep the unshifted texels at walking distance. During an
                // aerial shot repeated rows of identical texels form a grid.
                float aerial=smoothstep(0.004,0.024,max(length(dx),length(dy)));
                vec2 lattice=vec2(sample_uv.x-0.57735027*sample_uv.y,1.15470054*sample_uv.y);
                vec2 corner=floor(lattice);
                vec2 local=fract(lattice);
                float other=step(1.0,local.x+local.y);
                vec2 pair=mix(local,1.0-local,other);
                vec3 shares=vec3(1.0-pair.x-pair.y,pair);
                shares=shares*shares;
                shares/=dot(shares,vec3(1.0));
                vec2 a=sample_uv+phase(corner+vec2(other));
                vec2 b=sample_uv+phase(corner+vec2(1.0-other,other));
                vec2 c=sample_uv+phase(corner+vec2(other,1.0-other));

            """);
        for (int i = 0; i < count; i++)
        {
            int pack = i / 4;
            if (i % 4 == 0) fragment.AppendLine($"vec4 weights{pack}=weights({pack},int(patch_no)*{(count + 3) / 4},lower,factors);");
            declarations.AppendLine($"uniform sampler2D paint{i} : source_color, filter_linear_mipmap_anisotropic, repeat_enable;");
            string weight = $"weights{pack}.{"rgba"[i % 4]}";
            fragment.AppendLine($$"""
                if ({{weight}} > 0.0) {
                    vec3 base=vec3(0.0);
                    if(aerial<1.0)base=textureGrad(paint{{i}},sample_uv,dx,dy).rgb;
                    if(aerial>0.0) {
                        vec3 spread=textureGrad(paint{{i}},a,dx,dy).rgb*shares.x+
                                    textureGrad(paint{{i}},b,dx,dy).rgb*shares.y+
                                    textureGrad(paint{{i}},c,dx,dy).rgb*shares.z;
                        base=mix(base,spread,aerial);
                    }
                    color+=base*{{weight}};
                    total+={{weight}};
                }
                """);
        }
        return blends[count] = new Shader
        {
            Code = declarations.ToString() + fragment +
            "ALBEDO=color*COLOR.rgb/max(total,0.00001);ROUGHNESS=1.0;}"
        };
    }

    private void PaintTown(Landscape world, Archives archive)
    {
        if (records != null)
        {
            var settings = FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!);
            tiling = FalloutLandscapeMaterialInputs.QuadrantTiling(settings.Number("Landscape", "fLandTextureTilingMult"));
        }
        int applied = 0, missing = 0, batches = 0;
        var absent = new Dictionary<uint, int>();
        var cache = new Dictionary<uint, Texture2D?>();
        Texture2D? Resolve(uint id)
        {
            if (!cache.TryGetValue(id, out var texture))
            {
                var set = world.LandSets.GetValueOrDefault(id, id);
                if (world.Diffuse.TryGetValue(set, out var path)) texture = archive.Texture(path);
                cache.Add(id, texture);
            }
            if (texture != null) return texture;
            absent[id] = 1 + absent.GetValueOrDefault(id);
            missing++;
            return null;
        }
        foreach (var (key, value) in world.Tiles) groundHeights.Add(key, value);
        if (world.Surroundings != null)
            foreach (var (key, value) in world.Surroundings.Tiles) groundHeights.TryAdd(key, value);
        foreach (var block in groundHeights.GroupBy(t => (t.Key.Item1 >> 3, t.Key.Item2 >> 3)))
        {
            var buckets = new List<Batch>();
            foreach (var ((x, y), heights) in block)
            {
                var owner = world.Tiles.ContainsKey((x, y)) ? world : world.Surroundings!;
                if (!owner.BaseLayers.TryGetValue((x, y), out var layers)) continue;
                painted.Add((x, y));
                var tint = owner.VertexColors.GetValueOrDefault((x, y));
                var normals = owner.VertexNormals.GetValueOrDefault((x, y));
                for (int q = 0; q < 4; q++)
                {
                    var basis = Resolve(layers[q]);
                    var list = (owner.Overlays.GetValueOrDefault((x, y)) ?? []).Where(p => p.Quarter == q)
                        .OrderBy(p => p.Order).Select(p => (p.Alpha, Map: Resolve(p.Id))).Where(p => p.Map != null).ToArray();
                    var maps = new List<Texture2D>();
                    var weights = new float[list.Length + 1][];
                    weights[0] = new float[289];
                    if (basis != null) maps.Add(basis);
                    for (int i = 0; i < list.Length; i++)
                    {
                        weights[i + 1] = (float[])list[i].Alpha.Clone();
                        maps.Add(list[i].Map!);
                    }
                    FalloutLandscapeMaterialInputs.NormalizeWeights(weights);
                    if (basis == null) weights = weights[1..];
                    if (maps.Count == 0) continue;
                    applied += list.Length;
                    var unique = maps.Distinct().ToArray();
                    Batch? best = null;
                    int extra = int.MaxValue;
                    foreach (var b in buckets)
                    {
                        int n = unique.Count(m => !b.Palette.Contains(m));
                        if (n < extra && b.Palette.Count + n <= 12) { best = b; extra = n; }
                    }
                    if (best == null) buckets.Add(best = new Batch());
                    foreach (var m in unique) if (!best.Palette.Contains(m)) best.Palette.Add(m);
                    best.Patches.Add(new(x, y, q, heights, tint, normals, [.. maps], weights));
                }
            }
            foreach (var batch in buckets) DrawBatch(batch, block.Key);
            batches += buckets.Count;
        }
        foreach (var item in absent.OrderByDescending(p => p.Value).Take(8))
        {
            uint set = world.LandSets.GetValueOrDefault(item.Key, item.Key);
            GD.Print($"Unresolved LAND layer {item.Key:X8} set {set:X8} map {world.Diffuse.GetValueOrDefault(set)} uses {item.Value}");
        }
        GD.Print($"Ground tiles {painted.Count}, inherited {world.InheritedTiles}, overlays {applied}, unresolved layers {missing}, water {world.Water}, batches {batches}, bad normals {badNormals}, tiling {tiling}");
    }

    private static Color Tint(byte[]? data, int vertex) => data == null ? Colors.White :
        new Color(data[3 * vertex] / 255f, data[3 * vertex + 1] / 255f, data[3 * vertex + 2] / 255f);

    private Vector3 LandNormal(byte[]? normals, float[] heights, int side, int u, int v)
    {
        int k = v * side + u;
        if (normals != null)
        {
            var n = new Vector3(unchecked((sbyte)normals[3 * k]), unchecked((sbyte)normals[3 * k + 2]), -unchecked((sbyte)normals[3 * k + 1]));
            if (n != Vector3.Zero) return n.Normalized();
            badNormals++;
        }
        return new Vector3(heights[u == 0 ? k : k - 1] - heights[u == side - 1 ? k : k + 1], 2f / (side - 1),
            heights[v == side - 1 ? k : k + side] - heights[v == 0 ? k : k - side]).Normalized();
    }

    internal static void Quad(Span<int> result, int lower, int width, bool even)
    {
        int upper = lower + width;
        result[0] = lower;
        result[1] = upper;
        result[2] = even ? upper + 1 : lower + 1;
        result[3] = even ? lower : lower + 1;
        result[4] = even ? upper + 1 : upper;
        result[5] = even ? lower + 1 : upper + 1;
    }

    private sealed record TerrainTile(int X, int Y, int Q, float[] Heights, byte[]? Colors, byte[]? Normals);
    private sealed class TerrainGroup(TerrainTile[] tiles, MeshInstance3D node)
    {
        internal readonly TerrainTile[] Tiles = tiles;
        internal readonly MeshInstance3D Node = node;
        internal bool Detailed;
    }
    private readonly Dictionary<(int X, int Y), List<TerrainGroup>> landBlocks = [];
    private Vector2? lastDetail;
    private long terrainVertices;

    private void DrawBatch(Batch batch, (int X, int Y) block)
    {
        int count = batch.Patches.Count, packs = (batch.Palette.Count + 3) / 4;
        var weights = new byte[count * 289 * packs * 4];
        for (int j = 0; j < count; j++)
        {
            var patch = batch.Patches[j];
            for (int i = 0; i < patch.Maps.Length; i++)
            {
                int slot = batch.Palette.IndexOf(patch.Maps[i]);
                int offset = (j * packs + slot / 4) * 289 * 4 + slot % 4;
                var taps = patch.Weights[i];
                for (int k = 0; k < 289; k++, offset += 4)
                    weights[offset] = (byte)Math.Min(255, weights[offset] + (int)MathF.Round(255 * taps[k]));
            }
        }
        using var image = Image.CreateFromData(289, packs * count, false, Image.Format.Rgba8, weights);
        var material = new ShaderMaterial { Shader = Blend(batch.Palette.Count) };
        material.SetShaderParameter("mask_map", ImageTexture.CreateFromImage(image));
        material.SetShaderParameter("tiling", tiling / 16);
        for (int i = 0; i < batch.Palette.Count; i++) material.SetShaderParameter($"paint{i}", batch.Palette[i]);
        var node = new MeshInstance3D { MaterialOverride = material };
        var group = new TerrainGroup(batch.Patches.Select(p => new TerrainTile(p.X, p.Y, p.Q, p.Heights, p.Colors, p.Normals)).ToArray(), node);
        if (!landBlocks.TryGetValue(block, out var groups)) landBlocks[block] = groups = [];
        groups.Add(group);
        Remesh(group, false);
        AddChild(node);
    }

    private void Remesh(TerrainGroup group, bool detailed)
    {
        var patches = group.Tiles;
        int vertices = 0, triangles = 0;
        foreach (var patch in patches)
        {
            var layout = detailed ? LandGrid.Full : LandGrid.At(patch.X, patch.Y, patch.Q);
            vertices += layout.Samples.Length;
            triangles += layout.Indices.Length;
        }
        var positions = new Vector3[vertices];
        var normals = new Vector3[vertices];
        var colors = new Color[vertices];
        var uv = new Vector2[vertices];
        var mask = new Vector2[vertices];
        var indices = new int[triangles];
        int vertex = 0, index = 0;
        for (int j = 0; j < patches.Length; j++)
        {
            var patch = patches[j];
            var far = LandGrid.At(patch.X, patch.Y, patch.Q);
            var layout = detailed ? LandGrid.Full : far;
            int ox = patch.Q % 2 * 16, oy = patch.Q / 2 * 16;
            foreach (int n in layout.Indices) indices[index++] = n + vertex;
            foreach (int sample in layout.Samples)
            {
                int a = sample % 17, b = sample / 17;
                int u = a + ox, v = b + oy, k = v * 33 + u;
                float h = patch.Heights[k];
                positions[vertex] = new(patch.X + u / 32f, h, -patch.Y - v / 32f);
                colors[vertex] = Tint(patch.Colors, k);
                normals[vertex] = LandNormal(patch.Normals, patch.Heights, 33, u, v);
                uv[vertex] = new(detailed ? far.Height(sample, patch.Heights, oy * 33 + ox) : h, 0);
                mask[vertex] = new(a, b + 20 * j);
                vertex++;
            }
        }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = positions;
        arrays[(int)Mesh.ArrayType.Normal] = normals;
        arrays[(int)Mesh.ArrayType.Color] = colors;
        arrays[(int)Mesh.ArrayType.TexUV] = uv;
        arrays[(int)Mesh.ArrayType.TexUV2] = mask;
        arrays[(int)Mesh.ArrayType.Index] = indices;
        var surface = new ArrayMesh();
        surface.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        var old = group.Node.Mesh;
        if (old is ArrayMesh previous) terrainVertices -= previous.SurfaceGetArrayLen(0);
        group.Node.Mesh = surface;
        group.Detailed = detailed;
        terrainVertices += vertices;
        old?.Dispose();
    }

    private void CenterTerrain(Vector2 center)
    {
        if (landBlocks.Count == 0) return;
        RenderingServer.GlobalShaderParameterSet("opennv_flight_center", new Vector2(center.X, -center.Y));
        if (lastDetail.HasValue && lastDetail.Value.DistanceSquaredTo(center) < .5f) return;
        bool first = !lastDetail.HasValue;
        lastDetail = center;
        foreach (var (block, groups) in landBlocks)
        {
            var lower = new Vector2(block.X * 8, block.Y * 8);
            float distance = center.DistanceSquaredTo(center.Clamp(lower, lower + Vector2.One * 8));
            bool near = groups[0].Detailed ? distance < 16 * 16 : distance < 14 * 14;
            if (near == groups[0].Detailed) continue;
            foreach (var g in groups) Remesh(g, near);
        }
        if (first) GD.Print($"Terrain vertices {terrainVertices} full grid {painted.Count * 4L * 289}, blocks {landBlocks.Count}");
    }

    private void AddGroundContact(Vector2I cell, Node3D chunk)
    {
        if (population == null || !groundHeights.TryGetValue((cell.X, cell.Y), out var heights)) return;
        var triangles = new Vector3[32 * 32 * 6];
        Span<int> corners = stackalloc int[6];
        int cursor = 0;
        for (int v = 0; v < 32; v++)
            for (int u = 0; u < 32; u++)
            {
                Quad(corners, v * 33 + u, 33, ((u + v) & 1) == 0);
                foreach (int k in corners) triangles[cursor++] = new Vector3(k % 33 / 32f, heights[k], -(k / 33) / 32f) * mapScale;
            }
        var ground = new StaticBody3D { TopLevel = true, Position = new Vector3(cell.X, 0, -cell.Y) * mapScale };
        ground.AddChild(new CollisionShape3D { Shape = new ConcavePolygonShape3D { Data = triangles } });
        chunk.AddChild(ground);
    }
}
