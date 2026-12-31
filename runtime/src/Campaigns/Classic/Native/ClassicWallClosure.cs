using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Nothing passes between two walls on neighbouring hexes, so nothing may be seen between them either. The original
/// hides the inside of a corner behind the wall in front of it. From any other side it would stand open, so there a wall
/// carries on with its own panels until it meets its neighbour.
/// </summary>
internal static class ClassicWallClosure
{
    private const float Touching = .06f, Beside = .16f, Reach = 1.75f, Slender = .5f, Inset = .45f, Slight = .01f;
    private static readonly float[] Heights = [.7f, 1.1f, .3f, 1.22f, 2.3f];

    /// <summary>One straight stretch of wall from above: its axis, where it begins and ends, and the line it stands on.</summary>
    internal sealed record Leg(Node3D Root, bool AlongX, float From, float To, float Across, float Half, bool Blob, float Top = 0)
    {
        internal (float X0, float X1, float Z0, float Z1) Box => AlongX ? (From, To, Across - Half, Across + Half) : (Across - Half, Across + Half, From, To);
        internal float Apart(Leg other)
        {
            var (a, b) = (Box, other.Box);
            var x = Math.Max(0, Math.Max(a.X0 - b.X1, b.X0 - a.X1));
            var z = Math.Max(0, Math.Max(a.Z0 - b.Z1, b.Z0 - a.Z1));
            return MathF.Sqrt(x * x + z * z);
        }
    }

    /// <summary>An upright face of a wall from above: which way it runs, the line it stands on, and from where to where.</summary>
    private readonly record struct Side(bool AlongX, float At, float From, float To)
    {
        internal Side Moved(float x, float z) => AlongX ? new(true, At + z, From + x, To + x) : new(false, At + x, From + z, To + z);
    }
    private sealed record Shape((float X0, float X1, float Z0, float Z1) Box, Side[] Sides, bool Low = false);

    // No two walls that lie over one another may show a face in the same plane: the later one gives way by a hair.
    private sealed class Planes
    {
        private const float Hair = .0043f, Same = .0029f, Over = .003f;
        private readonly Dictionary<(int, int), List<Side>> _cells = [];

        internal Vector3 Settle(Shape shape)
        {
            var box = shape.Box;
            int x0 = (int)MathF.Floor(box.X0 - .1f), x1 = (int)MathF.Floor(box.X1 + .1f), z0 = (int)MathF.Floor(box.Z0 - .1f), z1 = (int)MathF.Floor(box.Z1 + .1f);
            var near = new HashSet<Side>();
            for (var x = x0; x <= x1; x++) for (var z = z0; z <= z1; z++) if (_cells.TryGetValue((x, z), out var here)) near.UnionWith(here);
            // Across its own line a wall may move freely. Along it there is only a hair: further, and daylight shows at the joint.
            var length = box.X1 - box.X0;
            var depth = box.Z1 - box.Z0;
            var best = new Vector2(Free(false, depth > length * 2 ? 19 : 5), Free(true, length > depth * 2 ? 19 : 5));
            float Free(bool alongX, int turns)
            {
                var (best, fewest) = (0f, float.MaxValue);
                for (var turn = 0; turn < turns && fewest > 0; turn++)
                {
                    var away = (turn + 1) / 2 * ((turn & 1) == 1 ? Hair : -Hair);
                    var shared = 0f;
                    foreach (var side in shape.Sides)
                    {
                        if (side.AlongX != alongX) continue;
                        foreach (var other in near)
                            if (other.AlongX == alongX && Math.Abs(other.At - side.At - away) < Same && Math.Min(other.To, side.To) - Math.Max(other.From, side.From) is > Over and var common) shared += common;
                    }
                    // Where no place is free of them all, the one that shares least.
                    if (shared < fewest) (best, fewest) = (away, shared);
                }
                return best;
            }
            foreach (var side in shape.Sides)
            {
                var moved = side.Moved(best.X, best.Y);
                for (var x = x0; x <= x1; x++)
                    for (var z = z0; z <= z1; z++)
                    {
                        if (moved.AlongX ? moved.At < z - .1f || moved.At > z + 1.1f || moved.To < x || moved.From > x + 1 : moved.At < x - .1f || moved.At > x + 1.1f || moved.To < z || moved.From > z + 1) continue;
                        if (!_cells.TryGetValue((x, z), out var here)) _cells.Add((x, z), here = []);
                        here.Add(moved);
                    }
            }
            return new(best.X, -Math.Max(Math.Abs(best.X), Math.Abs(best.Y)) * .4f, best.Y);
        }
    }
    [ThreadStatic] private static Planes? _planes;
    [ThreadStatic] private static Dictionary<string, Shape?>? _shapes;

    internal static IEnumerable<int> Span(int tile, IReadOnlySet<int> barriers)
    {
        for (var direction = 0; direction < 6; direction++)
        {
            var middle = ClassicHexGrid.Neighbor(tile, direction);
            if (middle < 0 || !barriers.Contains(middle)) continue;
            var end = ClassicHexGrid.Neighbor(middle, direction);
            if (end > tile) yield return end;
        }
    }

    internal static IReadOnlyList<Leg> Close(Node3D parent, IReadOnlyList<(Node3D Root, int Tile)> walls, uint layers, IReadOnlyList<(Node3D Root, int Tile)>? sleeves = null, IReadOnlySet<int>? barriers = null)
    {
        _planes = new();
        var links = new Dictionary<int, List<Leg>>();
        var shapes = _shapes = [];
        var home = new Dictionary<int, List<Leg>>();
        foreach (var (root, tile) in walls)
        {
            if (Footprint(root, shapes) is not { } shape) continue;
            var box = shape.Box;
            var give = _planes.Settle(shape);
            if (give != Vector3.Zero)
            {
                root.Position += give;
                box = (box.X0 + give.X, box.X1 + give.X, box.Z0 + give.Z, box.Z1 + give.Z);
            }
            if (shape.Low) continue; // Nobody looks past a kerb.
            float width = box.X1 - box.X0, depth = box.Z1 - box.Z0;
            if (Math.Max(width, depth) < Slight) continue; // An edge without any length has nothing to repeat.
            var alongX = width >= depth;
            var leg = new Leg(root, alongX, alongX ? box.X0 : box.Z0, alongX ? box.X1 : box.Z1, (alongX ? box.Z0 + box.Z1 : box.X0 + box.X1) / 2, (alongX ? depth : width) / 2,
                Math.Min(width, depth) > Slender, ClassicSceneryPlacement.Bounds(root).End.Y);
            if (!home.TryGetValue(tile, out var here)) home.Add(tile, here = []);
            here.Add(leg);
            root.SetMeta("wall_footprint", new float[] { box.X0, box.X1, box.Z0, box.Z1, leg.Top });
        }
        // A sleeve between two blocks of masonry already closes what is between them.
        foreach (var (root, tile) in sleeves ?? [])
        {
            if (Footprint(root, shapes) is not { } shape) continue;
            var box = shape.Box;
            var alongX = box.X1 - box.X0 >= box.Z1 - box.Z0;
            var give = _planes.Settle(shape);
            if (give != Vector3.Zero)
            {
                root.Position += give;
                box = (box.X0 + give.X, box.X1 + give.X, box.Z0 + give.Z, box.Z1 + give.Z);
            }
            if (!links.TryGetValue(tile, out var here)) links.Add(tile, here = []);
            here.Add(new(root, alongX, alongX ? box.X0 : box.Z0, alongX ? box.X1 : box.Z1, (alongX ? box.Z0 + box.Z1 : box.X0 + box.X1) / 2, (alongX ? box.Z1 - box.Z0 : box.X1 - box.X0) / 2, false));
        }
        foreach (var tile in home.Keys.Order().ToArray())
            foreach (var next in Fo1HexMath.Neighbors(tile).Where(other => other > tile && home.ContainsKey(other)))
            {
                foreach (var a in home[tile].ToArray())
                    foreach (var b in home[next].ToArray())
                    {
                        if (a.Root == b.Root || Joined(home, links, tile, a, b)) continue;
                        foreach (var (leg, from, to, turned) in Join(a, b))
                        {
                            var at = leg == a ? tile : next;
                            foreach (var (start, end) in Open(Near(home, links, at), leg, from, to, turned)) home[at].Add(Carry(parent, leg, start, end, turned, at, layers));
                        }
                    }
            }
        if (barriers is { Count: > 0 })
            foreach (var tile in home.Keys.Order())
                foreach (var next in Span(tile, barriers).Where(home.ContainsKey))
                    foreach (var a in home[tile].Where(Original).ToArray())
                        foreach (var b in home[next].Where(Original).ToArray())
                        {
                            // Span only a short, structurally blocked seam between two
                            // original panels. A window in one panel is never a candidate.
                            if (a.Blob || b.Blob || a.Apart(b) is < Touching or > .9f ||
                                Math.Abs(a.Top - b.Top) > .35f || Joined(home, links, tile, a, b)) continue;
                            foreach (var (leg, from, to, turned) in Join(a, b))
                            {
                                var at = leg == a ? tile : next;
                                foreach (var (start, end) in Open(Near(home, links, at), leg, from, to, turned))
                                    home[at].Add(Carry(parent, leg, start, end, turned, at, layers));
                            }
                        }
        return [.. home.Values.SelectMany(legs => legs)];

        static bool Original(Leg leg) => leg.Root.HasMeta("source_serial");
    }

    // Whether one can go from one wall to the other along walls within arm's reach.
    private static bool Joined(Dictionary<int, List<Leg>> home, Dictionary<int, List<Leg>> links, int tile, Leg a, Leg b)
    {
        var pool = Near(home, links, tile).Where(leg => leg != a).ToList();
        var walk = new Queue<Leg>([a]);
        while (walk.TryDequeue(out var at))
            foreach (var next in pool.Where(next => at.Apart(next) < Touching).ToArray())
            {
                if (next == b) return true;
                pool.Remove(next);
                walk.Enqueue(next);
            }
        return false;
    }

    private static IEnumerable<Leg> Near(Dictionary<int, List<Leg>> home, Dictionary<int, List<Leg>> links, int tile)
    {
        var near = new HashSet<int> { tile };
        for (var ring = 0; ring < 3; ring++) near.UnionWith(near.SelectMany(Fo1HexMath.Neighbors).ToArray());
        return near.SelectMany(at => (home.GetValueOrDefault(at) ?? []).Concat(links.GetValueOrDefault(at) ?? []));
    }

    // What of a stretch no wall on the same line fills already.
    private static List<(float From, float To)> Open(IEnumerable<Leg> near, Leg leg, float from, float to, float? turned)
    {
        var alongX = turned is null ? leg.AlongX : !leg.AlongX;
        var across = turned ?? leg.Across;
        var open = new List<(float From, float To)> { (from, to) };
        foreach (var other in near.Where(other => other != leg && !other.Blob && other.AlongX == alongX && Math.Abs(other.Across - across) < Math.Max(.05f, Math.Min(other.Half, leg.Half) * .6f) && (other.Top == 0 || other.Top > leg.Top - .12f)).ToArray())
            open = [.. open.SelectMany(row => new[] { (row.From, To: Math.Min(row.To, other.From + .02f)), (From: Math.Max(row.From, other.To - .02f), row.To) }).Where(row => row.Item2 - row.Item1 > .045f)];
        return open;
    }

    /// <summary>The stretches that bring two walls together, each named by the wall that is carried on.</summary>
    internal static IEnumerable<(Leg Leg, float From, float To, float? Turned)> Join(Leg a, Leg b)
    {
        static IEnumerable<(Leg, float, float, float?)> Until(Leg leg, float low, float high)
        {
            if (leg.To < high && high - leg.To <= Reach) yield return (leg, leg.To, high, null);
            if (leg.From > low && leg.From - low <= Reach) yield return (leg, low, leg.From, null);
        }
        if (a.Blob && b.Blob) return [];
        if (a.Blob || b.Blob)
        {
            var (leg, blob) = a.Blob ? (b, a) : (a, b);
            var box = blob.Box;
            var (from, to, low, high) = leg.AlongX ? (box.X0, box.X1, box.Z0, box.Z1) : (box.Z0, box.Z1, box.X0, box.X1);
            return leg.Across < low - Beside || leg.Across > high + Beside ? [] : leg.To < from ? Until(leg, leg.From, from + .02f) : Until(leg, to - .02f, leg.To);
        }
        if (a.AlongX != b.AlongX) return Until(a, b.Across - b.Half, b.Across + b.Half).Concat(Until(b, a.Across - a.Half, a.Across + a.Half));
        var (first, second) = a.From <= b.From ? (a, b) : (b, a);
        var gap = second.From - first.To;
        var aside = Math.Abs(a.Across - b.Across);
        // Two walls side by side are two walls.
        if (gap < -.3f || gap > Reach || aside > Reach) return [];
        // Parallel sheets can be very thin. Even a small offset requires a
        // return if their actual thicknesses do not meet.
        if (aside <= Math.Min(Beside, a.Half + b.Half))
        {
            // The lower one, or else the longer one, has the more to repeat. A post stays a single post.
            float rise = first.Top - second.Top, longer = first.To - first.From - (second.To - second.From);
            return gap <= 0 ? [] : [((Math.Abs(rise) > .08f ? rise < 0 : longer >= 0) ? first : second, first.To, second.From, null)];
        }
        // A step: across from one line to the other where the second begins.
        var near = Math.Min(a.Across - a.Half, b.Across - b.Half);
        var beyond = Math.Max(a.Across + a.Half, b.Across + b.Half);
        return gap > 0 ? [(first, first.To, second.From + first.Half, null), (first, near, beyond, second.From + first.Half)] : [(first, near, beyond, Math.Max(first.From, second.From) + first.Half)];
    }

    /// <summary>The walls the original left out, made of the ones it drew, all the way round to where they began.</summary>
    internal static IReadOnlyList<Leg> Finish(Node3D parent, IReadOnlyList<Leg> standing, ClassicFinishedHall hall, uint layers)
    {
        var front = standing.Where(leg => !leg.Blob && leg.Root.HasMeta("source_art") && leg.Root.GetMeta("source_art").AsString().Contains(hall.Front, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (front.Length == 0) return [];
        // The longest line of it is the face everybody knows; the plainest stretch of that is what the rest is made of.
        var line = front.GroupBy(leg => (leg.AlongX, At: MathF.Round(leg.Across))).OrderByDescending(row => row.Sum(leg => leg.To - leg.From)).First().ToArray();
        var pattern = line.GroupBy(leg => leg.Root.GetMeta("source_art").AsString()).OrderByDescending(row => row.Count()).First().First();
        var (alongX, across, from, to) = (pattern.AlongX, pattern.Across, line.Min(leg => leg.From), line.Max(leg => leg.To));
        var box = hall.Box;
        var (low, high) = alongX ? (box.Z0, box.Z1) : (box.X0, box.X1);
        var far = Math.Abs(low - across) > Math.Abs(high - across) ? low + Inset : high - Inset;
        var (start, end) = alongX ? (box.X0 + Inset, box.X1 - Inset) : (box.Z0 + Inset, box.Z1 - Inset);
        var (near, away) = (Math.Min(across, far), Math.Max(across, far));
        var made = new List<Leg>();
        // The front first: whatever it lacks of its full length.
        if (from > start + Touching) made.Add(Carry(parent, pattern, start, from, null, 0, layers));
        if (to < end - Touching) made.Add(Carry(parent, pattern, to, end, null, 0, layers));
        made.Add(Carry(parent, pattern, near, away, start, 0, layers));
        made.Add(Carry(parent, pattern, near, away, end, 0, layers));
        made.Add(Carry(parent, pattern, start, end, null, 0, layers, far));
        GD.Print($"OPENNV_CLASSIC_HALL map={hall.Map} front={line.Length} from={start:f1} to={end:f1} deep={away - near:f1}");
        return made;
    }

    /// <summary>Walls under the edge of a roof that the picture's own edge cut through, made of the plainest wall that stands near.</summary>
    internal static IReadOnlyList<Leg> Back(Node3D parent, IReadOnlyList<Leg> standing, IReadOnlyList<ClassicOpenBacks.Side> sides, uint layers)
    {
        const float Drawn = 2.4f, Set = .1f;
        var made = new List<Leg>();
        var plain = standing.Where(leg => !leg.Blob && leg.Top is > 2 and < 2.8f && leg.To - leg.From is > .7f and < 3 && leg.Root.HasMeta("source_art")).ToArray();
        if (plain.Length == 0) return [];
        var common = plain.GroupBy(leg => leg.Root.GetMeta("source_art").AsString()).ToDictionary(row => row.Key, row => row.Count());
        foreach (var side in sides)
        {
            float across = side.At + side.Inside * Set, from = side.From - Set, to = side.To + Set;
            var (x, z) = side.AlongX ? ((from + to) / 2, across) : (across, (from + to) / 2);
            // Whatever of it has a wall of its own is left alone.
            var open = new List<(float From, float To)> { (from, to) };
            foreach (var leg in standing.Where(leg => !leg.Blob && leg.AlongX == side.AlongX && leg.Top > 1.2f && Math.Abs(leg.Across - side.At) < Drawn))
                open = [.. open.SelectMany(row => new[] { (row.From, To: Math.Min(row.To, leg.From)), (From: Math.Max(row.From, leg.To), row.To) }).Where(row => row.Item2 - row.Item1 > .5f)];
            // What is left beside a wall of its own is only the roof's overhang at a corner.
            open.RemoveAll(row => row.To - row.From < 2.4f && row.To - row.From < to - from - .1f);
            if (open.Count == 0) continue;
            float Far(Leg leg)
            {
                var (a, b) = leg.AlongX ? ((leg.From + leg.To) / 2, leg.Across) : (leg.Across, (leg.From + leg.To) / 2);
                return new Vector2(a - x, b - z).Length();
            }
            var near = plain.Where(leg => Far(leg) < 40).ToArray();
            if (near.Length == 0) continue;
            var kind = near.GroupBy(leg => leg.Root.GetMeta("source_art").AsString()).OrderByDescending(row => row.Sum(leg => 1 / (2 + Far(leg)))).ThenByDescending(row => common[row.Key]).First();
            var pattern = kind.OrderBy(leg => leg.AlongX == side.AlongX ? 0 : 1).ThenBy(Far).First();
            foreach (var (start, end) in open) made.Add(pattern.AlongX == side.AlongX ? Carry(parent, pattern, start, end, null, 0, layers, across) : Carry(parent, pattern, start, end, across, 0, layers));
        }
        if (made.Count > 0) GD.Print($"OPENNV_CLASSIC_BACKS walls={made.Count} length={made.Sum(leg => leg.To - leg.From):f0}");
        return made;
    }

    // The same wall once more, squeezed or repeated to fill the stretch.
    private static Leg Carry(Node3D parent, Leg leg, float from, float to, float? turned, int tile, uint layers, float? opposite = null)
    {
        var holder = new Node3D { Name = $"WallClosure_{tile}_{parent.GetChildCount()}" };
        holder.SetMeta("closes_wall", tile);
        void Panel(Transform3D world)
        {
            var copy = (Node3D)leg.Root.Duplicate((int)Node.DuplicateFlags.UseInstantiation);
            copy.Name = "Panel";
            foreach (var key in copy.GetMetaList()) copy.RemoveMeta(key);
            foreach (var mesh in copy.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>()) mesh.Layers = layers;
            if (copy is GeometryInstance3D own) own.Layers = layers;
            holder.AddChild(copy);
            copy.Transform = world * leg.Root.Transform;
        }
        var length = leg.To - leg.From;
        var copies = Math.Max(1, (int)MathF.Ceiling((to - from) / length * .8f));
        var each = (to - from) / copies;
        var scale = each / length;
        // Turned a quarter, a stretch runs across the wall it is made of.
        var alongX = turned is null ? leg.AlongX : !leg.AlongX;
        var across = turned ?? opposite ?? leg.Across;
        for (var index = 0; index < copies; index++)
        {
            var shift = from + index * each - leg.From * scale;
            var fitted = leg.AlongX ? new Transform3D(Basis.FromScale(new(scale, 1, 1)), new(shift, 0, -leg.Across)) : new(Basis.FromScale(new(1, 1, scale)), new(-leg.Across, 0, shift));
            // From the wall's own frame, with its line on the axis, to where the stretch goes.
            var quarter = turned is null ? Basis.Identity : leg.AlongX ? new Basis(Vector3.Up, -Mathf.Pi / 2) : new Basis(Vector3.Up, Mathf.Pi / 2);
            var hair = across + (index & 1) * .0031f; // Copies that overlap at a broken edge are never in one plane either.
            Panel(new Transform3D(quarter, alongX ? new(0, 0, hair) : new(hair, 0, 0)) * fitted);
        }
        var made = new Leg(holder, alongX, from, to, across, leg.Half, false, leg.Top);
        // Never in one plane with the wall it carries on, nor with the next stretch.
        const float Apart = .013f;
        holder.Position = new Vector3(Apart, -Apart, Apart);
        if (Footprint(holder, _shapes!) is { } shape) holder.Position += _planes!.Settle(shape);
        parent.AddChild(holder);
        return made;
    }

    private static Shape? Footprint(Node3D root, Dictionary<string, Shape?> shapes)
    {
        var parts = new List<(Mesh Mesh, Transform3D Placed)>();
        var key = new System.Text.StringBuilder();
        void Visit(Node node, Transform3D placed)
        {
            if (node is Node3D spatial && node != root) placed *= spatial.Transform;
            if (node is MeshInstance3D { Mesh: { } mesh })
            {
                parts.Add((mesh, placed));
                key.Append(mesh.GetRid().Id).Append('/').Append(placed).Append(';');
            }
            foreach (var child in node.GetChildren()) Visit(child, placed);
        }
        Visit(root, new Transform3D(root.Basis, new(0, root.Position.Y, 0)));
        if (!shapes.TryGetValue(key.ToString(), out var known))
        {
            (float X0, float X1, float Z0, float Z1)? box = null;
            var sides = new Dictionary<(bool AlongX, int At), Side>();
            Span<Vector3> cuts = stackalloc Vector3[3];
            foreach (var (mesh, placed) in parts)
            {
                var faces = mesh.GetFaces();
                for (var index = 0; index < faces.Length; index++)
                {
                    faces[index] = placed * faces[index];
                    if (!faces[index].IsFinite())
                        throw new InvalidOperationException($"Wall {root.Name} has a non-finite vertex at index {index}.");
                }
                for (var index = 0; index + 2 < faces.Length; index += 3)
                {
                    foreach (var height in Heights)
                    {
                        var count = 0;
                        for (var side = 0; side < 3; side++)
                        {
                            var from = faces[index + side];
                            var to = faces[index + (side + 1) % 3];
                            if ((from.Y - height) * (to.Y - height) >= 0) continue;
                            var cut = cuts[count++] = from.Lerp(to, (height - from.Y) / (to.Y - from.Y));
                            if (height is .7f or 1.1f) box = box is { } now ? (Math.Min(now.X0, cut.X), Math.Max(now.X1, cut.X), Math.Min(now.Z0, cut.Z), Math.Max(now.Z1, cut.Z)) : (cut.X, cut.X, cut.Z, cut.Z);
                        }
                        if (count < 2) continue;
                        var way = cuts[1] - cuts[0];
                        var alongX = Math.Abs(way.X) > Math.Abs(way.Z);
                        if (alongX ? Math.Abs(way.Z) > .003f : Math.Abs(way.X) > .003f) continue;
                        var at = alongX ? (cuts[0].Z + cuts[1].Z) / 2 : (cuts[0].X + cuts[1].X) / 2;
                        var (low, high) = alongX ? (Math.Min(cuts[0].X, cuts[1].X), Math.Max(cuts[0].X, cuts[1].X)) : (Math.Min(cuts[0].Z, cuts[1].Z), Math.Max(cuts[0].Z, cuts[1].Z));
                        var line = (alongX, Mathf.RoundToInt(at * 1000));
                        sides[line] = sides.TryGetValue(line, out var old) ? old with { From = Math.Min(old.From, low), To = Math.Max(old.To, high) } : new(alongX, at, low, high);
                    }
                }
            }
            var low_ = box is null;
            if (low_ && sides.Count > 0) box = (sides.Values.Min(side => side.AlongX ? side.From : side.At), sides.Values.Max(side => side.AlongX ? side.To : side.At), sides.Values.Min(side => side.AlongX ? side.At : side.From), sides.Values.Max(side => side.AlongX ? side.At : side.To));
            // Faces a few centimetres wide are the grain of a wall and not its face.
            known = box is { } found ? new(found, [.. sides.Values.Where(side => side.To - side.From > .07f).OrderByDescending(side => side.To - side.From).Take(40)], low_) : null;
            shapes.Add(key.ToString(), known);
        }
        if (known is null) return null;
        var (x, z) = (root.Position.X, root.Position.Z);
        var here = known.Box;
        return new((here.X0 + x, here.X1 + x, here.Z0 + z, here.Z1 + z), [.. known.Sides.Select(side => side.Moved(x, z))], known.Low);
    }
}
