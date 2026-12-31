using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Where a cave or a floor under ground is left over its edge, the old picture simply stops. Somebody who walks there sees
/// a passage instead: out into the daylight where the way leads outside, and on into the dark where it leads farther in.
/// </summary>
internal static class ClassicWayOut
{
    private const float Deep = 11;

    internal static int Build(ClassicWorldPreview world, IReadOnlyList<Fallout1NativeMapObject> exits, IReadOnlySet<int> walls, bool cave, Material stone, Material ground)
    {
        var edge = exits.Where(row => row.Tile >= 0).GroupBy(row => row.Tile).ToDictionary(group => group.Key, group => group.First());
        var left = edge.Keys.ToHashSet();
        var built = 0;
        var ways = world.Navigation;
        if (System.Environment.GetEnvironmentVariable("OPENNV_WAY_PLAN") == "1") Plan(edge.Keys.ToHashSet(), walls, ways);
        while (left.Count > 0)
        {
            var row = new List<int>();
            var queue = new Queue<int>();
            var first = left.Min();
            left.Remove(first);
            queue.Enqueue(first);
            while (queue.TryDequeue(out var tile))
            {
                row.Add(tile);
                foreach (var next in left.Where(next => Fo1HexMath.Distance(next, tile) <= 2).ToArray())
                {
                    left.Remove(next);
                    queue.Enqueue(next);
                }
            }
            var way = Vector3.Zero;
            foreach (var tile in row)
                foreach (var beside in Fo1HexMath.Neighbors(tile))
                {
                    if (edge.ContainsKey(beside)) continue;
                    var off = (Fo1HexMath.Center(beside) - Fo1HexMath.Center(tile)).Normalized();
                    way += ways.Walkable.Contains(beside) ? -off : ways.FloorBacked.Contains(beside) ? off * .3f : off;
                }
            way.Y = 0;
            if (way.Length() < .8f) continue;
            way = way.Normalized();
            var side = new Vector3(-way.Z, 0, way.X);
            var middle = row.Aggregate(Vector3.Zero, (sum, tile) => sum + Fo1HexMath.Center(tile)) / row.Count;
            var spread = row.Select(tile => (Fo1HexMath.Center(tile) - middle).Dot(side)).ToArray();
            middle += side * (spread.Min() + spread.Max()) / 2;
            var wide = Math.Clamp(spread.Max() - spread.Min() + 1.3f, 2.6f, 26);
            // Rock on both sides of a place, or nothing.
            (float Left, float Right)? Gap(Vector3 at, float reach)
            {
                float Until(int sign)
                {
                    for (var off = 0f; off < reach; off += .35f) if (Fo1HexMath.NearestTile(at + side * sign * off) is >= 0 and var tile && walls.Contains(tile)) return off;
                    return -1;
                }
                float one = Until(-1), other = Until(1);
                return one < 0 || other < 0 || one + other < 1.2f ? null : (one, other);
            }
            float far = 0;
            var shut = false;
            var passes = Gap(middle, wide / 2 + 3) is not null;
            var close = passes;
            // The way out often lies outside the last opening of the rock: the passage starts at that opening.
            for (var back = .4f; !passes && back < 10; back += .4f)
                if (Gap(middle - way * back, wide / 2 + 5) is var (toLeft, toRight))
                {
                    middle += -way * (back - .5f) + side * (toRight - toLeft) / 2;
                    wide = Math.Clamp(toLeft + toRight + .9f, 2.6f, 26);
                    far = .9f;
                    passes = true;
                }
            // The floor may go on for a while beyond the edge, and rock may close it already.
            if (far == 0)
                for (; far < 16 && !shut; far += .4f)
                {
                    if (close && far > .8f && Gap(middle + way * far, wide / 2 + 5) is null)
                    {
                        far += .5f;
                        break;
                    }
                    var here = middle + way * far;
                    shut = new[] { -.3f, 0, .3f }.Count(off => Fo1HexMath.NearestTile(here + side * wide * off) is >= 0 and var tile && walls.Contains(tile)) >= 2;
                    if (!new[] { -.35f, 0, .35f }.Any(off => Fo1HexMath.NearestTile(here + side * wide * off) is >= 0 and var tile && ways.FloorBacked.Contains(tile))) break;
                }
            if (shut) continue;
            var outside = edge[row[0]].InstanceValues.FirstOrDefault() is ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex;
            var mouth = middle + way * Math.Max(0, far - .9f);
            world.AddChild(Passage(mouth, way, side, wide, cave, outside, stone, ground));
            built++;
            // No rock beside it: the face it is cut into runs on to the nearest wall, or to where the floor ends.
            if (!passes)
                foreach (var hand in new[] { -1, 1 })
                {
                    var run = wide / 2;
                    for (; run < 34; run += .4f)
                    {
                        var tile = Fo1HexMath.NearestTile(mouth + side * hand * run);
                        if (tile < 0 || walls.Contains(tile) || !ways.FloorBacked.Contains(tile)) break;
                    }
                    if (run - wide / 2 > .5f) world.AddChild(Face(mouth + way * .3f, way, side * hand, wide / 2 - .3f, run + .8f, cave ? 3.6f : 3.1f, cave, stone));
                }
            GD.Print($"OPENNV_CLASSIC_WAY_OUT tile={row[0]} wide={wide:f1} far={far:f1} between={(passes ? "rock" : "nothing")} cave={cave} outside={outside}");
        }
        return built;
    }

    // A rough upright face of rock, or a plain wall, seen from the room.
    private static Node3D Face(Vector3 from, Vector3 way, Vector3 along, float start, float end, float high, bool cave, Material stone)
    {
        var root = new Node3D { Name = "WayOutFace" };
        using var made = new SurfaceTool();
        made.Begin(Mesh.PrimitiveType.Triangles);
        if (!cave) made.SetSmoothGroup(uint.MaxValue);
        var steps = Math.Max(1, (int)((end - start) / .8f));
        const int rows = 6;
        Vector3 At(int step, int row)
        {
            float run = Mathf.Lerp(start, end, step / (float)steps), up = high * row / rows;
            var rough = cave ? .35f * MathF.Sin(run * 1.7f + up * 1.3f) * MathF.Cos(run * .6f - up * 2.1f) : 0;
            return from + along * run + way * (rough + (cave ? .12f * up : 0)) + Vector3.Up * (up - .04f);
        }
        for (var step = 0; step < steps; step++)
            for (var row = 0; row < rows; row++)
            {
                Vector3 a = At(step, row), b = At(step + 1, row), c = At(step + 1, row + 1), d = At(step, row + 1);
                var clock = (c - a).Cross(b - a).Dot(-way) > 0;
                foreach (var corner in clock ? new[] { a, b, c, a, c, d } : [a, c, b, a, d, c]) made.AddVertex(corner);
            }
        made.Index();
        made.GenerateNormals();
        root.AddChild(new MeshInstance3D { Name = "WayOutFaceRock", Mesh = NativeHold.Keep(made.Commit()), MaterialOverride = stone, Layers = ClassicWorldPreview.CaveCeilingLayer, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        return root;
    }

    /// <summary>Prints the floor around the ways out: E way out, # wall, . walkable, _ floor only.</summary>
    private static void Plan(HashSet<int> exits, IReadOnlySet<int> walls, ClassicMapNavigation ways)
    {
        if (exits.Count == 0) return;
        int west = exits.Min(tile => tile % 200) - 14, east = exits.Max(tile => tile % 200) + 14, north = exits.Min(tile => tile / 200) - 14, south = exits.Max(tile => tile / 200) + 14;
        for (var row = Math.Max(0, north); row <= Math.Min(199, south); row++)
            GD.Print($"PLAN {row,3} " + string.Concat(Enumerable.Range(Math.Max(0, west), Math.Min(199, east) - Math.Max(0, west) + 1).Select(column =>
            {
                var tile = row * 200 + column;
                return exits.Contains(tile) ? 'E' : walls.Contains(tile) ? '#' : ways.Walkable.Contains(tile) ? '.' : ways.FloorBacked.Contains(tile) ? '_' : ' ';
            })));
    }

    private static Node3D Passage(Vector3 from, Vector3 way, Vector3 side, float wide, bool cave, bool outside, Material stone, Material ground)
    {
        var root = new Node3D { Name = "WayOut" };
        var high = cave ? 3.3f + Math.Min(wide, 12) * .05f : 3.1f;
        const int round = 18;
        float[] rings = [0, .5f, 1.8f, 3.4f, 5, 6.7f, 8.4f, Deep];
        Vector3 At(int ring, int step)
        {
            var far = rings[ring];
            var narrow = ring == 0 ? 1.7f : cave ? 1 - .3f * far / Deep : 1;
            Vector2 off;
            if (cave)
            {
                var turn = MathF.PI * step / round;
                off = new(MathF.CopySign(MathF.Pow(MathF.Abs(MathF.Cos(turn)), .75f), MathF.Cos(turn)) * wide / 2, MathF.Pow(Math.Max(0, MathF.Sin(turn)), .62f) * high);
                var rough = MathF.Sin(far * 1.9f + turn * 3.1f) * MathF.Cos(far * .9f - turn * 5.3f);
                off *= narrow * (1 + .11f * rough);
            }
            else
            {
                var share = step / (float)round * (wide + 2 * high);
                off = share < high ? new(wide / 2, share) : share < high + wide ? new(wide / 2 - (share - high), high) : new(-wide / 2, wide + 2 * high - share);
                off *= narrow;
            }
            var bend = cave ? far * far * .02f : 0;
            return from + way * far + side * (off.X + bend) + Vector3.Up * (off.Y - .03f);
        }
        using (var walls = new SurfaceTool())
        {
            walls.Begin(Mesh.PrimitiveType.Triangles);
            if (cave) walls.SetSmoothGroup(0); else walls.SetSmoothGroup(uint.MaxValue);
            for (var ring = 0; ring + 1 < rings.Length; ring++)
                for (var step = 0; step < round; step++)
                {
                    Vector3 a = At(ring, step), b = At(ring, step + 1), c = At(ring + 1, step + 1), d = At(ring + 1, step);
                    var inward = from + way * rings[ring] + Vector3.Up * high * .4f - (a + c) / 2;
                    var clock = (c - a).Cross(b - a).Dot(inward) > 0;
                    foreach (var corner in clock ? new[] { a, b, c, a, c, d } : [a, c, b, a, d, c]) walls.AddVertex(corner);
                }
            walls.Index();
            walls.GenerateNormals();
            Add(NativeHold.Keep(walls.Commit()), stone, "WayOutRock");
        }
        using (var floor = new SurfaceTool())
        {
            floor.Begin(Mesh.PrimitiveType.Triangles);
            floor.SetNormal(Vector3.Up);
            for (var ring = 0; ring + 1 < rings.Length; ring++)
            {
                Vector3 a = At(ring, 0), b = At(ring, round), c = At(ring + 1, round), d = At(ring + 1, 0);
                foreach (var corner in (c - a).Cross(b - a).Y > 0 ? new[] { a, b, c, a, c, d } : [a, c, b, a, d, c]) floor.AddVertex(corner with { Y = -.035f });
            }
            Add(NativeHold.Keep(floor.Commit()), ground, "WayOutFloor");
        }
        var end = from + way * (Deep - .05f) + side * (cave ? Deep * Deep * .02f : 0) + Vector3.Up * high / 2;
        var pane = NativeHold.Keep(new ShaderMaterial { Shader = Light });
        pane.SetShaderParameter("bright", outside ? 2.6f : .1f);
        var beyond = Add(NativeHold.Keep(new QuadMesh { Size = new(wide * 1.3f, high * 1.3f) }), pane, "WayOutLight");
        beyond.Position = end;
        beyond.Basis = Basis.LookingAt(way, Vector3.Up);
        var lamp = new SpotLight3D { Name = "WayOutDay", Position = end - way * .4f, LightColor = new Color(outside ? "ffeccf" : "a9b4bd"), LightEnergy = outside ? 7 : .8f, SpotRange = 22, SpotAngle = 52, SpotAttenuation = .8f, ShadowEnabled = false, LightSpecular = .1f };
        root.AddChild(lamp);
        lamp.Basis = Basis.LookingAt(-way + Vector3.Down * .12f, Vector3.Up);
        return root;
        MeshInstance3D Add(Mesh mesh, Material material, string name)
        {
            var part = new MeshInstance3D { Name = name, Mesh = mesh, MaterialOverride = material, Layers = ClassicWorldPreview.CaveCeilingLayer, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
            root.AddChild(part);
            return part;
        }
    }

    private static readonly Shader Light = new() { Code = """
        shader_type spatial;
        render_mode unshaded, cull_disabled, shadows_disabled;
        uniform float bright = 1.;
        void fragment() { float sky = smoothstep(.95, .25, UV.y); ALBEDO = mix(vec3(.62, .47, .31), vec3(.86, .92, 1.), sky) * bright; }
        """ };
}
