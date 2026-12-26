using OpenNV.Runtime.SceneGraph;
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
            CheckOscillation();
            CheckRoof();
            CheckCeilingJoint();
            CheckRoomLighting();
            CheckCastInsignia();
            CheckRoofViews();
            var top = new Aabb(new(1, 0, 2), new(4, .8f, 1.2f));
            var goods = new Aabb(new(3, .27f, 0), new(3.66f, .59f, .68f));
            var shift = ClassicInteriorKit.TableOffset(top, goods);
            if (Math.Abs(goods.Position.Y + shift.Y - top.End.Y) > .002f ||
                (goods.GetCenter() + shift - top.GetCenter()).Cross(Vector3.Up).Length() > .0001f)
                throw new InvalidDataException("Table goods are floating or outside their support.");
            try
            {
                _ = ClassicInteriorKit.TableOffset(top, new Aabb(Vector3.Zero, new Vector3(1, .4f, 4)));
                throw new InvalidOperationException("Crosswise merchandise projected through the wall.");
            }
            catch (InvalidDataException) { }
            CheckCreatureClips();
            GD.Print("OPENNV_CLASSIC_SCENERY_FIT_CONTRACT_PASS indexed=true transformed=true hiddenExcluded=true articulation=true supportedRoof=true");
            if (args.Length > 0 && args[0] is "--survey" or "--rooms")
            {
                var status = args[0] == "--survey" ? await Survey(args) : await Rooms(args);
                // Flush wrappers and native release queues after the batch's
                // scene and resource owners have disposed. This runs only in
                // the audit process, never between gameplay frames.
                GC.Collect();
                GC.WaitForPendingFinalizers();
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                GetTree().Quit(status);
                return;
            }
            if (args.Length == 0)
            {
                GetTree().Quit();
                return;
            }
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
            var failures = new List<string>();
            var checkedFits = 0;
            var worst = 0f;
            var worstCenter = 0f;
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
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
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
                ClassicCaveJointAudit.Check(world, elevation);
                var gaps = ClassicWallSpanAudit.Check(world, map, elevation);
                var skipped = world.MissingModels + world.Unresolved.Count + gaps;
                missing += skipped;
                var roles = world.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("source_art") &&
                    node is Sprite3D && node is not null && node.HasMeta("presentation")).GroupBy(node =>
                        node.GetMeta("source_art").AsString()).ToDictionary(group => group.Key, group => group.Count());
                GD.Print($"OPENNV_ROOM_CHECK map={map.Path} level={elevation} visibleWalls={visibleWalls} " +
                    $"walls={world.GetMeta("interior_wall_models")} seams={world.GetMeta("closed_masonry_seams")} " +
                    $"mounted={world.GetMeta("mounted_fittings", 0)} lowered={world.GetMeta("lowered_squares", 0)} " +
                    $"stoneRoof={world.GetMeta("ceiling_stone_squares", 0)} rise={world.GetMeta("ceiling_rise", 0).AsSingle():F2} " +
                    $"articulations={articulations} frames={frames} missing={world.MissingModels} errors={world.Unresolved.Count} sprites={JsonSerializer.Serialize(roles)}");
                if (args.Length == 8 || DisplayServer.GetName() != "headless")
                {
                    var tile = args.Length == 8 ? int.Parse(args[6], System.Globalization.CultureInfo.InvariantCulture)
                        : world.Navigation.Walkable.MinBy(value => Fo1HexMath.Center(value)
                            .DistanceSquaredTo(Fo1HexMath.Center(map.Map.EnteringTile)));
                    if (!world.Navigation.Walkable.Contains(tile)) throw new InvalidDataException("Inspection tile is blocked.");
                    var foot = world.Relief.Foot(Fo1HexMath.Center(tile));
                    world.Camera.Focus = foot + Vector3.Up;
                    world.Camera.Distance = 15;
                    world.GetChildren().OfType<ClassicPresentationControls>().Single().EnterGameplay();
                    world.ShowPresentationChrome(false);
                    if (args.Length == 8) Directory.CreateDirectory(args[7]);
                    foreach (var suffix in new[] { "hex", "eye" })
                    {
                        if (suffix == "eye")
                        {
                            world.Camera.CullMask = world.EyeMask;
                            world.Camera.EnterFirstPerson(foot, Vector3.Forward);
                        }
                        for (var i = 0; i < 4; i++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                        if (args.Length != 8) continue;
                        using var image = GetViewport().GetTexture().GetImage();
                        if (image.SavePng(Path.Combine(args[7], args[1] + "-" + suffix + ".png")) != Error.Ok)
                            throw new IOException("Room diagnostic could not be saved.");
                    }
                    GD.Print($"OPENNV_ROOM_DRAWS level={elevation} frames=2");
                }
            }
            finally
            {
                RemoveChild(world);
                world.Free();
            }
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

    private static void CheckRoof()
    {
        var covered = Enumerable.Range(32, 13).SelectMany(y => Enumerable.Range(26, 13).Select(x => y * 100 + x)).ToHashSet();
        var center = 3832;
        var open = ClassicStoneCeiling.Span(covered, []);
        var pillar = new Aabb(Fo1HexMath.FloorPatchCenter(center) - new Vector3(.32f, 0, .32f), new(.64f, 2.91f, .64f));
        var supported = ClassicStoneCeiling.Span(covered, [pillar]);
        if (open[center] != 5 || supported[center] != 0 || supported[center + 1] != 1 || supported[center + 100] != 1)
            throw new InvalidDataException("Ceiling failed to return to wall height at an interior support.");
        covered.Remove(center);
        var outside = ClassicStoneCeiling.Span(covered, []);
        if (outside.ContainsKey(center) || outside[center - 1] != 0 || outside[center + 100] != 0)
            throw new InvalidDataException("The roof inferred an unsupported square outside its footprint.");
        foreach (var (key, step) in supported)
            foreach (var delta in new[] { 1, 100 })
                if (supported.TryGetValue(key + delta, out var adjacent) && Math.Abs(step - adjacent) > 1)
                    throw new InvalidDataException("Unsupported corbel step between adjacent squares.");
    }

    private static void CheckRoofViews()
    {
        var building = new Node3D();
        try
        {
            var sprite = new MultiMeshInstance3D { Layers = ClassicWorldPreview.SpriteLayer };
            var solid = new MultiMeshInstance3D { Layers = ClassicWorldPreview.ModelLayer | ClassicWorldPreview.CaveCeilingLayer };
            building.AddChild(sprite);
            building.AddChild(solid);
            foreach (var exterior in new[] { false, true, false })
            {
                ClassicRoofPresentation.SetOverhead(building, exterior);
                if (sprite.Visible != exterior || (solid.Layers & ClassicWorldPreview.ModelLayer) !=
                    (exterior ? ClassicWorldPreview.ModelLayer : 0u) || !solid.Visible ||
                    (solid.Layers & ClassicWorldPreview.CaveCeilingLayer) == 0 ||
                    (solid.Layers & ClassicWorldPreview.SpriteLayer) != 0)
                    throw new InvalidDataException("Roof cutaway hid the eye ceiling or leaked into the source layer.");
            }
        }
        finally { building.Free(); }
    }

    private static void CheckCreatureClips()
    {
        static int Select(string[] names, string? expected) => ClassicOwnedCreatures.SelectSequence(names, expected, "fixture");
        static void Reject(string[] names, string? expected)
        {
            try { _ = Select(names, expected); }
            catch (InvalidDataException) { return; }
            throw new InvalidOperationException("Ambiguous or absent creature animation was silently accepted.");
        }
        if (Select(["FastForward", "Forward"], "forward") != 1 || Select(["Idle"], null) != 0)
            throw new InvalidDataException("Creature animation binding used source order instead of the requested sequence.");
        Reject(["Forward", "FastForward"], null);
        Reject(["FastForward"], "Forward");
        Reject(["Forward", "FORWARD"], "Forward");
        Reject([], null);
    }

    private static void CheckCastInsignia()
    {
        // Four outside edges per side and a central punched hole. Both the
        // exterior rim and the four vertical faces of the hole must survive.
        var frame = new Fallout1NativeFrmFrame(4, 10, 1, 0, 0, 0, 3, 3, 0, 0, [1, 1, 1, 1, 0, 1, 1, 1, 1]);
        using var texture = new ImageTexture();
        foreach (var slope in new[] { -.25f, 0, .75f })
        {
            var body = ClassicArtExtrusion.Plaque(frame, texture, slope);
            try
            {
                var mesh = (ArrayMesh)body.Mesh;
                if (mesh.GetSurfaceCount() != 2 || mesh.SurfaceGetArrayIndexLen(1) != 16 * 6 ||
                    mesh.GetAabb().Position.Z != 0 || mesh.GetAabb().End.Z != 1)
                    throw new InvalidDataException("Cast wall plate lost its face, wall thickness or pierced centre.");
            }
            finally { body.Free(); }
        }
        try { ClassicArtExtrusion.Plaque(frame with { PaletteIndexes = new byte[9] }, texture, 0).Free(); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("A transparent marker became a solid wall plate.");
    }

    private static void CheckRoomLighting()
    {
        var covered = new bool[Fo1HexMath.FloorWidth * Fo1HexMath.FloorHeight];
        var index = 37 * Fo1HexMath.FloorWidth + 45;
        covered[index] = true;
        covered[Fo1HexMath.FloorWidth - 1] = true;
        var inside = Fo1HexMath.FloorPatchCenter(index);
        var outside = Fo1HexMath.FloorPatchCenter(index + 1);
        static void Check(float weight, float expected)
        {
            if (Math.Abs(weight - expected) > .0001f)
                throw new InvalidDataException($"Room exposure weight {weight} differs from {expected}.");
        }
        Check(ClassicRoomLighting.Cover(covered, inside), 1);
        Check(ClassicRoomLighting.Cover(covered, inside + Vector3.Up * 12), 1);
        Check(ClassicRoomLighting.Cover(covered, outside), 0);
        Check(ClassicRoomLighting.Cover(covered, inside.Lerp(outside, .5f)), .5f);
        Check(ClassicRoomLighting.Cover(covered, inside.Lerp(Fo1HexMath.FloorPatchCenter(index + 101), .5f)), .25f);
        Check(ClassicRoomLighting.Cover(covered, Fo1HexMath.FloorPatchCenter(100) - Vector3.Right * 1.73f), 0);
    }

    private static void CheckCeilingJoint()
    {
        var a = new Vector3(0, 2.4f, 0);
        var b = new Vector3(.7f, 2.7f, .25f);
        var c = new Vector3(1, 4.5f, .7f);
        using var stone = new StandardMaterial3D();
        var joint = ClassicHexBlockout.Seal([(a, b), (b, c)], 4.2f, stone);
        try
        {
            // Check the indexed surface directly. Physics face extraction can
            // reorder or quantize vertices and cannot prove shared columns.
            using var arrays = joint.Mesh.SurfaceGetArrays(0);
            var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (points.Length != 6 || !indices.SequenceEqual(new[] { 0, 3, 1, 0, 2, 3, 2, 5, 3, 2, 4, 5 }))
                throw new InvalidDataException($"Detached cave rim. Points={points.Length}, faces={string.Join(",", indices)}.");
            foreach (var (expected, index) in new[] { (a, 0), (b, 2), (c, 4) })
            {
                var top = points[index + 1];
                if (!points[index].IsEqualApprox(expected) || !top.IsEqualApprox(expected with { Y = top.Y }) ||
                    top.Y < 4.2f || top.Y <= expected.Y)
                    throw new InvalidDataException($"Cave seal column {index} expected {expected}, found {points[index]} to {top}.");
            }
        }
        finally { joint.Free(); }
    }

    private static void CheckOscillation()
    {
        var root = new ClassicInteriorAssembly();
        try
        {
            var hook = new Node3D();
            var bag = new Node3D();
            root.AddChild(hook);
            root.AddChild(bag);
            root.AddPart(bag, new ClassicMovingPart("swing", Roll: 10, HingeY: 2));
            foreach (float[] invalid in new float[][] { [0, 1], [0, 1, 1, .5f], [0, .5f, float.NaN, .5f], [0, .3f, 2, 0] })
            {
                try { root.SetCycle(invalid, 4); }
                catch (InvalidDataException) { continue; }
                throw new InvalidOperationException("Invalid oscillation was accepted.");
            }
            root.SetCycle([0, .5f, 1, .5f], 4);
            foreach (var i in new[] { 0, 3, 1, 2, 3, 0 })
            {
                root.Pose(i, 4);
                var angle = Mathf.DegToRad(i == 2 ? 10 : i == 0 ? 0 : 5);
                var expected = new Vector3(2 * Mathf.Sin(angle), 2 * (1 - Mathf.Cos(angle)), 0);
                if (!bag.Position.IsEqualApprox(expected) || hook.Transform != Transform3D.Identity)
                    throw new InvalidDataException("The suspended component or fixed stand left its pivot.");
            }
        }
        finally { root.Free(); }
    }

    private static void CheckPivot()
    {
        var root = new ClassicInteriorAssembly { Position = new(-2, 1, 3) };
        try
        {
            var leaf = new Node3D { Position = new Vector3(0, 1, 1) };
            root.AddChild(leaf);
            root.AddPart(leaf, new ClassicMovingPart("hinge", Pitch: -90, HingeY: 1));
            foreach (float[] invalid in new float[][] { [0, 1], [0, 0, 1], [.2f, .5f, 1], [0, float.NaN, 1] })
            {
                try { root.SetTravel(invalid, 3); }
                catch (InvalidDataException) { continue; }
                throw new InvalidOperationException("Invalid source travel curve was accepted.");
            }
            root.SetTravel([0, .25f, 1], 3);
            var rest = leaf.Transform;
            root.Pose(2, 3);
            if (!leaf.Position.IsEqualApprox(new Vector3(0, 2, 0)))
                throw new InvalidDataException("Hinged lid departed from its hinge.");
            root.Pose(1, 3);
            var middle = leaf.Transform;
            if (!Mathf.IsEqualApprox(leaf.Position.Y, 1 + Mathf.Sin(Mathf.Pi / 8)))
                throw new InvalidDataException("Motion failed to follow its source pose fraction.");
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
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = new Vector3[] { new(0, 0, 0), new(1, 0, 0), new(0, 1, 1), new(100, 100, 100) };
            arrays[(int)Mesh.ArrayType.Index] = new[] { 0, 1, 2 };
            mesh.AddTriangles(arrays);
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
            var baseline = ExactProjection(root);
            var helper = new MeshInstance3D { Mesh = new BoxMesh { Size = Vector3.One * 170 }, Layers = 0 };
            root.AddChild(helper);
            ClassicWorldPreview.Layer(root, ClassicWorldPreview.ModelLayer);
            if (helper.Layers != 0 || child.Layers != ClassicWorldPreview.ModelLayer)
                throw new InvalidDataException("Switching cameras changed the source render eligibility.");
            var exact = ExactProjection(root);
            if (!exact.IsEqualApprox(baseline)) throw new InvalidDataException("Camera helper changed projected reference geometry.");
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
            if (node is MeshInstance3D { Layers: not 0 } mesh)
                for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
                {
                    var arrays = mesh.Mesh.SurfaceGetArrays(surface);
                    var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                    foreach (var index in indices.Length == 0 ? Enumerable.Range(0, vertices.Length) : indices)
                    {
                        var point = placed * vertices[index];
                        visitPoint?.Invoke(point);
                        var pixel = new Vector2(16 * MathF.Sqrt(3) * point.X + 16 * point.Z,
                            -4 * MathF.Sqrt(3) * point.X - pixelsPerMeter * point.Y + 12 * point.Z);
                        result = result?.Expand(pixel) ?? new Rect2(pixel, Vector2.Zero);
                    }
                }
            foreach (var child in node.GetChildren().OfType<Node3D>()) Visit(child, placed);
        }
        Visit(root, Transform3D.Identity);
        return result ?? throw new InvalidDataException("No projected vertices.");
    }
}
