using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Lay ground-level paving on both triangles of every terrain cell
/// it touches. Retain the section's own crossfall, ragged edges and cracks.
/// A bridge, a tilted wreck or a loose road fragment is a rigid object.</summary>
internal static class ClassicSitePaving
{
    private const string Road = "meshes/landscape/roads/wastelandroad";
    internal static bool IsCourse(ClassicSiteThing piece) =>
        piece.Value(5) == 0 && piece.Value(6) == 0 && !piece.Model.Contains('+') &&
        (piece.Model.StartsWith(Road + "straight", StringComparison.OrdinalIgnoreCase) ||
        piece.Model.StartsWith(Road + "endcap", StringComparison.OrdinalIgnoreCase));

    /// <summary>Distance from the measured, rotated sections on the same
    /// three-metre lattice as the land. The shoulder affects colour and relief
    /// only. A missing carriageway must remain an opening in the geometry.</summary>
    internal static void Shoulders(Span<byte> covers, int width, int height, IEnumerable<ClassicFootprint> sections)
    {
        if (width <= 0 || height <= 0 || covers.Length != checked(width * height * 4))
            throw new InvalidDataException("Terrain cover extent does not match its lattice.");
        const float margin = 8;
        foreach (var section in sections)
        {
            var centre = ClassicCountryMap.Map(section.Centre);
            var reach = (section.Half.Length() + margin) / ClassicCountryMap.Metres;
            for (var y = Math.Max(0, Mathf.FloorToInt(centre.Y - reach)); y <= Math.Min(height - 1, centre.Y + reach); y++)
                for (var x = Math.Max(0, Mathf.FloorToInt(centre.X - reach)); x <= Math.Min(width - 1, centre.X + reach); x++)
                {
                    var edge = section.Outside(ClassicCountryMap.Ground(new(x, y)));
                    if (edge >= margin) continue;
                    var index = (y * width + x) * 4 + 2;
                    covers[index] = Math.Max(covers[index], (byte)Mathf.RoundToInt(255 * (1 - edge / margin)));
                }
        }
    }

    // Neighboring strips have the same survey line. Take up small rounding
    // gaps and overlaps at the halfway mark, leaving missing sections open.
    internal static (float From, float To) Join(ClassicCountrySite site, ClassicSiteThing piece, Aabb bounds)
    {
        var start = bounds.Position.X;
        var end = bounds.End.X;
        if (!piece.Model.StartsWith(Road + "straight", StringComparison.OrdinalIgnoreCase)) return (start, end);
        var (centre, turn) = site.Spot(piece);
        var scale = piece.Value(4, 1);
        foreach (var neighbor in site.Things)
        {
            if (piece == neighbor || !neighbor.Model.Equals(piece.Model, StringComparison.OrdinalIgnoreCase) ||
                !IsCourse(neighbor) || neighbor.Value(4, 1) != scale) continue;
            var (there, yaw) = site.Spot(neighbor);
            var delta = (there - centre).Rotated(turn) / scale;
            if (Math.Abs(MathF.Sin(yaw - turn)) > .001f || Math.Abs(delta.Y) > .02f ||
                Math.Abs(Math.Abs(delta.X) - bounds.Size.X) > bounds.Size.X * .10f) continue;
            if (delta.X < 0) start = delta.X / 2;
            else end = delta.X / 2;
        }
        return (start, end);
    }

    // On the long end cap the unbroken joint is the positive Z edge.
    // Align it with an open end of a matching carriageway, even on a
    // turned site and when the cap was listed before the straight.
    internal static (Vector2 Ground, float Yaw) Align(ClassicCountrySite site, ClassicSiteThing piece, Aabb bounds,
        Func<ClassicSiteThing, Aabb> extent)
    {
        var goal = site.Spot(piece);
        if (!IsCourse(piece) || !piece.Model.Equals(Road + "endcapl.nif", StringComparison.OrdinalIgnoreCase)) return goal;
        float best = float.PositiveInfinity;
        var cap = goal.Ground;
        var scale = piece.Value(4, 1);
        foreach (var segment in site.Things)
        {
            if (!IsCourse(segment) || !segment.Model.StartsWith(Road + "straight", StringComparison.OrdinalIgnoreCase) ||
                segment.Value(4, 1) != scale || segment.Value(3) != piece.Value(3)) continue;
            var (mark, yaw) = site.Spot(segment);
            var offset = (cap - mark).Rotated(yaw) / scale;
            if (Math.Abs(offset.Y) > .2f || Math.Abs(offset.X) > 2 * bounds.Size.X) continue;
            var mesh = extent(segment);
            if (Math.Abs(mesh.Size.Z - bounds.Size.X) > .1f) continue;
            var outward = Math.Sign(offset.X);
            var joint = outward > 0 ? mesh.End.X : mesh.Position.X;
            var ends = Join(site, segment, mesh);
            if ((outward > 0 ? ends.To : ends.From) != joint) continue;
            var reach = joint + outward * bounds.End.Z;
            var error = Math.Abs(offset.X - reach);
            if (error > bounds.Size.Z * .5f || error >= best) continue;
            best = error;
            goal = (mark + new Vector2(reach, 0).Rotated(-yaw) * scale, yaw - outward * Mathf.Pi / 2);
        }
        return goal;
    }

    internal readonly record struct Corner(Vector2 Cell, Vector3 Weights);

    // Split at the two grid axes and at the actual diagonal. Interpolate
    // attributes from the original triangle, without crossing a material seam.
    internal static IEnumerable<Corner[]> Divide(Vector2 a, Vector2 b, Vector2 c)
    {
        var polygons = new List<Corner[]> { new Corner[] { new(a, Vector3.Right), new(b, Vector3.Up), new(c, Vector3.Back) } };
        foreach (var axis in new[] { Vector2.Right, Vector2.Down, Vector2.One })
        {
            float low = Math.Min(a.Dot(axis), Math.Min(b.Dot(axis), c.Dot(axis)));
            float high = Math.Max(a.Dot(axis), Math.Max(b.Dot(axis), c.Dot(axis)));
            for (var wall = Mathf.FloorToInt(low) + 1; wall < high; ++wall)
                Split(polygons, v => v.Cell.Dot(axis), wall);
        }
        return polygons;
    }

    private static void Split(List<Corner[]> polygons, Func<Corner, float> coordinate, float wall)
    {
        var count = polygons.Count;
        for (var index = 0; index < count; ++index)
        {
            var loop = polygons[index];
            if (loop.All(v => coordinate(v) >= wall) || loop.All(v => coordinate(v) <= wall)) continue;
            var left = new List<Corner>();
            var right = new List<Corner>();
            var previous = loop[^1];
            var from = coordinate(previous) - wall;
            foreach (var point in loop)
            {
                var to = coordinate(point) - wall;
                if (from * to < 0)
                {
                    var t = from / (from - to);
                    var cut = new Corner(previous.Cell.Lerp(point.Cell, t), previous.Weights.Lerp(point.Weights, t));
                    left.Add(cut);
                    right.Add(cut);
                }
                if (to <= 0) left.Add(point);
                if (to >= 0) right.Add(point);
                previous = point;
                from = to;
            }
            polygons[index] = [.. left];
            polygons.Add([.. right]);
        }
    }

    // A lost end breaks under the sand. Only its ends and shoulders are
    // subdivided. No fade, projected decal or square vertical face.
    private const float Wear = 3.4f;

    internal static float Erosion(Vector2 ground, float distance)
    {
        if (distance >= Wear) return 0;
        float edge = ClassicCountryMap.Fractal(ground.X * .47f, ground.Y * .47f, 4, 659);
        float grit = ClassicCountryMap.Noise(ground.X * 2.7f, ground.Y * 2.7f, 153) - .5f;
        float start = Math.Clamp(1.42f + 4.12f * (edge - .5f) + .96f * grit, .15f, Wear - .44f);
        return .27f * (1 - Mathf.SmoothStep(Math.Max(0, start - .29f), start + .44f, distance));
    }

    private static float Sand(Vector2 ground, float distance, float across)
    {
        var end = Erosion(ground, distance);
        if (across < 2.66f) return end;
        var drift = ClassicCountryMap.Fractal(ground.X * .31f, ground.Y * .31f, 4, 277);
        var grit = ClassicCountryMap.Noise(ground.X * 2.13f, ground.Y * 2.13f, 901);
        var bank = .14f * Mathf.SmoothStep(.37f, .81f, .7f * drift + .3f * grit);
        return Math.Max(end, bank * Mathf.SmoothStep(2.66f, 3.56f, across));
    }

    internal readonly record struct Ends(float Left, float Right)
    {
        internal float Distance(float x) => Math.Min(x - Left, Right - x);

        internal IEnumerable<Corner[]> Break(IEnumerable<Corner[]> faces, Vector3 across, Vector3 along)
        {
            float X(Corner v) => v.Weights.Dot(along);
            float Z(Corner v) => v.Weights.Dot(across);
            var left = Left;
            var right = Right;
            var middle = Math.Min(Math.Min(along.X, along.Y), along.Z) > left + Wear &&
                Math.Max(Math.Max(along.X, along.Y), along.Z) < right - Wear;
            if (middle && Math.Max(Math.Abs(across.X), Math.Max(Math.Abs(across.Y), Math.Abs(across.Z))) < 2.66f) return faces;
            var parts = faces.ToList();
            const float step = .18f;
            if (middle)
            {
                var first = Mathf.FloorToInt(Math.Min(Math.Min(along.X, along.Y), along.Z) / .35f);
                var last = Mathf.CeilToInt(Math.Max(Math.Max(along.X, along.Y), along.Z) / .35f);
                for (int i = first + 1; i < last; i++) Split(parts, X, i * .35f);
            }
            else for (var i = 1; i <= 19; ++i)
            {
                if (float.IsFinite(left)) Split(parts, X, left + i * step);
                if (float.IsFinite(right)) Split(parts, X, right - i * step);
            }
            var lo = Mathf.FloorToInt(Math.Min(Math.Min(across.X, across.Y), across.Z) / step);
            var hi = Mathf.CeilToInt(Math.Max(Math.Max(across.X, across.Y), across.Z) / step);
            for (int i = lo + 1; i < hi; i++) Split(parts, Z, i * step);
            return parts;
        }
    }

    internal static void Fit(Node3D root, ClassicCountrySite site, ClassicSiteThing piece, Aabb bounds, ClassicCountryMap map)
    {
        var ends = Join(site, piece, bounds);
        var along = (ends.To - ends.From) / bounds.Size.X;
        var scale = piece.Value(4, 1);
        if (!float.IsFinite(along) || along <= 0 || !(scale > 0)) throw new InvalidDataException("Empty course of paving.");
        var pose = root.Transform;
        var survey = new Vector2(pose.Origin.X, pose.Origin.Z);
        // The old height was a minimum over the entire foundation. On a
        // slope that buried the uphill end as well as the entire crown.
        pose.Origin.Y = map.HeightAt(ClassicCountryMap.Map(survey)) + piece.Value(3);
        root.Transform = pose;
        var here = pose.AffineInverse();
        var straight = piece.Model.StartsWith(Road + "straight", StringComparison.OrdinalIgnoreCase);
        bool Open(float distance)
        {
            var end = pose * new Vector3(distance, 0, 0);
            return straight && !site.Paved(new(end.X, end.Z), .13f, piece);
        }
        // A recut end can reach past its original foundation. It is still a seam.
        Ends worn = new(ends.From == bounds.Position.X && Open(ends.From) ? ends.From : float.NegativeInfinity,
            ends.To == bounds.End.X && Open(ends.To) ? ends.To : float.PositiveInfinity);
        var axis = (pose.Basis.X / scale).Normalized();
        int count = 0;
        foreach (var part in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (part.Layers == 0 || part.Mesh == null) continue;
            if (part.Mesh is not ArrayMesh source || source.GetBlendShapeCount() != 0 || part.Skin != null)
                throw new InvalidDataException("A moving assembly cannot be laid as paving.");
            var relative = part.Transform;
            for (var parent = part.GetParent() as Node3D; parent != null && parent != root; parent = parent.GetParent() as Node3D)
                relative = parent.Transform * relative;
            var local = relative.AffineInverse();
            var result = NativeHold.Keep(new ArrayMesh());
            var all = pose * relative;
            var back = all.Basis.Transposed();
            var worldNormal = back.Inverse();
            var inverse = all.Basis.Inverse();
            for (var slot = 0; slot < source.GetSurfaceCount(); slot++)
            {
                if (source.SurfaceGetPrimitiveType(slot) != Mesh.PrimitiveType.Triangles)
                    throw new InvalidDataException("A paving surface was not triangles.");
                using var data = source.SurfaceGetArrays(slot);
                var points = data[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                var normals = data[(int)Mesh.ArrayType.Normal].AsVector3Array();
                var tangents = data[(int)Mesh.ArrayType.Tangent].AsFloat32Array();
                var uv = data[(int)Mesh.ArrayType.TexUV].AsVector2Array();
                var uv2 = data[(int)Mesh.ArrayType.TexUV2].AsVector2Array();
                var colors = data[(int)Mesh.ArrayType.Color].AsColorArray();
                var indices = data[(int)Mesh.ArrayType.Index].AsInt32Array();
                if (indices.Length == 0) indices = [.. Enumerable.Range(0, points.Length)];
                if (indices.Length % 3 != 0 || normals.Length != points.Length || uv.Length != points.Length)
                    throw new InvalidDataException("Incomplete paving surface.");
                var height = new float[points.Length];
                var east = new float[points.Length];
                var south = new float[points.Length];
                var cells = new Vector2[points.Length];
                for (var i = 0; i < points.Length; i++)
                {
                    var p = relative * points[i];
                    p.X = ends.From + along * (p.X - bounds.Position.X);
                    var at = pose * p;
                    east[i] = p.X;
                    south[i] = p.Z;
                    cells[i] = ClassicCountryMap.Map(new(at.X, at.Z));
                    height[i] = (p.Y - bounds.Position.Y) * scale + piece.Value(3) + .04f;
                }
                var outPoints = new List<Vector3>();
                var outNormals = new List<Vector3>();
                var outTangent = new List<float>();
                var outUv = new List<Vector2>();
                var outUv2 = new List<Vector2>();
                var outColor = new List<Color>();
                var order = new List<int>();
                Vector3 Tangent(int i) => new(tangents[4 * i], tangents[4 * i + 1], tangents[4 * i + 2]);
                for (int k = 0; k < indices.Length; k += 3)
                {
                    int a = indices[k], b = indices[k + 1], c = indices[k + 2];
                    Vector3 length = new(east[a], east[b], east[c]);
                    Vector3 width = new(south[a], south[b], south[c]);
                    foreach (var loop in worn.Break(Divide(cells[a], cells[b], cells[c]), width, length))
                    {
                        var first = outPoints.Count;
                        var middle = Vector2.Zero;
                        float centre = 0, across = 0;
                        foreach (var corner in loop)
                        {
                            middle += corner.Cell;
                            centre += corner.Weights.Dot(length);
                            across += corner.Weights.Dot(width);
                        }
                        centre /= loop.Length;
                        across /= loop.Length;
                        middle /= loop.Length;
                        var grade = Slope(middle, map.Cell);
                        if (worn.Distance(centre) < Wear || Math.Abs(across) > 2.66f)
                        {
                            var ground = ClassicCountryMap.Ground(middle);
                            float Drop(float dx, float dz) => Sand(ground + new Vector2(dx, dz),
                                worn.Distance(centre + (dx * axis.X + dz * axis.Z) / scale), Math.Abs(across + (dz * axis.X - dx * axis.Z) / scale));
                            grade.X += (Drop(-.1f, 0) - Drop(.1f, 0)) * 5;
                            grade.Z += (Drop(0, -.1f) - Drop(0, .1f)) * 5;
                        }
                        foreach (var (cell, weights) in loop)
                        {
                            float x = weights.X, y = weights.Y, z = weights.Z;
                            var spot = ClassicCountryMap.Ground(cell);
                            var level = map.HeightAt(cell) + x * height[a] + y * height[b] + z * height[c];
                            level -= Sand(spot, worn.Distance(weights.Dot(length)), Math.Abs(weights.Dot(width)));
                            outPoints.Add(local * (here * new Vector3(spot.X, level, spot.Y)));
                            var n = worldNormal * (x * normals[a] + y * normals[b] + z * normals[c]);
                            n -= grade * n.Y;
                            outNormals.Add((back * n).Normalized());
                            if (tangents.Length != 0)
                            {
                                var t = all.Basis * (x * Tangent(a) + y * Tangent(b) + z * Tangent(c));
                                t.Y += grade.Dot(t);
                                t = (inverse * t).Normalized();
                                var sign = tangents[4 * (x >= Math.Max(y, z) ? a : y >= z ? b : c) + 3];
                                outTangent.AddRange([t.X, t.Y, t.Z, sign]);
                            }
                            outUv.Add(x * uv[a] + y * uv[b] + z * uv[c]);
                            if (uv2.Length != 0) outUv2.Add(x * uv2[a] + y * uv2[b] + z * uv2[c]);
                            if (colors.Length != 0) outColor.Add(colors[a] * x + colors[b] * y + colors[c] * z);
                        }
                        for (var j = first + 2; j < outPoints.Count; ++j)
                        {
                            var u = outPoints[j - 1] - outPoints[first];
                            var v = outPoints[j] - outPoints[first];
                            if (u.Cross(v).LengthSquared() > 1e-16f) order.AddRange([first, j - 1, j]);
                        }
                    }
                }
                if (order.Count == 0) throw new InvalidDataException("Empty fitted pavement.");
                data[(int)Mesh.ArrayType.Vertex] = outPoints.ToArray();
                data[(int)Mesh.ArrayType.Index] = order.ToArray();
                data[(int)Mesh.ArrayType.Normal] = outNormals.ToArray();
                data[(int)Mesh.ArrayType.TexUV] = outUv.ToArray();
                if (outColor.Count > 0) data[(int)Mesh.ArrayType.Color] = outColor.ToArray();
                if (outUv2.Count > 0) data[(int)Mesh.ArrayType.TexUV2] = outUv2.ToArray();
                if (outTangent.Count > 0) data[(int)Mesh.ArrayType.Tangent] = outTangent.ToArray();
                result.AddTriangles(data);
                result.SurfaceSetMaterial(slot, part.GetActiveMaterial(slot));
                count++;
            }
            part.Mesh = result;
        }
        if (count == 0) throw new InvalidDataException("No road surfaces.");
    }

    internal static Vector3 Slope(Vector2 where, Func<int, int, float> height)
    {
        int x = Mathf.FloorToInt(where.X), y = Mathf.FloorToInt(where.Y);
        var south = height(x, y + 1);
        var east = height(x + 1, y);
        var lower = where.X - x + (where.Y - y) <= 1;
        var at = lower ? height(x, y) : height(x + 1, y + 1);
        var grade = (lower ? new Vector2(east - at, south - at) : new Vector2(at - south, at - east)) / ClassicCountryMap.Metres;
        var world = ClassicCountryMap.East * grade.X + ClassicCountryMap.South * grade.Y;
        return new(world.X, 0, world.Y);
    }
}
