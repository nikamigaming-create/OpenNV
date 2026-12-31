using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

// Hanging articles use the vertices of the other pieces of the same assembly.
// Recompute the occupied ground after the fit. Never edit a shared source mesh.
internal sealed partial class ClassicSiteSupport
{
    private readonly record struct Hitch(Vector3 Point, float Cost);

    // Query vertices on the actual triangles. Retain one candidate per small bin
    // so a finely modelled knot cannot crowd out a better second support.
    private Hitch[] Hitches(Vector3 target, float radius, float low, float high)
    {
        var close = new Dictionary<Vector3I, Hitch>();
        var limit = radius * radius;
        foreach (var (shape, pose, box) in _parts)
        {
            if (box.End.Y < low || box.Position.Y > high || target.DistanceSquaredTo(target.Clamp(box.Position, box.End)) > limit) continue;
            foreach (var point in shape.Faces)
            {
                var v = pose * point;
                if (v.Y < low || v.Y > high) continue;
                var cost = target.DistanceSquaredTo(v);
                if (cost > limit) continue;
                var key = (Vector3I)(v * 4).Round();
                if (close.TryGetValue(key, out var old) && old.Cost <= cost) continue;
                close[key] = new(v, cost);
            }
        }
        return [.. close.Values.OrderBy(item => item.Cost).Take(96)];
    }

    // A line of suspended articles has two ties, and the articles hang straight down.
    // Move the line between the ties with its vertical axis left intact.
    internal Transform3D Festoon(ClassicSiteSurface shape, Transform3D initial, Func<Vector2, float> ground)
    {
        var half = shape.Bounds.Size.X * .5f;
        var middle = shape.Bounds.GetCenter().X;
        var scale = initial.Basis.X.Length();
        var span = 2 * half * scale;
        if (span < .02f) throw new InvalidDataException("No space between the two ends of the line.");
        Vector3 Tip(int sign)
        {
            var edge = middle + sign * half;
            var last = shape.Faces.Where(p => sign * (p.X - edge) >= -.026f).ToArray();
            if (last.Length == 0) throw new InvalidDataException("No end vertices on the line.");
            return last.OrderByDescending(p => p.Y).First();
        }
        var left = Tip(-1);
        var right = Tip(1);
        var start = initial * left;
        var end = initial * right;
        var reach = Math.Max(2.4f, span * 1.55f);
        var clearance = shape.Bounds.Size.Y * initial.Basis.Y.Length() + .08f;
        var one = Hitches(start, reach, ground(Flat(start)) + clearance, start.Y + reach);
        var two = Hitches(end, reach, ground(Flat(end)) + clearance, end.Y + reach);
        var best = float.PositiveInfinity;
        var hung = initial;
        var direction = Flat(end - start).Normalized();
        foreach (var a in one)
            foreach (var b in two)
            {
                var across = b.Point - a.Point;
                var flat = Flat(across);
                var distance = flat.Length();
                if (distance < span * .69f || distance > span * 1.45f || Math.Abs(across.Y) > distance * .54f) continue;
                var facing = direction.Dot(flat / distance);
                if (facing < .18f) continue;
                var stretch = across.Length() - span;
                var cost = a.Cost + b.Cost + stretch * stretch * 5 + (1 - facing) * span * span;
                if (cost >= best) continue;
                var y = Vector3.Up * initial.Basis.Y.Length();
                var z = new Vector3(-flat.Y, 0, flat.X).Normalized() * initial.Basis.Z.Length();
                var x = (across - y * (right.Y - left.Y) - z * (right.Z - left.Z)) / (right.X - left.X);
                var basis = new Basis(x, y, z);
                var pose = new Transform3D(basis, a.Point - basis * left);
                if (pose.Basis.Determinant() <= 0) continue;
                var centre = pose * shape.Bounds.GetCenter();
                if (centre.Y < ground(Flat(centre)) + clearance * .5f) continue;
                best = cost;
                hung = pose;
            }
        if (float.IsFinite(best)) return hung;
        // An unfastened line lies flat, with all ornaments still attached.
        var flatLine = initial.Basis * new Basis(Vector3.Right, Mathf.Pi / 2);
        return Rest(shape, new(flatLine, initial.Origin - flatLine * shape.Bounds.GetCenter()), ground, false);
    }

    internal readonly record struct Cable(Vector3 Lower, Vector3 Upper)
    {
        internal float Length => Lower.DistanceTo(Upper);
        internal Transform3D Section(Vector3 foot, float length, float scale, int section, int count)
        {
            var delta = (Upper - Lower) / count;
            if (delta.LengthSquared() < .0001f || length <= 0 || scale <= 0) throw new InvalidDataException("A hoist cable has zero length.");
            var along = delta.Normalized();
            var rotation = new Basis(new Quaternion(Vector3.Up, along));
            // Seat the two caps in the attachments. Consecutive lays overlap
            // just enough that a beveled end cannot expose a gap.
            var basis = rotation * Basis.FromScale(new(scale, (delta.Length() + .042f * scale) / length, scale));
            return new(basis, Lower + delta * section - along * (.021f * scale) - basis * foot);
        }
    }

    internal Cable[] Haul(ClassicSiteSurface shape, Transform3D pose, Func<Vector2, float> ground)
    {
        var centre = pose.Origin;
        var arm = pose.Basis.X.Normalized();
        var height = shape.Bounds.Size.Y * pose.Basis.Y.Length();
        var width = shape.Bounds.Size.X * pose.Basis.X.Length();
        var load = new Vector3[2];
        var sand = ground(Flat(centre));
        for (var side = 0; side < 2; side++)
        {
            var sign = side * 2 - 1;
            var aim = centre + arm * (sign * width * .175f);
            var options = Hitches(aim, .42f * width, sand + .4f, centre.Y + .29f);
            var pick = options.Where(v => (v.Point - centre).Dot(arm) * sign > .06f * width).ToArray();
            if (pick.Length > 0) load[side] = pick[0].Point;
            else load[side] = new(aim.X, ground(Flat(aim)), aim.Z);
        }
        var top = Math.Max(load[0].Y, load[1].Y);
        var target = new Vector3(centre.X, top + height * 1.7f, centre.Z);
        var choices = Hitches(target, height * 5, top + height * .7f, top + height * 5);
        // The two slings lead to the same lifting point.
        if (choices.Length > 0)
        {
            var tip = choices[0].Point;
            return [new(load[0], tip), new(load[1], tip)];
        }
        var rests = new Cable[2];
        for (var side = 0; side < 2; side++)
        {
            var aim = centre + arm * ((side * 2 - 1) * width * .43f) + pose.Basis.Z.Normalized() * height;
            var near = Hitches(aim, height * 1.6f, sand + .32f * height, top + height);
            var point = near.Length == 0 ? new Vector3(aim.X, ground(Flat(aim)), aim.Z) : near[0].Point;
            rests[side] = new(load[side], point);
        }
        return rests;
    }

    // The source has two independent lengths in one indexed mesh. Use each
    // strand's own vertices, UVs and colours. Repeat the lay for a long drop.
    internal void Rig(Node3D root, ClassicSiteSurface shape, Transform3D initial, Func<Vector2, float> ground)
    {
        var lines = Haul(shape, initial, ground);
        var shown = root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
            .Where(m => m.Mesh != null && m.Layers != 0).ToArray();
        if (shown.Length != 1 || shown[0].Mesh.GetSurfaceCount() != 1) throw new InvalidDataException("Unexpected hoist geometry.");
        var part = shown[0];
        var relative = part.Transform;
        for (var parent = part.GetParent() as Node3D; parent != null && parent != root; parent = parent.GetParent() as Node3D)
            relative = parent.Transform * relative;
        var material = part.GetActiveMaterial(0);
        var mesh = NativeHold.Keep(new ArrayMesh());
        using var data = part.Mesh.SurfaceGetArrays(0);
        var positions = data[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var normals = data[(int)Mesh.ArrayType.Normal].AsVector3Array();
        var tangents = data[(int)Mesh.ArrayType.Tangent].AsFloat32Array();
        var indices = data[(int)Mesh.ArrayType.Index].AsInt32Array();
        var original = positions.Select(v => relative * v).ToArray();
        var which = original.Select(p => p.X < shape.Bounds.GetCenter().X ? 0 : 1).ToArray();
        if (indices.Length == 0) indices = [.. Enumerable.Range(0, positions.Length)];
        for (var i = 0; i < indices.Length; i += 3)
            if (which[indices[i]] != which[indices[i + 1]] || which[indices[i]] != which[indices[i + 2]])
                throw new InvalidDataException("A hoist triangle crosses between the two slings.");
        var feet = new Vector3[2];
        var lengths = new float[2];
        for (var i = 0; i < 2; i++)
        {
            var points = original.Where((_, j) => which[j] == i).ToArray();
            if (points.Length == 0) throw new InvalidDataException("A hoist strand is absent.");
            var bounds = points.Aggregate(new Aabb(points[0], Vector3.Zero), (box, point) => box.Expand(point));
            feet[i] = bounds.GetCenter() - Vector3.Up * bounds.Size.Y * .5f;
            lengths[i] = bounds.Size.Y;
        }
        var scale = initial.Basis.X.Length();
        var count = Math.Max(1, Mathf.RoundToInt(lines.Max(v => v.Length) / (lengths.Min() * scale)));
        var local = relative.AffineInverse() * initial.AffineInverse();
        for (var section = 0; section < count; section++)
        {
            var frames = lines.Select((line, i) => local * line.Section(feet[i], lengths[i], scale, section, count) * relative).ToArray();
            var normal = frames.Select(t => t.Basis.Inverse().Transposed()).ToArray();
            var vertices = new Vector3[positions.Length];
            var up = new Vector3[normals.Length];
            var along = new float[tangents.Length];
            for (var j = 0; j < vertices.Length; j++)
            {
                var frame = frames[which[j]];
                vertices[j] = frame * positions[j];
                if (up.Length != 0) up[j] = (normal[which[j]] * normals[j]).Normalized();
                if (along.Length == 0) continue;
                var u = j * 4;
                var t = (frame.Basis * new Vector3(tangents[u], tangents[u + 1], tangents[u + 2])).Normalized();
                (along[u], along[u + 1], along[u + 2], along[u + 3]) = (t.X, t.Y, t.Z, tangents[u + 3]);
            }
            data[(int)Mesh.ArrayType.Vertex] = vertices;
            if (up.Length != 0) data[(int)Mesh.ArrayType.Normal] = up;
            if (along.Length != 0) data[(int)Mesh.ArrayType.Tangent] = along;
            mesh.AddTriangles(data);
            mesh.SurfaceSetMaterial(section, material);
        }
        part.Mesh = mesh;
        root.SetMeta("hoist_ends", lines.SelectMany(line => new[] { line.Lower, line.Upper }).ToArray());
    }
}
