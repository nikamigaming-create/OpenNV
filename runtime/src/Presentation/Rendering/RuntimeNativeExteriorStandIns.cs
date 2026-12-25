using System.Buffers.Binary;
using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Everything of some size that the shipped far land leaves out — houses, lorries, pylons, rocks, trees — standing in its place
/// long before the full world reaches it. Each one dissolves in at a distance that suits its size and hands over to the full
/// thing dot for dot, so nothing appears from nowhere.
/// </summary>
internal sealed partial class RuntimeNativeExteriorStandIns : Node3D
{
    private readonly record struct Block(bool Big, int X, int Y);
    private sealed record Thing(FalloutPlacedReference Reference, string Key, string Model, bool Tree, Transform3D Place, float Reach);
    // What was read of a block, then which of it stands, then the finished shape.
    private sealed record Listed(Block Block, Thing[] Things);
    private sealed record Baked(Block Block, Thing[] Things, bool[] Shown, ArrayMesh[] Solid, int[] Layers, (ArrayMesh Mesh, int[] Things)[] Trees, ArrayMesh Shade);
    private sealed record Shape(Vector3[] Vertices, Vector3[] Normals, Vector2[] Uv, Color[]? Colors, int[] Indices, int[] Coarse, string Picture, float Cut, bool BothSides);
    private sealed class Resident(Node3D root, GeometryInstance3D[] meshes, Thing[] things, bool[] shown, int[] layers)
    {
        internal readonly Node3D Root = root; internal readonly GeometryInstance3D[] Meshes = meshes; internal readonly Thing[] Things = things;
        internal readonly bool[] Shown = shown; internal readonly int[] Layers = layers; internal float Arrived; internal bool Changing; internal Node3D? Shade;
    }

    // A thing is worth drawing until it is about a dot and a half per hundred of the picture's height.
    private const float ReachPerRadius = 60, SmallReach = 320, MostReach = 820, ArriveSeconds = .8f;
    private const int SmallCells = 2, BigCells = 4;
    // How far, in metres, a shape may stray from the thing itself: about a dot of the picture where it takes over from it, and once more
    // for the card to choose as soon as that, too, is less than a dot.
    private const float Fine = .13f, Coarse = .4f, DotsPerRadian = 935;
    private static readonly HashSet<string> Kinds = ["STAT", "SCOL", "TREE", "ACTI", "FURN", "CONT", "DOOR", "TACT", "TERM", "LIGH"];

    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _source = null!;
    private FalloutFormKey _world;
    private float _units, _least;
    private bool _retailObjects;
    private Func<FalloutPlacedReference, bool> _enabled = _ => true;
    private Lazy<ILookup<(int X, int Y), (FalloutPlacedReference Reference, FalloutBaseObjectDefinition Base)>> _persistent = null!;
    private readonly ConcurrentDictionary<string, Lazy<Shape[]>> _shapes = new();
    private readonly ConcurrentDictionary<FalloutFormKey, float> _radii = new();
    private NativeFarPictures _pictures = null!;
    private ShaderMaterial _look = null!;
    private readonly Dictionary<Block, Resident> _blocks = [];
    private readonly HashSet<Block> _asked = [];
    private readonly ConcurrentQueue<Listed> _listed = new();
    private readonly ConcurrentQueue<Baked> _baked = new();
    private readonly CancellationTokenSource _cancellation = new();
    private readonly SortedDictionary<string, string> _left = new(StringComparer.OrdinalIgnoreCase);
    private Vector3 _selectedAt = new(float.PositiveInfinity, 0, 0);
    private int _working, _checked, _faults; private long _corners;

    internal bool Busy => _working != 0 || !_listed.IsEmpty || Uploading;
    internal bool Uploading => !_baked.IsEmpty || _pictures.Waiting;
    internal object State => new
    {
        blocks = _blocks.Count,
        things = _blocks.Values.Sum(block => block.Things.Length),
        draws = _blocks.Values.Sum(block => block.Meshes.Length),
        corners = _corners,
        shapes = _shapes.Count,
        pictures = _pictures.Count,
        waiting = _working + _listed.Count + _baked.Count,
        faults = _faults,
        leftOut = _left.ToArray()
    };

    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutFormKey world, FalloutFormKey persistentCell, float units, int radius,
        bool retailObjects, Func<FalloutPlacedReference, bool> enabled)
    {
        Name = "ExteriorStandIns"; _records = records; _source = source; _world = world; _units = units; _retailObjects = retailObjects; _enabled = enabled;
        _least = radius * 4096 * units;
        _pictures = new(path => source.TryRead(path, null, out var bytes, out _) ? bytes : null);
        _look = new ShaderMaterial { Shader = _shader ??= new Shader { Code = Look() }, ResourceName = "Far things in one stack" };
        _persistent = new(() =>
        {
            var scene = FalloutCellSceneReader.Read(records, persistentCell);
            return scene.References.ToLookup(reference => ((int)MathF.Floor(reference.Position[0] / 4096), (int)MathF.Floor(reference.Position[1] / 4096)),
                reference => (reference, scene.BaseObjects[reference.Base]));
        });
    }

    // The land goes along from place to place, and each has rays of its own.
    public override void _EnterTree()
    {
        foreach (var block in _blocks.Values) if (block.Shade is { } shade) NativeRayScene.Admit(shade, NativeRayScene.Far, shown: true);
    }

    internal void Advance(Vector3 eye, float delta, bool loading)
    {
        if (eye.DistanceSquaredTo(_selectedAt) >= 256) { _selectedAt = eye; Select(eye); }
        foreach (var block in _blocks.Values)
        {
            if (block.Arrived >= 1) continue;
            block.Arrived = loading ? 1 : Math.Min(1, block.Arrived + delta / ArriveSeconds);
            foreach (var mesh in block.Meshes) mesh.SetInstanceShaderParameter(NativeExteriorDetailBlend.Arrive, block.Arrived);
        }
        while (_listed.TryDequeue(out var listed))
        {
            if (!_asked.Contains(listed.Block)) continue;
            // Whether a thing stands is the game's to say, so it is asked here and the shape is made elsewhere.
            var shown = Array.ConvertAll(listed.Things, thing => _enabled(thing.Reference)); Work(token => _baked.Enqueue(Bake(listed.Block, listed.Things, shown, token)), listed.Block);
        }
        while (Uploading && NativePublicationBudget.TryBegin(true, out var started))
        {
            try
            {
                if (_pictures.Waiting || _pictures.Stack is null) { if (_pictures.Advance(out _)) _look.SetShaderParameter("pictures", _pictures.Stack!); }
                else if (_baked.TryDequeue(out var next)) Publish(next);
            }
            catch (Exception error) { Fault("publish", error); }
            finally { NativePublicationBudget.Complete(started); }
        }
        Recheck();
    }

    private static float Span(Block block) => block.Big ? BigCells : SmallCells;
    private float Away(Block block, Vector3 eye)
    {
        var size = Span(block) * 4096 * _units; float left = block.X * 4096 * _units, near = -block.Y * 4096 * _units - size;
        float x = Math.Max(Math.Max(left - eye.X, eye.X - left - size), 0), z = Math.Max(Math.Max(near - eye.Z, eye.Z - near - size), 0);
        return MathF.Sqrt(x * x + z * z);
    }

    private void Select(Vector3 eye)
    {
        // Read well before the first thing of a block can be seen, and forgotten a good way after the last.
        const float ahead = 180, behind = 300;
        foreach (var (block, resident) in _blocks.Where(pair => Away(pair.Key, eye) > (pair.Key.Big ? MostReach : SmallReach) + behind).ToArray())
        { Drop(resident); _blocks.Remove(block); _asked.Remove(block); }
        if (_shapes.Count > 2500 && !Busy)
        {
            var used = _blocks.SelectMany(pair => pair.Value.Things.Select(thing => thing.Key)).ToHashSet();
            foreach (var key in _shapes.Keys.Where(key => !used.Contains(key)).ToArray()) _shapes.TryRemove(key, out _);
        }
        var wanted = new List<Block>();
        foreach (var big in new[] { true, false })
        {
            int cells = big ? BigCells : SmallCells; var size = cells * 4096 * _units; var reach = (big ? MostReach : SmallReach) + ahead; var around = (int)MathF.Ceiling(reach / size);
            int x = (int)MathF.Floor(eye.X / size), y = (int)MathF.Floor(-eye.Z / size);
            for (var dy = -around; dy <= around; dy++)
                for (var dx = -around; dx <= around; dx++)
                    if (new Block(big, (x + dx) * cells, (y + dy) * cells) is var block && !_asked.Contains(block) && Away(block, eye) <= reach) wanted.Add(block);
        }
        foreach (var block in wanted.OrderBy(block => Away(block, eye)))
        {
            _asked.Add(block); Work(token => _listed.Enqueue(new(block, [.. Read(block, token)])), block);
        }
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

    private void Drop(Resident resident) { _corners -= resident.Meshes.OfType<MeshInstance3D>().Sum(mesh => (long)((ArrayMesh)mesh.Mesh).SurfaceGetArrayLen(0)); _pictures.Release(resident.Layers); resident.Root.QueueFree(); }

    private List<Thing> Read(Block block, CancellationToken cancellation)
    {
        var things = new List<Thing>();
        for (var y = block.Y; y < block.Y + (int)Span(block); y++)
            for (var x = block.X; x < block.X + (int)Span(block); x++)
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
                    // The shipped far land already holds what is marked as seen from afar.
                    if (!tree && _retailObjects && (reference.Flags & 0x8000) != 0 && known.Signature is ("STAT" or "SCOL" or "TREE")) continue;
                    var reach = Math.Min(MostReach, Radius(known.FormKey) * reference.Scale * _units * ReachPerRadius);
                    if (reach < _least || reach >= SmallReach != block.Big) continue;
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

    /// <summary>A model as it looks from far off: at rest, and with no more corners than can be told apart at that distance.</summary>
    private Shape[] Simplified(string path, CancellationToken cancellation)
    {
        try
        {
            if (!_source.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("The model is missing.");
            var shapes = new List<Shape>();
            foreach (var surface in RuntimeNativeNifMeshBuilder.FarSurfaces(FalloutNifFile.Read(bytes), _units))
            {
                cancellation.ThrowIfCancellationRequested();
                var turn = surface.Place.Basis.Orthonormalized(); var bounds = new Aabb(surface.Place * surface.Vertices[0], Vector3.Zero); foreach (var point in surface.Vertices) bounds = bounds.Expand(surface.Place * point);
                if (bounds.Size.Length() < Fine * 3) continue;
                // Corners that only differ in how they catch the light are one corner from here.
                var welded = new Dictionary<(Vector3I, Vector2I), int>(); var names = new int[surface.Vertices.Length]; var firsts = new List<int>(); var sums = new List<Vector3>();
                for (var at = 0; at < names.Length; at++)
                {
                    var point = surface.Place * surface.Vertices[at]; var key = (new Vector3I((int)MathF.Round(point.X * 200), (int)MathF.Round(point.Y * 200), (int)MathF.Round(point.Z * 200)), new Vector2I((int)MathF.Round(surface.Uv[at].X * 64), (int)MathF.Round(surface.Uv[at].Y * 64)));
                    if (!welded.TryGetValue(key, out names[at])) { welded.Add(key, names[at] = firsts.Count); firsts.Add(at); sums.Add(Vector3.Zero); }
                    sums[names[at]] += turn * surface.Normals[at];
                }
                var points = firsts.Select(at => surface.Place * surface.Vertices[at]).ToArray(); var normals = sums.Select((sum, at) => sum.LengthSquared() > 1e-4f ? sum.Normalized() : turn * surface.Normals[firsts[at]]).ToArray();
                var texture = firsts.Select(at => surface.Uv[at]).ToArray(); var paint = surface.Colors is { } raw ? firsts.Select(at => raw[at]).ToArray() : null;
                var indices = Enumerable.Range(0, surface.Indices.Length / 3).Select(at => (names[surface.Indices[at * 3]], names[surface.Indices[at * 3 + 1]], names[surface.Indices[at * 3 + 2]]))
                    .Where(face => face.Item1 != face.Item2 && face.Item2 != face.Item3 && face.Item3 != face.Item1).SelectMany(face => new[] { face.Item1, face.Item2, face.Item3 }).ToArray();
                if (indices.Length == 0) continue;
                var fewer = indices;
                if (indices.Length > 36)
                {
                    using var whole = new ImporterMesh(); using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
                    arrays[(int)Mesh.ArrayType.Vertex] = points; arrays[(int)Mesh.ArrayType.Normal] = normals; arrays[(int)Mesh.ArrayType.TexUV] = texture; arrays[(int)Mesh.ArrayType.Index] = indices;
                    whole.AddSurface(Mesh.PrimitiveType.Triangles, arrays); whole.GenerateLods(180, 180, []);
                    for (var level = 0; level < whole.GetSurfaceLodCount(0); level++)
                    {
                        if (whole.GetSurfaceLodSize(0, level) <= Fine) indices = whole.GetSurfaceLodIndices(0, level);
                        if (whole.GetSurfaceLodSize(0, level) <= Coarse) fewer = whole.GetSurfaceLodIndices(0, level);
                    }
                }
                var order = Used(ref indices, ref fewer);
                shapes.Add(new(Array.ConvertAll(order, at => points[at]), Array.ConvertAll(order, at => normals[at]), Array.ConvertAll(order, at => texture[at]),
                    paint is null ? null : Array.ConvertAll(order, at => paint[at]), indices, fewer, surface.Picture, surface.Cut, surface.BothSides));
            }
            // A thing is never seen larger than its own size over the nearest distance; more corners than that shows would be wasted.
            var box = new Aabb(); var any = false; foreach (var point in shapes.SelectMany(shape => shape.Vertices)) { box = any ? box.Expand(point) : new(point, Vector3.Zero); any = true; }
            var across = box.Size.Length() * DotsPerRadian / _least; var total = shapes.Sum(shape => shape.Vertices.Length); var allowed = 60 + across * across * .11f;
            return total <= allowed ? [.. shapes] : [.. shapes.Select(shape => Clustered(shape, Math.Max(12, shape.Vertices.Length * allowed / total)))];
        }
        catch (Exception error) when (error is not OperationCanceledException) { Fault(path, error); return []; }
    }

    /// <summary>Numbers the corners that either set of triangles uses afresh, and returns the old number of each.</summary>
    private static int[] Used(ref int[] fine, ref int[] coarse)
    {
        var names = new Dictionary<int, int>();
        int Name(int corner) { if (!names.TryGetValue(corner, out var name)) names.Add(corner, name = names.Count); return name; }
        fine = Array.ConvertAll(fine, Name); coarse = Array.ConvertAll(coarse, Name);
        var order = new int[names.Count]; foreach (var (from, to) in names) order[to] = from;
        return order;
    }

    /// <summary>Joins corners that lie close together, in ever larger cells, until few enough are left or the thing would start to thin out.</summary>
    private static Shape Clustered(Shape whole, float most)
    {
        static float Area(Vector3[] points, int[] faces) { var sum = 0f; for (var at = 0; at < faces.Length; at += 3) sum += (points[faces[at + 1]] - points[faces[at]]).Cross(points[faces[at + 2]] - points[faces[at]]).Length(); return sum; }
        var covered = Area(whole.Vertices, whole.Indices); var best = whole;
        for (var cell = Fine; cell < Fine * 12 && best.Vertices.Length > most; cell *= 1.4f)
        {
            var names = new int[whole.Vertices.Length]; var cells = new Dictionary<(Vector3I, int), int>(); var kept = new List<int>();
            for (var at = 0; at < names.Length; at++)
            {
                var point = whole.Vertices[at] / cell; var normal = whole.Normals[at]; var size = normal.Abs(); var side = size.X > size.Y && size.X > size.Z ? normal.X > 0 ? 0 : 1 : size.Y > size.Z ? normal.Y > 0 ? 2 : 3 : normal.Z > 0 ? 4 : 5;
                var key = (new Vector3I((int)MathF.Floor(point.X), (int)MathF.Floor(point.Y), (int)MathF.Floor(point.Z)), side);
                if (!cells.TryGetValue(key, out names[at])) { cells.Add(key, names[at] = kept.Count); kept.Add(at); }
            }
            int[] Joined(int[] before)
            {
                var faces = new List<int>(); var seen = new HashSet<(int, int, int)>();
                for (var at = 0; at < before.Length; at += 3)
                {
                    int a = names[before[at]], b = names[before[at + 1]], c = names[before[at + 2]]; if (a == b || b == c || c == a) continue;
                    var turned = a < b && a < c ? (a, b, c) : b < c ? (b, c, a) : (c, a, b); if (seen.Add(turned)) { faces.Add(a); faces.Add(b); faces.Add(c); }
                }
                return [.. faces];
            }
            var points = kept.Select(at => whole.Vertices[at]).ToArray(); int[] indices = Joined(whole.Indices), fewer = Joined(whole.Coarse); if (indices.Length == 0 || Area(points, indices) < covered * .72f) break;
            var order = Array.ConvertAll(Used(ref indices, ref fewer), at => kept[at]);
            best = whole with { Vertices = Array.ConvertAll(order, at => whole.Vertices[at]), Normals = Array.ConvertAll(order, at => whole.Normals[at]), Uv = Array.ConvertAll(order, at => whole.Uv[at]), Colors = whole.Colors is { } paint ? Array.ConvertAll(order, at => paint[at]) : null, Indices = indices, Coarse = fewer };
        }
        return best;
    }

    private Baked Bake(Block block, Thing[] things, bool[] shown, CancellationToken cancellation)
    {
        var origin = Origin(block); var layers = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase); var solid = new List<ArrayMesh>(); var trees = new Dictionary<string, (ArrayMesh Mesh, Vector3[] Shade, List<int> Things)>();
        var points = new List<Vector3>(); var normals = new List<Vector3>(); var uv = new List<Vector2>(); var colours = new List<Color>(); var indices = new List<int>(); var fewer = new List<int>(); var looks = new List<byte>(); var stands = new List<byte>();
        // What keeps the sun away. Only the corners' places count for that, so the whole block is one shape.
        var shade = new List<Vector3>();
        void Half4(float a, float b, float c, float d) { foreach (var value in (ReadOnlySpan<float>)[a, b, c, d]) { var bits = BitConverter.HalfToUInt16Bits((Half)value); stands.Add((byte)bits); stands.Add((byte)(bits >> 8)); } }
        void Finish()
        {
            if (indices.Count == 0) return;
            using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = points.ToArray(); arrays[(int)Mesh.ArrayType.Normal] = normals.ToArray(); arrays[(int)Mesh.ArrayType.TexUV] = uv.ToArray(); arrays[(int)Mesh.ArrayType.Color] = colours.ToArray();
            arrays[(int)Mesh.ArrayType.Custom0] = looks.ToArray(); arrays[(int)Mesh.ArrayType.Custom1] = stands.ToArray(); arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
            var mesh = new ArrayMesh(); using var choices = new Godot.Collections.Dictionary(); if (fewer.Count != 0 && fewer.Count < indices.Count) choices.Add(Coarse, fewer.ToArray());
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, lods: choices, flags: (Mesh.ArrayFormat)((ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom0Shift | (ulong)Mesh.ArrayCustomFormat.RgbaHalf << (int)Mesh.ArrayFormat.FormatCustom1Shift));
            solid.Add(mesh); points.Clear(); normals.Clear(); uv.Clear(); colours.Clear(); indices.Clear(); fewer.Clear(); looks.Clear(); stands.Clear();
        }
        try
        {
            for (var index = 0; index < things.Length; index++)
            {
                cancellation.ThrowIfCancellationRequested(); if (!shown[index]) continue;
                var thing = things[index];
                if (thing.Tree)
                {
                    try
                    {
                        if (!trees.TryGetValue(thing.Key, out var stand))
                        {
                            var (mesh, kept) = RuntimeNativeSpeedTree.FarShape(_records, _source, thing.Reference.Base, thing.Reference.FormKey, thing.Model, _units);
                            trees.Add(thing.Key, stand = (mesh, kept, []));
                        }
                        stand.Things.Add(index);
                        foreach (var corner in stand.Shade) shade.Add(thing.Place * corner - origin);
                    }
                    catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException) { Fault(thing.Model, error); }
                    continue;
                }
                var turn = thing.Place.Basis.Orthonormalized(); var at = thing.Place.Origin - origin;
                foreach (var shape in _shapes.GetOrAdd(thing.Key, key => new(() => Simplified(key, cancellation))).Value)
                {
                    if (!layers.TryGetValue(shape.Picture, out var layer)) layers.Add(shape.Picture, layer = _pictures.Take(shape.Picture));
                    if (layer < 0) continue;
                    if (points.Count + shape.Vertices.Length > 60000) Finish();
                    var first = points.Count;
                    for (var corner = 0; corner < shape.Vertices.Length; corner++)
                    {
                        points.Add(thing.Place.Basis * shape.Vertices[corner] + at); normals.Add(turn * shape.Normals[corner]); uv.Add(shape.Uv[corner]); colours.Add(shape.Colors?[corner] ?? Colors.White);
                        looks.Add((byte)layer); looks.Add((byte)(layer >> 8)); looks.Add((byte)Math.Round(shape.Cut * 255)); looks.Add(shape.BothSides ? (byte)255 : (byte)0); Half4(at.X, at.Z, thing.Reach, 0);
                    }
                    foreach (var corner in shape.Indices) indices.Add(first + corner);
                    // Small things are gone before they could do with less.
                    if (block.Big) foreach (var corner in shape.Coarse) fewer.Add(first + corner);
                    // Wire and leaves let about half of the sun through: every other triangle of them stands in its way.
                    var stride = shape.Cut > 0 ? 6 : 3;
                    for (var face = 0; face < shape.Indices.Length; face += stride)
                        for (var corner = face; corner < face + 3; corner++) shade.Add(points[first + shape.Indices[corner]]);
                }
            }
            Finish();
        }
        catch { _pictures.Release(layers.Values.Where(layer => layer >= 0)); throw; }
        var shades = new ArrayMesh();
        NativeRayShape.Attach(shades, [.. shade], [.. Enumerable.Range(0, shade.Count)]);
        return new(block, things, shown, [.. solid], [.. layers.Values.Where(layer => layer >= 0)], [.. trees.Values.Select(stand => (stand.Mesh, stand.Things.ToArray()))], shades);
    }

    private Vector3 Origin(Block block) => new((block.X + Span(block) / 2) * 4096 * _units, 0, -(block.Y + Span(block) / 2) * 4096 * _units);

    private void Publish(Baked baked)
    {
        if (!_asked.Contains(baked.Block)) { _pictures.Release(baked.Layers); return; }
        var root = new Node3D { Name = $"StandIns_{(baked.Block.Big ? "far" : "mid")}_{baked.Block.X}_{baked.Block.Y}" }; var origin = Origin(baked.Block); var meshes = new List<GeometryInstance3D>();
        void Add(GeometryInstance3D visual)
        {
            visual.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off; NativeExteriorDetailBlend.Mark(visual, NativeExteriorDetailBlend.StandIn);
            visual.SetInstanceShaderParameter("source_exterior_environment", true); root.AddChild(visual); meshes.Add(visual);
        }
        foreach (var solid in baked.Solid) { Add(new MeshInstance3D { Mesh = solid, MaterialOverride = _look, Position = origin }); _corners += solid.SurfaceGetArrayLen(0); }
        foreach (var (mesh, things) in baked.Trees)
        {
            var pool = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = mesh, InstanceCount = things.Length };
            for (var index = 0; index < things.Length; index++) { pool.SetInstanceTransform(index, baked.Things[things[index]].Place); pool.SetInstanceCustomData(index, new Color(baked.Things[things[index]].Reach, 0, 0, 0)); }
            Add(new MultiMeshInstance3D { Multimesh = pool });
        }
        var resident = new Resident(root, [.. meshes], baked.Things, baked.Shown, baked.Layers);
        // What a quest changed takes the old block's place at once; a new block dissolves in.
        if (_blocks.Remove(baked.Block, out var old)) { resident.Arrived = old.Arrived; Drop(old); }
        foreach (var mesh in meshes) mesh.SetInstanceShaderParameter(NativeExteriorDetailBlend.Arrive, resident.Arrived);
        var shade = new Node3D { Name = "Shade" };
        shade.AddChild(new MeshInstance3D { Mesh = baked.Shade, Position = origin });
        root.AddChild(shade); AddChild(root);
        NativeRayScene.Admit(shade, NativeRayScene.Far, shown: true);
        resident.Shade = shade; _blocks.Add(baked.Block, resident);
    }

    // A quest may raise or clear a thing while nobody is near it.
    private void Recheck()
    {
        if (_blocks.Count == 0) return;
        var block = _blocks.Values.ElementAt(_checked++ % _blocks.Count);
        if (block.Changing) return;
        for (var index = 0; index < block.Things.Length; index++)
        {
            if (_enabled(block.Things[index].Reference) == block.Shown[index]) continue;
            block.Changing = true; var at = _blocks.First(pair => pair.Value == block).Key; var shown = Array.ConvertAll(block.Things, thing => _enabled(thing.Reference));
            Work(token => _baked.Enqueue(Bake(at, block.Things, shown, token)), at); return;
        }
    }

    private static Shader? _shader;
    private static string Look()
    {
        var code = new System.Text.StringBuilder($$"""
            shader_type spatial;
            render_mode cull_disabled, depth_draw_opaque, ambient_light_disabled, specular_disabled;
            uniform sampler2DArray pictures : filter_linear_mipmap_anisotropic, repeat_enable;
            {{NativeNifMaterialEnvironment.ShaderSource}}
            {{RetailVertexFog.ShaderSource}}
            {{NativeExteriorDetailBlend.NearDeclarations}}
            varying flat float layer; varying flat float cut; varying flat float both;
            varying float source_fog_factor;
            void vertex() {
                vec2 stood = (MODEL_MATRIX * vec4(CUSTOM1.x, 0.0, CUSTOM1.y, 1.0)).xz;
                opennv_detail_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
                opennv_detail_far = 1.0 - smoothstep(CUSTOM1.z * 0.82, CUSTOM1.z, length(stood - opennv_stand_region.xy));
                layer = floor(CUSTOM0.x * 255.0 + 0.5) + floor(CUSTOM0.y * 255.0 + 0.5) * 256.0; cut = CUSTOM0.z; both = CUSTOM0.w;
                source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0), PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
            }
            void fragment() {
                if (!FRONT_FACING && both < 0.5 || opennv_detail_hidden(FRAGCOORD.xy)) discard;
                vec4 seen = texture(pictures, vec3(UV, layer));
                // Leaves and wire keep their fullness though the picture is small.
                vec2 span = UV * {{NativeFarPictures.Side}}.0; float level = max(0.0, 0.5 * log2(max(dot(dFdx(span), dFdx(span)), dot(dFdy(span), dFdy(span)))));
                if (cut > 0.0 && seen.a * (1.0 + level * 0.25) < cut) discard;
                vec3 base = seen.rgb * COLOR.rgb;
                ALBEDO = base; EMISSION = base * owned_environment_ambient(); FOG = vec4(owned_environment_fog_color(), source_fog_factor);
            }
            """);
        RetailLighting.AppendDiffuseLightFunction(code); return code.ToString();
    }

    private void Fault(string what, Exception error)
    {
        Interlocked.Increment(ref _faults); lock (_left) { if (_left.ContainsKey(what)) return; _left[what] = error.Message; }
        GD.PushError($"OPENNV_STAND_IN_DIVERGENCE source={what}: {error.Message}");
    }

    internal void Stop() => _cancellation.Cancel();
    public override void _Notification(int what) { if (what == NotificationPredelete) { Stop(); _pictures?.Dispose(); } }
}
