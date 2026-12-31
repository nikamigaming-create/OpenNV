using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The original draws what stands before a wall over it, however deep it is. Given their real depth such things reach
/// into the wall. They are moved out along the line of sight of the original view, where they stay in the same place.
/// </summary>
internal static class ClassicPropClearance
{
    private const float Slack = .015f, Most = 1.1f, OffGround = .25f;
    // Towards the eye on the ground, and how far something rises to stay put in the picture while it comes nearer.
    private static Vector3 Nearer(float pixelsPerMetre)
    {
        var down = ClassicSceneryPlacement.ScreenY(0);
        var level = down.Length();
        var way = down / level;
        return way + Vector3.Up * (level / pixelsPerMetre);
    }

    internal static int Clear(IEnumerable<Node3D> props, IReadOnlyList<ClassicWallClosure.Leg> walls, float pixelsPerMetre = 43.11f)
    {
        var way = Nearer(pixelsPerMetre);
        var moved = 0;
        var cells = new Dictionary<(int, int), List<ClassicWallClosure.Leg>>();
        foreach (var wall in walls)
        {
            var box = wall.Box;
            for (var x = (int)MathF.Floor(box.X0 / 4); x <= (int)MathF.Floor(box.X1 / 4); x++)
                for (var z = (int)MathF.Floor(box.Z0 / 4); z <= (int)MathF.Floor(box.Z1 / 4); z++)
                {
                    if (!cells.TryGetValue((x, z), out var list)) cells.Add((x, z), list = []);
                    list.Add(wall);
                }
        }
        var all = new List<(Node3D Prop, Aabb Bounds)>();
        var faces = new Dictionary<Rid, Vector3[]>();
        foreach (var prop in props)
        {
            // Fittings with a wall of their own are already on it.
            if (!prop.Visible || prop.GetChildren().Any(child => child.HasMeta("wall_offset")) || !prop.HasMeta("source_tile")) continue;
            Aabb bounds;
            try { bounds = ClassicSceneryPlacement.Bounds(prop); } catch (InvalidDataException) { continue; }
            if (bounds.Size.Y < .06f || bounds.Size.X > 6 || bounds.Size.Z > 6) continue;
            var entry = all.Count;
            all.Add((prop, bounds));
            var home = Fo1HexMath.Center(prop.GetMeta("source_tile").AsInt32());
            var total = 0f;
            var hung = bounds.Position.Y > OffGround;
            for (var pass = 0; pass < 4; pass++)
            {
                var low = bounds.Position + way * total;
                var high = bounds.End + way * total;
                var need = 0f;
                for (var x = (int)MathF.Floor(low.X / 4); x <= (int)MathF.Floor(high.X / 4); x++)
                    for (var z = (int)MathF.Floor(low.Z / 4); z <= (int)MathF.Floor(high.Z / 4); z++)
                        foreach (var wall in cells.GetValueOrDefault((x, z)) ?? [])
                        {
                            var box = wall.Box;
                            float deepX = Math.Min(high.X - box.X0, box.X1 - low.X), deepZ = Math.Min(high.Z - box.Z0, box.Z1 - low.Z);
                            if (deepX < .03f || deepZ < .03f || wall.Blob) continue;
                            // On which side it belongs: the side its hex is on, or the one that can be seen.
                            var side = wall.AlongX ? home.Z - wall.Across : wall.Across - home.X;
                            var nearer = side > -.45f || hung;
                            var step = wall.AlongX ? nearer ? box.Z1 - low.Z : box.Z0 - high.Z : nearer ? high.X - box.X0 : high.X - box.X1 - (high.X - low.X);
                            step = wall.AlongX ? step / way.Z : step / -way.X;
                            step += nearer ? Slack : -Slack;
                            if (Math.Abs(step) > Math.Abs(need)) need = step;
                        }
                if (need == 0) break;
                total += need;
                if (Math.Abs(total) > Most)
                {
                    total = 0;
                    break;
                }
            }
            if (total == 0) continue;
            // What stands on the ground stays on it.
            prop.Position += hung ? way * total : (way * total) with { Y = 0 };
            prop.SetMeta("wall_clearance", total);
            moved++;
            all[entry] = (prop, new(bounds.Position + (hung ? way * total : (way * total) with { Y = 0 }), bounds.Size));
        }
        foreach (var (prop, bounds) in all)
            if (bounds.Position.Y > OffGround && Hold(prop, bounds) is { } shift)
            {
                prop.Position += way * shift;
                prop.SetMeta("wall_clearance", shift);
                moved++;
            }
        return moved;

        // Something that hangs in the air is held by what is behind it in the picture. It goes along the line of sight until it touches that.
        float? Hold(Node3D prop, Aabb bounds)
        {
            var near = all.Where(other => other.Prop != prop && (other.Bounds.GetCenter() - bounds.GetCenter()).Length() < 5 && other.Bounds.Size.Y > .4f).ToArray();
            bool Touches(float shift, float slack)
            {
                var low = bounds.Position + way * shift - Vector3.One * slack;
                var high = bounds.End + way * shift + Vector3.One * slack;
                for (var x = (int)MathF.Floor(low.X / 4); x <= (int)MathF.Floor(high.X / 4); x++)
                    for (var z = (int)MathF.Floor(low.Z / 4); z <= (int)MathF.Floor(high.Z / 4); z++)
                        if ((cells.GetValueOrDefault((x, z)) ?? []).Any(wall => high.X > wall.Box.X0 && low.X < wall.Box.X1 && high.Z > wall.Box.Z0 && low.Z < wall.Box.Z1)) return true;
                return false;
            }
            float Meets(Vector3 from, Vector3 line, float most) => near.Where(other => other.Bounds.Grow(.05f).IntersectsSegment(from, from + line * most)).Select(other => Cast(other.Prop, from, line)).Where(far => far <= most).DefaultIfEmpty(float.PositiveInfinity).Min();
            var center = bounds.GetCenter();
            if (Touches(0, .1f) || Meets(center with { Y = bounds.Position.Y + .05f }, Vector3.Down, .2f) < 1) return null;
            var length = way.Length();
            var line = -way / length;
            // Starting a little nearer to the eye, in case it is already inside.
            const float before = .4f;
            var met = Meets(center - line * before, line, 3 * length + before);
            var thin = bounds.Size.X < bounds.Size.Z ? bounds.Size.X / 2 / Math.Abs(line.X) : bounds.Size.Z / 2 / Math.Abs(line.Z);
            var most = float.IsFinite(met) ? Math.Max(0, (met - before - thin) / length) : 3;
            for (var back = 0f; back <= most; back += .05f) if (Touches(-back, 0)) return -back + .05f;
            if (float.IsFinite(met)) return -(met - before - thin) / length;
            for (var forth = 0f; forth <= 1; forth += .05f) if (Touches(forth, 0)) return forth - .05f;
            return null;
        }

        float Cast(Node3D prop, Vector3 from, Vector3 line)
        {
            var best = float.PositiveInfinity;
            void Visit(Node node, Transform3D placed)
            {
                if (node is Node3D spatial) placed *= spatial.Transform;
                if (node is MeshInstance3D { Mesh: { } mesh, Visible: true })
                {
                    if (!faces.TryGetValue(mesh.GetRid(), out var triangles)) faces.Add(mesh.GetRid(), triangles = mesh.GetFaces());
                    var into = placed.AffineInverse();
                    var start = into * from;
                    var course = into.Basis * line;
                    for (var index = 0; index + 2 < triangles.Length; index += 3)
                    {
                        Vector3 a = triangles[index], first = triangles[index + 1] - a, second = triangles[index + 2] - a, across = course.Cross(second);
                        var turn = first.Dot(across);
                        if (Math.Abs(turn) < 1e-9f) continue;
                        var offset = start - a;
                        var u = offset.Dot(across) / turn;
                        if (u is < 0 or > 1) continue;
                        var up = offset.Cross(first);
                        var v = course.Dot(up) / turn;
                        if (v < 0 || u + v > 1) continue;
                        var far = second.Dot(up) / turn;
                        if (far >= 0) best = Math.Min(best, far);
                    }
                }
                foreach (var child in node.GetChildren()) Visit(child, placed);
            }
            Visit(prop, Transform3D.Identity);
            return best;
        }
    }
}
