using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Closed joined wall surfaces from source hex occupancy; no placed wall columns.</summary>
internal static class ClassicHexBlockout
{
    private static readonly Vector2I[] CornerOffsets = [new(2, 0), new(1, 1), new(-1, 1), new(-2, 0), new(-1, -1), new(1, -1)];

    internal static MeshInstance3D Build(IReadOnlyDictionary<int, float> walls, Color stone, ClassicWallShape? shape = null, Material? material = null,
        MeshInstance3D? canopy = null)
    {
        var points = new Dictionary<Vector2I, float>();
        var edgeCounts = new Dictionary<(Vector2I, Vector2I), int>();
        Vector2I Corner(int tile, int index)
        {
            var hex = Fo1HexMath.Coordinate(tile);
            return new Vector2I(hex.X * -3, hex.Y * 2 - (hex.X & 1)) + CornerOffsets[index];
        }
        static (Vector2I, Vector2I) Edge(Vector2I a, Vector2I b) => a.X < b.X || a.X == b.X && a.Y < b.Y ? (a, b) : (b, a);
        foreach (var (tile, height) in walls)
            for (var index = 0; index < 6; index++)
            {
                var a = Corner(tile, index);
                var b = Corner(tile, (index + 1) % 6);
                points[a] = Math.Max(points.GetValueOrDefault(a), height);
                var edge = Edge(a, b);
                edgeCounts[edge] = edgeCounts.GetValueOrDefault(edge) + 1;
            }
        var keys = points.Keys.ToArray();
        var lookup = keys.Select((key, index) => (key, index)).ToDictionary(row => row.key, row => row.index);
        var original = keys.Select(key => new Vector2(key.X / (2f * MathF.Sqrt(3)), key.Y / 2f)).ToArray();
        var smooth = original.ToArray();
        var adjacency = Enumerable.Range(0, keys.Length).Select(_ => new HashSet<int>()).ToArray();
        var boundary = Enumerable.Range(0, keys.Length).Select(_ => new HashSet<int>()).ToArray();
        foreach (var (edge, count) in edgeCounts)
        {
            var a = lookup[edge.Item1];
            var b = lookup[edge.Item2];
            adjacency[a].Add(b);
            adjacency[b].Add(a);
            if (count == 1)
            {
                boundary[a].Add(b);
                boundary[b].Add(a);
            }
        }
        // Accumulate actual outward face normals. The mean of neighboring
        // hex corners points the wrong way in a concave joint.
        var facings = new Vector2[keys.Length];
        foreach (var tile in walls.Keys)
            for (var index = 0; index < 6; index++)
            {
                var a = Corner(tile, index);
                var b = Corner(tile, (index + 1) % 6);
                if (edgeCounts[Edge(a, b)] != 1) continue;
                var edge = original[lookup[b]] - original[lookup[a]];
                var face = new Vector2(edge.Y, -edge.X).Normalized();
                facings[lookup[a]] += face;
                facings[lookup[b]] += face;
            }
        var heights = keys.Select(key => points[key]).ToArray();
        if (shape is not null)
            for (var pass = 0; pass < shape.SmoothPasses; pass++)
            {
                var next = smooth.ToArray();
                var nextHeight = heights.ToArray();
                for (var index = 0; index < keys.Length; index++)
                {
                    if (boundary[index].Count == 2)
                    {
                        var average = boundary[index].Aggregate(Vector2.Zero, (sum, neighbor) => sum + smooth[neighbor]) / 2;
                        next[index] = smooth[index].Lerp(average, shape.SmoothStrength);
                        // The construction field still bounds the visible edge.
                        next[index] = original[index] + (next[index] - original[index]).LimitLength(0.22f);
                    }
                    if (adjacency[index].Count > 0)
                        nextHeight[index] = Mathf.Lerp(heights[index], adjacency[index].Average(neighbor => heights[neighbor]), shape.SmoothStrength);
                }
                smooth = next;
                heights = nextHeight;
            }
        var levels = shape?.Layers ?? 2;
        if (levels < 2) throw new InvalidDataException("Wall shell requires ground and cap levels.");
        var vertices = new Vector3[keys.Length * levels];
        for (var index = 0; index < keys.Length; index++)
        {
            var position = original[index];
            var outward = facings[index].Normalized();
            var vein = MathF.Sin(2.7f * position.X - 1.6f * position.Y);
            for (var level = 0; level < levels; level++)
            {
                var fraction = level / (float)(levels - 1);
                var planar = position.Lerp(smooth[index], Math.Min(1, fraction * 4));
                var noise = shape is null ? 0 : MathF.Sin((position.X + position.Y * 0.73f) / shape.NoiseWavelength * Mathf.Tau);
                if (shape is not null)
                {
                    var crease = MathF.Sin(fraction * 18f + vein + 0.5f * noise);
                    var band = MathF.Cos(fraction * 31f + noise - vein);
                    var foot = Mathf.Pow(1 - fraction, 6);
                    var ledge = Mathf.Pow(fraction, 5);
                    planar += outward * shape.BulgeMeters * (foot + .65f * ledge + .35f * noise + .46f * crease + .22f * band);
                }
                var height = heights[index] + (shape?.HeightNoiseMeters ?? 0) * (.69f * noise + .31f * vein);
                vertices[index * levels + level] = new(planar.X, Mathf.Lerp(-0.08f, height, fraction), planar.Y);
            }
        }
        var triangles = new List<int>();
        var rim = new List<(Vector3 A, Vector3 B)>();
        void Triangle(int a, int b, int c)
        {
            triangles.Add(a);
            triangles.Add(b);
            triangles.Add(c);
        }
        foreach (var tile in walls.Keys)
        {
            var corners = Enumerable.Range(0, 6).Select(index => lookup[Corner(tile, index)] * levels).ToArray();
            for (var index = 1; index < 5; index++)
            {
                Triangle(corners[0] + levels - 1, corners[index] + levels - 1, corners[index + 1] + levels - 1);
                Triangle(corners[0], corners[index + 1], corners[index]);
            }
            for (var index = 0; index < 6; index++)
            {
                if (edgeCounts[Edge(Corner(tile, index), Corner(tile, (index + 1) % 6))] != 1) continue;
                var a = corners[index];
                var b = corners[(index + 1) % 6];
                if (canopy is not null) rim.Add((vertices[a + levels - 1], vertices[b + levels - 1]));
                for (var level = 0; level < levels - 1; level++)
                {
                    Triangle(a + level, b + level + 1, a + level + 1);
                    Triangle(a + level, b + level, b + level + 1);
                }
            }
        }
        var normals = new Vector3[vertices.Length];
        for (var index = 0; index < triangles.Count; index += 3)
        {
            var a = triangles[index];
            var b = triangles[index + 1];
            var c = triangles[index + 2];
            var normal = (vertices[c] - vertices[a]).Cross(vertices[b] - vertices[a]);
            normals[a] += normal;
            normals[b] += normal;
            normals[c] += normal;
        }
        for (var index = 0; index < normals.Length; index++) normals[index] = normals[index].Normalized();
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices;
        arrays[(int)Mesh.ArrayType.Normal] = normals;
        arrays[(int)Mesh.ArrayType.Index] = triangles.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        if (triangles.Count > 0) mesh.AddTriangles(arrays);
        material ??= NativeHold.Keep(new StandardMaterial3D { AlbedoColor = stone, Roughness = 0.96f, CullMode = BaseMaterial3D.CullModeEnum.Back });
        var result = new MeshInstance3D { Name = "SourceJoinedWallBlockout", Mesh = mesh, MaterialOverride = material };
        if (canopy is not null && rim.Count > 0)
            result.AddChild(Seal(rim, canopy.GetAabb().End.Y, material));
        result.SetMeta("source_wall_hexes", walls.Count);
        result.SetMeta("boundary_edges", edgeCounts.Count(row => row.Value == 1));
        result.SetMeta("presentation", shape is null ? "joined-source-hex-shell" : "molded-source-boundary-with-world-material");
        return result;
    }

    // The overhead shell follows the original silhouettes. At eye height
    // carry each exposed rim edge through the actual highest canopy vertex.
    // The lower edge shares the final smoothed, displaced wall coordinates.
    internal static MeshInstance3D Seal(IReadOnlyList<(Vector3 A, Vector3 B)> rim, float canopyTop, Material stone)
    {
        if (!float.IsFinite(canopyTop) || rim.Count == 0) throw new InvalidDataException("Missing cave canopy or rim.");
        var vertices = new List<Vector3>();
        var normals = new List<Vector3>();
        var indices = new List<int>();
        var lookup = new Dictionary<Vector3, int>();
        int Column(Vector3 point)
        {
            if (lookup.TryGetValue(point, out var index)) return index;
            index = vertices.Count;
            lookup.Add(point, index);
            vertices.Add(point);
            vertices.Add(new Vector3(point.X, Math.Max(point.Y + .025f, canopyTop + .1f), point.Z));
            normals.Add(Vector3.Zero);
            normals.Add(Vector3.Zero);
            return index;
        }
        foreach (var edge in rim)
        {
            var a = Column(edge.A);
            var b = Column(edge.B);
            if (a == b) throw new InvalidDataException("Degenerate cave wall boundary.");
            var normal = Vector3.Up.Cross(edge.B - edge.A);
            normals[a] += normal;
            normals[a + 1] += normal;
            normals[b] += normal;
            normals[b + 1] += normal;
            indices.Add(a);
            indices.Add(b + 1);
            indices.Add(a + 1);
            indices.Add(a);
            indices.Add(b);
            indices.Add(b + 1);
        }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = normals.Select(normal => normal.Normalized()).ToArray();
        arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        return new MeshInstance3D
        {
            Name = "RockCeilingJoint",
            Mesh = mesh,
            MaterialOverride = stone,
            Layers = ClassicWorldPreview.CaveCeilingLayer,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        };
    }

    // The inward-facing canopy follows the existing cave occupancy and rock
    // heights. It supplies no collision, roof flags or authored light sources.
    internal static MeshInstance3D CaveCeiling(IEnumerable<int> tiles, IReadOnlyDictionary<int, float> walls,
        Material material, float clearance, float height)
    {
        var distance = new int[Fo1HexMath.Width * Fo1HexMath.Height];
        Array.Fill(distance, 6);
        var pending = new Queue<int>();
        foreach (var tile in walls.Keys)
        {
            pending.Enqueue(tile);
            distance[tile] = 0;
        }
        while (pending.TryDequeue(out var tile))
            for (var side = 0; side < 6; side++)
            {
                var next = Fo1HexMath.TileInDirection(tile, side);
                if (next < 0 || distance[next] <= distance[tile] + 1) continue;
                distance[next] = distance[tile] + 1;
                pending.Enqueue(next);
            }
        using var rock = new FastNoiseLite { Frequency = 0.38f };
        float Elevation(Vector3 point)
        {
            var index = Fo1HexMath.NearestTile(point);
            var span = index < 0 ? 0 : distance[index];
            var rise = Mathf.SmoothStep(0, 5, span);
            var roughness = rock.GetNoise2D(point.X, point.Z);
            return clearance - 0.16f + (height - clearance + 0.8f) * rise + roughness * (0.16f + 0.54f * rise);
        }
        var roof = HorizontalSurface(tiles.Concat(walls.Keys).Concat(walls.Keys.SelectMany(ClassicHexGrid.Neighbors)).Distinct(), material, Elevation);
        roof.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        roof.SetMeta("source_cave_walls", walls.Count);
        return roof;
    }

    internal static MeshInstance3D Floor(IEnumerable<int> tiles, Material material) => HorizontalSurface(tiles, material, null);

    private static MeshInstance3D HorizontalSurface(IEnumerable<int> tiles, Material material, Func<Vector3, float>? ceiling)
    {
        var vertices = new List<Vector3>();
        var indices = new List<int>();
        var corners = new Dictionary<Vector2I, int>();
        foreach (var tile in tiles)
        {
            var coordinate = Fo1HexMath.Coordinate(tile);
            var center = vertices.Count;
            vertices.Add(Fo1HexMath.Center(tile));
            var ring = new int[6];
            for (var side = 0; side < 6; side++)
            {
                var key = new Vector2I(coordinate.X * -3, coordinate.Y * 2 - (coordinate.X & 1)) + CornerOffsets[side];
                if (!corners.TryGetValue(key, out var index))
                {
                    index = vertices.Count;
                    corners.Add(key, index);
                    vertices.Add(new(key.X / (2f * MathF.Sqrt(3)), 0, key.Y / 2f));
                }
                ring[side] = index;
            }
            for (var side = 0; side < 6; side++)
            {
                indices.Add(center);
                indices.Add(ring[side]);
                indices.Add(ring[(side + 1) % 6]);
            }
        }
        var normals = new Vector3[vertices.Count];
        if (ceiling is null) Array.Fill(normals, Vector3.Up);
        else
        {
            for (var index = 0; index < vertices.Count; index++)
            {
                var point = vertices[index];
                point.Y = ceiling(point);
                vertices[index] = point;
            }
            for (var at = 0; at < indices.Count; at += 3)
            {
                var a = indices[at];
                var b = indices[at + 1];
                var c = indices[at + 2];
                var normal = (vertices[b] - vertices[a]).Cross(vertices[c] - vertices[a]);
                normals[a] += normal;
                normals[b] += normal;
                normals[c] += normal;
                indices[at + 1] = c;
                indices[at + 2] = b;
            }
            for (var index = 0; index < normals.Length; index++) normals[index] = normals[index].Normalized();
        }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = normals;
        var mesh = NativeHold.Keep(new ArrayMesh());
        if (indices.Count > 0) mesh.AddTriangles(arrays);
        return new MeshInstance3D { Name = ceiling is null ? "ClassicContinuousGround" : "ClassicCaveCeiling", Mesh = mesh, MaterialOverride = material };
    }

    internal static ArrayMesh FloorPatch(Material material)
    {
        var halfWidth = Fo1HexMath.ColumnSpacingMeters;
        Vector3[] vertices = [new(-halfWidth, 0, -1), new(-halfWidth, 0, 1), new(halfWidth, 0, 1), new(halfWidth, 0, -1)];
        // The picture's columns run with the map's, towards negative X.
        Vector2[] uv = [new(1, 0), new(1, 1), new(0, 1), new(0, 0)];
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices;
        arrays[(int)Mesh.ArrayType.TexUV] = uv;
        arrays[(int)Mesh.ArrayType.Normal] = Enumerable.Repeat(Vector3.Up, 4).ToArray();
        arrays[(int)Mesh.ArrayType.Tangent] = new float[] { -1, 0, 0, 1, -1, 0, 0, 1, -1, 0, 0, 1, -1, 0, 0, 1 };
        arrays[(int)Mesh.ArrayType.Index] = new[] { 0, 3, 2, 0, 2, 1 };
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }

    internal static ArrayMesh HexRing(float outer, float inner)
    {
        var vertices = new List<Vector3>();
        var indices = new List<int>();
        for (var side = 0; side < 6; side++)
        {
            vertices.Add(Fo1HexMath.CornerOffset(side, outer));
            vertices.Add(Fo1HexMath.CornerOffset(side, inner));
        }
        for (var side = 0; side < 6; side++)
        {
            var a = side * 2;
            var b = (side + 1) % 6 * 2;
            indices.AddRange([a, b, b + 1, a, b + 1, a + 1]);
        }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = Enumerable.Repeat(Vector3.Up, 12).ToArray();
        arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        return mesh;
    }

    internal static ArrayMesh GridMesh(IEnumerable<int> tiles, ClassicGroundRelief? relief = null)
    {
        // Half of each shared edge belongs to each hex. A narrow ink border
        // holds the line against light sand as well as dark vault floors.
        // Unlike hardware hairlines the same strips survive stereo resolve.
        var vertices = new List<Vector3>();
        var uvs = new List<Vector2>();
        var indices = new List<int>();
        foreach (var tile in tiles)
        {
            var center = Fo1HexMath.Center(tile);
            var start = vertices.Count;
            for (var i = 0; i < 6; i++)
            {
                var corner = center + Fo1HexMath.CornerOffset(i);
                var inset = center.Lerp(corner, .906f);
                vertices.Add((relief?.GridFoot(corner) ?? corner) + Vector3.Up * .029f);
                vertices.Add((relief?.GridFoot(inset) ?? inset) + Vector3.Up * .029f);
                uvs.Add(Vector2.Zero);
                uvs.Add(Vector2.Right);
                var a = start + i * 2;
                var b = start + (i + 1) % 6 * 2;
                indices.Add(a);
                indices.Add(b);
                indices.Add(a + 1);
                indices.Add(b);
                indices.Add(b + 1);
                indices.Add(a + 1);
            }
        }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices.ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = uvs.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        if (vertices.Count > 0) mesh.AddTriangles(arrays);
        return mesh;
    }

    internal static MeshInstance3D Grid(ArrayMesh mesh) =>
        new MeshInstance3D
        {
            Name = "SourceHexGrid",
            Mesh = mesh,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = NativeHold.Keep(new ShaderMaterial
            {
                Shader = NativeHold.Keep(new Shader
                {
                    Code = """
                        shader_type spatial;
                        render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never;
                        uniform vec4 line : source_color = vec4(.41, .88, .57, .72);
                        uniform vec4 border : source_color = vec4(.045, .095, .067, .46);
                        void fragment() {
                            float aa = clamp(fwidth(UV.x) * .55, .025, .38);
                            float width = .24 + aa * .46;
                            float stroke = 1.0 - smoothstep(width - aa, width + aa, UV.x);
                            vec4 ink = mix(border, line, stroke);
                            ALBEDO = ink.rgb;
                            ALPHA = ink.a * (1.0 - smoothstep(.56 - aa, .69 + aa, UV.x));
                        }
                        """
                })
            })
        };
}
