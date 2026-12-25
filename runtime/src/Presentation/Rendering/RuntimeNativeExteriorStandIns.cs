using System.Buffers.Binary;
using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Everything of some size — houses, lorries, pylons, rocks, trees — standing where the full world does not reach yet. Each one is made from
/// the thing itself, dissolves in at a distance that suits its size and hands over to the full thing dot for dot, so nothing appears from
/// nowhere. The whole country is sent for at once, nearest first, and stays on the card for as long as there is room.
/// </summary>
internal sealed partial class RuntimeNativeExteriorStandIns : Node3D
{
    // Larger things are seen from farther away, so they are kept in larger blocks of their own.
    private readonly record struct Block(bool Big, int X, int Y)
    {
        internal int Cells => Big ? BigCells : SmallCells;
        internal float Reach => Big ? MostReach : SmallReach;
        internal static Block Around((int X, int Y) cell, bool big)
        {
            var cells = big ? BigCells : SmallCells;
            return new(big, Mathf.FloorToInt((float)cell.X / cells) * cells, Mathf.FloorToInt((float)cell.Y / cells) * cells);
        }
    }
    private sealed record Thing(FalloutPlacedReference Reference, string Key, string Model, bool Tree, Transform3D Place, float Reach);
    // What was read of a block, then which of it stands, then the finished shape.
    private sealed record Listed(Block Block, Thing[] Things);
    private sealed record Baked(Block Block, Thing[] Things, bool[] Shown, ArrayMesh[] Solid, int Corners, int[] Layers, (ArrayMesh Mesh, int[] Things)[] Trees, ArrayMesh Shade);

    private sealed class Resident(Baked baked, Node3D root, Node3D shade, GeometryInstance3D[] meshes)
    {
        internal Baked Of { get; } = baked;
        internal Node3D Root { get; } = root;
        internal Node3D Shade { get; } = shade;
        internal bool InSight { get; private set; }
        internal float Arrived { get; private set; }
        /// <summary>A new shape of it is being made because something in it came or went.</summary>
        internal bool Changing { get; set; }

        internal void Show(bool inSight)
        {
            if (InSight == inSight) return;
            InSight = Root.Visible = inSight;
            NativeRayScene.Show(Shade, inSight);
        }

        internal void Arrive(float share)
        {
            Arrived = share;
            foreach (var mesh in meshes) mesh.SetInstanceShaderParameter(NativeExteriorDetailBlend.Arrive, share);
        }
    }

    // A thing is worth drawing until it is about one hundredth of the picture's height.
    private const float ReachPerRadius = 90, SmallReach = 320;
    internal const float MostReach = 820;
    private const float ArriveSeconds = .8f;
    private const int SmallCells = 2, BigCells = 4;
    // How far the eye moves before it is asked again what can be seen, and how much farther than that is loaded before anybody sets off.
    private const float Step = 16, Ahead = 180;
    // How many corners are kept on the card: with their pictures and shadows about a gigabyte.
    private const int Room = 16_000_000;
    private static readonly HashSet<string> Kinds = ["STAT", "SCOL", "TREE", "ACTI", "FURN", "CONT", "DOOR", "TACT", "TERM", "LIGH"];

    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _source = null!;
    private FalloutFormKey _world;
    private float _units, _nearest;
    private Func<FalloutPlacedReference, bool> _enabled = null!;
    private Lazy<ILookup<(int X, int Y), (FalloutPlacedReference Reference, FalloutBaseObjectDefinition Base)>> _persistent = null!;
    private readonly ConcurrentDictionary<string, Lazy<NativeFarShape[]>> _shapes = new();
    private readonly ConcurrentDictionary<FalloutFormKey, float> _radii = new();
    private NativeFarPictures _pictures = null!;
    private ShaderMaterial _look = null!;
    private readonly Dictionary<Block, Resident> _blocks = [];
    private readonly List<Resident> _inSight = [], _arriving = [];
    // What nobody has asked for yet, by how far the eye has to go before any of it can be seen.
    private PriorityQueue<Block, float> _toSend = new();
    private readonly ConcurrentQueue<Listed> _listed = new();
    private readonly ConcurrentQueue<Baked> _baked = new();
    private readonly CancellationTokenSource _cancellation = new();
    private readonly SortedDictionary<string, string> _left = new(StringComparer.OrdinalIgnoreCase);
    private Vector3 _lookedFrom = new(float.PositiveInfinity, 0, 0);
    private int _working, _checked, _faults, _corners;
    private bool _full;

    internal bool Busy => _working != 0 || !_listed.IsEmpty || Uploading;
    internal bool Uploading => !_baked.IsEmpty || _pictures.Waiting;
    internal object State => new
    {
        blocks = _blocks.Count,
        inSight = _inSight.Count,
        toSend = _toSend.Count,
        full = _full,
        things = _blocks.Values.Sum(block => block.Of.Things.Length),
        corners = _corners,
        shapes = _shapes.Count,
        pictures = _pictures.Count,
        waiting = _working + _listed.Count + _baked.Count,
        faults = _faults,
        leftOut = _left.ToArray()
    };

    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutFormKey world, FalloutFormKey persistentCell, float units, int radius,
        Func<FalloutPlacedReference, bool> enabled)
    {
        Name = "ExteriorStandIns"; _records = records; _source = source; _world = world; _units = units; _enabled = enabled;
        _nearest = NativeExteriorDetailBlend.Reach.Width(radius, FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * units);
        _pictures = new(path => source.TryRead(path, null, out var bytes, out _) ? bytes : null, first: 1024);
        _look = new ShaderMaterial { Shader = _shader ??= new Shader { Code = Look() }, ResourceName = "Far things in one stack" };
        _persistent = new(() =>
        {
            var scene = FalloutCellSceneReader.Read(records, persistentCell);
            return scene.References.ToLookup(reference => ((int)MathF.Floor(reference.Position[0] / 4096), (int)MathF.Floor(reference.Position[1] / 4096)),
                reference => (reference, scene.BaseObjects[reference.Base]));
        });
        foreach (var big in new[] { true, false })
            _toSend.EnqueueRange(FalloutExteriorGrid.Extent(records, world).Select(cell => Block.Around(cell, big)).Distinct(), 0);
    }

    // The land goes along from place to place, and each has rays of its own.
    public override void _EnterTree()
    {
        foreach (var block in _blocks.Values) NativeRayScene.Admit(block.Shade, NativeRayScene.Far, block.InSight);
    }

    internal void Advance(Vector3 eye, float delta, bool loading)
    {
        if (eye.DistanceSquaredTo(_lookedFrom) >= Step * Step) LookAround(eye);
        _arriving.RemoveAll(block => { block.Arrive(Math.Min(1, block.Arrived + delta / ArriveSeconds)); return block.Arrived >= 1; });
        while (_listed.TryDequeue(out var listed))
            // Whether a thing stands is the game's to say, so it is asked here and the shape is made elsewhere.
            if (listed.Things.Length != 0) Shape(listed.Block, listed.Things);
        while (Uploading && NativePublicationBudget.TryBegin(true, out var started))
        {
            try
            {
                if (_pictures.Waiting || _pictures.Stack is null) { if (_pictures.Advance(out _)) _look.SetShaderParameter("pictures", _pictures.Stack!); }
                else if (_baked.TryDequeue(out var next)) Publish(next, loading);
            }
            catch (Exception error) { Fault("publish", error); }
            finally { NativePublicationBudget.Complete(started); }
        }
        Send(loading);
        Recheck();
    }

    private float Away(Block block)
    {
        var cell = FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * _units;
        float size = block.Cells * cell, left = block.X * cell, top = -block.Y * cell - size;
        float x = Math.Max(Math.Max(left - _lookedFrom.X, _lookedFrom.X - left - size), 0), z = Math.Max(Math.Max(top - _lookedFrom.Z, _lookedFrom.Z - top - size), 0);
        return MathF.Sqrt(x * x + z * z);
    }

    /// <summary>How far the eye has to go before anything of a block can be seen; less than nothing for what may be in sight.</summary>
    private float Beyond(Block block) => Away(block) - block.Reach - Step;

    private void LookAround(Vector3 eye)
    {
        _lookedFrom = eye; _full = false;
        _toSend = new(_toSend.UnorderedItems.Select(waiting => (waiting.Element, Beyond(waiting.Element))));
        _inSight.Clear();
        foreach (var (block, resident) in _blocks)
        {
            resident.Show(Beyond(block) <= 0);
            if (resident.InSight) _inSight.Add(resident);
        }
    }

    // Behind the loading screen everything that can be seen on the first stretch of the way is sent for, with all hands. The rest of the
    // country follows during play, a few blocks at a time.
    private void Send(bool loading)
    {
        var hands = loading ? FalloutContentWorkers.Concurrency * 2 : Math.Max(1, FalloutContentWorkers.Concurrency / 2);
        while (!_full && _working + _listed.Count + _baked.Count < hands && _toSend.TryPeek(out var block, out var beyond) && (!loading || beyond <= Ahead))
        {
            if (_corners >= Room && !MakeRoom(beyond)) { _full = true; return; }
            _toSend.Dequeue();
            Work(token => _listed.Enqueue(new(block, [.. Read(block, token)])), block);
        }
        // The shapes were kept for other blocks with the same things in them.
        if (_toSend.Count == 0 && !Busy) _shapes.Clear();
    }

    /// <summary>Lets go of the block that is farthest out of sight, if it is farther than what is to come.</summary>
    private bool MakeRoom(float nearer)
    {
        var farthest = _blocks.Where(pair => !pair.Value.Changing).Select(pair => (Block: pair.Key, Beyond: Beyond(pair.Key))).MaxBy(row => row.Beyond);
        if (farthest.Beyond <= Math.Max(0, nearer + Step)) return false;
        _blocks.Remove(farthest.Block, out var left);
        Drop(left!);
        _toSend.Enqueue(farthest.Block, farthest.Beyond);
        return true;
    }

    private void Drop(Resident resident)
    {
        _corners -= resident.Of.Corners;
        _pictures.Release(resident.Of.Layers);
        _arriving.Remove(resident); _inSight.Remove(resident);
        resident.Root.QueueFree();
    }

    private void Work(Action<CancellationToken> job, Block block)
    {
        Interlocked.Increment(ref _working); var token = _cancellation.Token;
        _ = FalloutContentWorkers.Run(() => { job(token); return true; }, token).ContinueWith(task =>
        {
            if (task.IsFaulted) Fault($"block {block.X},{block.Y}", task.Exception!.GetBaseException());
            Interlocked.Decrement(ref _working);
        }, TaskScheduler.Default);
    }

    private List<Thing> Read(Block block, CancellationToken cancellation)
    {
        var things = new List<Thing>();
        for (var y = block.Y; y < block.Y + block.Cells; y++)
            for (var x = block.X; x < block.X + block.Cells; x++)
            {
                cancellation.ThrowIfCancellationRequested();
                var placed = _persistent.Value[(x, y)];
                if (FalloutExteriorGrid.CellAt(_records, _world, (x, y)) is { } cell)
                {
                    try
                    {
                        var scene = FalloutCellSceneReader.Read(_records, cell);
                        placed = placed.Concat(scene.References.Select(reference => (reference, scene.BaseObjects[reference.Base])));
                    }
                    catch (Exception error) when (error is InvalidDataException or NotSupportedException) { Fault(cell.ToString(), error); }
                }
                foreach (var (reference, known) in placed)
                {
                    if (known.ModelPath is not { } model || !Kinds.Contains(known.Signature) || model.Contains("marker", StringComparison.OrdinalIgnoreCase)) continue;
                    var tree = model.EndsWith(".spt", StringComparison.OrdinalIgnoreCase);
                    // What is marked as seen from afar has a shipped far shape, which takes over where our own shapes end.
                    var shipped = !tree && (reference.Flags & 0x8000) != 0 && known.Signature is ("STAT" or "SCOL" or "TREE");
                    var reach = shipped ? MostReach : Math.Min(MostReach, Radius(known.FormKey) * reference.Scale * _units * ReachPerRadius);
                    if (reach < _nearest || reach >= SmallReach != block.Big) continue;
                    var key = model;
                    if (tree) key = $"{known.FormKey}#{RuntimeNativeSpeedTree.SeedOf(_records, known.FormKey, reference.FormKey)}";
                    things.Add(new(reference, key, model, tree, new Transform3D(
                        GamebryoCoordinate.ConvertReferenceEuler(new(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]), reference.Scale),
                        GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * _units), reach));
                }
            }
        return things;
    }

    private float Radius(FalloutFormKey form) => _radii.GetOrAdd(form, key =>
    {
        var bounds = _records.GetEffective(key).ReadSubrecords().FirstOrDefault(field => field.Signature == "OBND").Data;
        if (bounds.Length != 12) return 0;
        float Side(int axis) => BinaryPrimitives.ReadInt16LittleEndian(bounds.Span[(6 + axis * 2)..]) - (float)BinaryPrimitives.ReadInt16LittleEndian(bounds.Span[(axis * 2)..]);
        return new Vector3(Side(0), Side(1), Side(2)).Length() / 2;
    });

    private NativeFarShape[] Shapes(string model, CancellationToken cancellation)
    {
        try
        {
            if (!_source.TryRead(model, null, out var bytes, out _)) throw new FileNotFoundException("The model is missing.");
            return NativeFarShape.Of(FalloutNifFile.Read(bytes), _units, _nearest, cancellation);
        }
        catch (Exception error) when (error is not OperationCanceledException) { Fault(model, error); return []; }
    }

    private void Shape(Block block, Thing[] things)
    {
        var shown = Array.ConvertAll(things, thing => _enabled(thing.Reference));
        Work(token => _baked.Enqueue(Bake(block, things, shown, token)), block);
    }

    private Baked Bake(Block block, Thing[] things, bool[] shown, CancellationToken cancellation)
    {
        // Small things are gone before they could do with less.
        var origin = Origin(block); var country = new NativeFarBlockMesh(fewerFacesFarOff: block.Big);
        var layers = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase); var trees = new Dictionary<string, (ArrayMesh Mesh, Vector3[] Shade, List<int> Things)>();
        try
        {
            for (var index = 0; index < things.Length; index++)
            {
                cancellation.ThrowIfCancellationRequested();
                if (!shown[index]) continue;
                var thing = things[index];
                if (thing.Tree) { Plant(thing, index); continue; }
                foreach (var shape in _shapes.GetOrAdd(thing.Key, key => new(() => Shapes(key, cancellation))).Value)
                    if (Layer(shape.Picture) is >= 0 and var picture)
                        country.Add(shape, thing.Place.Basis, thing.Place.Origin - origin, thing.Reach, picture, shape.Relief is { } relief ? Layer(relief) : -1);
            }
        }
        catch { _pictures.Release(Taken()); throw; }
        var (solid, shade) = country.Build();
        return new(block, things, shown, solid, country.Corners, [.. Taken()], [.. trees.Values.Select(stand => (stand.Mesh, stand.Things.ToArray()))], shade);

        IEnumerable<int> Taken() => layers.Values.Where(layer => layer >= 0);

        int Layer(string picture)
        {
            if (!layers.TryGetValue(picture, out var layer)) layers.Add(picture, layer = _pictures.Take(picture));
            return layer;
        }

        void Plant(Thing thing, int index)
        {
            try
            {
                if (!trees.TryGetValue(thing.Key, out var stand))
                {
                    var (mesh, kept) = RuntimeNativeSpeedTree.FarShape(_records, _source, thing.Reference.Base, thing.Reference.FormKey, thing.Model, _units);
                    trees.Add(thing.Key, stand = (mesh, kept, []));
                }
                stand.Things.Add(index);
                country.AddShade(stand.Shade.Select(corner => thing.Place * corner - origin));
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException) { Fault(thing.Model, error); }
        }
    }

    private Vector3 Origin(Block block) => new Vector3(block.X + block.Cells / 2f, 0, -(block.Y + block.Cells / 2f)) * FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * _units;

    private void Publish(Baked baked, bool loading)
    {
        var root = new Node3D { Name = $"StandIns_{(baked.Block.Big ? "far" : "mid")}_{baked.Block.X}_{baked.Block.Y}", Visible = false };
        var origin = Origin(baked.Block); var meshes = new List<GeometryInstance3D>();
        foreach (var solid in baked.Solid) Add(new MeshInstance3D { Mesh = solid, MaterialOverride = _look, Position = origin });
        foreach (var (mesh, things) in baked.Trees)
        {
            var pool = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = mesh, InstanceCount = things.Length });
            for (var index = 0; index < things.Length; index++)
            {
                pool.SetInstanceTransform(index, baked.Things[things[index]].Place);
                pool.SetInstanceCustomData(index, new Color(baked.Things[things[index]].Reach, 0, 0, 0));
            }
            Add(new MultiMeshInstance3D { Multimesh = pool });
        }
        var shade = new Node3D { Name = "Shade" };
        shade.AddChild(new MeshInstance3D { Mesh = baked.Shade, Position = origin });
        root.AddChild(shade); AddChild(root);
        NativeRayScene.Admit(shade, NativeRayScene.Far, shown: false);
        var resident = new Resident(baked, root, shade, [.. meshes]); resident.Show(Beyond(baked.Block) <= 0);
        // What a quest changed takes the old block's place at once. A new one dissolves in if anybody could see it come.
        var arrived = loading || !resident.InSight ? 1f : 0;
        if (_blocks.Remove(baked.Block, out var old)) { arrived = old.Arrived; Drop(old); }
        resident.Arrive(arrived);
        if (arrived < 1) _arriving.Add(resident);
        if (resident.InSight) _inSight.Add(resident);
        _blocks.Add(baked.Block, resident); _corners += baked.Corners;

        void Add(GeometryInstance3D visual)
        {
            visual.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            NativeExteriorDetailBlend.Mark(visual, NativeExteriorDetailBlend.StandIn);
            visual.SetInstanceShaderParameter("source_exterior_environment", true);
            root.AddChild(visual); meshes.Add(visual);
        }
    }

    // A quest may raise or clear a thing while nobody is near it. One block that can be seen is looked over in each frame.
    private void Recheck()
    {
        if (_inSight.Count == 0) return;
        var block = _inSight[_checked++ % _inSight.Count];
        if (block.Changing || Enumerable.Range(0, block.Of.Things.Length).All(index => _enabled(block.Of.Things[index].Reference) == block.Of.Shown[index])) return;
        block.Changing = true;
        Shape(block.Of.Block, block.Of.Things);
    }

    private static Shader? _shader;
    private static string Look()
    {
        var code = new System.Text.StringBuilder($$"""
            shader_type spatial;
            render_mode cull_disabled, depth_draw_opaque, ambient_light_disabled;
            uniform sampler2DArray pictures : filter_linear_mipmap_anisotropic, repeat_enable;
            {{NativeNifMaterialEnvironment.ShaderSource}}
            {{RetailVertexFog.ShaderSource}}
            {{NativeExteriorDetailBlend.NearDeclarations}}
            varying flat float picture; varying flat float relief; varying flat float cut; varying flat float both; varying flat vec4 shine;
            varying float shines;
            varying float source_fog_factor;
            // Whether the thing is out of its own reach, or stands so deep within the full world that none of it can show.
            bool gone(vec2 stands, float reach) {
                if (opennv_detail_far <= 0.0) return true;
                float radius = reach / {{ReachPerRadius:F1}}; vec2 inside = min(stands - opennv_near_edges.xy, opennv_near_edges.zw - stands);
                return reach < {{MostReach:F1}} && length(stands - opennv_stand_region.xy) + radius < opennv_stand_region.z
                    && min(inside.x, inside.y) > radius + opennv_stand_region.w - opennv_stand_region.z;
            }
            void vertex() {
                vec2 stands = (MODEL_MATRIX * vec4(CUSTOM1.x, 0.0, CUSTOM1.y, 1.0)).xz;
                opennv_detail_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
                opennv_detail_far = 1.0 - smoothstep(CUSTOM1.z * {{NativeExteriorDetailBlend.StandInFades:F2}}, CUSTOM1.z, length(stands - opennv_stand_region.xy));
                picture = floor(CUSTOM0.x * 255.0 + 0.5) + floor(CUSTOM0.y * 255.0 + 0.5) * 256.0; cut = CUSTOM0.z; both = CUSTOM0.w;
                relief = CUSTOM1.w; shine = CUSTOM2;
                source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0), PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
                // All its corners in one place leave nothing to draw.
                if (gone(stands, CUSTOM1.z)) VERTEX = vec3(0.0);
            }
            void fragment() {
                if (!FRONT_FACING && both < 0.5 || opennv_detail_hidden(FRAGCOORD.xy)) discard;
                vec4 seen = texture(pictures, vec3(UV, picture));
                // Leaves and wire keep their fullness though the picture is small.
                vec2 span = UV * {{NativeFarPictures.Side}}.0; float level = max(0.0, 0.5 * log2(max(dot(dFdx(span), dFdx(span)), dot(dFdy(span), dFdy(span)))));
                if (cut > 0.0 && seen.a * (1.0 + level * 0.25) < cut) discard;
                shines = 1.0;
                if (relief >= 0.0) {
                    vec4 uneven = texture(pictures, vec3(UV, relief)); vec3 bent = normalize(uneven.rgb * 2.0 - 1.0);
                    NORMAL = normalize(TANGENT * bent.x + BINORMAL * bent.y + NORMAL * bent.z); shines = uneven.a;
                }
                vec3 base = seen.rgb * COLOR.rgb;
                ALBEDO = base; FOG = vec4(owned_environment_fog_color(), source_fog_factor);
                EMISSION = base * owned_environment_ambient() * owned_sky_open(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz);
            }
            """);
        RetailLighting.AppendDiffuseLightFunction(code);
        RetailLighting.AddShine(code, "shine.rgb * shines", $"max(shine.a * {RuntimeNativeNifMeshBuilder.NarrowestShine:F1}, 1.0)");
        return code.ToString();
    }

    private void Fault(string what, Exception error)
    {
        Interlocked.Increment(ref _faults); lock (_left) { if (_left.ContainsKey(what)) return; _left[what] = error.Message; }
        GD.PushError($"OPENNV_STAND_IN_DIVERGENCE source={what}: {error.Message}");
    }

    internal void Stop() => _cancellation.Cancel();
    public override void _Notification(int what) { if (what == NotificationPredelete) { Stop(); _pictures?.Dispose(); } }
}
