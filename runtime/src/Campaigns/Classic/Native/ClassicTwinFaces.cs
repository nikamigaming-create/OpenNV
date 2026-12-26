using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A trim nailed onto a panel was sometimes modelled flush with it. Two faces in one plane fight over every pixel, so the smaller part
/// is brought out by the thickness of a coat of paint.
/// </summary>
internal static class ClassicTwinFaces
{
    // What a camera cannot tell apart a few steps away, and what it can.
    private const float Close = .0024f, Out = .0045f;

    internal static void Part(Node3D block)
    {
        foreach (var worn in block.FindChildren("*", "MeshInstance3D", true, false).Prepend(block).OfType<MeshInstance3D>())
            if (worn.Mesh is ArrayMesh mesh && Part(mesh) is { } parted) worn.Mesh = parted;
    }

    private static ArrayMesh? Part(ArrayMesh mesh)
    {
        var sheets = Enumerable.Range(0, mesh.GetSurfaceCount()).Select(mesh.SurfaceGetArrays).ToArray();
        var points = new List<Vector3>();
        var starts = new List<int>();
        var faces = new List<(int A, int B, int C)>();
        foreach (var sheet in sheets)
        {
            var first = points.Count;
            starts.Add(first);
            points.AddRange(sheet[(int)Mesh.ArrayType.Vertex].AsVector3Array());
            var order = sheet[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (order.Length == 0) order = [.. Enumerable.Range(0, points.Count - first)];
            for (var at = 0; at + 2 < order.Length; at += 3) faces.Add((first + order[at], first + order[at + 1], first + order[at + 2]));
        }
        if (faces.Count is 0 or > 20000) return null;
        // Points in one place are one point, and what hangs together by them is one part.
        var spots = new Dictionary<Vector3I, int>();
        var spot = new int[points.Count];
        for (var at = 0; at < spot.Length; at++)
        {
            var key = (Vector3I)(points[at] * 5000).Round();
            if (!spots.TryGetValue(key, out spot[at])) spots.Add(key, spot[at] = spots.Count);
        }
        var parent = Enumerable.Range(0, spots.Count).ToArray();
        int Root(int at)
        {
            while (parent[at] != at) at = parent[at] = parent[parent[at]];
            return at;
        }
        foreach (var (a, b, c) in faces)
        {
            parent[Root(spot[a])] = Root(spot[b]);
            parent[Root(spot[b])] = Root(spot[c]);
        }
        var flat = new List<(int Face, Vector3 Way, float At, int Part, float Area)>();
        var sizes = new Dictionary<int, float>();
        for (var at = 0; at < faces.Count; at++)
        {
            var (a, b, c) = faces[at];
            var cross = (points[c] - points[a]).Cross(points[b] - points[a]);
            var area = cross.Length() / 2;
            if (area < 1e-6f) continue;
            var way = cross / (2 * area);
            var part = Root(spot[a]);
            flat.Add((at, way, way.Dot(points[a]), part, area));
            sizes[part] = sizes.GetValueOrDefault(part) + area;
        }
        var moved = new Dictionary<(int Part, Vector3I Way, int At), Vector3>();
        foreach (var side in flat.GroupBy(face => (Vector3I)(face.Way * 50).Round()))
        {
            var row = side.OrderBy(face => face.At).ToArray();
            for (var one = 0; one < row.Length; one++)
                for (var two = one + 1; two < row.Length && row[two].At - row[one].At < Close; two++)
                {
                    if (row[one].Part == row[two].Part || !Meet(row[one].Face, row[two].Face, row[one].Way)) continue;
                    // The smaller part is the one that was put on.
                    var on = sizes[row[one].Part] < sizes[row[two].Part] || sizes[row[one].Part] == sizes[row[two].Part] && row[one].Part < row[two].Part ? row[one] : row[two];
                    var under = on.Face == row[one].Face ? row[two] : row[one];
                    var key = (on.Part, side.Key, Mathf.RoundToInt(on.At * 500));
                    var step = on.Way * (Out + under.At - on.At);
                    if (!moved.TryGetValue(key, out var old) || old.Length() < step.Length()) moved[key] = step;
                }
        }
        if (moved.Count == 0) return null;
        // Everything of that part that lies in the plane goes along, so that it stays closed.
        var shift = new Dictionary<int, Vector3>();
        foreach (var (face, way, height, part, _) in flat)
            if (moved.TryGetValue((part, (Vector3I)(way * 50).Round(), Mathf.RoundToInt(height * 500)), out var step))
            {
                var (a, b, c) = faces[face];
                foreach (var corner in new[] { a, b, c })
                {
                    var old = shift.GetValueOrDefault(spot[corner]);
                    var already = old.Dot(way);
                    if (already < step.Length() - 1e-5f) shift[spot[corner]] = old + way * (step.Length() - already);
                }
            }
        // The ends stay where they are along the wall's run: they meet the next piece, and a step there would open the joint.
        var bounds = new Aabb(points[0], Vector3.Zero);
        foreach (var point in points) bounds = bounds.Expand(point);
        var run = bounds.Size.X >= bounds.Size.Z ? Vector3.Axis.X : Vector3.Axis.Z;
        float from = bounds.Position[(int)run], to = bounds.End[(int)run];
        for (var at = 0; at < points.Count; at++)
            if (shift.TryGetValue(spot[at], out var step) && (points[at][(int)run] < from + .02f || points[at][(int)run] > to - .02f))
            {
                step[(int)run] = 0;
                shift[spot[at]] = step;
            }
        var parted = NativeHold.Keep(new ArrayMesh());
        for (var surface = 0; surface < sheets.Length; surface++)
        {
            var own = sheets[surface][(int)Mesh.ArrayType.Vertex].AsVector3Array();
            for (var at = 0; at < own.Length; at++) if (shift.TryGetValue(spot[starts[surface] + at], out var step)) own[at] += step;
            sheets[surface][(int)Mesh.ArrayType.Vertex] = own;
            parted.Add(mesh.SurfaceGetPrimitiveType(surface), NativeHold.Keep(sheets[surface]));
            parted.SurfaceSetMaterial(surface, mesh.SurfaceGetMaterial(surface));
            parted.SurfaceSetName(surface, mesh.SurfaceGetName(surface));
        }
        return parted;

        // Whether two triangles of one plane cover some of the same ground: no edge of either parts them.
        bool Meet(int one, int two, Vector3 way)
        {
            var right = (Math.Abs(way.Y) < .9f ? Vector3.Up : Vector3.Right).Cross(way).Normalized();
            var up = way.Cross(right);
            Vector2[] Flat(int face)
            {
                var (a, b, c) = faces[face];
                return [.. new[] { a, b, c }.Select(at => new Vector2(points[at].Dot(right), points[at].Dot(up)))];
            }
            var first = Flat(one);
            var second = Flat(two);
            foreach (var shape in new[] { first, second })
                for (var at = 0; at < 3; at++)
                {
                    var edge = shape[(at + 1) % 3] - shape[at];
                    var off = new Vector2(-edge.Y, edge.X).Normalized();
                    if (first.Max(off.Dot) < second.Min(off.Dot) + .002f || second.Max(off.Dot) < first.Min(off.Dot) + .002f) return false;
                }
            return true;
        }
    }
}
