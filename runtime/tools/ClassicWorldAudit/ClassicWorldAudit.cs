using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Fallout1;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using System.Text.Json;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicWorldAudit : Node
{
    public override async void _Ready()
    {
        AddChild(new OpenNV.Runtime.Formats.Gamebryo.RuntimeNifApplicationClock());
        try
        {
            var args = OS.GetCmdlineUserArgs();
            var args2 = args;
            var inspectViews = args.Contains("--views", StringComparer.Ordinal);
            var donor = args.FirstOrDefault(argument => argument.StartsWith("--assets=", StringComparison.Ordinal))?[9..];
            var sheet = args.FirstOrDefault(argument => argument.StartsWith("--sheet=", StringComparison.Ordinal))?[8..];
            var scan = args.FirstOrDefault(argument => argument.StartsWith("--scan=", StringComparison.Ordinal))?[7..];
            var look = args.FirstOrDefault(argument => argument.StartsWith("--look=", StringComparison.Ordinal))?[7..];
            args = args.Where(argument => !argument.StartsWith("--", StringComparison.Ordinal)).ToArray();
            if (args.Length < 1) throw new ArgumentException("Provide an owned classic installation, optional MAP/output/campaign/model prefix, and optional candidate recipe/model root.");
            using IFalloutClassicOwnedSource source = args.Length > 3 && args[3] == "fallout-2"
                ? Fo2NativeOwnedSource.LoadInstall(args[0]) : Fallout1OwnedContentSource.LoadInstall(args[0]);
            var maps = args.Length > 1 && args[1] != "all" ? args[1].Split(',') : source.EffectiveLogicalPaths("maps/", ".map");
            // "part:3/8" takes every eighth map from the third on, so that several runs can share the work.
            if (args.Length > 1 && args[1].StartsWith("part:", StringComparison.Ordinal) && args[1][5..].Split('/') is [var part, var parts])
                maps = [.. source.EffectiveLogicalPaths("maps/", ".map").Order(StringComparer.Ordinal).Where((_, index) => index % int.Parse(parts) == int.Parse(part))];
            if (args2.FirstOrDefault(argument => argument.StartsWith("--match=", StringComparison.Ordinal))?[8..] is { } candidates)
            {
                await Match(source, donor ?? throw new ArgumentException("A match needs --assets."), candidates, args[2]);
                GetTree().Quit();
                return;
            }
            if (args2.FirstOrDefault(argument => argument.StartsWith("--people=", StringComparison.Ordinal))?[9..] is { } folk)
            {
                await People(source, donor ?? throw new ArgumentException("A comparison needs --assets."), args[2], folk);
                GetTree().Quit();
                return;
            }
            if (args2.FirstOrDefault(argument => argument.StartsWith("--pairs=", StringComparison.Ordinal))?[8..] is { } some)
            {
                await Pairs(source, donor ?? throw new ArgumentException("A comparison needs --assets."), args[2], some);
                GetTree().Quit();
                return;
            }
            if (args2.FirstOrDefault(argument => argument.StartsWith("--around=", StringComparison.Ordinal))?[9..] is { } only)
            {
                await Around(donor ?? throw new ArgumentException("A look around needs --assets."), args[2], only);
                GetTree().Quit();
                return;
            }
            if (sheet is not null)
            {
                await Sheet(source, donor ?? throw new ArgumentException("A sheet needs --assets."), sheet, args[1].Split(','));
                GetTree().Quit();
                return;
            }
            var failures = new List<string>();
            var elevations = 0;
            if (args.Length == 6) throw new ArgumentException("Candidate recipe and model root must be supplied together.");
            using var authored = args.Length > 6 ? new ClassicAuthoredScenery(
                JsonSerializer.Deserialize<ClassicAuthoredSceneryRecipe>(File.ReadAllText(args[5])) ??
                    throw new InvalidDataException("Candidate recipe is absent."), args[6]) : null;
            using var shared = donor is null ? null : new ClassicOwnedWorldAssets(donor);
            // The rules for a few pictures differ between the two games, so the towns are asked for through the game they belong to.
            var catalog = new ClassicMapCatalog(source, args.Length > 3 ? args[3] : "fallout-1");
            foreach (var path in maps)
            {
                try
                {
                    var map = Fallout1NativeMapReader.Read(source.Read(path, out _));
                    foreach (var elevation in map.Elevations.Keys)
                    {
                        var world = ClassicWorldPreview.Build(this, catalog, path, elevation, sharedAssets: shared, sharedAuthored: authored);
                        try
                        {
                            if (world.Unresolved.Count != 0) failures.Add($"{path}/{elevation}: {world.Unresolved.Count} unresolved objects");
                            if (look is not null)
                            {
                                if (shared is not null) Lay(world, path, source, args.Length > 3 ? args[3] : "fallout-1", shared);
                                await Look(world, path, elevation, look, args[2]);
                            }
                            else if (args.Length > 2 && DisplayServer.GetName() != "headless")
                            {
                                if (args.Length > 4)
                                {
                                    var selected = world.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("authored_model") &&
                                        node.GetMeta("authored_model").AsString().StartsWith(args[4], StringComparison.Ordinal)).ToArray();
                                    if (selected.Length == 0) throw new InvalidDataException("Requested authored model group is absent.");
                                    var bounds = ClassicSceneryPlacement.Bounds(selected[0]);
                                    foreach (var node in selected.Skip(1)) bounds = bounds.Merge(ClassicSceneryPlacement.Bounds(node));
                                    world.Camera.StopShot();
                                    world.Camera.Pitch = .65f;
                                    world.Camera.FrameLevel(bounds);
                                    world.Camera.SaveView();
                                    if (inspectViews)
                                    {
                                        InspectFloors(source, map, elevation, bounds, args[2]);
                                        var views = new (string Name, float Yaw, float Pitch)[]
                                        { ("front", 0, .65f), ("back", MathF.PI, .65f),
                                            ("left", -MathF.PI / 2, .65f), ("right", MathF.PI / 2, .65f),
                                            ("overhead", 0, 1.55f), ("low-oblique", .4f, .28f) };
                                        var distance = world.Camera.Distance;
                                        foreach (var view in views)
                                        {
                                            world.Camera.InspectOrbit(view.Yaw, view.Pitch);
                                            world.Camera.FrameLevel(bounds);
                                            distance = Math.Max(distance, world.Camera.Distance);
                                        }
                                        Directory.CreateDirectory(args[2]);
                                        var poses = new List<object>();
                                        foreach (var view in views)
                                        {
                                            world.Camera.Distance = distance;
                                            world.Camera.InspectOrbit(view.Yaw, view.Pitch);
                                            for (var frame = 0; frame < 4; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                                            using var capture = GetViewport().GetTexture().GetImage();
                                            if (capture.SavePng(Path.Combine(args[2], view.Name + ".png")) != Error.Ok) throw new IOException("Inspection capture failed.");
                                            poses.Add(new
                                            {
                                                view.Name,
                                                view.Yaw,
                                                view.Pitch,
                                                distance,
                                                camera = world.Camera.GlobalTransform.ToString(),
                                                focus = world.Camera.Focus.ToString(),
                                                sourceMap = path,
                                                elevation,
                                                world.SourceSha256
                                            });
                                        }
                                        File.WriteAllText(Path.Combine(args[2], "inspection-views.json"), JsonSerializer.Serialize(poses));
                                        world.Camera.RestoreView();
                                    }
                                    Directory.CreateDirectory(args[2]);
                                    File.WriteAllText(Path.Combine(args[2], "authored-placement.json"), JsonSerializer.Serialize(selected.Select(node => new
                                    {
                                        Serial = node.GetMeta("source_serial").AsInt32(),
                                        Model = node.GetMeta("authored_model").AsString(),
                                        Position = new[] { node.Position.X, node.Position.Y, node.Position.Z },
                                        Basis = node.Basis.ToString(),
                                        Bounds = ClassicSceneryPlacement.Bounds(node).ToString(),
                                        Materials = MaterialState(node)
                                    })));
                                }
                                for (var frame = 0; frame < 4; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                                Directory.CreateDirectory(args[2]);
                                using var image = GetViewport().GetTexture().GetImage();
                                if (image.SavePng(Path.Combine(args[2], Path.GetFileNameWithoutExtension(path.Replace('\\', '/')) + $"-{elevation}.png")) != Error.Ok)
                                    throw new IOException("Could not save the selected private visual diagnostic.");
                            }
                            if (scan is not null) Scan(source, world, path, elevation, scan);
                            var walls = world.FindChild("SourceJoinedWallBlockout", true, false) as MeshInstance3D;
                            if (donor is null) ValidateWallShell(world.VisibleWallObjects, walls);
                            GD.Print($"OPENNV_CLASSIC_WALL_PRESENTATION sourceWallHexes={world.WallHexes} visibleSourceWalls={world.VisibleWallObjects} shell={walls is not null}");
                            elevations++;
                        }
                        finally
                        {
                            RemoveChild(world);
                            world.Free();
                        }
                        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    }
                }
                catch (Exception error) { failures.Add($"{path}: {error.Message}"); }
            }
            foreach (var error in failures) GD.Print($"OPENNV_CLASSIC_WORLD_AUDIT_UNBOUND {error}");
            GD.Print($"OPENNV_CLASSIC_WORLD_AUDIT maps={maps.Count} elevations={elevations} failures={failures.Count} gameplay=false parity=unverified");
            GetTree().Quit(failures.Count == 0 ? 0 : 1);
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
    }

    private static void InspectFloors(IFalloutClassicOwnedSource source, Fallout1NativeMap map,
        int elevation, Aabb bounds, string output)
    {
        var names = Fallout1NativeLists.Read(source.Read("art/tiles/tiles.lst", out _));
        var region = bounds.Grow(3);
        var squares = map.Elevations[elevation].Select((packed, index) => new
        { index, id = (int)(packed & 0xfff), center = Fo1HexMath.FloorPatchCenter(index) })
            .Where(row => row.id != 1 && region.HasPoint(new Vector3(row.center.X, region.GetCenter().Y, row.center.Z))).ToArray();
        var files = squares.Select(row => row.id).Distinct().Select(id =>
        {
            var frame = Fallout1NativeFrmReader.ReadFrame(source.Read("art/tiles/" + names[id], out _), 0, 0);
            var spans = Enumerable.Range(0, frame.Height).Select(y =>
            {
                var opaque = Enumerable.Range(0, frame.Width).Where(x => frame.PaletteIndexes[y * frame.Width + x] != 0).ToArray();
                return new { y, first = opaque.FirstOrDefault(-1), last = opaque.LastOrDefault(-1), count = opaque.Length };
            }).ToArray();
            return new { id, name = names[id], frame.Width, frame.Height, spans };
        }).ToArray();
        Directory.CreateDirectory(output);
        File.WriteAllText(Path.Combine(output, "floor-registration.json"), JsonSerializer.Serialize(new
        {
            map.MapIndex,
            elevation,
            scope = "actual nearby source floor pixels and production mapping; not native pixel parity",
            sourceSampleCorners = new[] { ClassicMapProjection.FloorSample(0, 0), ClassicMapProjection.FloorSample(1, 0),
                ClassicMapProjection.FloorSample(1, 1), ClassicMapProjection.FloorSample(0, 1) },
            squares = squares.Select(row => new
            {
                row.index,
                row.id,
                world = row.center.ToString(),
                sourceTopLeft = ClassicMapProjection.FloorScreen(row.index)
            }),
            files
        }, new JsonSerializerOptions { IncludeFields = true }));
    }

    internal static void ValidateWallShell(int visibleSourceWalls, MeshInstance3D? walls)
    {
        if (visibleSourceWalls < 0 || visibleSourceWalls > 0 && walls is null)
            throw new InvalidDataException("Visible source wall shell is absent.");
        if (walls is null) return; // Only transparent source navigation markers.
        if (walls.Mesh is null || visibleSourceWalls > 0 && walls.Mesh.GetSurfaceCount() == 0)
            throw new InvalidDataException("Visible source wall shell has no geometry.");
        for (var surface = 0; surface < walls.Mesh.GetSurfaceCount(); surface++)
        {
            var arrays = walls.Mesh.SurfaceGetArrays(surface);
            var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (indices.Length == 0 || indices.Length % 3 != 0)
                throw new InvalidDataException("Joined wall shell has no complete indexed triangles.");
            var edges = new Dictionary<(int, int), int>();
            for (var at = 0; at < indices.Length; at += 3)
            {
                var a = points[indices[at]];
                var b = points[indices[at + 1]];
                var c = points[indices[at + 2]];
                if (!a.IsFinite() || !b.IsFinite() || !c.IsFinite() || (b - a).Cross(c - a).LengthSquared() < 1e-12f)
                    throw new InvalidDataException("Joined wall shell contains an invalid triangle.");
                for (var side = 0; side < 3; side++)
                {
                    var first = indices[at + side];
                    var second = indices[at + (side + 1) % 3];
                    var edge = first < second ? (first, second) : (second, first);
                    edges[edge] = edges.GetValueOrDefault(edge) + 1;
                }
            }
            if (edges.Values.Any(count => count != 2)) throw new InvalidDataException("Joined wall shell is open or non-manifold.");
        }
    }
    private static object[] MaterialState(Node3D root) => root.FindChildren("*", "MeshInstance3D", true, false)
        .OfType<MeshInstance3D>().SelectMany(mesh => Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(surface =>
        {
            var material = mesh.GetActiveMaterial(surface) as BaseMaterial3D;
            var arrays = mesh.Mesh.SurfaceGetArrays(surface);
            var colors = arrays[(int)Mesh.ArrayType.Color].VariantType == Variant.Type.Nil
                ? [] : arrays[(int)Mesh.ArrayType.Color].AsColorArray();
            var mean = colors.Length == 0 ? Colors.White : new Color(colors.Average(color => color.R),
                colors.Average(color => color.G), colors.Average(color => color.B));
            return (object)new
            {
                Mesh = mesh.Name.ToString(),
                Surface = surface,
                Material = mesh.GetActiveMaterial(surface)?.ResourceName,
                Shader = (mesh.GetActiveMaterial(surface) as ShaderMaterial)?.Shader?.ResourcePath,
                Albedo = material?.AlbedoColor.ToString(),
                material?.VertexColorUseAsAlbedo,
                material?.VertexColorIsSrgb,
                material?.Roughness,
                material?.ShadingMode,
                ColorCount = colors.Length,
                MeanColor = new[] { mean.R, mean.G, mean.B }
            };
        })).ToArray();
}
