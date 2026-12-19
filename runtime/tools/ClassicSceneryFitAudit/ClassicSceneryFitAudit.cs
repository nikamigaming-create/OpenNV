using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>Geometry fitting checks; these do not certify model likeness or campaign parity.</summary>
public sealed partial class ClassicSceneryFitAudit : Node
{
    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            Synthetic();
            CheckPivot();
            GD.Print("OPENNV_CLASSIC_SCENERY_FIT_CONTRACT_PASS indexed=true transformed=true hiddenExcluded=true articulation=true");
            if (args.Length > 0 && args[0] == "--rooms")
            {
                GetTree().Quit(await Rooms(args));
                return;
            }
            if (args.Length == 0) { GetTree().Quit(); return; }
            if (args.Length is not (1 or 2)) throw new ArgumentException("Provide Fallout 1 and optionally the New Vegas installation.");
            using var source = Fallout1OwnedContentSource.LoadInstall(args[0]);
            var art = new ClassicArtCache(path => source.Read(path).Bytes);
            var recipe = JsonSerializer.Deserialize<ClassicAuthoredSceneryRecipe>(
                Godot.FileAccess.GetFileAsString("res://config/classic-authored-scenery-v1.json"))!;
            var policy = JsonSerializer.Deserialize<ClassicBlockoutPolicy>(
                Godot.FileAccess.GetFileAsString("res://config/classic-blockout-v1.json"))!;
            var pixelsPerMeter = policy.PixelsPerMeter;
            using var scenery = new ClassicAuthoredScenery();
            if (args.Length == 2)
            {
                using var assets = new ClassicOwnedWorldAssets(args[1]);
                CheckMounts(scenery, recipe, art, assets, pixelsPerMeter);
            }
            var failures = new List<string>(); var checkedFits = 0; var worst = 0f; var worstCenter = 0f;
            foreach (var binding in recipe.Bindings.Where(row => row.OwnedSurface is null && row.VisualPlacement is null && !row.Model.StartsWith("arroyo/", StringComparison.Ordinal)))
                for (var rotation = 0; rotation < 6; rotation++)
                {
                    var path = "art/scenery/" + binding.Art;
                    var frame = art.Frame(path, rotation);
                    var prop = scenery.Prop(path, art, frame.Frame, pixelsPerMeter, sourceRotation: rotation)!;
                    try
                    {
                        prop.Rotation = new(0, -rotation * Mathf.Pi / 3, 0);
                        var measured = ExactProjection(prop, pixelsPerMeter);
                        var fitted = Math.Max(measured.Size.X / frame.Frame.Width, measured.Size.Y / frame.Frame.Height);
                        var error = Math.Abs(1 - fitted);
                        worst = Math.Max(worst, error);
                        if (error > 0.0001f) failures.Add($"{binding.Art}/{rotation}: fitted extent {fitted}");
                        prop.Position += ClassicSceneryPlacement.ArtOffset(prop, frame.Frame, pixelsPerMeter);
                        var center = ExactProjection(prop, pixelsPerMeter).GetCenter();
                        var expected = new Vector2(frame.Frame.DirectionX + frame.Frame.FrameX,
                            frame.Frame.DirectionY + frame.Frame.FrameY - frame.Frame.Height / 2f);
                        worstCenter = Math.Max(worstCenter, center.DistanceTo(expected));
                        if (center.DistanceTo(expected) > 0.001f) failures.Add($"{binding.Art}/{rotation}: center error {center.DistanceTo(expected)} pixels");
                        checkedFits++;
                    }
                    finally { prop.Free(); }
                }
            GD.Print(JsonSerializer.Serialize(new { checkedFits, worstExtentError = worst, worstCenterErrorPixels = worstCenter, failures, likeness = "unverified" }));
            GetTree().Quit(failures.Count == 0 ? 0 : 1);
        }
        catch (Exception error) { GD.PushError(error.ToString()); GetTree().Quit(1); }
    }

    private async Task<int> Rooms(string[] args)
    {
        if (args.Length is not (5 or 8)) throw new ArgumentException("Use --rooms campaign install NV map [elevation tile outputDirectory].");
        IFalloutClassicOwnedSource source = args[1] switch
        {
            "fallout-1" => Fallout1OwnedContentSource.LoadInstall(args[2]),
            "fallout-2" => Fo2NativeOwnedSource.LoadInstall(args[2]),
            _ => throw new ArgumentException("Select a classic campaign.")
        };
        using var catalog = new ClassicMapCatalog(source, args[1]);
        using var assets = new ClassicOwnedWorldAssets(args[3], System.Environment.GetEnvironmentVariable("OPENNV_TEST_FO3_ROOT"));
        using var scenery = new ClassicAuthoredScenery();
        var map = catalog.Load(args[4]);
        var missing = 0;
        var checkedLevels = 0;
        foreach (var elevation in map.Map.Elevations.Keys.Order())
        {
            if (args.Length == 8 && int.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture) != elevation) continue;
            var world = ClassicWorldPreview.Build(this, catalog, map.Path, elevation,
                sharedAssets: assets, sharedAuthored: scenery);
            try
            {
                checkedLevels++;
                var (articulations, frames) = CheckAssemblies(world, catalog, map);
                var visibleWalls = world.VisibleWallObjects;
                var skipped = world.MissingModels + world.Unresolved.Count;
                missing += skipped;
                var roles = world.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("source_art") &&
                    node is Sprite3D && node is not null && node.HasMeta("presentation")).GroupBy(node =>
                        node.GetMeta("source_art").AsString()).ToDictionary(group => group.Key, group => group.Count());
                GD.Print($"OPENNV_ROOM_CHECK map={map.Path} level={elevation} visibleWalls={visibleWalls} " +
                    $"walls={world.GetMeta("interior_wall_models")} seams={world.GetMeta("closed_masonry_seams")} " +
                    $"mounted={world.GetMeta("mounted_fittings", 0)} lowered={world.GetMeta("lowered_squares", 0)} " +
                    $"articulations={articulations} frames={frames} missing={world.MissingModels} errors={world.Unresolved.Count} sprites={JsonSerializer.Serialize(roles)}");
                if (args.Length == 8)
                {
                    var tile = int.Parse(args[6], System.Globalization.CultureInfo.InvariantCulture);
                    if (!world.Navigation.Walkable.Contains(tile)) throw new InvalidDataException("Inspection tile is blocked.");
                    var foot = world.Relief.Foot(Fo1HexMath.Center(tile));
                    world.Camera.Focus = foot + Vector3.Up;
                    world.Camera.Distance = 15;
                    world.GetChildren().OfType<ClassicPresentationControls>().Single().EnterGameplay();
                    world.ShowPresentationChrome(false);
                    Directory.CreateDirectory(args[7]);
                    foreach (var suffix in new[] { "hex", "eye" })
                    {
                        if (suffix == "eye")
                        {
                            world.Camera.CullMask = world.EyeMask;
                            world.Camera.EnterFirstPerson(foot, Vector3.Forward);
                        }
                        for (var i = 0; i < 4; i++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                        using var image = GetViewport().GetTexture().GetImage();
                        if (image.SavePng(Path.Combine(args[7], args[1] + "-" + suffix + ".png")) != Error.Ok)
                            throw new IOException("Room diagnostic could not be saved.");
                    }
                }
            }
            finally { RemoveChild(world); world.Free(); }
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        if (checkedLevels == 0 || checkedLevels != (args.Length == 8 ? 1 : map.Map.Elevations.Count))
            throw new InvalidDataException("No matching elevation or incomplete interior coverage.");
        if (missing != 0) return 2;
        GD.Print($"OPENNV_ROOM_AUDIT_PASS map={map.Path} levels={checkedLevels}");
        return 0;
    }

    private static (int Assemblies, int Poses) CheckAssemblies(ClassicWorldPreview world, ClassicMapCatalog catalog, ClassicMapLevel map)
    {
        var assemblies = 0;
        var poses = 0;
        var bySerial = map.Objects.TopLevelObjects.ToDictionary(row => row.Serial);
        foreach (var item in world.GetChildren().OfType<ClassicInteriorAssembly>().Where(node => node.HasMotion))
        {
            var serial = item.GetMeta("source_serial").AsInt32();
            var source = bySerial[serial];
            var path = item.GetMeta("source_art").AsString();
            var bytes = catalog.Read(path, out _);
            var count = Fallout1NativeFrmReader.ReadFirstFrame(bytes, source.Rotation).FramesPerDirection;
            var initial = item.GetMeta("source_pose").AsInt32();
            var anchor = item.Transform;
            var parts = item.GetChild<Node3D>(0).GetChildren().OfType<Node3D>().ToArray();
            var neutral = parts.Select(part => part.Transform).ToArray();
            var water = parts.OfType<MeshInstance3D>().Select(node => node.MaterialOverride).OfType<ShaderMaterial>()
                .FirstOrDefault(material => material.GetShaderParameter("phase").VariantType == Variant.Type.Float);
            var previous = Array.Empty<Transform3D>();
            for (var i = 0; i < count; i++)
            {
                _ = Fallout1NativeFrmReader.ReadFrame(bytes, source.Rotation, i);
                item.Pose(i, count);
                var box = ClassicSceneryPlacement.Bounds(item);
                if (!box.IsFinite() || !box.HasVolume() || item.Transform != anchor || item.GetMeta("source_pose").AsInt32() != i)
                    throw new InvalidDataException($"Invalid moving assembly or anchor at {path} serial {serial} pose {i}.");
                var current = parts.Select(part => part.Transform).ToArray();
                if (water is not null)
                {
                    if (!Mathf.IsEqualApprox(water.GetShaderParameter("phase").AsSingle(), i / (float)count))
                        throw new InvalidDataException($"Invalid water phase for {path} at frame {i}.");
                }
                else if (i > 0 && current.SequenceEqual(previous))
                    throw new InvalidDataException($"Static pose for {path} serial {serial} frame {i}.");
                previous = current;
                poses++;
            }
            for (var i = count - 1; i >= initial; i--) item.Pose(i, count);
            if (item.Transform != anchor || !neutral.SequenceEqual(parts.Select(part => part.Transform)))
                throw new InvalidDataException($"Reverse animation failed to restore local transforms for {path} serial {serial}.");
            assemblies++;
        }
        return (assemblies, poses);
    }

    private static void CheckPivot()
    {
        var root = new ClassicInteriorAssembly { Position = new(-2, 1, 3) };
        try
        {
            var leaf = new Node3D { Position = new Vector3(0, 1, 1) };
            root.AddChild(leaf);
            root.AddPart(leaf, new ClassicMovingPart("hinge", Pitch: -90, HingeY: 1));
            var rest = leaf.Transform;
            root.Pose(2, 3);
            if (!leaf.Position.IsEqualApprox(new Vector3(0, 2, 0)))
                throw new InvalidDataException("Hinged lid departed from its hinge.");
            root.Pose(1, 3);
            var middle = leaf.Transform;
            root.Pose(0, 3);
            if (leaf.Transform != rest) throw new InvalidDataException("Closure did not restore the lid.");
            root.Pose(1, 3);
            if (leaf.Transform != middle) throw new InvalidDataException("Frame pose depends on animation direction.");
            foreach (var (index, count) in new[] { (-1, 3), (3, 3), (1, 4), (0, 1) })
            {
                try
                {
                    root.Pose(index, count);
                    throw new InvalidOperationException("Invalid articulation was accepted.");
                }
                catch (InvalidDataException) { }
            }
            if (leaf.Transform != middle) throw new InvalidDataException("Invalid pose moved the assembly.");
        }
        finally { root.Free(); }
    }

    private static void CheckMounts(ClassicAuthoredScenery scenery, ClassicAuthoredSceneryRecipe recipe, ClassicArtCache art,
        ClassicOwnedWorldAssets assets, float pixelsPerMeter)
    {
        var count = 0;
        foreach (var binding in recipe.Bindings.Where(row => row.Mount?.Poses is not null))
        {
            var path = "art/scenery/" + binding.Art;
            var countFrames = art.Frame(path).Frame.FramesPerDirection;
            Aabb? first = null;
            Aabb? last = null;
            for (var i = 0; i < countFrames; i++)
            {
                var frame = art.Frame(path, 0, i);
                var model = scenery.Prop(path, art, frame.Frame, pixelsPerMeter, assets, frameIndex: i)
                    ?? throw new InvalidDataException($"No 3D adapter for {path} frame {i}.");
                try
                {
                    if (model.GetMeta("source_pose").AsInt32() != i || ClassicSceneryPlacement.ArtOffset(model, frame.Frame, pixelsPerMeter) != Vector3.Zero)
                        throw new InvalidDataException($"Moving component slipped from its anchor at frame {i}.");
                    // Rotating the local box sweeps empty corners below the
                    // track. Measure the referenced gear teeth themselves.
                    Aabb? bounds3D = null;
                    ExactProjection(model, pixelsPerMeter, p => bounds3D = bounds3D?.Expand(p) ?? new Aabb(p, Vector3.Zero));
                    var bounds = bounds3D ?? throw new InvalidDataException("Assembly has no surfaces.");
                    if (!bounds.IsFinite() || !bounds.HasVolume() || bounds.Position.Y < -.01f)
                        throw new InvalidDataException($"Invalid mounted geometry at frame {i}: {bounds}");
                    first ??= bounds;
                    last = bounds;
                    count++;
                }
                finally { model.Free(); }
            }
            if (first is null || last is null || first.Value.Position.X >= 0 || first.Value.End.X <= 0 || last.Value.End.X >= -.45f)
                throw new InvalidDataException($"Moving assembly does not clear its aperture for {path}.");
            GD.Print($"OPENNV_CLASSIC_ASSEMBLY_PASS frames={count} closed={first} open={last} gameplay=false");
        }
        if (count == 0) throw new InvalidDataException("No moving assemblies were qualified.");
    }

    private static void Synthetic()
    {
        var root = new Node3D { Position = new(2, 1, -3), Rotation = new(0, 0.3f, 0) };
        try
        {
            var mount = new ClassicAssemblyMount(new(8, 6, 0, 0, 0, 0, 2, 0),
                [new(0, 1, 2, 0), new(-3, 1, 3, 1)]);
            var frame = new Fallout1NativeFrmFrame(4, 10, 2, 0, 0, 0, 8, 6, 0, 0, new byte[48]);
            ClassicAssembly.Pose(root, mount, frame, 0, 1);
            if (root.Position != new Vector3(-3, 1, 3)) throw new InvalidDataException("Assembly translation is missing.");
            try
            {
                ClassicAssembly.Pose(root, mount, frame with { Width = 9 }, 0, 0);
                throw new InvalidDataException("Wrong source dimensions passed.");
            }
            catch (NotSupportedException) { }
            try
            {
                ClassicAssembly.Pose(root, mount, frame, 0, 2);
                throw new InvalidDataException("Out-of-range frame passed.");
            }
            catch (NotSupportedException) { }
            root.Position = new(2, 1, -3);
            root.Rotation = new(0, 0.3f, 0);
            var mesh = new ArrayMesh();
            var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = new Vector3[] { new(0, 0, 0), new(1, 0, 0), new(0, 1, 1), new(100, 100, 100) };
            arrays[(int)Mesh.ArrayType.Index] = new[] { 0, 1, 2 };
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            var child = new MeshInstance3D { Mesh = mesh, Position = new(0.4f, 0, -0.2f), Scale = new(2, 1, 3) };
            root.AddChild(child);
            ClassicWorldAudit.ValidateWallShell(0, null);
            try
            {
                ClassicWorldAudit.ValidateWallShell(1, null);
                throw new InvalidOperationException("Visible source walls passed without their shell.");
            }
            catch (InvalidDataException) { }
            try
            {
                ClassicWorldAudit.ValidateWallShell(1, child);
                throw new InvalidOperationException("An open triangle passed the wall-shell contract.");
            }
            catch (InvalidDataException) { }
            root.AddChild(new MeshInstance3D { Mesh = new BoxMesh { Size = Vector3.One * 100 }, Visible = false });
            var exact = ExactProjection(root);
            var measured = ClassicSceneryPlacement.Project(root, 32);
            if (exact.Position.DistanceTo(measured.Position) > 0.0001f || exact.Size.DistanceTo(measured.Size) > 0.0001f)
                throw new InvalidDataException("Projected scenery includes empty box corners, unused vertices or hidden geometry.");
        }
        finally { root.Free(); }
    }

    private static Rect2 ExactProjection(Node3D root, float pixelsPerMeter = 32, Action<Vector3>? visitPoint = null)
    {
        Rect2? result = null;
        void Visit(Node3D node, Transform3D parent)
        {
            if (!node.Visible) return;
            var placed = parent * node.Transform;
            if (node is MeshInstance3D mesh)
                for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
                {
                    var arrays = mesh.Mesh.SurfaceGetArrays(surface);
                    var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                    foreach (var index in indices.Length == 0 ? Enumerable.Range(0, vertices.Length) : indices)
                    {
                        var point = placed * vertices[index];
                        visitPoint?.Invoke(point);
                        var pixel = new Vector2(-16 * MathF.Sqrt(3) * point.X + 16 * point.Z,
                            4 * MathF.Sqrt(3) * point.X - pixelsPerMeter * point.Y + 12 * point.Z);
                        result = result?.Expand(pixel) ?? new Rect2(pixel, Vector2.Zero);
                    }
                }
            foreach (var child in node.GetChildren().OfType<Node3D>()) Visit(child, placed);
        }
        Visit(root, Transform3D.Identity);
        return result ?? throw new InvalidDataException("No projected vertices.");
    }
}
