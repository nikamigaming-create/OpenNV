using System.Text.Json;
using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicInteriorBinding(int Type, string Art, string Model, float X = 0, float Y = 0, float Z = 0,
    float Yaw = 0, float Width = 1, float Depth = 1, float Height = 1, int Frames = 1, bool Sconce = false,
    ClassicMovingPart[]? Parts = null, bool Water = false, bool Structural = true, string? Joint = "masonry_course", string? LoweredFloor = null,
    float? Back = null, string? Follows = null, float[]? Extension = null, int Aperture = 0,
    int? TableMate = null, bool OnTable = false, float? PlaqueSlope = null, float[]? Cycle = null, string? SocketFinish = null, bool Freestanding = false, bool Twin = false, string? Carved = null, string? Glass = null);
internal sealed record ClassicMovingPart(string Model, float X = 0, float Y = 0, float Z = 0,
    float Pitch = 0, float Yaw = 0, float HingeX = 0, float HingeY = 0, float HingeZ = 0, float Roll = 0);
internal sealed record ClassicInteriorRecipe(string Schema, ClassicInteriorBinding[] Bindings);

/// <summary>
/// Source art families specify the structural axis, reveal, sill and pivot.
/// Bindings carry local dimensions only. Every instance belongs to its MAP row.
/// </summary>
internal sealed class ClassicInteriorKit(ClassicOwnedWorldAssets assets, List<ShaderMaterial> cuts) : IDisposable
{
    private static readonly Lazy<(Regex Pattern, ClassicInteriorBinding Binding)[]> Families = new(() =>
    {
        var recipe = JsonSerializer.Deserialize<ClassicInteriorRecipe>(
            Godot.FileAccess.GetFileAsString("res://config/classic-interior-kit-v1.json"));
        if (recipe?.Schema != "opennv-classic-interior-kit/v1" || recipe.Bindings is not { Length: > 0 })
            throw new InvalidDataException("Missing interior architecture kit.");
        return recipe.Bindings.Select(row => (new Regex("^(" + row.Art + @")\.frm$",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant), row)).ToArray();
    });

    private readonly Dictionary<string, Node3D> _parts = [];
    private readonly Dictionary<(ulong, ulong), ShaderMaterial> _surfaces = [];
    private readonly Dictionary<(int, string), ClassicInteriorBinding?> _lookup = [];
    private readonly Dictionary<int, Aabb> _walls = [];
    private readonly Dictionary<int, string?> _seams = [];
    private readonly List<(Vector3 Edge, Vector3 Inward)> _rim = [];
    internal int Walls { get; private set; }
    internal int Fixtures { get; private set; }

    internal ClassicInteriorBinding? Binding(int type, string art)
    {
        if (!_lookup.TryGetValue((type, art), out var found))
        {
            var name = Path.GetFileName(art.Replace('\\', '/'));
            found = Families.Value.Where(row => row.Binding.Type == type && row.Pattern.IsMatch(name))
                .Select(row => row.Binding).SingleOrDefault();
            _lookup.Add((type, art), found);
        }
        return found;
    }

    // Plinth, wall and coping of a block end in one plane. Each a hair further in than the last, they do not fight there.
    private static void Stagger(Node3D block)
    {
        foreach (var worn in block.FindChildren("*", "MeshInstance3D", true, false).Prepend(block).OfType<MeshInstance3D>())
        {
            if (worn.Mesh is not ArrayMesh mesh || mesh.GetSurfaceCount() < 2) continue;
            var box = mesh.GetAabb();
            var shorter = NativeHold.Keep(new ArrayMesh());
            for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
            {
                using var arrays = mesh.SurfaceGetArrays(surface);
                var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                var inward = surface * .0021f;
                for (var at = 0; at < points.Length; at++)
                    if (points[at].X < box.Position.X + .0005f) points[at].X += inward; else if (points[at].X > box.End.X - .0005f) points[at].X -= inward;
                arrays[(int)Mesh.ArrayType.Vertex] = points;
                shorter.Add(mesh.SurfaceGetPrimitiveType(surface), arrays);
                shorter.SurfaceSetMaterial(surface, mesh.SurfaceGetMaterial(surface));
                shorter.SurfaceSetName(surface, mesh.SurfaceGetName(surface));
            }
            worn.Mesh = shorter;
        }
    }

    private Node3D Copy(string name)
    {
        if (!_parts.TryGetValue(name, out var prototype))
        {
            prototype = ClassicAuthoredScenery.LoadModel("res://assets/classic/architecture/" + name + ".glb");
            try
            {
                var source = name switch
                {
                    _ when name.StartsWith("cell_", StringComparison.Ordinal) => assets.Recipe.IndustrialFinish,
                    _ when name.StartsWith("town_", StringComparison.Ordinal) => assets.Recipe.RoofLining,
                    _ when name.StartsWith("wood_", StringComparison.Ordinal) => assets.Recipe.Joinery,
                    _ => assets.Recipe.OutdoorStone
                } ?? throw new InvalidDataException($"Missing architectural surface for {name}.");
                ClassicAssembly.Dress(prototype, assets.Material(source), _surfaces,
                    assets.Recipe.IndustrialFinish is { } metal ? assets.Material(metal) : null,
                    assets.Recipe.Joinery is { } wood ? assets.Material(wood) : null);
                // The tiled houses are of soot-black stone.
                if (name.StartsWith("town_deco_", StringComparison.Ordinal)) ClassicAssembly.Darken(prototype, SootBlack);
                foreach (var material in _surfaces.Values)
                    if (!cuts.Contains(material)) cuts.Add(material);
                Stagger(prototype);
                ClassicTwinFaces.Part(prototype);
                _parts.Add(name, prototype);
            }
            catch
            {
                prototype.Free();
                throw;
            }
        }
        return ClassicDonorPresentation.CloneStatic(prototype);
    }

    // Determine which parts of the footprint extend through the standing
    // height of a wall. Caps and kick plates are not load-bearing ends. Work
    // in the kit's own basis once per reusable module, before its MAP pose.
    private readonly Dictionary<string, Aabb> _profiles = [];
    private readonly Dictionary<int, Aabb> _cores = [];

    private Aabb WallBody(string name, Node3D mount, Transform3D world)
    {
        if (!_profiles.TryGetValue(name, out var body))
        {
            var module = mount.GetChild<Node3D>(0);
            var complete = ClassicSceneryPlacement.Bounds(module);
            var slices = new Rect2?[24];
            void Section(Vector3 a, Vector3 b)
            {
                if (a.Y == b.Y) return;
                if (a.Y > b.Y) (a, b) = (b, a);
                for (var row = 0; row < slices.Length; row++)
                {
                    var y = .125f + row * .095f;
                    if (y < a.Y || y >= b.Y) continue;
                    var point = a.Lerp(b, (y - a.Y) / (b.Y - a.Y));
                    var plane = new Vector2(point.X, point.Z);
                    slices[row] = slices[row]?.Expand(plane) ?? new Rect2(plane, Vector2.Zero);
                }
            }
            void Visit(Node3D part, Transform3D transform)
            {
                transform *= part.Transform;
                if (part is MeshInstance3D mesh)
                {
                    var triangles = mesh.Mesh.GetFaces();
                    for (var i = 0; i < triangles.Length; i += 3)
                    {
                        var a = transform * triangles[i];
                        var b = transform * triangles[i + 1];
                        var c = transform * triangles[i + 2];
                        Section(a, b);
                        Section(b, c);
                        Section(c, a);
                    }
                }
                foreach (var child in part.GetChildren().OfType<Node3D>()) Visit(child, transform);
            }
            Visit(module, Transform3D.Identity);
            var footprint = new Rect2(complete.Position.X, complete.Position.Z, complete.Size.X, complete.Size.Z);
            foreach (var slice in slices)
                footprint = footprint.Intersection(slice ?? throw new InvalidDataException($"No upright section in {name}."));
            if (!footprint.HasArea()) throw new InvalidDataException($"No common wall footprint for {name}.");
            // An asymmetric span which opens wider towards the floor (an
            // arch) has an intentional void. Never run a joint into that void.
            body = footprint.Size.X < complete.Size.X * .55f || footprint.Size.Y < complete.Size.Z * .45f
                ? complete
                : new(new(footprint.Position.X, complete.Position.Y, footprint.Position.Y),
                    new(footprint.Size.X, complete.Size.Y, footprint.Size.Y));
            _profiles.Add(name, body);
        }
        return world * mount.Transform * body;
    }

    private const float SootBlack = .36f;

    private readonly Dictionary<string, Mesh> _carvings = [];
    private ShaderMaterial? _carved;
    private readonly Dictionary<string, ShaderMaterial> _glass = [];

    private MeshInstance3D Carving(string kind, Vector3 at)
    {
        if (_carved is null) cuts.Add(_carved = ClassicTownSurface.New());
        if (!_carvings.TryGetValue(kind, out var mesh)) _carvings.Add(kind, mesh = ClassicCarvedPost.Build(kind, _carved));
        return new() { Name = "Carving", Mesh = mesh, Position = at };
    }

    internal Node3D Build(ClassicInteriorBinding binding, Fallout1NativeFrmFrame frame, int frameIndex, Vector3 anchor, int tile, Texture2D? original = null)
    {
        if (frame.FramesPerDirection != binding.Frames || frameIndex < 0 || frameIndex >= binding.Frames ||
            !float.IsFinite(binding.Width + binding.Depth + binding.Height + binding.X + binding.Y + binding.Z + binding.Yaw) ||
            binding.Width <= 0 || binding.Depth <= 0 || binding.Height <= 0)
            throw new InvalidDataException($"Structural placement or frame contract changed for {binding.Model}.");
        var result = new ClassicInteriorAssembly { Position = anchor };
        try
        {
            var mount = new Node3D
            {
                // The kit was measured with the map's columns running the other way. Lettering keeps its reading order.
                Position = new(-binding.X, binding.Y, binding.Z),
                RotationDegrees = new(0, -binding.Yaw, 0),
                Scale = new(binding.PlaqueSlope is null ? -binding.Width : binding.Width, binding.Height, binding.Depth)
            };
            result.AddChild(mount);
            if (binding.PlaqueSlope is { } slope)
            {
                if (original is null || binding.Back is null || binding.Parts is not null)
                    throw new InvalidDataException("A cast plaque requires original art and a supporting wall.");
                mount.AddChild(ClassicArtExtrusion.Plaque(frame, original, slope));
            }
            else if (binding.Parts is { } leaves)
            {
                if (binding.Extension is { } extension) result.SetTravel(extension, binding.Frames);
                if (binding.Cycle is { } cycle) result.SetCycle(cycle, binding.Frames);
                // Do not interpolate from elapsed time. A reversed or restored
                // source pose has the same geometry at the same frame index.
                if (binding.Frames < 2 || leaves.Length == 0) throw new InvalidDataException("Empty segmented door.");
                foreach (var leaf in leaves)
                {
                    var part = Copy(leaf.Model);
                    result.AddPart(part, leaf);
                    mount.AddChild(part);
                }
            }
            else mount.AddChild(Copy(binding.Model));
            if (binding.Glass is { } colour) ClassicAssembly.Stain(mount, pane =>
            {
                if (_glass.TryGetValue(colour, out var glass)) return glass;
                cuts.Add(glass = ClassicAssembly.Stained(pane, Color.FromHtml(colour)));
                return _glass[colour] = glass;
            });
            // A carved post is as thick on a long wall as on a short one.
            if (binding.Carved is { } carved) result.AddChild(Carving(carved, mount.Position));
            if (binding.Sconce)
            {
                Fixtures++;
                result.SetMeta("fire_socket", mount.Transform * new Vector3(0, .108f, .298f));
            }
            if (binding.Type == 3 && binding.Structural)
            {
                Walls++;
                var bounds = ClassicSceneryPlacement.Bounds(result);
                _seams[tile] = binding.Joint;
                if (binding.Joint is not null)
                {
                    result.SetMeta("joint_material", binding.Joint);
                    if (binding.Aperture != 0)
                    {
                        if (Math.Abs(binding.Aperture) is not (1 or ClassicHexGrid.Width))
                            throw new InvalidDataException("A paired window requires an adjacent panel.");
                        result.SetMeta("aperture_neighbor", tile + binding.Aperture);
                        result.SetMeta("aperture_extent", .848f * binding.Width);
                    }
                    var core = WallBody(binding.Model, mount, result.Transform);
                    _cores[tile] = _cores.TryGetValue(tile, out var previous) ? previous.Merge(core) : core;
                }
                _walls[tile] = _walls.TryGetValue(tile, out var other) ? other.Merge(bounds) : bounds;
            }
            result.SetMeta("physical_item_anchor", true);
            result.SetMeta("authored_model", "architecture/" + binding.Model);
            // Keep the logical assembly key for scenery counts and lighting. Only
            // the leaves are repository models. A plaque comes from the FRM.
            if (binding.Parts is { } parts)
                result.SetMeta("authored_sources", parts.Select(part => "architecture/" + part.Model).ToArray());
            else if (binding.PlaqueSlope is not null)
                result.SetMeta("authored_sources", Array.Empty<string>());
            if (binding.Water)
            {
                // The FRM pivot is down the shaft. Attach the sill to the
                // closest actual edge of its floor mask, facing the recess.
                if (_rim.Count == 0) throw new InvalidDataException("A spillway requires a recessed floor boundary.");
                var point = result.Position + mount.Position;
                var edge = _rim.MinBy(row => row.Edge.DistanceSquaredTo(point));
                if (edge.Edge.DistanceSquaredTo(point) > 16)
                    throw new InvalidDataException("The spillway has no nearby floor edge.");
                mount.Position = edge.Edge - result.Position + Vector3.Up * binding.Y;
                mount.Rotation = new(0, Mathf.Atan2(edge.Inward.X, edge.Inward.Z), 0);
                result.BindWater(mount);
            }
            result.Pose(frameIndex, binding.Frames);
            if (binding.Back.HasValue || binding.Follows is not null || binding.TableMate.HasValue || binding.OnTable)
                _attachments.Add((binding, tile, result, mount));
            return result;
        }
        catch
        {
            result.Free();
            throw;
        }
    }

    internal Dictionary<int, float> BuildRecesses(Node3D parent, IFalloutClassicOwnedSource source,
        IEnumerable<Fallout1NativeMapObject> objects, IReadOnlyList<string> names, int[] squares)
    {
        var drops = new Dictionary<int, float>();
        var edges = new Node3D { Name = "SunkenMasonry" };
        parent.AddChild(edges);
        foreach (var item in objects)
        {
            if (item.Prototype.ObjectType != 2 || item.Tile < 0 || (item.Flags & 1) != 0) continue;
            string path;
            try { path = Fallout1NativePrototypeReader.ResolveArt(source, item.Fid); }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
            { continue; } // The placement loop retains the per-object diagnostic.
            if (Binding(2, path) is not { LoweredFloor: { } floor } fixture) continue;
            var start = Fo1HexMath.FloorIndex(item.Tile);
            bool Matches(int index) => index >= 0 && index < squares.Length &&
                squares[index] < names.Count && names[squares[index]].Equals(floor, StringComparison.OrdinalIgnoreCase);
            if (fixture.Y >= 0 || !Matches(start))
                throw new InvalidDataException("A lowered chamber has no matching floor at the source pivot.");
            // Lower just the connected portion of the mask owned by the
            // recessed fixture. Reused dark tiles elsewhere stay at grade.
            var open = new Queue<int>();
            open.Enqueue(start);
            while (open.TryDequeue(out var current))
            {
                if (!drops.TryAdd(current, fixture.Y))
                {
                    if (drops[current] != fixture.Y)
                        throw new InvalidDataException("A chamber contains conflicting floor levels.");
                    continue;
                }
                foreach (var step in new[] { 1, -1, 100, -100 })
                {
                    var next = current + step;
                    var side = Math.Abs(step) == 1;
                    if ((!side || current / 100 == next / 100) && Matches(next))
                    {
                        open.Enqueue(next);
                        continue;
                    }
                    var lining = Copy("masonry_course");
                    var normal = side ? Vector3.Right : Vector3.Back;
                    var outward = side ? -Math.Sign(step) : Math.Sign(step);
                    var offset = outward * ((side ? .8660254f : 1) + .19f);
                    _rim.Add((Fo1HexMath.FloorPatchCenter(current) + normal * offset, -outward * normal));
                    lining.Position = Fo1HexMath.FloorPatchCenter(current) + normal * offset + Vector3.Up * fixture.Y;
                    lining.RotationDegrees = side ? new(0, 90, 0) : Vector3.Zero;
                    lining.Scale = new(side ? 2 : 1.7320508f, -fixture.Y / 2.92f, 1);
                    foreach (var part in lining.FindChildren("*", "MeshInstance3D", true, false).Prepend(lining).OfType<MeshInstance3D>())
                        part.Layers = ClassicWorldPreview.ModelLayer;
                    edges.AddChild(lining);
                }
            }
        }
        parent.SetMeta("lowered_squares", drops.Count);
        return drops;
    }

    // Art pivots are expressed at the source hex, even when the fitting
    // is hung on the wall in the next hex. Preserve that gameplay origin and
    // solve the normal offset against the finished face after all walls exist.
    private readonly List<(ClassicInteriorBinding Recipe, int Tile, Node3D Anchor, Node3D Mount)> _attachments = [];

    internal static Vector3 TableOffset(Aabb support, Aabb objects)
    {
        const float tolerance = .012f;
        if (objects.Size.X > support.Size.X + tolerance || objects.Size.Z > support.Size.Z + tolerance)
            throw new InvalidDataException("The selected goods project outside their supporting table.");
        var shift = support.GetCenter() - objects.GetCenter();
        shift.Y = support.End.Y - objects.Position.Y + .0015f;
        return shift;
    }

    private void PlaceTableContents(Node3D parent, Action<string> failure)
    {
        var placed = 0;
        var tops = _attachments.Where(row => row.Recipe.TableMate.HasValue).ToLookup(row => row.Tile);
        foreach (var (binding, tile, anchor, mount) in _attachments)
        {
            if (!binding.OnTable) continue;
            var candidates = tops[tile].ToArray();
            if (candidates.Length != 1)
            {
                failure($"Expected one table under {binding.Model} on tile {tile}, found {candidates.Length}.");
                continue;
            }
            var host = candidates[0];
            var support = ClassicSceneryPlacement.Bounds(host.Anchor);
            var mate = host.Recipe.TableMate!.Value;
            if (mate != 0)
            {
                var other = tops[tile + mate].Where(row => row.Recipe.TableMate == -mate).ToArray();
                if (other.Length != 1)
                {
                    failure($"Missing matching table section on tile {tile + mate}.");
                    continue;
                }
                support = support.Merge(ClassicSceneryPlacement.Bounds(other[0].Anchor));
            }
            try
            {
                // Goods made for a longer table stand a little closer together on a short one.
                var goods = ClassicSceneryPlacement.Bounds(anchor);
                var room = Math.Min(support.Size.X / Math.Max(.01f, goods.Size.X), support.Size.Z / Math.Max(.01f, goods.Size.Z));
                if (room is < 1 and > .55f)
                {
                    mount.Scale *= room * .985f;
                    goods = ClassicSceneryPlacement.Bounds(anchor);
                }
                mount.Position += TableOffset(support, goods);
                anchor.SetMeta("support_top", support.End.Y);
                placed++;
            }
            catch (InvalidDataException error) { failure($"Table at {tile}: {error.Message}"); }
        }
        parent.SetMeta("supported_goods", placed);
    }

    private readonly List<(ClassicInteriorBinding Binding, int Tile, Node3D Anchor, Node3D Mount)> _inserts = [];

    /// <summary>Do this after the housing has been aligned and cleared of the surrounding walls.</summary>
    internal void SeatInserts(Node3D parent, Action<string> failure)
    {
        foreach (var (binding, tile, anchor, mount) in _inserts)
        {
            if (binding.Twin)
            {
                if (!ClassicTwinMount.Place(parent, anchor, mount))
                    failure($"No supports for both ends of {binding.Model} on tile {tile}.");
            }
            else if (!ClassicSurfaceSocket.Seat(parent, tile, anchor, mount, binding.SocketFinish!))
                failure($"No {binding.Follows} socket for {binding.Model} on tile {tile}.");
        }
        _inserts.Clear();
    }

    internal void MountEquipment(Node3D parent, Func<int, ClassicGroundBinding?> ground, Action<string> failure, IReadOnlyList<ClassicWallClosure.Leg> standing)
    {
        var offsets = new Dictionary<(int, string), Vector3>();
        var count = 0;
        foreach (var (binding, tile, anchor, mount) in _attachments)
        {
            if (binding.Back is not { } back) continue;
            var side = mount.Basis.Z.Normalized();
            var point = anchor.Position + mount.Position;
            var x = Math.Abs(side.X) > .99f;
            var best = float.PositiveInfinity;
            var shift = 0f;
            foreach (var (key, box) in _walls)
            {
                if (_seams[key] is null || box.Size.Y < 1.8f) continue;
                var far = box.End;
                var across = x ? point.Z : point.X;
                var first = x ? box.Position.Z : box.Position.X;
                var last = x ? far.Z : far.X;
                var lateral = Math.Abs(across - Math.Clamp(across, first, last));
                if (lateral > .31f) continue;
                var normal = x ? side.X : side.Z;
                var face = normal > 0 ? x ? far.X : far.Z : x ? box.Position.X : box.Position.Z;
                // Allow for the kick plate and cornice in the mesh bounds.
                var inset = Math.Min(.136f, (x ? box.Size.X : box.Size.Z) * .21f);
                var correction = (face - (x ? point.X : point.Z)) * normal + back - inset;
                var score = Math.Abs(correction) + lateral * 2;
                if (score >= best) continue;
                best = score;
                shift = correction;
            }
            // Any other wall will do as well.
            foreach (var wall in standing)
            {
                if (wall.Blob || wall.AlongX == x) continue;
                var across = x ? point.Z : point.X;
                var lateral = Math.Abs(across - Math.Clamp(across, Math.Min(wall.From, wall.To), Math.Max(wall.From, wall.To)));
                if (lateral > .31f) continue;
                var normal = x ? side.X : side.Z;
                var correction = (wall.Across + normal * wall.Half - (x ? point.X : point.Z)) * normal + back;
                var score = Math.Abs(correction) + lateral * 2;
                if (score < best) (best, shift) = (score, correction);
            }
            if (best > 1.85f)
            {
                if (binding.Twin)
                {
                    _inserts.Add((binding, tile, anchor, mount));
                    continue;
                }
                if (binding.Freestanding && ground(tile) is not null && ClassicSceneryPlacement.Extent(anchor) is { } bounds &&
                    Math.Abs(bounds.Position.Y - anchor.Position.Y) <= .015f)
                {
                    mount.Position -= Vector3.Up * (bounds.Position.Y - anchor.Position.Y);
                    mount.SetMeta("floor_supported", true);
                    count++;
                    continue;
                }
                failure($"No backing wall for {binding.Model} on tile {tile}.");
                continue;
            }
            offsets[(tile, binding.Model)] = side * shift;
            mount.Position += side * shift;
            mount.SetMeta("wall_offset", shift);
            count++;
        }
        foreach (var (binding, tile, anchor, mount) in _attachments)
        {
            if (binding.Follows is not { } host) continue;
            if (offsets.TryGetValue((tile, host), out var delta))
                mount.Position += delta;
            else if (binding.SocketFinish is not null) _inserts.Add((binding, tile, anchor, mount));
            else failure($"No {host} socket for {binding.Model} on tile {tile}.");
        }
        parent.SetMeta("mounted_fittings", count);
        PlaceTableContents(parent, failure);

        // An invisible MAP light with a fitted metal roof is represented by
        // a ceiling luminaire. Exposed lights and torches keep their own pose.
        foreach (var light in parent.GetChildren().OfType<OmniLight3D>().Where(node =>
            node.HasMeta("source_tile") && node.HasMeta("light_marker") && !node.HasMeta("fixture_serial")))
        {
            var tile = light.GetMeta("source_tile").AsInt32();
            if (ground(tile) is not { CeilingHeight: > 0, CeilingSurface: not null } roof) continue;
            var lamp = Copy("cell_strip");
            lamp.Position = new Vector3(light.Position.X, roof.CeilingHeight, light.Position.Z);
            foreach (var mesh in lamp.FindChildren("*", "MeshInstance3D", true, false).Prepend(lamp).OfType<MeshInstance3D>())
            {
                mesh.Layers = ClassicWorldPreview.CaveCeilingLayer;
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
            lamp.SetMeta("source_light", light.GetMeta("source_serial"));
            parent.AddChild(lamp);
            light.SetMeta("source_light_origin", light.Position);
            light.Position = lamp.Position - Vector3.Up * .29f;
            light.LightColor = new Color("ffe8bd");
            light.LightVolumetricFogEnergy = .53f;
            light.OmniAttenuation = 1.05f;
            light.LightEnergy *= 1.14f;
        }
    }

    internal float Cover(Node3D parent, Dictionary<int, float> overhead, ClassicSurfaceDetail detail, IEnumerable<int>? drops)
    {
        if (overhead.Count == 0) return 0;
        var floor = overhead.Keys.ToHashSet();
        if (drops is not null) floor.ExceptWith(drops);
        foreach (var (tile, bound) in _walls)
            if (_seams[tile] == "masonry_course") detail.AddMasonry(tile, bound, floor);
        return ClassicStoneCeiling.Build(parent, overhead, _walls.Values, Copy);
    }

    internal void BindStation(ClassicPlayerBody body, string model) => body.AttachStation(Copy(model));

    // A blocked seam between two visible pieces can have one transparent
    // collision record between its ends. Bridge only the uncovered part of
    // those spans. An unoccupied square and an actual doorway stay open.
    internal void Join(Node3D parent, HashSet<int> wallBlocks)
    {
        var joins = new Node3D { Name = "SourceMasonryJoints" };
        parent.AddChild(joins);
        foreach (var (tile, shell) in _walls)
            foreach (var stride in new[] { 1, ClassicHexGrid.Width })
                for (var distance = 1; distance <= 2; distance++)
                {
                    var next = tile + distance * stride;
                    if (stride == 1 && next / ClassicHexGrid.Width != tile / ClassicHexGrid.Width) break;
                    if (!_walls.TryGetValue(next, out var otherShell))
                    {
                        if (!wallBlocks.Contains(next)) break;
                        continue;
                    }
                    if (_seams[tile] is not { } joint || _seams[next] != joint) break;
                    var a = _cores[tile];
                    var b = _cores[next];
                    var alongX = stride == 1;
                    var gap = alongX ? a.Position.X - b.End.X : b.Position.Z - a.End.Z;
                    var low = alongX ? Math.Max(shell.Position.Z, otherShell.Position.Z) : Math.Max(shell.Position.X, otherShell.Position.X);
                    var high = alongX ? Math.Min(shell.End.Z, otherShell.End.Z) : Math.Min(shell.End.X, otherShell.End.X);
                    if (gap <= .0005f || high - low < .07f) break;
                    var middle = (low + high) * .5f;
                    var cover = Copy(joint);
                    cover.Position = alongX ? new(b.End.X + gap / 2, 0, middle) : new(middle, 0, a.End.Z + gap / 2);
                    cover.RotationDegrees = new(0, alongX ? 0 : 90, 0);
                    // The sleeve is slightly recessed so its skins never
                    // occupy the exact same plane as the dressed ends.
                    cover.Scale = new(gap + .098f, .998f, Math.Clamp((high - low) / .62f, .62f, .925f));
                    foreach (var piece in cover.FindChildren("*", "MeshInstance3D", true, false).Prepend(cover).OfType<MeshInstance3D>())
                        piece.Layers = ClassicWorldPreview.ModelLayer;
                    cover.SetMeta("from_tile", tile);
                    cover.SetMeta("to_tile", next);
                    joins.AddChild(cover);
                    break;
                }
        parent.SetMeta("closed_masonry_seams", joins.GetChildCount());
    }

    public void Dispose()
    {
        foreach (var item in _parts.Values) item.Free();
        _parts.Clear();
        _surfaces.Clear();
    }
}
