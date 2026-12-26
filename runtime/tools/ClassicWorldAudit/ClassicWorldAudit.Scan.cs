using System.Collections.Concurrent;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Measures a built floor the way a surveyor with a range finder would: from every hex a person can stand on, rays go
/// out at body height and down to the ground. What they meet is compared with what the map says is there.
/// </summary>
public sealed partial class ClassicWorldAudit
{
    // OPENNV_TWINS=<picture> tells where faces of that kind fall together with others.
    private static readonly string? _twins = System.Environment.GetEnvironmentVariable("OPENNV_TWINS");
    private enum Solid { Ground, Wall, Prop, Door, Other }
    private sealed record Thing(Solid Kind, int Serial, int Tile, string Art)
    {
        internal List<Vector3> Points { get; } = [];
        /// <summary>Where it crosses body height, seen from above.</summary>
        internal List<(Vector2 From, Vector2 To)> Cuts { get; } = [];
    }

    private sealed class Cloud
    {
        private const float Cell = 1;
        private readonly List<(Vector3 A, Vector3 E, Vector3 F, int Owner)> _faces = [];
        private readonly List<bool> _bothSides = [];
        private readonly Dictionary<(int, int), List<int>> _cells = [];
        internal List<Thing> Things { get; } = [];

        internal void Add(Thing thing, Mesh mesh, Transform3D placed, Material? cover = null, MeshInstance3D? shown = null)
        {
            var owner = Things.IndexOf(thing);
            if (owner < 0)
            {
                owner = Things.Count;
                Things.Add(thing);
            }
            for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
            {
                if (mesh is ArrayMesh drawn && drawn.SurfaceGetPrimitiveType(surface) != Mesh.PrimitiveType.Triangles) continue;
                var stuff = cover ?? shown?.GetSurfaceOverrideMaterial(surface) ?? mesh.SurfaceGetMaterial(surface);
                var both = stuff is BaseMaterial3D { CullMode: BaseMaterial3D.CullModeEnum.Disabled } or BaseMaterial3D { Transparency: BaseMaterial3D.TransparencyEnum.Alpha } || stuff is ShaderMaterial { Shader: { } program } && program.Code.Contains("cull_disabled");
                var mirrored = placed.Basis.Determinant() < 0;
                using var arrays = mesh.SurfaceGetArrays(surface);
                var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                var order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                for (var index = 0; index < points.Length; index++) points[index] = placed * points[index];
                if (thing.Kind is not (Solid.Ground or Solid.Other)) thing.Points.AddRange(points);
                if (order.Length == 0) order = [.. Enumerable.Range(0, points.Length)];
                for (var index = 0; index + 2 < order.Length; index += 3)
                {
                    Vector3 a = points[order[index]], b = points[order[index + 1]], c = points[order[index + 2]];
                    if (mirrored) (b, c) = (c, b);
                    var face = _faces.Count;
                    _faces.Add((a, b - a, c - a, owner));
                    _bothSides.Add(both);
                    if (thing.Kind is not (Solid.Ground or Solid.Other))
                        foreach (var height in new[] { .7f, 1.1f })
                        {
                            Vector2? first = null;
                            foreach (var (from, to) in new[] { (a, b), (b, c), (c, a) })
                                if ((from.Y - height) * (to.Y - height) < 0)
                                {
                                    var cut = from.Lerp(to, (height - from.Y) / (to.Y - from.Y));
                                    var flat = new Vector2(cut.X, cut.Z);
                                    if (first is { } start) thing.Cuts.Add((start, flat)); else first = flat;
                                }
                        }
                    var low = a.Min(b).Min(c);
                    var high = a.Max(b).Max(c);
                    for (var x = (int)MathF.Floor(low.X / Cell); x <= (int)MathF.Floor(high.X / Cell); x++)
                        for (var z = (int)MathF.Floor(low.Z / Cell); z <= (int)MathF.Floor(high.Z / Cell); z++)
                        {
                            if (!_cells.TryGetValue((x, z), out var list)) _cells.Add((x, z), list = []);
                            list.Add(face);
                        }
                }
            }
        }

        /// <summary>A plan of everything that crosses one height, with the wall hexes and the hexes that can be stood on.</summary>
        internal void Plan(Vector3 middle, float height, IReadOnlySet<int> walls, IReadOnlySet<int> stood, string output)
        {
            const int scale = 44, side = 14 * scale;
            using var image = Image.CreateEmpty(side, side, false, Image.Format.Rgb8);
            void Dot(float x, float z, Color color, int size = 1)
            {
                int across = (int)((x - middle.X) * scale) + side / 2, down = (int)((z - middle.Z) * scale) + side / 2;
                for (var u = 0; u < size; u++) for (var v = 0; v < size; v++) if (across + u is >= 0 and < side && down + v is >= 0 and < side) image.SetPixel(across + u, down + v, color);
            }
            for (var x = -7f; x < 7; x += .02f)
                for (var z = -7f; z < 7; z += .02f)
                {
                    var hex = Fo1HexMath.NearestTile(middle + new Vector3(x, 0, z));
                    if (hex >= 0) Dot(middle.X + x, middle.Z + z, walls.Contains(hex) ? new(.42f, .1f, .1f) : stood.Contains(hex) ? new(.06f, .16f + (hex % 2) * .04f, .08f) : new(.1f, .1f, .14f));
                }
            foreach (var (a, e, f, owner) in _faces)
            {
                Vector3[] corners = [a, a + e, a + f];
                var cuts = new List<Vector3>();
                if (corners.All(point => Math.Abs(point.X - middle.X) > 9 || Math.Abs(point.Z - middle.Z) > 9)) continue;
                for (var side3 = 0; side3 < 3; side3++)
                {
                    var from = corners[side3];
                    var to = corners[(side3 + 1) % 3];
                    if ((from.Y - height) * (to.Y - height) < 0) cuts.Add(from.Lerp(to, (height - from.Y) / (to.Y - from.Y)));
                }
                if (cuts.Count < 2) continue;
                var color = Things[owner].Kind switch { Solid.Wall => Colors.White, Solid.Door => Colors.Yellow, _ => Colors.Cyan };
                for (var share = 0f; share <= 1; share += .01f)
                {
                    var at = cuts[0].Lerp(cuts[1], share);
                    Dot(at.X, at.Z, color, 2);
                }
            }
            foreach (var thing in Things.Where(thing => thing.Serial >= 0 && thing.Points.Count > 0))
            {
                var low = thing.Points.Aggregate((a, b) => a.Min(b)) - middle;
                var high = thing.Points.Aggregate((a, b) => a.Max(b)) - middle;
                var home = Fo1HexMath.Center(thing.Tile) - middle;
                if (home.Length() < 5) GD.Print($"PLAN {thing.Kind} {thing.Art.Split('\\')[^1]} tile={thing.Tile} home=({home.X:0.00},{home.Z:0.00}) x={low.X:0.00}..{high.X:0.00} z={low.Z:0.00}..{high.Z:0.00} y={low.Y:0.00}..{high.Y:0.00} faces={thing.Points.Count}");
            }
            image.SavePng(output);
        }

        /// <summary>What a camera sees along the ray: the nearest face, whether it is the back of one, and another face lying in the same plane.</summary>
        internal (float Far, Thing? Thing, bool Back, Thing? Twin, float Apart) See(Vector3 from, Vector3 way, float reach)
        {
            var hits = new List<(float Far, int Owner, bool Back, Vector3 Way, bool Inner, int Face)>();
            var best = reach;
            int x = (int)MathF.Floor(from.X / Cell), z = (int)MathF.Floor(from.Z / Cell);
            int stepX = way.X > 0 ? 1 : -1, stepZ = way.Z > 0 ? 1 : -1;
            float Next(float at, float along, int cell, int step) => Math.Abs(along) < 1e-6f ? float.PositiveInfinity : ((cell + (step > 0 ? 1 : 0)) * Cell - at) / along;
            var nextX = Next(from.X, way.X, x, stepX);
            var nextZ = Next(from.Z, way.Z, z, stepZ);
            var entered = 0f;
            var seen = new HashSet<int>();
            while (entered <= best + .01f)
            {
                if (_cells.TryGetValue((x, z), out var list))
                    foreach (var face in list)
                    {
                        var (a, e, f, owner) = _faces[face];
                        var p = way.Cross(f);
                        var volume = e.Dot(p);
                        if (Math.Abs(volume) < 1e-9f) continue;
                        var t = from - a;
                        var u = t.Dot(p) / volume;
                        if (u is < 0 or > 1) continue;
                        var q = t.Cross(e);
                        var v = way.Dot(q) / volume;
                        if (v < 0 || u + v > 1) continue;
                        var far = f.Dot(q) / volume;
                        if (far < .02f || far > best + .01f || !seen.Add(face)) continue;
                        best = Math.Min(best, far);
                        hits.Add((far, owner, volume > 0 && !_bothSides[face], e.Cross(f).Normalized(), Math.Min(Math.Min(u, v), 1 - u - v) > .02f, face));
                    }
                if (float.IsPositiveInfinity(nextX) && float.IsPositiveInfinity(nextZ)) break;
                if (nextX < nextZ)
                {
                    entered = nextX;
                    x += stepX;
                    nextX += Cell / Math.Abs(way.X);
                }
                else
                {
                    entered = nextZ;
                    z += stepZ;
                    nextZ += Cell / Math.Abs(way.Z);
                }
            }
            if (hits.Count == 0) return (reach, null, false, null, 0);
            hits.Sort((one, other) => one.Far.CompareTo(other.Far));
            var first = hits[0];
            var front = hits.FirstOrDefault(hit => !hit.Back);
            if (front.Way == Vector3.Zero) return (first.Far, Things[first.Owner], first.Back, null, 0);
            foreach (var hit in hits)
                if (!hit.Back && hit.Face != front.Face && !(hit.Owner == front.Owner && hit.Way.Dot(front.Way) > 0 && Things[hit.Owner].Kind is not (Solid.Wall or Solid.Ground)) && hit.Inner && front.Inner && Math.Abs(hit.Way.Dot(front.Way)) > .995f && (hit.Far - front.Far) * Math.Abs(way.Dot(front.Way)) < .0016f)
                {
                    if (hit.Owner == front.Owner && _twins == "same")
                    {
                        var (a, e, g, _) = _faces[front.Face];
                        var (b, h, k, _) = _faces[hit.Face];
                        GD.Print($"SAME {Things[hit.Owner].Art}/{Things[hit.Owner].Serial} {a} {a + e} {a + g} | {b} {b + h} {b + k}");
                    }
                    return (front.Far, Things[front.Owner], first.Back, Things[hit.Owner], (hit.Far - front.Far) * 1000);
                }
            return (first.Far, Things[first.Owner], first.Back, null, 0);
        }

        /// <summary>The nearest face along the ray, as distance and owner.</summary>
        internal (float Far, Thing? Thing) Cast(Vector3 from, Vector3 way, float reach, Func<Thing, bool> counts)
        {
            var best = reach;
            Thing? met = null;
            int x = (int)MathF.Floor(from.X / Cell), z = (int)MathF.Floor(from.Z / Cell);
            int stepX = way.X > 0 ? 1 : -1, stepZ = way.Z > 0 ? 1 : -1;
            float Next(float at, float along, int cell, int step) => Math.Abs(along) < 1e-6f ? float.PositiveInfinity : ((cell + (step > 0 ? 1 : 0)) * Cell - at) / along;
            var nextX = Next(from.X, way.X, x, stepX);
            var nextZ = Next(from.Z, way.Z, z, stepZ);
            var entered = 0f;
            while (entered <= best)
            {
                if (_cells.TryGetValue((x, z), out var list))
                    foreach (var face in list)
                    {
                        var (a, e, f, owner) = _faces[face];
                        var p = way.Cross(f);
                        var volume = e.Dot(p);
                        if (Math.Abs(volume) < 1e-9f) continue;
                        var t = from - a;
                        var u = t.Dot(p) / volume;
                        if (u is < -1e-4f or > 1.0001f) continue;
                        var q = t.Cross(e);
                        var v = way.Dot(q) / volume;
                        if (v < -1e-4f || u + v > 1.0001f) continue;
                        var far = f.Dot(q) / volume;
                        if (far > 1e-4f && far < best && counts(Things[owner]))
                        {
                            best = far;
                            met = Things[owner];
                        }
                    }
                if (float.IsPositiveInfinity(nextX) && float.IsPositiveInfinity(nextZ)) break;
                if (nextX < nextZ)
                {
                    entered = nextX;
                    x += stepX;
                    nextX += Cell / Math.Abs(way.X);
                }
                else
                {
                    entered = nextZ;
                    z += stepZ;
                    nextZ += Cell / Math.Abs(way.Z);
                }
            }
            return (best, met);
        }
    }

    private sealed record Finding(string Kind, string Art, int Serial, int Tile, float Amount, string More = "");

    private static void Scan(IFalloutClassicOwnedSource source, ClassicWorldPreview world, string path, int elevation, string output)
    {
        var resource = source.Read(path, out _);
        var map = Fallout1NativeMapReader.Read(resource);
        var graph = Fallout1NativeObjectGraphReader.Read(resource, map, source);
        var here = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && (row.Flags & 1) == 0 && row.Prototype.ObjectType != 5).ToArray();
        var bySerial = here.ToDictionary(row => row.Serial);
        var art = new ClassicArtCache(name => source.Read(name, out _));
        var scale = world.Policy.PixelsPerMeter;
        var findings = new ConcurrentBag<Finding>();
        var cloud = new Cloud();
        var things = new Dictionary<string, Thing>();

        static string name_of(Node node) => node.Name.ToString();
        void Visit(Node node, Transform3D placed, Thing? thing)
        {
            if (node is Node3D { Visible: false }) return;
            if (node is Node3D spatial)
            {
                placed *= spatial.Transform;
                var name = spatial.Name.ToString();
                if (node.HasMeta("source_serial") && bySerial.TryGetValue(node.GetMeta("source_serial").AsInt32(), out var row))
                {
                    if (row.Prototype.ObjectType == 1) return;
                    var kind = ClassicDoorWorld.IsDoor(row) ? Solid.Door : row.Prototype.ObjectType == 3 ? Solid.Wall : Solid.Prop;
                    if (!things.TryGetValue(row.Serial.ToString(), out thing)) things.Add(row.Serial.ToString(), thing = new(kind, row.Serial, row.Tile, Name(row)));
                }
                else if (node.HasMeta("closes_wall"))
                    things.Add(name, thing = new(Solid.Wall, -2, node.GetMeta("closes_wall").AsInt32(), "closure"));
                else if (node.HasMeta("from_tile"))
                    things.Add("joint" + node.GetInstanceId(), thing = new(Solid.Wall, -3, node.GetMeta("from_tile").AsInt32(), "joint"));
                else if (thing is null)
                {
                    var loose = name.StartsWith("Roof") || name.Contains("Ceiling") || name.Contains("Detail") || node is ClassicRoofPresentation;
                    var ground = name.StartsWith("Floor_") || name.StartsWith("Recess_") || name == "GroundBeyond" || node.HasMeta("source_marker");
                    var wall = node.HasMeta("source_wall_hexes") || node.HasMeta("source_cave_walls") || name.Contains("Wall") || name.Contains("Join") || name.Contains("Seam") || name.Contains("Masonry");
                    things.TryAdd(name, new(loose ? Solid.Other : ground ? Solid.Ground : wall ? Solid.Wall : Solid.Other, -1, -1, name));
                    thing = things[name];
                }
            }
            const uint drawn = ClassicWorldPreview.SharedLayer | ClassicWorldPreview.ModelLayer | ClassicWorldPreview.PresentationLayer;
            if (node is Sprite3D card && (card.Layers & drawn) != 0 && card.Texture is not null && node.HasMeta("source_serial"))
                findings.Add(new("flat-card", node.HasMeta("source_art") ? node.GetMeta("source_art").AsString() : card.Name, node.GetMeta("source_serial").AsInt32(), -1, 0));
            if (thing is not null && node is GeometryInstance3D { CastShadow: not GeometryInstance3D.ShadowCastingSetting.ShadowsOnly } shown && (shown.Layers & drawn) != 0)
            {
                if (node is MeshInstance3D { Mesh: { } mesh, Skin: null } single && !name_of(node).Contains("Contours")) cloud.Add(thing, mesh, placed, single.MaterialOverride, single);
                if (node is MultiMeshInstance3D { Multimesh: { Mesh: { } patch } many })
                {
                    // Without a display the engine keeps no instance transforms, so floors also say which squares they cover.
                    if (node.HasMeta("source_squares"))
                        foreach (var square in node.GetMeta("source_squares").AsInt32Array()) cloud.Add(thing, patch, placed * new Transform3D(Basis.Identity, Fo1HexMath.FloorPatchCenter(square)), shown.MaterialOverride);
                    else if (DisplayServer.GetName() != "headless")
                        for (var index = 0; index < many.InstanceCount; index++) cloud.Add(thing, patch, placed * many.GetInstanceTransform(index), shown.MaterialOverride);
                }
            }
            foreach (var child in node.GetChildren()) Visit(child, placed, thing);
        }
        string Name(Fallout1NativeMapObject row)
        {
            try { return Fallout1NativePrototypeReader.ResolveArt(source, row.Fid); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException) { return row.Fid.ToString("x8"); }
        }
        foreach (var child in world.GetChildren()) Visit(child, Transform3D.Identity, null);

        // Everywhere a person can get to from the ways in, with every door open.
        var doors = here.Where(ClassicDoorWorld.IsDoor).Select(row => row.Tile).ToHashSet();
        var open = world.Navigation.Walkable;
        var reached = new HashSet<int>();
        var queue = new Queue<int>();
        void Enter(int tile)
        {
            if (tile >= 0 && (open.Contains(tile) || doors.Contains(tile)) && reached.Add(tile)) queue.Enqueue(tile);
        }
        if (map.EnteringElevation == elevation) Enter(map.EnteringTile);
        foreach (var row in here.Where(row => Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) || row.Prototype is { ObjectType: 2, Subtype: 1 or 2 or 3 or 4 } || row.Prototype.ObjectType == 1))
        {
            Enter(row.Tile);
            foreach (var beside in Fo1HexMath.Neighbors(row.Tile)) Enter(beside);
        }
        if (!world.Outdoors)
        {
            // Under ground the ways out are the end of it: nobody gets behind the rock by walking over them.
            var ways = here.Where(row => Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype)).Select(row => row.Tile).ToHashSet();
            var all = reached.ToArray();
            reached.Clear();
            queue.Clear();
            var inner = (map.EnteringElevation == elevation ? new[] { map.EnteringTile } : []).Concat(here.Where(row => row.Prototype.ObjectType == 1 || row.Prototype is { ObjectType: 2, Subtype: 1 or 2 or 3 or 4 }).SelectMany(row => Fo1HexMath.Neighbors(row.Tile).Append(row.Tile))).ToArray();
            foreach (var spot in inner) if (!ways.Contains(spot)) Enter(spot);
            while (queue.TryDequeue(out var at)) foreach (var beside in Fo1HexMath.Neighbors(at)) if (!ways.Contains(beside)) Enter(beside); else reached.Add(beside);
            if (reached.Count < 20) foreach (var spot in all)
            {
                reached.Add(spot);
                queue.Enqueue(spot);
            }
        }
        while (queue.TryDequeue(out var tile)) foreach (var beside in Fo1HexMath.Neighbors(tile)) Enter(beside);
        var stood = reached.ToArray();

        // Walls that ought to stop a ray: tall ones without holes in their picture.
        var walls = new Dictionary<int, (int Serial, string Art)>();
        foreach (var row in here.Where(row => row.Prototype.ObjectType == 3))
        {
            var name = Name(row);
            Fallout1NativeFrmFrame frame;
            try
            {
                frame = art.Frame(name, row.Rotation, row.Frame).Frame;
            }
            catch (Exception error) when (error is IOException or InvalidDataException)
            {
                continue;
            }
            var filled = Enumerable.Range(0, frame.Width).Count(x =>
            {
                var column = Enumerable.Range(0, frame.Height).Where(y => frame.PaletteIndexes[y * frame.Width + x] != 0).ToArray();
                return column.Length > 1.6f * scale && column.Length > (column[^1] - column[0]) * .93f;
            });
            if (frame.Width >= 12 && filled > frame.Width * .85f) walls.TryAdd(row.Tile, (row.Serial, name));
        }

        var pictures = cloud.Things.Where(thing => thing.Serial >= 0).ToDictionary(thing => thing.Serial, thing => art.Frame(thing.Art, bySerial[thing.Serial].Rotation, bySerial[thing.Serial].Frame).Frame);
        // Pictures stand up to a hex along from the hex that owns them, so only the middle of a row has to be closed there.
        var closed = new Dictionary<int, Vector3>();
        foreach (var tile in walls.Keys)
        {
            var beside = Fo1HexMath.Neighbors(tile).Where(walls.ContainsKey).ToArray();
            foreach (var a in beside) foreach (var b in beside) if (Fo1HexMath.Distance(a, b) == 2) closed[tile] = (Fo1HexMath.Center(a) - Fo1HexMath.Center(b)).Normalized();
        }
        var barred = here.Where(row => row.Prototype.ObjectType == 3).Select(row => row.Tile).ToHashSet();
        Directory.CreateDirectory(output);
        foreach (var tile in (System.Environment.GetEnvironmentVariable("SCAN_PLAN") ?? "").Split(',').Where(row => row.Length > 0).Select(int.Parse).Where(barred.Contains))
            cloud.Plan(Fo1HexMath.Center(tile), 1, barred, reached, Path.Combine(output, $"plan-{tile}.png"));
        static bool Stands(Thing thing) => thing.Kind is not (Solid.Ground or Solid.Other);
        var within = closed.Keys.ToHashSet();
        var rim = within.ToArray();
        for (var ring = 0; ring < 9; ring++) rim = [.. rim.SelectMany(Fo1HexMath.Neighbors).Where(within.Add)];
        var rays = stood.Count(within.Contains) * 72L + stood.Length * 9L;
        var leaks = new ConcurrentDictionary<int, int>();
        var shimmer = new ConcurrentDictionary<(string, string), (int Count, int Tile, float Far)>();
        var hollow = new ConcurrentDictionary<(string, int), (int Count, int Tile)>();
        long looks = 0;
        static string Label(Thing thing) => thing.Art.Split('\\')[^1];
        // What somebody standing there sees: two faces in one plane flicker, and the inside of a thing must not show.
        void Look(int tile, Vector3 eye)
        {
            var behind = new Dictionary<Thing, (int Count, int Sides)>();
            for (var turn = 0; turn < 40; turn++)
                foreach (var rise in new[] { -.42f, -.12f, .06f, .5f })
                {
                    var way = new Vector3(MathF.Cos((turn + rise) * MathF.Tau / 40), rise, MathF.Sin((turn + rise) * MathF.Tau / 40)).Normalized();
                    var (far, thing, back, twin, apart) = cloud.See(eye, way, 26);
                    if (thing is null) continue;
                    if (twin is not null)
                    {
                        if (_twins is { } wanted && (Label(thing).Contains(wanted) || Label(twin).Contains(wanted))) GD.Print($"TWIN {Label(thing)}/{thing.Serial} {Label(twin)}/{twin.Serial} at {eye + way * far} apart={apart:f2}mm");
                        var pair = (Label(thing), Label(twin));
                        if (string.CompareOrdinal(pair.Item1, pair.Item2) > 0) pair = (pair.Item2, pair.Item1);
                        shimmer.AddOrUpdate(pair, (1, tile, far), (_, old) => (old.Count + 1, old.Tile, old.Far));
                    }
                    // Whoever stands in the middle of a doorway stands inside its leaf.
                    if (back && thing.Tile != tile && far > .5f)
                    {
                        var old = behind.GetValueOrDefault(thing);
                        behind[thing] = (old.Count + 1, old.Sides | 1 << turn / 10);
                    }
                }
            // A thing whose inside is seen to all four sides has the eye in it: that is somebody standing in a leaf or a shelf, which prop-in-path already tells, and no hole.
            foreach (var (thing, (count, sides)) in behind)
                if (sides != 15 || thing.Kind == Solid.Ground) hollow.AddOrUpdate((Label(thing), thing.Serial), (count, tile), (_, old) => (old.Count + count, old.Tile));
            Interlocked.Add(ref looks, 160);
        }
        Parallel.ForEach(stood, tile =>
        {
            var foot = Fo1HexMath.Center(tile);
            var (down, ground) = cloud.Cast(foot + Vector3.Up * 3, Vector3.Down, 6, thing => thing.Kind == Solid.Ground);
            if (ground is null)
            {
                findings.Add(new("no-ground", world.StepMaterial(tile), -1, tile, 0));
                return;
            }
            foot.Y = 3 - down;
            if (tile % 3 == 0) Look(tile, foot + Vector3.Up * 1.62f);
            // Whatever is inside the space a body takes up.
            if (!doors.Contains(tile))
                foreach (var height in new[] { .45f, .9f, 1.4f })
                {
                    Thing? met = null;
                    var near = .2f;
                    var plant = false;
                    for (var turn = 0; turn < 8 && met is null; turn++)
                    {
                        var (far, thing) = cloud.Cast(foot + Vector3.Up * height, Vector3.Right.Rotated(Vector3.Up, turn * Mathf.Pi / 4), near, thing => thing.Kind is Solid.Wall or Solid.Prop);
                        if (thing is not null)
                        {
                            met = thing;
                            near = far;
                        }
                    }
                    // Twigs and leaves give way. A trunk is on the hex that is barred for it.
                    plant = met is not null && System.Text.RegularExpressions.Regex.IsMatch(met.Art, @"\\(tree|weed|corn|cvweed|bush|grass|plant)", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
                    if (met is null || plant) continue;
                    findings.Add(new(met.Kind == Solid.Wall ? "wall-in-path" : "prop-in-path", met.Art, met.Serial, tile, .2f - near));
                    break;
                }
            if (!within.Contains(tile)) return;
            for (var turn = 0; turn < 72; turn++)
            {
                var way = Vector3.Right.Rotated(Vector3.Up, (turn + .37f) * Mathf.Tau / 72);
                var expected = -1;
                var at = 0f;
                for (var far = .5f; far < 9 && expected < 0; far += .2f)
                {
                    var point = foot + way * far;
                    var hex = Fo1HexMath.NearestTile(point);
                    if (hex >= 0 && closed.TryGetValue(hex, out var row) && Math.Abs(row.Dot(way)) < .75f && (Fo1HexMath.Center(hex) - point with { Y = 0 }).Length() < .22f) (expected, at) = (hex, far);
                }
                if (expected < 0) continue;
                // A wall may stand a little off the middle of its hex.
                if (new[] { .5f, 1f, 1.5f }.All(height => cloud.Cast(foot + Vector3.Up * height, way, at + 1.7f, Stands).Thing is null))
                    leaks.AddOrUpdate(expected, 1, (_, count) => count + 1);
            }
        });
        Directory.CreateDirectory(output);
        foreach (var (pair, (count, tile, far)) in shimmer) if (count > 1) findings.Add(new("z-fight", pair.Item1 + "+" + pair.Item2, -1, tile, count, $"far={far:0.0}"));
        foreach (var ((name, serial), (count, tile)) in hollow) if (count > 2) findings.Add(new("hollow", name, serial, tile, count));
        foreach (var (tile, count) in leaks) if (count >= 2)
        {
            findings.Add(new("wall-gap", walls[tile].Art, walls[tile].Serial, tile, count));
            if (System.Environment.GetEnvironmentVariable("SCAN_SHOW") is not null && cloud.Things.FirstOrDefault(thing => thing.Serial == walls[tile].Serial) is { } shape)
            {
                var middle = Fo1HexMath.Center(tile);
                var low = shape.Points.Aggregate((a, b) => a.Min(b)) - middle;
                var high = shape.Points.Aggregate((a, b) => a.Max(b)) - middle;
                GD.Print($"GAP {walls[tile].Art} tile={tile} low={low} high={high} count={count} pixel={bySerial[shape.Serial].PixelX},{bySerial[shape.Serial].PixelY}");
            }
        }

        // Two walls on neighbouring hexes are one wall. Within arm's reach there has to be a way from one to the other along what stands there.
        var upright = cloud.Things.Where(thing => thing.Kind is Solid.Wall or Solid.Door && thing.Serial != -1 && thing.Cuts.Count > 0).ToArray();
        var home = upright.GroupBy(thing => thing.Tile).ToDictionary(group => group.Key, group => group.ToArray());
        static float Apart(Thing a, Thing b)
        {
            static float To(Vector2 point, (Vector2 From, Vector2 To) cut)
            {
                var span = cut.To - cut.From;
                var share = span.LengthSquared() < 1e-9f ? 0 : Math.Clamp((point - cut.From).Dot(span) / span.LengthSquared(), 0, 1);
                return point.DistanceTo(cut.From + span * share);
            }
            var least = 9f;
            foreach (var one in a.Cuts) foreach (var other in b.Cuts) least = Math.Min(least, Math.Min(Math.Min(To(one.From, other), To(one.To, other)), Math.Min(To(other.From, one), To(other.To, one))));
            return least;
        }
        Parallel.ForEach(upright.Where(thing => thing.Kind == Solid.Wall && thing.Serial >= 0), thing =>
        {
            foreach (var tile in Fo1HexMath.Neighbors(thing.Tile))
                foreach (var other in home.GetValueOrDefault(tile) ?? [])
                {
                    if (other.Serial <= thing.Serial || other.Kind != Solid.Wall) continue;
                    var gap = Apart(thing, other);
                    if (gap < .13f) continue;
                    var near = new HashSet<int> { thing.Tile };
                    for (var ring = 0; ring < 3; ring++) near.UnionWith(near.SelectMany(Fo1HexMath.Neighbors).ToArray());
                    var pool = near.SelectMany(at => home.GetValueOrDefault(at) ?? []).ToList();
                    var walk = new Queue<Thing>([thing]);
                    pool.Remove(thing);
                    var joined = false;
                    while (!joined && walk.TryDequeue(out var at))
                        foreach (var next in pool.Where(next => Apart(at, next) < .13f).ToArray())
                        {
                            pool.Remove(next);
                            walk.Enqueue(next);
                            joined |= next == other;
                        }
                    if (!joined) findings.Add(new("walls-apart", $"{thing.Art.Split('\\')[^1]}+{other.Art.Split('\\')[^1]}", thing.Serial, thing.Tile, gap));
                }
        });

        // Walls that carry on in one line have to stand in one plane and end at one height, or the side of the house looks bent.
        var plain = upright.Where(thing => thing.Kind == Solid.Wall && thing.Serial >= 0 && thing.Points.Count > 11).Select(thing =>
        {
            var cuts = thing.Cuts;
            var way = cuts.Aggregate(Vector2.Zero, (sum, cut) =>
            {
                var run = cut.To - cut.From;
                if (run.Dot(sum) < 0) run = -run;
                return sum + run * run.Length();
            }).Normalized();
            var across = way.Orthogonal();
            var sides = cuts.SelectMany(cut => new[] { cut.From.Dot(across), cut.To.Dot(across) }).ToArray();
            var ends = cuts.SelectMany(cut => new[] { cut.From.Dot(way), cut.To.Dot(way) }).ToArray();
            return (Thing: thing, Way: way, Low: sides.Min(), High: sides.Max(), From: ends.Min(), To: ends.Max(), Top: thing.Points.Max(point => point.Y), Family: System.Text.RegularExpressions.Regex.Replace(thing.Art.Split('\\')[^1], @"[0-9]+\.frm$", ""));
        }).Where(wall => wall.High - wall.Low < .3f && wall.To - wall.From > .3f).ToArray();
        var rowsOf = plain.GroupBy(wall => wall.Thing.Tile).ToDictionary(group => group.Key, group => group.ToArray());
        Parallel.ForEach(plain, wall =>
        {
            foreach (var other in Fo1HexMath.Neighbors(wall.Thing.Tile).SelectMany(Fo1HexMath.Neighbors).Distinct().SelectMany(tile => rowsOf.GetValueOrDefault(tile) ?? []))
            {
                if (other.Thing.Serial <= wall.Thing.Serial || other.Family != wall.Family || Math.Abs(other.Way.Cross(wall.Way)) > .5f) continue;
                var gap = Math.Max(other.From, wall.From) - Math.Min(other.To, wall.To);
                if (gap is > .12f or < -.25f) continue;
                var bend = Math.Abs(other.Way.Cross(wall.Way));
                if (bend > .05f) findings.Add(new("bent-row", wall.Thing.Art, wall.Thing.Serial, wall.Thing.Tile, bend, other.Thing.Art));
                var off = Math.Max(Math.Abs(other.Low - wall.Low), Math.Abs(other.High - wall.High));
                if (off is > .03f and < .5f) findings.Add(new("stepped-row", wall.Thing.Art, wall.Thing.Serial, wall.Thing.Tile, off, other.Thing.Art));
                var step = Math.Abs(other.Top - wall.Top);
                if (step is > .025f and < .35f) findings.Add(new("uneven-top", wall.Thing.Art, wall.Thing.Serial, wall.Thing.Tile, step, other.Thing.Art));
            }
        });

        var standing = stood.ToHashSet();
        Parallel.ForEach(cloud.Things.Where(thing => thing.Kind is Solid.Prop or Solid.Wall or Solid.Door && thing.Serial >= 0 && thing.Points.Count > 0), thing =>
        {
            var row = bySerial[thing.Serial];
            var points = thing.Points;
            Vector3 low = points[0], high = points[0];
            foreach (var point in points)
            {
                low = low.Min(point);
                high = high.Max(point);
            }
            var size = high - low;
            if (size.Y > .5f && Math.Min(size.X, size.Z) < .02f) findings.Add(new("flat-shape", thing.Art, thing.Serial, thing.Tile, size.Y));

            // From the original view it has to cover the place its picture covers.
            var anchor = Fo1HexMath.Center(row.Tile);
            var offset = ClassicMapProjection.World(4816 + row.PixelX, 11 + row.PixelY);
            anchor += new Vector3((float)offset.X, 0, (float)offset.Z);
            var frame = pictures[thing.Serial];
            var picture = ClassicSceneryPlacement.Shown(frame);
            Vector2 least = new(1e9f, 1e9f), most = -least;
            foreach (var point in points)
            {
                var seen = new Vector2(ClassicSceneryPlacement.ScreenX.Dot(point - anchor), ClassicSceneryPlacement.ScreenY(scale).Dot(point - anchor));
                least = least.Min(seen);
                most = most.Max(seen);
            }
            // A wall runs on into the next one, so only its height tells anything.
            var astray = (least + most) / 2 - picture.GetCenter();
            var drawn = most - least;
            if (thing.Kind == Solid.Wall) drawn.X = picture.Size.X;
            if (astray.Length() > 10) findings.Add(new("off-its-picture", thing.Art, thing.Serial, thing.Tile, astray.Length(), $"centre={astray.X:0},{astray.Y:0} left={least.X - picture.Position.X:0} right={most.X - picture.End.X:0} top={least.Y - picture.Position.Y:0} foot={most.Y - picture.End.Y:0} low={low.Y:0.00}"));
            else if (Math.Max(Math.Abs(drawn.X - picture.Size.X) - picture.Size.X * .15f, Math.Abs(drawn.Y - picture.Size.Y) - picture.Size.Y * .15f) > 12)
                findings.Add(new("wrong-size", thing.Art, thing.Serial, thing.Tile, Math.Max(drawn.X / picture.Size.X, drawn.Y / picture.Size.Y)));
            if (thing.Kind == Solid.Wall && size.Y > 1 && points.Count > 11)
            {
                // A wall that is upright has its upper half over its lower half, and both run the same way.
                (Vector2 Middle, Vector2 Way) Half(float from, float to)
                {
                    var part = points.Where(point => point.Y - low.Y >= size.Y * from && point.Y - low.Y <= size.Y * to).Select(point => new Vector2(point.X, point.Z)).Distinct().ToArray();
                    if (part.Length < 3) return default;
                    // The way it runs is the way its points spread most, whatever its thickness.
                    var middle = part.Aggregate((one, other) => one + other) / part.Length;
                    float xx = 0, xz = 0, zz = 0;
                    foreach (var point in part)
                    {
                        var off = point - middle;
                        xx += off.X * off.X;
                        xz += off.X * off.Y;
                        zz += off.Y * off.Y;
                    }
                    if (MathF.Sqrt((xx - zz) * (xx - zz) + 4 * xz * xz) < .6f * (xx + zz)) return default;
                    var turn = .5f * MathF.Atan2(2 * xz, xx - zz);
                    return (middle, new(MathF.Cos(turn), MathF.Sin(turn)));
                }
                var (under, along) = Half(0, .3f);
                var (over, turned) = Half(.7f, 1);
                if (along != default && turned != default && Math.Min(size.X, size.Z) < .5f && (Math.Abs(along.Cross(turned)) > .2f || Math.Abs((over - under).Cross(along)) > .15f)) findings.Add(new("crooked", thing.Art, thing.Serial, thing.Tile, Math.Max(Math.Abs(along.Cross(turned)), Math.Abs((over - under).Cross(along)))));
            }
            if (thing.Kind != Solid.Prop) return;

            // Its foot against the ground below it. What hangs on a wall or stands on something is meant to be off the ground.
            var foot = points.MinBy(point => point.Y);
            var (down, ground) = cloud.Cast(foot with { Y = 3 }, Vector3.Down, 6, other => other.Kind == Solid.Ground);
            if (ground is not null)
            {
                var gap = foot.Y - (3 - down);
                bool Held() => cloud.Cast(foot + Vector3.Up * .02f, Vector3.Down, .2f, other => other != thing && other.Kind != Solid.Ground).Thing is not null ||
                    points.Where((_, index) => index % Math.Max(1, points.Count / 60) == 0).Any(point => Enumerable.Range(0, 4).Any(turn =>
                        cloud.Cast(point, Vector3.Right.Rotated(Vector3.Up, turn * Mathf.Pi / 2), .3f, other => other.Kind is Solid.Wall or Solid.Door).Thing is not null));
                if (gap > .12f && !Held()) findings.Add(new("floating", thing.Art, thing.Serial, thing.Tile, gap));
                if (gap < -.25f) findings.Add(new("buried", thing.Art, thing.Serial, thing.Tile, -gap));
            }
            // Seen from where people stand beside it, how much of it is on the far side of a wall.
            var beside = Fo1HexMath.Neighbors(row.Tile).Append(row.Tile).Where(standing.Contains).ToArray();
            if (beside.Length == 0) return;
            var picked = points.Where((_, index) => index % Math.Max(1, points.Count / 160) == 0).ToArray();
            var hidden = 1f;
            foreach (var tile in beside)
            {
                var eye = Fo1HexMath.Center(tile);
                var behind = 0;
                foreach (var point in picked)
                {
                    var from = eye with { Y = point.Y };
                    var way = point - from;
                    var far = way.Length();
                    if (far > .1f && cloud.Cast(from, way / far, far - .07f, other => other.Kind == Solid.Wall).Thing is not null) behind++;
                }
                hidden = Math.Min(hidden, behind / (float)picked.Length);
            }
            if (hidden > .08f && size.Y > .06f) findings.Add(new("in-a-wall", thing.Art, thing.Serial, thing.Tile, hidden));
        });

        // Colours nobody painted ground with: left-overs that stood for depth or for nothing at all.
        var names = Fallout1NativeLists.Read(art.Read("art/tiles/tiles.lst"));
        var squares = Enumerable.Range(0, 40000).Where(tile => tile >= 0).Select(ClassicHexGrid.FloorIndex).ToArray();
        var drawnAt = new HashSet<int>();
        var odd = new HashSet<int>();
        foreach (var floor in world.GetChildren().OfType<MultiMeshInstance3D>().Where(node => node.HasMeta("source_squares")))
        {
            var covers = floor.GetMeta("source_squares").AsInt32Array();
            drawnAt.UnionWith(covers);
            using var image = art.FloorImage(floor.GetMeta("source_art").AsString(), 16);
            var bad = 0;
            for (var x = 0; x < 16; x++) for (var y = 0; y < 16; y++) if (image.GetPixel(x, y) is var color && color.R > color.G * 1.55f && color.B > color.G * 1.5f && color.R > .12f) bad++;
            if (bad > 25) odd.UnionWith(covers);
        }
        for (var tile = 0; tile < 40000; tile++) if (odd.Contains(squares[tile]) && tile % 2 == 0 && tile / 200 % 2 == 0) findings.Add(new("odd-colour", "floor", -1, tile, 1));
        var marks = new char[40000];
        for (var tile = 0; tile < 40000; tile++) marks[tile] = standing.Contains(tile) ? '+' : drawnAt.Contains(squares[tile]) ? 'o' : '.';
        foreach (var finding in findings) if (finding.Tile >= 0) marks[finding.Tile] = finding.Kind switch { "no-ground" => 'n', "wall-in-path" => 'w', "prop-in-path" => 'p', "wall-gap" => 'g', "walls-apart" => 'a', "crooked" or "bent-row" or "stepped-row" => 'c', "uneven-top" => 't', "floating" => 'f', "buried" => 'b', "in-a-wall" => 'i', "off-its-picture" => 'm', "wrong-size" => 's', _ => 'x' };
        File.WriteAllText(Path.Combine(output, Path.GetFileNameWithoutExtension(path.Replace('\\', '/')) + $"-{elevation}.grid"), new string(marks));
        var rows = findings.OrderBy(row => row.Kind).ThenBy(row => row.Art).ThenBy(row => row.Tile).ToArray();
        GD.Print($"OPENNV_CLASSIC_SCAN map={path} elevation={elevation} hexes={stood.Length} rays={rays} faces={cloud.Things.Count} " +
            string.Join(" ", rows.GroupBy(row => row.Kind).Select(group => $"{group.Key}={group.Count()}")));
        Directory.CreateDirectory(output);
        File.WriteAllLines(Path.Combine(output, Path.GetFileNameWithoutExtension(path.Replace('\\', '/')) + $"-{elevation}.jsonl"), rows.Select(row => JsonSerializer.Serialize(row)));
    }
}
