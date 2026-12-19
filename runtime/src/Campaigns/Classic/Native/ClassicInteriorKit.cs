using System.Text.Json;
using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicInteriorBinding(int Type, string Art, string Model, float X = 0, float Y = 0, float Z = 0,
    float Yaw = 0, float Width = 1, float Depth = 1, float Height = 1, int Frames = 1, bool Sconce = false,
    ClassicMovingPart[]? Parts = null, bool Water = false, bool Structural = true, string? Joint = "masonry_course", string? LoweredFloor = null,
    float? Back = null, string? Follows = null);
internal sealed record ClassicMovingPart(string Model, float X = 0, float Y = 0, float Z = 0,
    float Pitch = 0, float Yaw = 0, float HingeX = 0, float HingeY = 0, float HingeZ = 0);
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

    private Node3D Copy(string name)
    {
        if (!_parts.TryGetValue(name, out var prototype))
        {
            prototype = ClassicAuthoredScenery.LoadModel("res://assets/classic/architecture/" + name + ".glb");
            try
            {
                var source = name.StartsWith("cell_", StringComparison.Ordinal)
                    ? assets.Recipe.IndustrialFinish ?? throw new InvalidDataException("Missing industrial finish.")
                    : assets.Recipe.OutdoorStone ?? throw new InvalidDataException("Missing worked stone surface.");
                ClassicAssembly.Dress(prototype, assets.Material(source), _surfaces);
                foreach (var material in _surfaces.Values)
                    if (!cuts.Contains(material)) cuts.Add(material);
                _parts.Add(name, prototype);
            }
            catch { prototype.Free(); throw; }
        }
        return ClassicDonorPresentation.CloneStatic(prototype);
    }

    internal Node3D Build(ClassicInteriorBinding binding, Fallout1NativeFrmFrame frame, int frameIndex, Vector3 anchor, int tile)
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
                Position = new(binding.X, binding.Y, binding.Z),
                RotationDegrees = new(0, binding.Yaw, 0),
                Scale = new(binding.Width, binding.Height, binding.Depth)
            };
            result.AddChild(mount);
            if (binding.Parts is { } leaves)
            {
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
                _walls[tile] = _walls.TryGetValue(tile, out var other) ? other.Merge(bounds) : bounds;
            }
            result.SetMeta("physical_item_anchor", true);
            result.SetMeta("authored_model", "architecture/" + binding.Model);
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
            if (binding.Back.HasValue || binding.Follows is not null) _attachments.Add((binding, tile, result, mount));
            return result;
        }
        catch { result.Free(); throw; }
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
                    { open.Enqueue(next); continue; }
                    var lining = Copy("masonry_course");
                    var normal = side ? Vector3.Right : Vector3.Back;
                    var offset = Math.Sign(step) * ((side ? .8660254f : 1) + .19f);
                    _rim.Add((Fo1HexMath.FloorPatchCenter(current) + normal * offset, -Math.Sign(step) * normal));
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

    internal void MountEquipment(Node3D parent, Func<int, ClassicGroundBinding?> ground, Action<string> failure)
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
            if (best > 1.85f)
            {
                failure($"No backing wall for {binding.Model} on tile {tile}.");
                continue;
            }
            offsets[(tile, binding.Model)] = side * shift;
            mount.Position += side * shift;
            mount.SetMeta("wall_offset", shift);
            count++;
        }
        foreach (var (binding, tile, _, mount) in _attachments)
        {
            if (binding.Follows is not { } host) continue;
            if (offsets.TryGetValue((tile, host), out var delta))
                mount.Position += delta;
            else failure($"No {host} socket for {binding.Model} on tile {tile}.");
        }
        parent.SetMeta("mounted_fittings", count);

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

    internal void BindStation(ClassicPlayerBody body, string model) => body.AttachStation(Copy(model));

    // A blocked seam between two visible pieces can have one transparent
    // collision record between its ends. Bridge only the uncovered part of
    // those spans. An unoccupied square and an actual doorway stay open.
    internal void Join(Node3D parent, HashSet<int> wallBlocks)
    {
        var joins = new Node3D { Name = "SourceMasonryJoints" };
        parent.AddChild(joins);
        foreach (var (tile, a) in _walls)
            foreach (var stride in new[] { 1, ClassicHexGrid.Width })
                for (var distance = 1; distance <= 2; distance++)
                {
                    var next = tile + distance * stride;
                    if (stride == 1 && next / ClassicHexGrid.Width != tile / ClassicHexGrid.Width) break;
                    if (!_walls.TryGetValue(next, out var b))
                    {
                        if (!wallBlocks.Contains(next)) break;
                        continue;
                    }
                    if (_seams[tile] is not { } joint || _seams[next] != joint) break;
                    var alongX = stride == 1;
                    var gap = alongX ? b.Position.X - a.End.X : b.Position.Z - a.End.Z;
                    var low = alongX ? Math.Max(a.Position.Z, b.Position.Z) : Math.Max(a.Position.X, b.Position.X);
                    var high = alongX ? Math.Min(a.End.Z, b.End.Z) : Math.Min(a.End.X, b.End.X);
                    if (gap <= .002f || gap > 1.4f || high - low < .09f) break;
                    var middle = (low + high) * .5f;
                    var cover = Copy(joint);
                    cover.Position = alongX ? new(a.End.X + gap / 2, 0, middle) : new(middle, 0, a.End.Z + gap / 2);
                    cover.RotationDegrees = new(0, alongX ? 0 : 90, 0);
                    // The sleeve is slightly recessed so its skins never
                    // occupy the exact same plane as the dressed ends.
                    cover.Scale = new(gap + .077f, .998f, Math.Clamp((high - low) / .62f, .62f, .947f));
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
