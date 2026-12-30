extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Formats.Gamebryo;

internal sealed partial class Scenery(Archives archive)
{
    private readonly ArrayMesh mesh = new();
    internal readonly List<(FalloutNifFile File, FalloutNifCollisionObject Source, Transform3D Local)> Contacts = [];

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

    private void Surface(Transform3D transform, Vector3[] points, Vector2[] uv, int[] indices, string texture, bool alpha, Color[]? colors = null, Finish? finish = null)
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
        var material = new StandardMaterial3D { CullMode = BaseMaterial3D.CullModeEnum.Disabled, TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic, Roughness = 1 };
        if (colors != null)
        {
            arrays[(int)Mesh.ArrayType.Color] = colors;
            material.VertexColorUseAsAlbedo = true;
        }
        if (finish != null)
        {
            material.Uv1Offset = new(finish.Offset.X, finish.Offset.Y, 0);
            material.Uv1Scale = new(finish.Scale.X, finish.Scale.Y, 1);
            if (!finish.TwoSided) material.CullMode = BaseMaterial3D.CullModeEnum.Back;
            if (!finish.Write) material.DepthDrawMode = BaseMaterial3D.DepthDrawModeEnum.Disabled;
            material.NoDepthTest = !finish.Test;
            alpha |= finish.Cutout;
            if (finish.Cutout) material.AlphaScissorThreshold = finish.Threshold;
            if (finish.Blend || finish.Decal)
            {
                material.Transparency = BaseMaterial3D.TransparencyEnum.Alpha;
                material.AlbedoColor = new Color(1, 1, 1, finish.Opacity);
                if (finish.Decal) material.RenderPriority = 1;
            }
        }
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
        void Contact(int id, Transform3D local)
        {
            if (id >= 0 && file.ReadObject(id) is FalloutNifCollisionObject shape && shape.Body >= 0)
                Contacts.Add((file, shape, local));
        }
        void Visit(int i, Transform3D parent)
        {
            if (i < 0 || !seen.Add(i)) return;
            if (file.Blocks[i].TypeName.EndsWith("Node"))
            {
                var node = file.ReadNode(i);
                Contact(node.CollisionObject, parent * Local(node.Transform));
                if ((node.Flags & 1) != 0) return;
                foreach (int child in node.Children) Visit(child, parent * Local(node.Transform));
                return;
            }
            if (file.Blocks[i].TypeName is not ("NiTriShape" or "NiTriStrips" or "BSLODTriShape" or "BSSegmentedTriShape")) return;
            var shape = file.ReadGeometry(i);
            Contact(shape.CollisionObject, parent * Local(shape.Transform));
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
    private readonly Dictionary<string, Scenery> physics = new(StringComparer.OrdinalIgnoreCase);
    private Archives? library;
    private Landscape? current;
    private Vector2 loadedCenter;
    private readonly Dictionary<Vector2I, Node3D> chunks = [];
    private readonly Dictionary<string, ArrayMesh?> models = new(StringComparer.OrdinalIgnoreCase);
    private ILookup<Vector2I, Landscape.Placement> cells = null!;

    public override void _ExitTree()
    {
        CloseFilm();
        EndResidents();
        library?.Dispose();
        Input.MouseMode = Input.MouseModeEnum.Visible;
    }

    private void DrawTown(string master, Landscape world, (float X, float Y) center)
    {
        library = new Archives(master);
        current = world;
        BeginResidents(master);
        cells = world.References.ToLookup(o => new Vector2I(Mathf.FloorToInt(o.Position.X / 4096), Mathf.FloorToInt(o.Position.Y / 4096)));
        foreach (var stop in stops) PaintTown(world, library, stop.Value);
        Page(new Vector2(center.X, center.Y));
    }

    private void Page(Vector2 point)
    {
        if (current == null || library == null) return;
        var archive = library;
        var world = current;
        loadedCenter = point;
        var wanted = new HashSet<Vector2I>();
        void Include(Vector2 center)
        {
            var first = new Vector2I(Mathf.RoundToInt(center.X) - 3, Mathf.RoundToInt(center.Y) - 3);
            for (int x = 0; x < 6; x++)
                for (int y = 0; y < 6; y++) wanted.Add(first + new Vector2I(x, y));
        }
        Include(point);
        if (stops.Count > 1)
            foreach (var stop in stops) Include(new(stop.Value.X, stop.Value.Y));
        foreach (var key in chunks.Keys)
            if (Math.Abs(point.X - key.X - .5f) < 4 && Math.Abs(point.Y - key.Y - .5f) < 4) wanted.Add(key);
        foreach (var key in chunks.Keys.Except(wanted).ToArray())
        {
            chunks[key].Visible = false;
            chunks[key].QueueFree();
            chunks.Remove(key);
            screens.Remove(key);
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
            physics.Clear();
            archive.ReleaseTextures();
        }
        var actors = nearby.Where(o => world.Actors.Contains(o.Reference) && painted.Contains((Mathf.FloorToInt(o.Position.X / 4096), Mathf.FloorToInt(o.Position.Y / 4096)))).ToArray();
        foreach (var actor in actors) Admit(actor);
        foreach (var person in residents.Values)
        {
            var pos = person.GlobalPosition / mapScale;
            bool active = wanted.Contains(new(Mathf.FloorToInt(pos.X), Mathf.FloorToInt(-pos.Z)));
            person.Visible = active;
            person.ProcessMode = active ? ProcessModeEnum.Inherit : ProcessModeEnum.Disabled;
        }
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
                    if (!models.TryGetValue(group.Key, out mesh))
                    {
                        var model = new Scenery(archive);
                        models[group.Key] = mesh = model.Load(group.Key);
                        if (population != null && model.Contacts.Count > 0) physics[group.Key] = model;
                    }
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
                    var rotation = Basis.FromEuler(new(-r.X, -r.Y, -r.Z), EulerOrder.Xyz);
                    if (physics.TryGetValue(group.Key, out var model))
                    {
                        var pose = new Transform3D(GamebryoCoordinate.ConvertReferenceEuler(new(r.X, r.Y, r.Z), o.Scale),
                            GamebryoCoordinate.ConvertVector(new(p.X, p.Y, p.Z)) * Units);
                        foreach (var (file, source, local) in model.Contacts)
                        {
                            try
                            {
                                var body = NativeNifCollisionBuilder.Build(file, source, Units).Body;
                                if (body is RigidBody3D rigid) rigid.Freeze = true;
                                body.TopLevel = true;
                                body.Transform = pose * new Transform3D(axis.Orthonormalized() * local.Basis * axis.Orthonormalized().Inverse(),
                                    GamebryoCoordinate.ConvertVector(local.Origin) * Units) * body.Transform;
                                chunks[cell.Key].AddChild(body);
                            }
                            catch (Exception ex) when (ex is InvalidDataException or NotSupportedException)
                            {
                                GD.Print($"Unsupported collision {o.Reference:X8}: {ex.Message}");
                            }
                        }
                    }
                    var transform = new Transform3D(axis * rotation.Scaled(Vector3.One * o.Scale), axis * new Vector3(p.X, p.Y, p.Z));
                    batch.SetInstanceTransform(i++, transform);
                    if (population != null) RegisterScreen(mesh, transform, cell.Key);
                }
                shown += i;
                chunks[cell.Key].AddChild(new MultiMeshInstance3D { Multimesh = batch });
            }

        GD.Print($"Nearby {nearby.Count} instanced {shown} unsupported {failed} unselected {nearby.Count - shown - failed} textures {archive.LoadedTextures} missing {archive.MissingTextures}");
    }
}
