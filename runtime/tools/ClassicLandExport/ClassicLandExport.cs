using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Writes the connected land of a campaign and the maps of its towns in a neutral form another engine can read: metres, Y up,
/// one list of shapes with the places they stand in, and what each surface is made of. The result is made from the player's
/// own installation. It belongs on that computer only and never in a repository or a package.
/// Arguments: install, campaign, New Vegas data, Fallout 3 data or "-", output folder, then "land", "ways", "sites", "growth" or map paths with "@elevation".
/// </summary>
public sealed partial class ClassicLandExport : Node3D
{
    private const uint Shown = ClassicWorldPreview.SharedLayer | ClassicWorldPreview.ModelLayer | ClassicWorldPreview.CaveCeilingLayer | ClassicWorldPreview.PresentationLayer;
    private static readonly JsonSerializerOptions Plain = new() { WriteIndented = false };
    private static readonly JsonSerializerOptions Named = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private string _out = "";
    private readonly HashSet<string> _writtenPictures = new(StringComparer.Ordinal);

    public override void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs(); if (args.Length < 6) throw new ArgumentException("Provide install, campaign, New Vegas Data, Fallout 3 Data or -, output folder and what to write.");
            _out = Path.Combine(args[4], args[1]); Directory.CreateDirectory(Path.Combine(_out, "textures")); Directory.CreateDirectory(Path.Combine(_out, "maps"));
            using IFalloutClassicOwnedSource source = args[1] == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
            using var catalog = new ClassicMapCatalog(source, args[1]); using var assets = args[3] == "-" ? new ClassicOwnedWorldAssets(args[2]) : new ClassicOwnedWorldAssets(args[2], args[3]);
            var tasks = args.Skip(5).ToArray();
            foreach (var task in tasks)
            {
                var clock = System.Diagnostics.Stopwatch.StartNew();
                if (task == "land") Land(catalog, assets, args[1]);
                else if (task == "ways") Ways(catalog, args[1]);
                else if (task is "sites" or "growth")
                {
                    var country = Raise(catalog, assets, whole: true);
                    try
                    {
                        if (task == "sites") Sites(country, assets, args[1]);
                        Growth(country, assets, args[1]);
                    }
                    finally { Lower(country); }
                }
                else Town(catalog, assets, task);
                GD.Print($"OPENNV_CLASSIC_EXPORT {args[1]} {task} ms={clock.ElapsedMilliseconds}");
            }
            GetTree().Quit();
        }
        catch (Exception error) { GD.PushError(error.ToString()); GetTree().Quit(1); }
    }

    // The land as the game raises it. Sites and growth are put up only when asked for.
    private ClassicCountry Raise(ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, bool whole)
    {
        var country = new ClassicCountry();
        AddChild(country);
        country.Configure(catalog, new ClassicArtCache(path => catalog.Read(path, out _)), assets);
        if (whole) country.Finish();
        return country;
    }

    private void Lower(ClassicCountry country)
    {
        RemoveChild(country);
        country.Free();
    }

    private static void Raw<T>(string path, T[] values) where T : unmanaged => File.WriteAllBytes(path, MemoryMarshal.AsBytes(values.AsSpan()).ToArray());
    private static float[] Pair(Vector2 at) => [at.X, at.Y];

    private void Land(ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, string campaign)
    {
        var country = Raise(catalog, assets, whole: false);
        var map = country.Map;
        Raw(Path.Combine(_out, "heights.f32"), map.Heights); Raw(Path.Combine(_out, "road.f32"), map.Road); Raw(Path.Combine(_out, "water.u8"), [.. map.Water.Select(wet => (byte)(wet ? 1 : 0))]);
        File.WriteAllBytes(Path.Combine(_out, "colours.rgba8"), map.Colours[..(map.Width * map.Height * 4)]);
        var middle = ClassicCountry.Middle;
        File.WriteAllText(Path.Combine(_out, "land.json"), JsonSerializer.Serialize(new
        {
            schema = "opennv-classic-land-export/v1",
            campaign,
            width = map.Width,
            height = map.Height,
            metres = ClassicCountryMap.Metres,
            sea = ClassicCountryMap.Sea,
            east = Pair(ClassicCountryMap.East),
            south = Pair(ClassicCountryMap.South),
            middle = new[] { middle.X, middle.Y, middle.Z },
            half = new[] { ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong },
            places = map.Places.Select(place => new
            {
                area = place.Area,
                name = place.Name.Trim(),
                at = Pair(place.At),
                level = place.Level,
                sea = place.AtSea,
                under = place.Under,
                opens = Pair(place.Opens),
                ways = place.Ways.Select(way => new { name = way.Name, map = way.MapPath, elevation = way.Elevation, tile = way.Tile, rotation = way.Rotation })
            }),
            roads = map.Roads.Select(road => road.Select(Pair)),
            sites = map.Sites.Select(site => new { name = site.Recipe.Name, story = site.Recipe.Story, at = Pair(site.At), yaw = site.Yaw, level = site.Level, clear = site.Recipe.Clear }),
            lost = map.Lost,
        }, Plain));
        Lower(country);
    }

    // Where every edge, stair, ladder and lift of the campaign leads. An edge without a destination opens the world map.
    private void Ways(ClassicMapCatalog catalog, string campaign)
    {
        static object? Place(ClassicMapExit? exit) => exit is null ? null : new { map = exit.MapPath, elevation = exit.Elevation, tile = exit.Tile, rotation = exit.Rotation };
        ClassicMapExit? Over(IReadOnlyList<int> values) =>
            values[0] is ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex ? null : new(catalog.ResolveMap(values[0]), values[2], values[1], values[3]);
        var maps = catalog.Maps.Select(path =>
        {
            var level = catalog.Load(path);
            var objects = level.Objects.TopLevelObjects;
            return new
            {
                map = path,
                floors = level.Map.Elevations.Keys.Order().Select(elevation => new { elevation, name = catalog.ElevationName(path, elevation) }),
                entering = new { elevation = level.Map.EnteringElevation, tile = level.Map.EnteringTile, rotation = level.Map.EnteringRotation },
                edges = objects.Where(row => Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) && row.InstanceValues.Count == 4).Select(row => new { row.Serial, row.Tile, row.Elevation, to = Place(Over(row.InstanceValues)) }),
                climbs = objects.Where(ClassicPassages.Is).Select(row => new { row.Serial, row.Tile, row.Elevation, to = Place(ClassicPassages.Through(catalog, level, row)) }),
            };
        }).ToArray();
        var lifts = new ClassicElevators(catalog).Stops.Select(stop => new { line = stop.Type, stop.Floor, stop.Map, stop.Elevation, stop.Tile, stop.Arrival });
        File.WriteAllText(Path.Combine(_out, "ways.json"), JsonSerializer.Serialize(new { schema = "opennv-classic-ways-export/v1", campaign, maps, lifts }, Named));
    }

    // Every hand-made site as one export, each about its own middle. The things stand where the game itself put them.
    private void Sites(ClassicCountry country, ClassicOwnedWorldAssets assets, string campaign)
    {
        var book = new Book(this, assets);
        var numbers = country.Map.Sites.Select((site, number) => (site.Recipe.Name, number)).ToDictionary(row => row.Name, row => row.number);
        foreach (var made in country.Sites.GetChildren().SelectMany(root => root.GetChildren()).OfType<Node3D>().Where(node => node.HasMeta("source_site")).ToArray())
        {
            var number = numbers[made.GetMeta("source_site").AsString()];
            var site = country.Map.Sites[number];
            var middle = ClassicCountryMap.Ground(site.At);
            made.Position -= new Vector3(middle.X, site.Level, middle.Y);
            book.Put(made, new() { ["site"] = number, ["model"] = made.GetMeta("source_model").AsString() });
        }
        book.Save(Path.Combine(_out, "maps", "sites"), new() { ["campaign"] = campaign, ["missing"] = country.Sites.Missing });
    }

    // Reuse the completed country. Each model is written once with its actual instance transforms.
    private void Growth(ClassicCountry country, ClassicOwnedWorldAssets assets, string campaign)
    {
        var growth = new Book(this, assets);
        var solids = ClassicCountryKind.All.ToLookup(kind => kind.Model, kind => kind.Solid);
        foreach (var group in country.Growth.Standing().GroupBy(item => (item.Model, item.Shape)))
        {
            var poses = group.Select(item => item.Place).OrderBy(p => p.Origin.X).ThenBy(p => p.Origin.Z)
                .ThenBy(p => p.Origin.Y).ToArray();
            growth.Grove(group.Key.Model, group.Key.Shape, solids[group.Key.Model].First(), poses, country);
        }
        growth.Save(Path.Combine(_out, "maps", "growth"), new()
        {
            ["campaign"] = campaign,
            ["missing"] = country.Growth.Missing,
            ["unsupported"] = growth.Left,
            ["rule"] = "opennv-classic-standing/v1"
        });
    }

    private void Town(ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, string task)
    {
        var cut = task.LastIndexOf('@'); var path = cut < 0 ? task : task[..cut]; var level = catalog.Load(path); var elevation = cut < 0 ? level.Map.EnteringElevation : int.Parse(task[(cut + 1)..]);
        var preview = ClassicWorldPreview.Build(this, catalog, path, elevation, sharedAssets: assets); var book = new Book(this, assets);
        foreach (var child in preview.GetChildren().OfType<Node3D>())
        {
            var name = child.Name.ToString(); if (name is "DistantRelief" or "GroundBeyond" || child is ClassicCreatureBody or Camera3D or DirectionalLight3D) continue;
            var said = new Dictionary<string, object?> { ["name"] = name };
            foreach (var key in new[] { "source_serial", "source_tile", "source_art", "owned_model", "authored_model", "wall_piece", "hung_on_wall" }) if (child.HasMeta(key)) said[key] = child.GetMeta(key).VariantType switch { Variant.Type.Int => child.GetMeta(key).AsInt64(), Variant.Type.Bool => child.GetMeta(key).AsBool(), _ => child.GetMeta(key).ToString() };
            book.Put(child, said);
        }
        var pictures = new ClassicArtCache(name => catalog.Read(name, out _));
        string Art(Fallout1NativeMapObject row) { try { return row.Prototype.ObjectType == 1 ? pictures.Critter(row.Fid, row.Frame).Item1 : Fallout1NativePrototypeReader.ResolveArt(catalog, row.Fid); } catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException) { return ""; } }
        object Thing(Fallout1NativeMapObject row)
        {
            var at = row.Tile is >= 0 and < ClassicHexGrid.Count ? Fo1HexMath.Center(row.Tile) : Vector3.Zero;
            return new
            {
                serial = row.Serial,
                pid = row.Pid,
                fid = row.Fid,
                type = row.Prototype.ObjectType,
                subtype = row.Prototype.Subtype,
                tile = row.Tile,
                at = new[] { at.X, at.Y, at.Z },
                rotation = row.Rotation,
                flags = row.Flags,
                script = row.ScriptId,
                door = row.Prototype.ObjectType == 2 && ClassicDoorWorld.IsDoor(row),
                art = Art(row),
                values = row.InstanceValues,
                quantity = row.Quantity,
                light = row.LightRadius,
                inventory = row.Inventory.Select(Thing).ToArray()
            };
        }
        var names = Fallout1NativeLists.Read(catalog.Read("art/tiles/tiles.lst", out _)); var tiles = level.Map.Elevations[elevation]; string Tile(uint id) => id < names.Count ? names[(int)id] : "";
        book.Save(Path.Combine(_out, "maps", Path.GetFileNameWithoutExtension(path) + "-" + elevation), new()
        {
            ["map"] = path,
            ["title"] = catalog.DisplayName(path),
            ["elevation"] = elevation,
            ["outdoors"] = preview.Outdoors,
            ["entering"] = new[] { level.Map.EnteringTile, level.Map.EnteringRotation },
            ["walkable"] = preview.Navigation.Walkable.ToArray(),
            ["blocked"] = preview.Navigation.Blocked.ToArray(),
            ["sprites"] = preview.SpriteFallbackObjects,
            ["unresolved"] = preview.MissingModels,
            ["left_out"] = book.Left,
            ["floors"] = tiles.Select(row => { var id = (uint)row & 0xfff; var floor = Tile(id); return id == 1 ? -1 : (int)id; }).ToArray(),
            ["roofs"] = tiles.Select(row => { var id = ((uint)row >> 16) & 0xfff; return id == 1 ? -1 : (int)id; }).ToArray(),
            ["tile_names"] = tiles.SelectMany(row => new[] { (uint)row & 0xfff, ((uint)row >> 16) & 0xfff }).Distinct().ToDictionary(id => id.ToString(), Tile),
            ["grounds"] = tiles.SelectMany(row => new[] { (uint)row & 0xfff, ((uint)row >> 16) & 0xfff }).Distinct().Where(id => Tile(id) != "" && assets.GroundBinding(Tile(id)) is not null).ToDictionary(id => id.ToString(), id =>
                { var row = assets.GroundBinding(Tile(id))!; return new { wild = row.Wild, enclosed = row.Enclosed, paved = row.Paved, woven = row.Woven, albedo = row.Surface.Albedo, normal = row.Surface.Normal, game = row.Surface.SourceGame, tint = row.Surface.Tint, metres = row.Surface.RepeatMeters }; }),
            ["objects"] = level.Objects.TopLevelObjects.Where(row => row.Elevation == elevation).Select(Thing).ToArray(),
            ["lights"] = preview.FindChildren("*", "OmniLight3D", true, false).OfType<OmniLight3D>().Select(light => { var at = Book.Within(preview, light); return new { at = new[] { at.Origin.X, at.Origin.Y, at.Origin.Z }, colour = new[] { light.LightColor.R, light.LightColor.G, light.LightColor.B }, energy = light.LightEnergy, range = light.OmniRange }; }).ToArray(),
        });
        GD.Print($"OPENNV_CLASSIC_EXPORT_MAP {path}@{elevation} shapes={book.Shapes} things={book.Things} surfaces={book.Surfaces} corners={book.Corners} pictures={book.Pictures} instanced={book.Many}");
        foreach (var piece in book.Left) GD.Print($"OPENNV_CLASSIC_EXPORT left out of {path}@{elevation}: {piece}");
        RemoveChild(preview); preview.Free();
    }

    /// <summary>One list of shapes, surfaces and pictures, and where everything stands.</summary>
    private sealed class Book(ClassicLandExport owner, ClassicOwnedWorldAssets assets)
    {
        private static readonly Regex Uniform = new(@"^\s*(?:global\s+|instance\s+)?uniform\s+(?:\w+\s+)?(\w+)\s+(\w+)\s*(?:[:=;\[])", RegexOptions.Multiline);
        private readonly MemoryStream _data = new();
        private readonly List<object> _pieces = [], _shapes = [], _things = [], _materials = [], _pictures = [];
        private readonly Dictionary<(ulong, int), int> _pieceOf = []; private readonly Dictionary<string, int> _pieceSame = [], _shapeSame = [], _pictureSame = [], _materialSame = [];
        private readonly Dictionary<ulong, int> _materialOf = [], _pictureOf = []; private readonly Dictionary<ulong, string> _paths = [];
        private readonly List<GodotObject> _held = [];
        internal int Shapes => _shapes.Count; internal int Things => _things.Count; internal int Surfaces => _materials.Count; internal int Pictures => _pictures.Count; internal int Corners { get; private set; }
        internal int Many { get; private set; }
        // One bad piece is left out and named, so that the rest of the land can still be built.
        private const int Broken = -2;
        internal List<string> Left { get; } = [];
        private void Leave(string why, Dictionary<string, object?> said) => Left.Add($"{why}: {string.Join(", ", said.Where(row => row.Key is not "at").Select(row => row.Key + " " + row.Value))}");

        internal static Transform3D Within(Node3D root, Node3D node) { var at = Transform3D.Identity; for (Node? step = node; step is not null && step != root; step = step.GetParent()) if (step is Node3D placed) at = placed.Transform * at; return at; }
        private static float[] Row(Transform3D at) => [at.Basis.X.X, at.Basis.X.Y, at.Basis.X.Z, at.Basis.Y.X, at.Basis.Y.Y, at.Basis.Y.Z, at.Basis.Z.X, at.Basis.Z.Y, at.Basis.Z.Z, at.Origin.X, at.Origin.Y, at.Origin.Z];

        internal void Grove(string model, Mesh shape, float solid, Transform3D[] poses, ClassicCountry country)
        {
            // Keep the native linear transform and the height relative to the actual source terrain.
            // The destination can then compensate for LAND quantisation without rerolling the plants.
            var rows = new float[checked(poses.Length * 12)];
            for (var i = 0; i < poses.Length; ++i)
            {
                var pose = poses[i];
                if (!pose.IsFinite()) throw new InvalidDataException($"Non-finite placement in {model}");
                var at = ClassicCountryMap.Map(new(pose.Origin.X, pose.Origin.Z));
                pose.Origin = new(at.X, pose.Origin.Y - country.Map.HeightAt(at), at.Y);
                Row(pose).CopyTo(rows, 12 * i);
            }
            var tree = new MeshInstance3D { Mesh = shape, Layers = Shown };
            var before = Things;
            try
            {
                Put(tree, new() { ["model"] = model, ["solid"] = solid, ["rows"] = Write(rows), ["count"] = poses.Length });
                if (Things == before) throw new InvalidDataException($"No exportable surfaces in {model}");
            }
            finally { tree.Free(); }
        }

        internal void Put(Node3D root, Dictionary<string, object?> said)
        {
            var parts = new List<object>(); var key = new System.Text.StringBuilder(); Walk(root, Transform3D.Identity); if (parts.Count == 0) return; var name = key.ToString();
            if (!_shapeSame.TryGetValue(name, out var shape)) { _shapeSame.Add(name, shape = _shapes.Count); _shapes.Add(parts); }
            said["shape"] = shape; said["at"] = Row(root.Transform); _things.Add(said);

            void Walk(Node node, Transform3D at)
            {
                if (node is ClassicCreatureBody || node is Node3D { Visible: false }) return;
                if (!at.IsFinite() || !(root.Transform * at).IsFinite())
                {
                    Leave($"Non-finite transform on {node.Name}", said);
                    return;
                }
                if (node is MeshInstance3D { Mesh: not null, Skin: null } mesh && (mesh.Layers & Shown) != 0)
                    for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++) Part(mesh.Mesh, surface, mesh.MaterialOverride ?? mesh.GetActiveMaterial(surface), Row(at), null);
                if (node is MultiMeshInstance3D { Multimesh: { Mesh: not null } many } drawn && (drawn.Layers & Shown) != 0)
                {
                    var visible = many.VisibleInstanceCount < 0 ? many.InstanceCount : many.VisibleInstanceCount;
                    var rows = new float[visible * 12];
                    float[]? extra = many.UseCustomData || many.UseColors ? new float[visible * 4] : null;
                    var count = 0;
                    for (var index = 0; index < visible; index++)
                    {
                        var transform = at * many.GetInstanceTransform(index);
                        if (!transform.IsFinite() || !(root.Transform * transform).IsFinite())
                        {
                            Leave($"Non-finite transform on {node.Name} instance {index}", said);
                            continue;
                        }
                        Row(transform).CopyTo(rows, count * 12);
                        if (extra is not null)
                        {
                            var tone = many.UseCustomData ? many.GetInstanceCustomData(index) : many.GetInstanceColor(index);
                            (extra[count * 4], extra[count * 4 + 1], extra[count * 4 + 2], extra[count * 4 + 3]) = (tone.R, tone.G, tone.B, tone.A);
                        }
                        count++;
                    }
                    if (count > 0)
                    {
                        Many += count;
                        var place = Write(rows, count * 12);
                        var tones = extra is null ? null : Write(extra, count * 4);
                        for (var surface = 0; surface < many.Mesh.GetSurfaceCount(); surface++)
                            Part(many.Mesh, surface, drawn.MaterialOverride ?? many.Mesh.SurfaceGetMaterial(surface), null, new { count, rows = place, tones, custom = many.UseCustomData });
                    }
                }
                foreach (var child in node.GetChildren()) Walk(child, child is Node3D placed ? at * placed.Transform : at);
            }
            void Part(Mesh mesh, int surface, Material? material, float[]? at, object? many)
            {
                var piece = Piece(mesh, surface);
                if (piece == Broken) Leave($"Invalid mesh data on surface {surface}", said);
                if (piece < 0) return;
                var look = material is null ? -1 : Material(material);
                parts.Add(new { piece, material = look, at, many }); key.Append(piece).Append(':').Append(look).Append(':').Append(at is null ? $"many{_things.Count}" : string.Join(',', at.Select(value => MathF.Round(value, 4)))).Append(';');
            }
        }

        private long[] Write<T>(T[] values, int? count = null) where T : unmanaged
        {
            var from = _data.Position;
            var span = values.AsSpan(0, count ?? values.Length);
            _data.Write(MemoryMarshal.AsBytes(span));
            return [from, span.Length];
        }

        private int Piece(Mesh mesh, int surface)
        {
            if (_pieceOf.TryGetValue((mesh.GetInstanceId(), surface), out var known)) return known; _held.Add(mesh);
            using var arrays = mesh.SurfaceGetArrays(surface);
            var points = arrays.Count == 0 ? [] : arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            if (points.Length == 0) return _pieceOf[(mesh.GetInstanceId(), surface)] = -1;
            var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array(); var uvs = arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array(); var tones = arrays[(int)Mesh.ArrayType.Color].AsColorArray(); var order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (points.Length < 3 || points.Any(point => !point.IsFinite()) || normals.Any(normal => !normal.IsFinite())
                || uvs.Any(uv => !uv.IsFinite()) || order.Any(index => (uint)index >= points.Length))
                return _pieceOf[(mesh.GetInstanceId(), surface)] = Broken;
            if (order.Length == 0) order = [.. Enumerable.Range(0, points.Length)];
            using var sum = IncrementalHash.CreateHash(HashAlgorithmName.SHA1); foreach (var bytes in new[] { MemoryMarshal.AsBytes(points.AsSpan()).ToArray(), MemoryMarshal.AsBytes(uvs.AsSpan()).ToArray(), MemoryMarshal.AsBytes(tones.AsSpan()).ToArray(), MemoryMarshal.AsBytes(order.AsSpan()).ToArray() }) sum.AppendData(bytes);
            var name = Convert.ToHexString(sum.GetHashAndReset()); if (_pieceSame.TryGetValue(name, out var same)) return _pieceOf[(mesh.GetInstanceId(), surface)] = same;
            Corners += order.Length / 3; _pieces.Add(new { points = Write(points), normals = Write(normals), uvs = Write(uvs), tones = Write(tones), order = Write(order) });
            return _pieceSame[name] = _pieceOf[(mesh.GetInstanceId(), surface)] = _pieces.Count - 1;
        }

        private int Material(Material material)
        {
            if (_materialOf.TryGetValue(material.GetInstanceId(), out var known)) return known; _held.Add(material); object row;
            if (material is ShaderMaterial { Shader: { } shader } made)
            {
                var values = new SortedDictionary<string, object?>(StringComparer.Ordinal);
                foreach (Match uniform in Uniform.Matches(shader.Code)) { var name = uniform.Groups[2].Value; var value = made.GetShaderParameter(name); if (value.VariantType != Variant.Type.Nil) values[name] = Said(value); }
                row = new
                {
                    kind = shader.ResourcePath is { Length: > 0 } file ? Path.GetFileNameWithoutExtension(file) : "code",
                    mode = Regex.Match(shader.Code, @"render_mode\s+([^;]+);").Groups[1].Value,
                    name = material.ResourceName,
                    values,
                    alpha = material.HasMeta("opennv_nif_alpha_flags") ? material.GetMeta("opennv_nif_alpha_flags").AsInt32() : -1,
                    uses_alpha = shader.Code.Contains("ALPHA =", StringComparison.Ordinal)
                };
            }
            else if (material is BaseMaterial3D plain)
                row = new
                {
                    kind = "standard",
                    name = material.ResourceName,
                    values = new SortedDictionary<string, object?>(StringComparer.Ordinal)
                    {
                        ["albedo"] = Said(plain.AlbedoColor),
                        ["albedo_map"] = plain.AlbedoTexture is { } paint ? Said(paint) : null,
                        ["normal_map"] = plain.NormalEnabled && plain.NormalTexture is { } bumps ? Said(bumps) : null,
                        ["roughness"] = plain.Roughness,
                        ["metallic"] = plain.Metallic,
                        ["emission"] = plain.EmissionEnabled ? Said(plain.Emission * plain.EmissionEnergyMultiplier) : null,
                        ["transparency"] = (int)plain.Transparency,
                        ["cutoff"] = plain.AlphaScissorThreshold,
                        ["cull"] = (int)plain.CullMode,
                        ["uv_scale"] = Said(plain.Uv1Scale),
                        ["triplanar"] = plain.Uv1Triplanar,
                        ["world_triplanar"] = plain.Uv1WorldTriplanar,
                        ["vertex_paint"] = plain.VertexColorUseAsAlbedo,
                        ["unlit"] = plain.ShadingMode == BaseMaterial3D.ShadingModeEnum.Unshaded,
                    }
                };
            else row = new { kind = material.GetClass(), name = material.ResourceName };
            var text = JsonSerializer.Serialize(row, Plain); if (!_materialSame.TryGetValue(text, out var same)) { _materialSame.Add(text, same = _materials.Count); _materials.Add(row); }
            return _materialOf[material.GetInstanceId()] = same;
        }

        private object? Said(Variant value) => value.VariantType switch
        {
            Variant.Type.Bool => value.AsBool(),
            Variant.Type.Int => value.AsInt64(),
            Variant.Type.Float => value.AsSingle(),
            Variant.Type.Vector2 => Pair(value.AsVector2()),
            Variant.Type.Vector3 => (float[])[value.AsVector3().X, value.AsVector3().Y, value.AsVector3().Z],
            Variant.Type.Vector4 => (float[])[value.AsVector4().X, value.AsVector4().Y, value.AsVector4().Z, value.AsVector4().W],
            Variant.Type.Color => (float[])[value.AsColor().R, value.AsColor().G, value.AsColor().B, value.AsColor().A],
            Variant.Type.Transform3D => Row(value.AsTransform3D()),
            Variant.Type.Object => value.AsGodotObject() is Texture2D picture ? new { picture = Picture(picture) } : null,
            _ => value.ToString(),
        };

        private int Picture(Texture2D texture)
        {
            if (_pictureOf.TryGetValue(texture.GetInstanceId(), out var known)) return known; _held.Add(texture);
            if (_paths.Count == 0) foreach (var (path, row) in (Dictionary<string, Texture2D>)typeof(ClassicOwnedWorldAssets).GetField("_textures", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(assets)!) _paths[row.GetInstanceId()] = path;
            using var image = texture.GetImage(); if (image is null || image.IsEmpty()) return _pictureOf[texture.GetInstanceId()] = -1;
            var name = Convert.ToHexString(SHA1.HashData(image.GetData()))[..20]; if (_pictureSame.TryGetValue(name, out var same)) return _pictureOf[texture.GetInstanceId()] = same;
            var file = name + (image.IsCompressed() ? ".dds" : ".png"); var target = Path.Combine(owner._out, "textures", file);
            if (owner._writtenPictures.Add(file)) { var fault = image.IsCompressed() ? image.SaveDds(target) : image.SavePng(target); if (fault != Error.Ok) throw new IOException($"A picture could not be written: {fault} {image.GetFormat()}"); }
            _pictures.Add(new { file, width = image.GetWidth(), height = image.GetHeight(), format = image.GetFormat().ToString(), source = _paths.GetValueOrDefault(texture.GetInstanceId()) ?? (texture.HasMeta("owned_source") ? texture.GetMeta("owned_source").ToString() : null) });
            return _pictureSame[name] = _pictureOf[texture.GetInstanceId()] = _pictures.Count - 1;
        }

        internal void Save(string stem, Dictionary<string, object?> said)
        {
            said["schema"] = "opennv-classic-map-export/v1"; said["shapes"] = _shapes; said["pieces"] = _pieces; said["materials"] = _materials; said["pictures"] = _pictures; said["things"] = _things;
            File.WriteAllBytes(stem + ".bin", _data.ToArray()); File.WriteAllText(stem + ".json", JsonSerializer.Serialize(said, Plain));
        }
    }
}
