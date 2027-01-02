extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Formats.Gamebryo;

internal sealed partial class Scenery(Archives archive, SurfacePaint paint, SurfacePaint.Model variant, DistantBlock? block = null)
{
    private readonly ArrayMesh mesh = new();
    internal ModernSkin? Character;
    internal readonly List<(FalloutNifFile File, FalloutNifCollisionObject Source, Transform3D Local)> Contacts = [];

    internal ArrayMesh Load(string path)
    {
        mesh.ResourceName = path;
        byte[] bytes = archive.Read(path);
        int version = Array.IndexOf(bytes, (byte)10) + 1;
        uint nif = BitConverter.ToUInt32(bytes, version);
        if (nif is 0x14000005 or 0x14000004 or 0x0a020000) Oblivion(bytes);
        else if (BitConverter.ToUInt32(bytes, version + 5) == 12) Modern(bytes);
        else Fallout(bytes);
        if (mesh.GetSurfaceCount() == 0) throw new InvalidDataException("No static surfaces");
        return mesh;
    }

    private void Surface(Transform3D transform, Vector3[] points, Vector2[] uv, int[] indices, string texture, bool alpha, Color[]? colors = null, Fallout4Material? finish = null, Vector3[]? sourceNormals = null, float[]? tangents = null, string normalPath = "", FalloutDistantCell[]? runs = null, Material? owned = null)
    {
        if (owned == null && string.IsNullOrWhiteSpace(texture))
        {
            if (block != null) throw new InvalidDataException("Distant surface lacks a texture set");
            return;
        }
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
        var rotation = transform.Basis.Orthonormalized();
        for (int i = 0; i < normals.Length; i++)
        {
            normals[i] = sourceNormals == null ? normals[i].Normalized() : (rotation * sourceNormals[i]).Normalized();
            if (tangents == null) continue;
            var tangent = rotation * new Vector3(tangents[i * 4], tangents[i * 4 + 1], tangents[i * 4 + 2]);
            tangent = tangent.Slide(normals[i]).Normalized();
            tangents[i * 4] = tangent.X; tangents[i * 4 + 1] = tangent.Y; tangents[i * 4 + 2] = tangent.Z;
            if (rotation.Determinant() < 0) tangents[i * 4 + 3] *= -1;
        }
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points;
        arrays[(int)Mesh.ArrayType.Normal] = normals;
        arrays[(int)Mesh.ArrayType.Index] = indices;
        if (Character != null)
        {
            arrays[(int)Mesh.ArrayType.Bones] = Character.Indices;
            arrays[(int)Mesh.ArrayType.Weights] = Character.Weights;
        }
        if (uv.Length == points.Length) arrays[(int)Mesh.ArrayType.TexUV] = uv;
        if (owned != null)
        {
            if (colors != null) arrays[(int)Mesh.ArrayType.Color] = colors;
            if (tangents != null) arrays[(int)Mesh.ArrayType.Tangent] = tangents;
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            int slot = mesh.GetSurfaceCount() - 1;
            mesh.SurfaceSetName(slot, texture);
            mesh.SurfaceSetMaterial(slot, owned);
            return;
        }
        var material = new StandardMaterial3D { CullMode = BaseMaterial3D.CullModeEnum.Disabled, TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic, Roughness = 1 };
        if (tangents != null)
        {
            arrays[(int)Mesh.ArrayType.Tangent] = tangents;
            if (!string.IsNullOrWhiteSpace(normalPath) && archive.Texture(normalPath) is { } normal)
            {
                material.NormalTexture = normal;
                material.NormalEnabled = true;
                archive.NormalMapped++;
            }
        }
        if (colors != null)
        {
            arrays[(int)Mesh.ArrayType.Color] = colors;
            material.VertexColorUseAsAlbedo = true;
        }
        if (finish != null)
        {
            material.Uv1Offset = new(finish.OffsetU, finish.OffsetV, 0);
            material.Uv1Scale = new(finish.ScaleU, finish.ScaleV, 1);
            if (!finish.TwoSided) material.CullMode = BaseMaterial3D.CullModeEnum.Back;
            if (!finish.Write) material.DepthDrawMode = BaseMaterial3D.DepthDrawModeEnum.Disabled;
            material.NoDepthTest = !finish.Test;
            alpha = finish.Cutout;
            if (finish.Cutout) material.AlphaScissorThreshold = finish.Threshold;
            if (finish.Blend)
            {
                material.Transparency = BaseMaterial3D.TransparencyEnum.Alpha;
                material.AlbedoColor = new Color(1, 1, 1, finish.Opacity);
            }
            if (finish.Decal)
            {
                // Keep authored coplanar overlays at their projected XY. Pull depth forward by a few
                // float ULPs in view space, independent of the model transform and camera distance.
                material.UseZClipScale = true;
                material.ZClipScale = .999992f;
                material.RenderPriority = 1;
            }
        }
        if (texture.Length > 0) material.AlbedoTexture = finish == null ? archive.Texture(texture) : archive.Painted(finish);
        if (material.AlbedoTexture == null && Character != null) throw new InvalidDataException($"Missing actor texture {texture}");
        if (material.AlbedoTexture == null) material.AlbedoColor = new Color("948978");
        else if (alpha && finish?.Blend != true)
        {
            material.Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor;
            material.AlphaAntialiasingMode = BaseMaterial3D.AlphaAntiAliasing.AlphaToCoverage;
            material.AlphaAntialiasingEdge = Math.Min(.25f, material.AlphaScissorThreshold * .5f);
        }
        if (block != null)
        {
            if (material.AlbedoTexture == null) throw new InvalidDataException($"Missing distant atlas {texture}");
            block.Register(arrays, indices, material, runs ?? throw new InvalidDataException("Missing cell ranges"));
        }
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        mesh.SurfaceSetName(mesh.GetSurfaceCount() - 1, texture);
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
        void Visit(int i, Transform3D parent, bool omitMarkers = false)
        {
            if (i < 0 || !seen.Add(i)) return;
            if (file.Blocks[i].TypeName.EndsWith("Node"))
            {
                var node = file.ReadNode(i);
                Contact(node.CollisionObject, parent * Local(node.Transform));
                if ((node.Flags & 1) != 0) return;
                if (omitMarkers && node.Name == "EditorMarker") { archive.EditorBranches++; return; }
                omitMarkers |= node.ExtraData.Any(n => n >= 0 && file.Blocks[n].TypeName == "BSXFlags" &&
                    file.ReadObject(n) is FalloutNifBsxFlags flags && (flags.Flags & FalloutNifBsxContract.EditorMarkers) != 0);
                foreach (int child in node.Children) Visit(child, parent * Local(node.Transform), omitMarkers);
                return;
            }
            if (file.Blocks[i].TypeName is not ("NiTriShape" or "NiTriStrips" or "BSLODTriShape" or "BSSegmentedTriShape")) return;
            var shape = file.ReadGeometry(i);
            Contact(shape.CollisionObject, parent * Local(shape.Transform));
            if ((shape.Flags & 1) != 0 || shape.Data < 0) return;
            var data = file.ReadMeshData(shape.Data);
            if (block == null)
            {
                // The shared builder owns the shader family, texture slots, alpha
                // functions, depth state and colour space for installed Fallout.
                // Never substitute a lit cutout for a no-lighting effect.
                var material = NativeNifMeshBuilder.BuildMaterial(file, shape,
                    contentSource: Native::OpenNV.Runtime.Content.RuntimeLiveContentSource.Current);
                if (material.HasMeta("opennv_nif_no_render_shader"))
                {
                    archive.NoRenderShapes++;
                    return;
                }
                var properties = shape.Properties.Where(p => p >= 0).Select(file.ReadObject).ToArray();
                var shader = properties.OfType<FalloutNifShaderProperty>().SingleOrDefault();
                bool vertexAlpha = shader == null || (shader.ShaderFlags & (1u << 3)) != 0;
                var colors = data.Colors.Select(c => FalloutNifVertexColorState.Project(c, vertexAlpha))
                    .Select(c => new Color(c.R, c.G, c.B, c.A)).ToArray();
                float[]? tangents = null;
                if (data.Tangents.Length != 0)
                {
                    if (data.Tangents.Length != data.Vertices.Length || data.Bitangents.Length != data.Vertices.Length ||
                        data.Normals.Length != data.Vertices.Length) throw new InvalidDataException("Incomplete NIF tangent basis");
                    tangents = new float[4 * data.Tangents.Length];
                    for (int j = 0; j < data.Tangents.Length; j++)
                    {
                        var tangent = Point(data.Tangents[j]);
                        tangents[4 * j] = tangent.X;
                        tangents[4 * j + 1] = tangent.Y;
                        tangents[4 * j + 2] = tangent.Z;
                        tangents[4 * j + 3] = Point(data.Normals[j]).Cross(tangent).Dot(Point(data.Bitangents[j])) < 0 ? -1 : 1;
                    }
                }
                var effect = properties.OfType<FalloutNifNoLightingProperty>().SingleOrDefault();
                if (effect != null) archive.Effects++;
                if (shader != null)
                {
                    archive.LitSurfaces++;
                    if (properties.OfType<FalloutNifAlphaProperty>().Any(p => (p.Flags & 1) != 0))
                    {
                        archive.Translucent++;
                        if (vertexAlpha && colors.Any(c => c.A < .99f)) archive.VertexAlpha++;
                    }
                }
                if (material is ShaderMaterial process)
                {
                    if (process.ResourceName == NativeNifLightingMaterial.ResourceIdentity)
                        process.SetShaderParameter("owned_store_encoded", true);
                    if (process.ResourceName == NativeNifEffectMaterial.ResourceIdentity)
                        process.SetShaderParameter("source_store_encoded", true);
                }
                Surface(parent * Local(shape.Transform), data.Vertices.Select(Point).ToArray(),
                    data.TextureCoordinates.FirstOrDefault()?.Select(v => new Vector2(v.U, v.V)).ToArray() ?? [],
                    data.Triangles.SelectMany(t => new int[] { t.A, t.B, t.C }).ToArray(),
                    effect?.FileName ?? material.ResourceName, false, colors.Length == 0 ? null : colors,
                    sourceNormals: data.Normals.Length == 0 ? null : data.Normals.Select(Point).ToArray(),
                    tangents: tangents, owned: material);
                return;
            }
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
                data.Triangles.SelectMany(t => new int[] { t.A, t.B, t.C }).ToArray(), texture, alpha, runs: block == null ? null : FalloutDistantCells.Validate(shape.Segments, data.Triangles.Count()));
        }
        foreach (int i in file.Roots) Visit(i, Transform3D.Identity);
    }
}

public partial class Atlas
{
    private readonly Dictionary<SurfacePaint.Model, Scenery> physics = new();
    private Archives? library;
    private Landscape? current;
    private Vector2 loadedCenter;
    private readonly Dictionary<(Vector2I Cell, SurfacePaint.Model Model, bool Shell), Node3D> skyline = [];
    private readonly Dictionary<Vector2I, int> scannedSky = [];
    private readonly HashSet<SurfacePaint.Model> spacious = [];

    private static Vector2I DrawCell(Landscape world, Landscape.Placement item)
    {
        var cell = world.DrawCell(item);
        return new(cell.X, cell.Y);
    }

    private bool IsLandmark(SurfacePaint.Model key, ArrayMesh mesh, List<Landscape.Placement> items)
    {
        if (items.Any(o => !current!.Paints.Static(o.Base))) return false;
        if (spacious.Contains(key)) return true;
        var size = mesh.GetAabb().Size;
        if (Math.Max(Math.Max(size.X, size.Y), size.Z) * items.Max(o => o.Scale) < 420 && !items.Any(o => (o.Flags & 0x8000) != 0)) return false;
        spacious.Add(key);
        return true;
    }

    // Register distant copies of large, already decoded statics by their real references.
    // The exact same draw remains resident as physics wakes and sleeps in the active grid.
    private IEnumerable<Landscape.Placement> SkylineCandidates(Landscape world, Vector2 center, ISet<Vector2I> active)
    {
        int added = 0;
        var low = new Vector2I(Mathf.FloorToInt(center.X), Mathf.FloorToInt(center.Y));
        bool small = world.References.Count <= 30000;
        int range = small ? 18 : 7;
        foreach (var (key, node) in skyline.ToArray())
        {
            var d = (key.Cell - low).Abs();
            bool retiringShell = active.Contains(key.Cell) && key.Shell;
            if (!retiringShell && (active.Contains(key.Cell) || Math.Max(d.X, d.Y) <= range + 3)) continue;
            node.Visible = false;
            node.QueueFree();
            skyline.Remove(key);
            scannedSky.Remove(key.Cell);
        }
        for (int x = low.X - range; x <= low.X + range; x++)
            for (int y = low.Y - range; y <= low.Y + range; y++)
            {
                var cell = new Vector2I(x, y);
                if (distantCells.Contains(cell) || active.Contains(cell) || scannedSky.GetValueOrDefault(cell, -1) == spacious.Count) continue;
                scannedSky[cell] = spacious.Count;
                foreach (var o in cells[cell])
                {
                    if (world.Aggregates.Owner(o.Reference) != o.Reference ||
                        !world.Paints.Static(o.Base) || !world.Paths.TryGetValue(o.Base, out var path)) continue;
                    var key = world.Paints.Select(o, path);
                    if (skyline.ContainsKey((cell, key, world.Aggregates.IsShell(o.Reference))) || (!small && !world.Aggregates.IsShell(o.Reference) && !spacious.Contains(key) && (o.Flags & 0x8000) == 0)) continue;
                    if (Path.GetFileName(path).Contains("Marker", StringComparison.OrdinalIgnoreCase) || world.Enabled(o.Reference) != true) continue;
                    added++;
                    yield return o;
                }
            }
        GD.Print($"Skyline candidates {added}, persistent draws {skyline.Count}");
    }
    private readonly Dictionary<Vector2I, Node3D> chunks = [];
    private readonly Dictionary<SurfacePaint.Model, ArrayMesh?> models = new();
    private ILookup<Vector2I, Landscape.Placement> cells = null!;

    public override void _ExitTree()
    {
        if (profileFrames > 0) RenderingServer.FramePostDraw -= SampleDelivery;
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
        BindWeather(world, center);
        // Page all linked pieces as a unit with the BTO segment that owns
        // the aggregate. Keep the source transform and form on every part.
        cells = world.References.ToLookup(o => DrawCell(world, o));
        var groups = world.Aggregates;
        if (groups.Parts != 0 || groups.Unresolved != 0)
            GD.Print($"MultirefLOD shells={groups.Shells} parts={groups.Parts} indirect={groups.Indirect} unresolved={groups.Unresolved}");
        PaintTown(world, library);
        ReadDistant(world, library);
        Page(new Vector2(center.X, center.Y));
    }

    private void Page(Vector2 point, Vector2? departing = null)
    {
        if (current == null || library == null) return;
        var archive = library;
        var world = current;
        loadedCenter = point;
        CenterTerrain(point);
        int radius = detailRadius ?? 3;
        var wanted = new HashSet<Vector2I>();
        void Include(Vector2 center)
        {
            var first = new Vector2I(Mathf.RoundToInt(center.X) - radius, Mathf.RoundToInt(center.Y) - radius);
            for (int x = 0; x < radius * 2; x++)
                for (int y = 0; y < radius * 2; y++) wanted.Add(first + new Vector2I(x, y));
        }
        if (interior != null) wanted.UnionWith(cells.Select(c => c.Key));
        else Include(point);
        if (departing.HasValue) Include(departing.Value);
        foreach (var key in chunks.Keys)
            if (Math.Abs(point.X - key.X - .5f) < radius + 1 && Math.Abs(point.Y - key.Y - .5f) < radius + 1) wanted.Add(key);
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
            AddGroundContact(key, chunks[key]);
            nearby.AddRange(cells[key]);
        }
        if (models.Count > 2500)
        {
            models.Clear();
            physics.Clear();
            archive.ReleaseTextures();
        }
        var actors = nearby.Where(o => world.Actors.Contains(o.Reference) && (interior != null || painted.Contains((Mathf.FloorToInt(o.Position.X / 4096), Mathf.FloorToInt(o.Position.Y / 4096))))).ToArray();
        List<ModernResident>? arrivals = null;
        WalkSurface? supports = null;
        if (world.Cast != null)
        {
            arrivals = AddModern(world, archive, actors, wanted);
            if (arrivals.Count != 0) supports = new WalkSurface();
        }
        else if (routine != null) AddCitizens(world, archive, actors, wanted);
        else foreach (var actor in actors) Admit(actor);
        foreach (var person in residents.Values)
        {
            var pos = person.GlobalPosition / mapScale;
            bool active = wanted.Contains(new(Mathf.FloorToInt(pos.X), Mathf.FloorToInt(-pos.Z)));
            person.Visible = active;
            person.ProcessMode = active ? ProcessModeEnum.Inherit : ProcessModeEnum.Disabled;
        }
        GD.Print($"Actor references {actors.Length}, explicit package lists {actors.Count(o => world.Packages.ContainsKey(o.Base))}, unresolved enable chains {nearby.Count(o => world.Enabled(o.Reference) == null)}");
        int substituted = nearby.Count(o => world.Aggregates.IsShell(o.Reference));
        if (substituted != 0) GD.Print($"MultirefLOD shells replaced by linked detail={substituted}");
        var selected = nearby.Where(o => !world.Aggregates.IsShell(o.Reference) && world.Enabled(o.Reference) == true && world.Paths.TryGetValue(o.Base, out var path) &&
            !Path.GetFileName(path).Contains("Marker", StringComparison.OrdinalIgnoreCase));
        int coalesced = 0;
        var axis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(Vector3.One / 4096);
        int shown = 0, failed = 0, farFailed = 0;
        if (records != null && world.TreePaths.Count != 0)
            DrawTrees(world, nearby, axis, ref shown, ref failed);
        int horizon = 0;
        foreach (bool distant in interior == null ? new[] { false, true } : new[] { false })
            foreach (var cell in (distant ? SkylineCandidates(world, point, wanted) : selected).GroupBy(o => DrawCell(world, o)))
                // A linked part and a permanent landmark can use the very same model.
                // Their lifetime differs even if their paint key is identical.
                foreach (var type in cell.GroupBy(o => (Static: world.Paints.Static(o.Base),
                    Linked: world.Aggregates.Owner(o.Reference) != o.Reference, Shell: world.Aggregates.IsShell(o.Reference))))
                    foreach (var group in type.GroupBy(o => world.Paints.Select(o, world.Paths[o.Base])))
                    {
                        ArrayMesh? mesh;
                        try
                        {
                            if (!models.TryGetValue(group.Key, out mesh))
                            {
                                var model = new Scenery(archive, world.Paints, group.Key);
                                models[group.Key] = mesh = model.Load(group.Key.Path);
                                if (population != null && model.Contacts.Count > 0) physics[group.Key] = model;
                            }
                            if (mesh == null) { if (distant) farFailed += group.Count(); else failed += group.Count(); continue; }
                        }
                        catch (Exception ex) when (ex is IOException or InvalidDataException or KeyNotFoundException or
                            IndexOutOfRangeException or ArgumentException or NotSupportedException or OverflowException)
                        {
                            models[group.Key] = null;
                            GD.Print($"Unsupported {group.Key} {ex.Message}");
                            if (distant) farFailed += group.Count(); else failed += group.Count();
                            continue;
                        }
                        // References stay in the world. Only identical static render instances can share a draw.
                        var poses = new HashSet<(System.Numerics.Vector3, System.Numerics.Vector3, float, uint)>();
                        var items = group.Where(o => !world.Paints.Static(o.Base) || poses.Add((o.Position, o.Rotation, o.Scale, o.Base))).ToList();
                        if (!distant) coalesced += group.Count() - items.Count;
                        var (isStatic, linked, shell) = type.Key;
                        bool pinned = isStatic && !linked && skyline.ContainsKey((cell.Key, group.Key, shell));
                        bool landmark = !linked && interior == null && !distantCells.Contains(cell.Key) && (shell || IsLandmark(group.Key, mesh, items));
                        if (distant && !landmark) continue;
                        var emitting = !pinned && group.Key.Emittance != 0 ? EmissionGroup(group.Key.Emittance) : null;
                        var batch = pinned || emitting != null ? null : new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = items.Count };
                        int i = 0;
                        foreach (var o in items)
                        {
                            var r = o.Rotation;
                            var p = o.Position;
                            var rotation = Basis.FromEuler(new(-r.X, -r.Y, -r.Z), EulerOrder.Xyz);
                            if (supports != null && !distant && isStatic)
                            {
                                var placed = new Transform3D(rotation.Scaled(Vector3.One * o.Scale), new(p.X, p.Y, p.Z));
                                var box = placed * mesh.GetAabb();
                                foreach (var resident in arrivals!)
                                {
                                    var foot = resident.Support;
                                    if (foot.X < box.Position.X || foot.X > box.End.X || foot.Y < box.Position.Y ||
                                        foot.Y > box.End.Y || foot.Z + 16 < box.Position.Z || foot.Z - 96 > box.End.Z) continue;
                                    supports.Register(mesh, placed);
                                    break;
                                }
                            }
                            if (!distant && physics.TryGetValue(group.Key, out var model))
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
                            if (batch != null) DrawInstance(batch, i, transform, reference: o.Reference);
                            if (emitting != null)
                            {
                                var piece = new MeshInstance3D { Mesh = mesh, Transform = transform };
                                if (interior?.Cell.Lighting is { } room) NativeNifMaterialEnvironment.Bind(piece, room, Units);
                                piece.SetMeta("opennv_reference", o.Reference);
                                emitting.AddChild(piece);
                            }
                            i++;
                            if (!distant && population != null) RegisterScreen(mesh, transform, cell.Key);
                        }
                        if (distant) horizon += i; else shown += i;
                        if (!pinned)
                        {
                            Node3D instance = emitting ?? new MultiMeshInstance3D { Multimesh = batch };
                            if (instance is MultiMeshInstance3D multi && interior?.Cell.Lighting is { } ambient)
                                NativeNifMaterialEnvironment.Bind(multi, ambient, Units);
                            if (landmark)
                            {
                                skyline.Add((cell.Key, group.Key, shell), instance);
                                AddChild(instance);
                            }
                            else chunks[cell.Key].AddChild(instance);
                        }
                    }

        if (supports != null) SupportModern(arrivals!, supports);
        if (interior == null) ChangeDistance(wanted);
        if (interior == null) GD.Print($"Skyline added {horizon} unsupported {farFailed}");
        GD.Print($"Native draws lit={archive.LitSurfaces} effects={archive.Effects} emissive groups={externalDraws} vertex alpha={archive.VertexAlpha}/{archive.Translucent} editor branches={archive.EditorBranches} non-rendering={archive.NoRenderShapes}");
        GD.Print($"Texture detail high={archive.FullResolution} normal surfaces={archive.NormalMapped} source MiB={archive.TextureBytes >> 20} coincident opaque faces={archive.MatchedDuplicates} unbound surfaces={archive.UnboundSurfaces} CPU-only mip checks={archive.ValidatedLevels}");
        GD.Print($"Nearby {nearby.Count} instanced {shown} unsupported {failed} unselected {nearby.Count - shown - failed - coalesced} textures {archive.LoadedTextures} missing {archive.MissingTextures} palettes {archive.PaintVariants} coalesced {coalesced} missing swaps {archive.MissingSwaps.Count}");
        if (archive.SceneryControllerBlocks > 0)
            GD.Print($"Scenery controller blocks read in bind pose {archive.SceneryControllerBlocks}, controller playback unsupported");
    }
}
