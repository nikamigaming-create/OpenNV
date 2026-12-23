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
    private const float Touching = .06f, Beside = .16f, Reach = 1.75f, Slender = .5f;
    private static readonly float[] Heights = [.7f, 1.1f];

    /// <summary>One straight stretch of wall from above: its axis, where it begins and ends, and the line it stands on.</summary>
    internal sealed record Leg(Node3D Root, bool AlongX, float From, float To, float Across, float Half, bool Blob, float Top = 0)
    {
        internal (float X0, float X1, float Z0, float Z1) Box => AlongX ? (From, To, Across - Half, Across + Half) : (Across - Half, Across + Half, From, To);
        internal float Apart(Leg other)
        {
            var (a, b) = (Box, other.Box);
            var x = Math.Max(0, Math.Max(a.X0 - b.X1, b.X0 - a.X1)); var z = Math.Max(0, Math.Max(a.Z0 - b.Z1, b.Z0 - a.Z1));
            return MathF.Sqrt(x * x + z * z);
        }
    }

    // Which hair's breadth each stretch near another one was given.
    [ThreadStatic] private static List<(Node Parent, int Tile, int Set)>? _set;
    private static List<(Node Parent, int Tile, int Set)> Set => _set ??= [];

    internal static IReadOnlyList<Leg> Close(Node3D parent, IReadOnlyList<(Node3D Root, int Tile)> walls, uint layers)
    {
        Set.Clear(); var shapes = new Dictionary<string, (float X0, float X1, float Z0, float Z1)?>(); var home = new Dictionary<int, List<Leg>>();
        foreach (var (root, tile) in walls)
        {
            if (Footprint(root, shapes) is not { } box) continue;
            float width = box.X1 - box.X0, depth = box.Z1 - box.Z0; var alongX = width >= depth;
            var leg = new Leg(root, alongX, alongX ? box.X0 : box.Z0, alongX ? box.X1 : box.Z1, (alongX ? box.Z0 + box.Z1 : box.X0 + box.X1) / 2, (alongX ? depth : width) / 2,
                Math.Min(width, depth) > Slender, ClassicSceneryPlacement.Bounds(root).End.Y);
            if (!home.TryGetValue(tile, out var here)) home.Add(tile, here = []);
            here.Add(leg);
        }
        foreach (var tile in home.Keys.Order().ToArray())
            foreach (var next in Fo1HexMath.Neighbors(tile).Where(other => other > tile && home.ContainsKey(other)))
            {
                foreach (var a in home[tile].ToArray())
                    foreach (var b in home[next].ToArray())
                    {
                        if (a.Root == b.Root || Joined(home, tile, a, b)) continue;
                        foreach (var (leg, from, to, turned) in Join(a, b))
                        {
                            home[leg == a ? tile : next].Add(Carry(parent, leg, from, to, turned, leg == a ? tile : next, layers));
                        }
                    }
            }
        return [.. home.Values.SelectMany(legs => legs)];
    }

    // Whether one can go from one wall to the other along walls within arm's reach.
    private static bool Joined(Dictionary<int, List<Leg>> home, int tile, Leg a, Leg b)
    {
        var near = new HashSet<int> { tile }; for (var ring = 0; ring < 3; ring++) near.UnionWith(near.SelectMany(Fo1HexMath.Neighbors).ToArray());
        var pool = near.SelectMany(at => home.GetValueOrDefault(at) ?? []).Where(leg => leg != a).ToList(); var walk = new Queue<Leg>([a]);
        while (walk.TryDequeue(out var at))
            foreach (var next in pool.Where(next => at.Apart(next) < Touching).ToArray())
            {
                if (next == b) return true;
                pool.Remove(next); walk.Enqueue(next);
            }
        return false;
    }

    /// <summary>The stretches that bring two walls together, each named by the wall that is carried on.</summary>
    private static IEnumerable<(Leg Leg, float From, float To, float? Turned)> Join(Leg a, Leg b)
    {
        static IEnumerable<(Leg, float, float, float?)> Until(Leg leg, float low, float high)
        {
            if (leg.To < high && high - leg.To <= Reach) yield return (leg, leg.To, high, null);
            if (leg.From > low && leg.From - low <= Reach) yield return (leg, low, leg.From, null);
        }
        if (a.Blob && b.Blob) return [];
        if (a.Blob || b.Blob)
        {
            var (leg, blob) = a.Blob ? (b, a) : (a, b); var box = blob.Box;
            var (from, to, low, high) = leg.AlongX ? (box.X0, box.X1, box.Z0, box.Z1) : (box.Z0, box.Z1, box.X0, box.X1);
            return leg.Across < low - Beside || leg.Across > high + Beside ? [] : leg.To < from ? Until(leg, leg.From, from + .02f) : Until(leg, to - .02f, leg.To);
        }
        if (a.AlongX != b.AlongX) return Until(a, b.Across - b.Half, b.Across + b.Half).Concat(Until(b, a.Across - a.Half, a.Across + a.Half));
        var (first, second) = a.From <= b.From ? (a, b) : (b, a); var gap = second.From - first.To; var aside = Math.Abs(a.Across - b.Across);
        // Two walls side by side are two walls.
        if (gap < -.3f || aside > Reach) return [];
        if (aside <= Beside)
        {
            // The lower one, or else the longer one, has the more to repeat. A post stays a single post.
            float rise = first.Top - second.Top, longer = first.To - first.From - (second.To - second.From);
            return gap > Reach ? [] : [((Math.Abs(rise) > .08f ? rise < 0 : longer >= 0) ? first : second, first.To, second.From, null)];
        }
        // A step: across from one line to the other where the second begins.
        var near = Math.Min(a.Across - a.Half, b.Across - b.Half); var beyond = Math.Max(a.Across + a.Half, b.Across + b.Half);
        return gap > Touching ? [(first, first.To, second.From + first.Half, null), (first, near, beyond, second.From + first.Half)] : [(first, near, beyond, Math.Max(first.From, second.From) + first.Half)];
    }

    // The same wall once more, squeezed or repeated to fill the stretch.
    private static Leg Carry(Node3D parent, Leg leg, float from, float to, float? turned, int tile, uint layers)
    {
        var holder = new Node3D { Name = $"WallClosure_{tile}_{parent.GetChildCount()}" }; holder.SetMeta("closes_wall", tile);
        void Panel(Transform3D world)
        {
            var copy = (Node3D)leg.Root.Duplicate((int)Node.DuplicateFlags.UseInstantiation); copy.Name = "Panel";
            foreach (var key in copy.GetMetaList()) copy.RemoveMeta(key);
            foreach (var mesh in copy.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>()) mesh.Layers = layers;
            if (copy is GeometryInstance3D own) own.Layers = layers;
            holder.AddChild(copy); copy.Transform = world * leg.Root.Transform;
        }
        var length = leg.To - leg.From; var copies = Math.Max(1, (int)MathF.Ceiling((to - from) / length * .8f)); var each = (to - from) / copies; var scale = each / length;
        // Turned a quarter, a stretch runs across the wall it is made of.
        var alongX = turned is null ? leg.AlongX : !leg.AlongX; var across = turned ?? leg.Across;
        for (var index = 0; index < copies; index++)
        {
            var shift = from + index * each - leg.From * scale;
            var fitted = leg.AlongX ? new Transform3D(Basis.FromScale(new(scale, 1, 1)), new(shift, 0, -leg.Across)) : new(Basis.FromScale(new(1, 1, scale)), new(-leg.Across, 0, shift));
            // From the wall's own frame, with its line on the axis, to where the stretch goes.
            var quarter = turned is null ? Basis.Identity : leg.AlongX ? new Basis(Vector3.Up, -Mathf.Pi / 2) : new Basis(Vector3.Up, Mathf.Pi / 2);
            Panel(new Transform3D(quarter, alongX ? new(0, 0, across) : new(across, 0, 0)) * fitted);
        }
        var made = new Leg(holder, alongX, from, to, across, leg.Half, false, leg.Top);
        // Never in one plane with the wall it carries on, nor with the next stretch.
        var set = 0; while (Set.Any(other => other.Parent == parent && other.Set == set && ClassicHexGrid.Distance(other.Tile, tile) < 6)) set++;
        Set.Add((parent, tile, set)); var apart = .013f + .0019f * set; holder.Position = new(apart, -apart, apart); parent.AddChild(holder);
        return made;
    }

    private static (float X0, float X1, float Z0, float Z1)? Footprint(Node3D root, Dictionary<string, (float X0, float X1, float Z0, float Z1)?> shapes)
    {
        var parts = new List<(Mesh Mesh, Transform3D Placed)>(); var key = new System.Text.StringBuilder();
        void Visit(Node node, Transform3D placed)
        {
            if (node is Node3D spatial && node != root) placed *= spatial.Transform;
            if (node is MeshInstance3D { Mesh: { } mesh }) { parts.Add((mesh, placed)); key.Append(mesh.GetRid().Id).Append('/').Append(placed).Append(';'); }
            foreach (var child in node.GetChildren()) Visit(child, placed);
        }
        Visit(root, new Transform3D(root.Basis, new(0, root.Position.Y, 0)));
        if (!shapes.TryGetValue(key.ToString(), out var box))
        {
            foreach (var (mesh, placed) in parts)
            {
                var faces = mesh.GetFaces();
                for (var index = 0; index < faces.Length; index++) faces[index] = placed * faces[index];
                for (var index = 0; index + 2 < faces.Length; index += 3)
                    foreach (var height in Heights)
                        for (var side = 0; side < 3; side++)
                        {
                            var from = faces[index + side]; var to = faces[index + (side + 1) % 3];
                            if ((from.Y - height) * (to.Y - height) >= 0) continue;
                            var cut = from.Lerp(to, (height - from.Y) / (to.Y - from.Y));
                            box = box is { } now ? (Math.Min(now.X0, cut.X), Math.Max(now.X1, cut.X), Math.Min(now.Z0, cut.Z), Math.Max(now.Z1, cut.Z)) : (cut.X, cut.X, cut.Z, cut.Z);
                        }
            }
            shapes.Add(key.ToString(), box);
        }
        return box is { } shape ? (shape.X0 + root.Position.X, shape.X1 + root.Position.X, shape.Z0 + root.Position.Z, shape.Z1 + root.Position.Z) : null;
    }
}
