using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

internal sealed partial class Scenery(Archives archive)
{
    private readonly ArrayMesh mesh = new();

    internal ArrayMesh Load(string path)
    {
        byte[] bytes = archive.Read(path);
        int version = Array.IndexOf(bytes, (byte)10) + 1;
        uint nif = BitConverter.ToUInt32(bytes, version);
        if (nif is 0x14000005 or 0x14000004 or 0x0a020000) Oblivion(bytes);
        else if (BitConverter.ToUInt32(bytes, version + 5) == 12) Modern(bytes);
        else Fallout(bytes);
        if (mesh.GetSurfaceCount() == 0) throw new InvalidDataException("No static surfaces");
        return mesh;
    }

    private void Surface(Transform3D transform, Vector3[] points, Vector2[] uv, int[] indices, string texture, bool alpha)
    {
        if (string.IsNullOrWhiteSpace(texture)) return;
        if (indices.Length == 0 || indices.Length % 3 != 0 || indices.Any(i => (uint)i >= points.Length))
            throw new InvalidDataException("Invalid triangle indices");
        if (points.Any(p => !p.IsFinite())) throw new InvalidDataException("Invalid vertex");
        var normals = new Vector3[points.Length];
        for (int i = 0; i < points.Length; i++) points[i] = transform * points[i];
        for (int i = 0; i < indices.Length; i += 3)
        {
            int a = indices[i], b = indices[i + 1], c = indices[i + 2];
            var normal = (points[b] - points[a]).Cross(points[c] - points[a]);
            normals[a] += normal;
            normals[b] += normal;
            normals[c] += normal;
            indices[i + 1] = c;
            indices[i + 2] = b;
        }
        for (int i = 0; i < normals.Length; i++) normals[i] = normals[i].Normalized();
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points;
        arrays[(int)Mesh.ArrayType.Normal] = normals;
        arrays[(int)Mesh.ArrayType.Index] = indices;
        if (uv.Length == points.Length) arrays[(int)Mesh.ArrayType.TexUV] = uv;
        var material = new StandardMaterial3D { CullMode = BaseMaterial3D.CullModeEnum.Disabled, Roughness = 1 };
        if (texture.Length > 0) material.AlbedoTexture = archive.Texture(texture);
        if (material.AlbedoTexture == null) material.AlbedoColor = new Color("948978");
        else if (alpha) material.Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor;
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
    }

    private void Fallout(byte[] bytes)
    {
        var file = FalloutNifFile.Read(bytes);
        static Vector3 Point(FalloutNifVector3 v) => new(v.X, v.Y, v.Z);
        static Transform3D Local(FalloutNifTransform t)
        {
            var r = t.RotationRowMajor;
            return new(new Basis(new(r[0], r[3], r[6]), new(r[1], r[4], r[7]), new(r[2], r[5], r[8]))
                .Scaled(Vector3.One * t.Scale), Point(t.Translation));
        }
        var seen = new HashSet<int>();
        void Visit(int i, Transform3D parent)
        {
            if (i < 0 || !seen.Add(i)) return;
            if (file.Blocks[i].TypeName.EndsWith("Node"))
            {
                var node = file.ReadNode(i);
                if ((node.Flags & 1) != 0) return;
                foreach (int child in node.Children) Visit(child, parent * Local(node.Transform));
                return;
            }
            if (file.Blocks[i].TypeName is not ("NiTriShape" or "NiTriStrips" or "BSLODTriShape" or "BSSegmentedTriShape")) return;
            var shape = file.ReadGeometry(i);
            if ((shape.Flags & 1) != 0 || shape.Data < 0) return;
            var data = file.ReadMeshData(shape.Data);
            string texture = "";
            bool alpha = false;
            foreach (int p in shape.Properties.Where(p => p >= 0))
            {
                if (file.Blocks[p].TypeName == "NiAlphaProperty") alpha = true;
                if (file.Blocks[p].TypeName == "BSShaderPPLightingProperty" &&
                    file.ReadObject(p) is FalloutNifShaderProperty { TextureSet: >= 0 } shader &&
                    file.ReadObject(shader.TextureSet) is FalloutNifShaderTextureSet set)
                    texture = set.Textures.FirstOrDefault() ?? "";
                if (file.Blocks[p].TypeName == "NiTexturingProperty" &&
                    file.ReadObject(p) is FalloutNifTexturingProperty { BaseTexture: { } slot } &&
                    file.ReadObject(slot.Source) is FalloutNifSourceTexture source) texture = source.FileName;
            }
            Surface(parent * Local(shape.Transform), data.Vertices.Select(Point).ToArray(),
                data.TextureCoordinates.FirstOrDefault()?.Select(v => new Vector2(v.U, v.V)).ToArray() ?? [],
                data.Triangles.SelectMany(t => new int[] { t.A, t.B, t.C }).ToArray(), texture, alpha);
        }
        foreach (int i in file.Roots) Visit(i, Transform3D.Identity);
    }
}

public partial class Atlas
{
    private void PaintTown(Landscape world, Archives archive, (float X, float Y) target)
    {
        var surfaces = new Dictionary<uint, SurfaceTool>();
        var terrain = new Dictionary<(int X, int Y), float[]>(world.Tiles);
        if (world.Surroundings != null)
            foreach (var (key, value) in world.Surroundings.Tiles)
                if (Math.Abs(key.X - target.X) < 5 && Math.Abs(key.Y - target.Y) < 5) terrain.TryAdd(key, value);
        foreach (var ((x, y), heights) in terrain)
        {
            if (Math.Abs(x + .5f - target.X) > 4 || Math.Abs(y + .5f - target.Y) > 4 ||
                (!world.BaseLayers.TryGetValue((x, y), out var layers) &&
                 world.Surroundings?.BaseLayers.TryGetValue((x, y), out layers) != true)) continue;
            painted.Add((x, y));
            for (int v = 0; v < 32; v++)
                for (int u = 0; u < 32; u++)
                {
                    uint layer = layers![v / 16 * 2 + u / 16];
                    uint set = world.LandSets.GetValueOrDefault(layer, layer);
                    if (!surfaces.TryGetValue(set, out var surface))
                    {
                        surfaces[set] = surface = new SurfaceTool();
                        surface.Begin(Mesh.PrimitiveType.Triangles);
                        var texture = world.Diffuse.TryGetValue(set, out var path) ? archive.Texture(path) : null;
                        surface.SetMaterial(new StandardMaterial3D
                        {
                            AlbedoTexture = texture,
                            Roughness = 1,
                            AlbedoColor = texture == null ? new Color("84775c") : new Color("cccccc")
                        });
                    }
                    void Point(int a, int b)
                    {
                        surface.SetUV(new Vector2(a, -b) / 4);
                        surface.AddVertex(new(x + a / 32f, heights[b * 33 + a], -y - b / 32f));
                    }
                    Point(u, v);
                    Point(u, v + 1);
                    Point(u + 1, v);
                    Point(u + 1, v);
                    Point(u, v + 1);
                    Point(u + 1, v + 1);
                }
        }
        foreach (var surface in surfaces.Values)
        {
            surface.GenerateNormals();
            surface.Index();
            AddChild(new MeshInstance3D { Mesh = surface.Commit() });
            surface.Dispose();
        }
        GD.Print($"Ground tiles {painted.Count}, layer ids {surfaces.Count}, water {world.Water}");
    }

    private Archives? library;
    private Landscape? current;
    private Vector2 loadedCenter;
    private readonly Dictionary<Vector2I, Node3D> chunks = [];
    private readonly Dictionary<string, ArrayMesh?> models = new(StringComparer.OrdinalIgnoreCase);
    private ILookup<Vector2I, Landscape.Placement> cells = null!;

    public override void _ExitTree()
    {
        library?.Dispose();
        Input.MouseMode = Input.MouseModeEnum.Visible;
    }

    private void DrawTown(string master, Landscape world, (float X, float Y) center)
    {
        library = new Archives(master);
        current = world;
        cells = world.References.ToLookup(o => new Vector2I(Mathf.FloorToInt(o.Position.X / 4096), Mathf.FloorToInt(o.Position.Y / 4096)));
        PaintTown(world, library, center);
        Page(new Vector2(center.X, center.Y));
    }

    private void Page(Vector2 point)
    {
        if (current == null || library == null) return;
        var archive = library;
        var world = current;
        loadedCenter = point;
        var first = new Vector2I(Mathf.RoundToInt(point.X) - 2, Mathf.RoundToInt(point.Y) - 2);
        var wanted = new HashSet<Vector2I>();
        for (int x = 0; x < 4; x++)
            for (int y = 0; y < 4; y++) wanted.Add(first + new Vector2I(x, y));
        foreach (var key in chunks.Keys.Except(wanted).ToArray())
        {
            chunks[key].QueueFree();
            chunks.Remove(key);
        }
        var nearby = new List<Landscape.Placement>();
        foreach (var key in wanted.Except(chunks.Keys).ToArray())
        {
            AddChild(chunks[key] = new Node3D());
            nearby.AddRange(cells[key]);
        }
        if (models.Count > 2500)
        {
            models.Clear();
            archive.ReleaseTextures();
        }
        var actors = nearby.Where(o => world.Actors.Contains(o.Reference)).ToArray();
        GD.Print($"Actor references {actors.Length}, explicit package lists {actors.Count(o => world.Packages.ContainsKey(o.Base))}, unresolved enable chains {nearby.Count(o => world.Enabled(o.Reference) == null)}");
        var selected = nearby.Where(o => world.Enabled(o.Reference) == true && world.Paths.TryGetValue(o.Base, out var path) &&
            !Path.GetFileName(path).Contains("Marker", StringComparison.OrdinalIgnoreCase));
        var axis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(Vector3.One / 4096);
        int shown = 0, failed = 0;
        foreach (var cell in selected.GroupBy(o => new Vector2I(Mathf.FloorToInt(o.Position.X / 4096), Mathf.FloorToInt(o.Position.Y / 4096))))
            foreach (var group in cell.GroupBy(o => world.Paths[o.Base], StringComparer.OrdinalIgnoreCase))
            {
                ArrayMesh? mesh;
                try
                {
                    if (!models.TryGetValue(group.Key, out mesh)) models[group.Key] = mesh = new Scenery(archive).Load(group.Key);
                    if (mesh == null) { failed += group.Count(); continue; }
                }
                catch (Exception ex) when (ex is IOException or InvalidDataException or KeyNotFoundException or
                    IndexOutOfRangeException or ArgumentException or NotSupportedException or OverflowException)
                {
                    models[group.Key] = null;
                    GD.Print($"Unsupported {group.Key} {ex.Message}");
                    failed += group.Count();
                    continue;
                }
                var batch = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = group.Count() };
                int i = 0;
                foreach (var o in group)
                {
                    var r = o.Rotation;
                    var p = o.Position;
                    var rotation = Basis.FromEuler(new(-r.X, -r.Y, -r.Z), EulerOrder.Zyx);
                    batch.SetInstanceTransform(i++, new(axis * rotation.Scaled(Vector3.One * o.Scale), axis * new Vector3(p.X, p.Y, p.Z)));
                }
                shown += i;
                chunks[cell.Key].AddChild(new MultiMeshInstance3D { Multimesh = batch });
            }

        GD.Print($"Nearby {nearby.Count} instanced {shown} unsupported {failed} unselected {nearby.Count - shown - failed} textures {archive.LoadedTextures} missing {archive.MissingTextures}");
    }
}
