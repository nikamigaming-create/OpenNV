using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Look for sight lines between neighbouring solids at walking and seated eye
/// heights. A cornice, foot or decorative pipe can make two overall bounds
/// intersect while the actual mid-wall triangles are centimetres apart.
/// </summary>
internal static class ClassicWallSpanAudit
{
    private static readonly float[] Heights = [.22f, .52f, 1.02f, 1.42f, 1.66f, 1.82f, 2.13f];
    private sealed class Section
    {
        internal readonly Rect2?[] Plan = new Rect2?[Heights.Length];

        internal void Include(Vector3 a, Vector3 b)
        {
            if (a.Y == b.Y) return;
            if (a.Y > b.Y) (a, b) = (b, a);
            for (var i = 0; i < Heights.Length; i++)
            {
                var y = Heights[i];
                if (y < a.Y || y >= b.Y) continue;
                var p = a.Lerp(b, (y - a.Y) / (b.Y - a.Y));
                var point = new Vector2(p.X, p.Z);
                Plan[i] = Plan[i]?.Expand(point) ?? new Rect2(point, Vector2.Zero);
            }
        }

        internal void Add(Node3D item, Dictionary<ulong, Vector3[]> meshes)
        {
            foreach (var node in item.FindChildren("*", "MeshInstance3D", true, false).Prepend(item).OfType<MeshInstance3D>())
            {
                if (!node.Visible) continue;
                var mesh = node.Mesh;
                if (!meshes.TryGetValue(mesh.GetInstanceId(), out var triangles))
                    meshes.Add(mesh.GetInstanceId(), triangles = mesh.GetFaces());
                var transform = node.GlobalTransform;
                for (var i = 0; i < triangles.Length; i += 3)
                {
                    var a = transform * triangles[i];
                    var b = transform * triangles[i + 1];
                    var c = transform * triangles[i + 2];
                    Include(a, b);
                    Include(b, c);
                    Include(c, a);
                }
            }
        }
    }

    internal static int Check(ClassicWorldPreview world, ClassicMapLevel level, int elevation)
    {
        var blocks = level.Objects.TopLevelObjects.Where(row => row.Elevation == elevation &&
            row.Prototype.ObjectType == 3 && (row.Flags & 0x11) == 0).Select(row => row.Tile).ToHashSet();
        var windows = new Dictionary<int, (int Other, float Reach)>();
        var meshes = new Dictionary<ulong, Vector3[]>();
        var segments = new Dictionary<int, (Section Body, string Kind, string Model)>();
        foreach (var piece in world.GetChildren().OfType<ClassicInteriorAssembly>().Where(node => node.HasMeta("joint_material")))
        {
            var tile = piece.GetMeta("source_tile").AsInt32();
            var kind = piece.GetMeta("joint_material").AsString();
            if (piece.HasMeta("aperture_neighbor"))
                windows.Add(tile, (piece.GetMeta("aperture_neighbor").AsInt32(), piece.GetMeta("aperture_extent").AsSingle()));
            var name = piece.GetMeta("authored_model").AsString();
            if (!segments.TryGetValue(tile, out var found))
                segments.Add(tile, found = (new Section(), kind, name));
            found.Body.Add(piece, meshes);
        }
        var joins = new Dictionary<(int, int), Section>();
        var root = world.GetNodeOrNull<Node3D>("SourceMasonryJoints");
        if (root is not null)
            foreach (var sleeve in root.GetChildren().OfType<Node3D>())
            {
                var pair = (sleeve.GetMeta("from_tile").AsInt32(), sleeve.GetMeta("to_tile").AsInt32());
                var section = new Section();
                section.Add(sleeve, meshes);
                joins.Add(pair, section);
            }
        var samples = 0;
        var gaps = new Dictionary<(int, int), float>();
        foreach (var (tile, first) in segments)
            foreach (var stride in new[] { 1, 200 })
                for (var n = 1; n <= 2; n++)
                {
                    var next = tile + stride * n;
                    if (stride == 1 && tile / 200 != next / 200) break;
                    if (!segments.TryGetValue(next, out var last))
                    {
                        if (!blocks.Contains(next)) break;
                        continue;
                    }
                    if (first.Kind != last.Kind) break;
                    // Door openings and archways intentionally expose the inner
                    // half of a span. Only measure edges between solid modules.
                    if (first.Model.EndsWith("_arch_half", StringComparison.Ordinal) ||
                        last.Model.EndsWith("_arch_half", StringComparison.Ordinal)) break;
                    var along = stride == 1 ? 0 : 1;
                    var across = 1 - along;
                    var pair = (tile, next);
                    for (var i = 0; i < Heights.Length; i++)
                    {
                        if (first.Body.Plan[i] is not { } a || last.Body.Plan[i] is not { } b)
                            throw new InvalidDataException($"Wall missing at {tile}/{next} height {Heights[i]}.");
                        var shared = Math.Min(a.End[across], b.End[across]) - Math.Max(a.Position[across], b.Position[across]);
                        if (shared < .07f) continue;
                        var gap = b.Position[along] - a.End[along];
                        samples++;
                        if (joins.TryGetValue(pair, out var joint) && joint.Plan[i] is { } cover &&
                            cover.End[across] > Math.Max(a.Position[across], b.Position[across]) &&
                            cover.Position[across] < Math.Min(a.End[across], b.End[across]))
                            gap = Math.Max(cover.Position[along] - a.End[along], b.Position[along] - cover.End[along]);
                        // Only two reciprocal window panels may have a gap
                        // between their sill and lintel. The opening must be
                        // the designed width. A solid infill would fail too.
                        if (Heights[i] is > .97f and < 2.04f &&
                            windows.TryGetValue(tile, out var one) && one.Other == next &&
                            windows.TryGetValue(next, out var two) && two.Other == tile)
                            gap = Math.Abs(gap - one.Reach - two.Reach);
                        if (gap > .002f) gaps[pair] = Math.Max(gaps.GetValueOrDefault(pair), gap);
                    }
                    break;
                }
        var worst = gaps.OrderByDescending(row => row.Value).Take(4).Select(row =>
            $"{row.Key.Item1}/{row.Key.Item2} {segments[row.Key.Item1].Model}+{segments[row.Key.Item2].Model} {row.Value:F4}m");
        GD.Print($"OPENNV_ROOM_SECTIONS level={elevation} samples={samples} openSpans={gaps.Count} {string.Join(", ", worst)}");
        return gaps.Count;
    }
}
