using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;
using V = System.Numerics.Vector3;

namespace OpenNV.TacticsPlayProbe;

internal static class SculptureTests
{
    internal static void Run()
    {
        var views = Enumerable.Range(0, 4).Select(Observe).ToArray();
        if (TacticsSculpture.Carve([views[1], views[3]]) is not null ||
            TacticsSculpture.Carve([views[0]]) is not null)
            throw new InvalidDataException("A single axis cannot resolve the object's thickness.");
        var body = TacticsSculpture.Carve(views) ?? throw new InvalidDataException("Missing reconstruction.");
        if (!body.Supported || body.Coverage.Length != 4 || body.Coverage.Any(x => !float.IsFinite(x) || x > 1))
            throw new InvalidDataException($"Directional coverage {string.Join(", ", body.Coverage)}.");
        if (TacticsSculpture.TurnOf("fixture_NE.TIL") != 3 || TacticsSculpture.TurnOf("fixture_SE.txt") != -1 ||
            TacticsSculpture.TurnOf("fixture_SW.til") != 1 || TacticsSculpture.TurnOf("fixture_NW.til") != 2)
            throw new InvalidDataException("Directional suffix.");
        var edges = new HashSet<(int From, int To)>();
        var volume = 0d;
        for (var j = 0; j < body.Order.Length; j++)
        {
            var a = body.Order[j];
            var b = body.Order[j - j % 3 + (j + 1) % 3];
            if (a == b || !edges.Add((a, b))) throw new InvalidDataException("Repeated directed edge.");
            if (j % 3 == 0)
                volume += V.Dot(body.Points[a], V.Cross(body.Points[b], body.Points[body.Order[j + 2]])) / 6d;
        }
        if (edges.Any(edge => !edges.Contains((edge.To, edge.From))) || !(volume > 0))
            throw new InvalidDataException("Open or inverted reconstruction.");
        CheckSurface(body);
    }

    internal static void CheckSurface(TacticsSculpture body)
    {
        var page = new TacticsCarvedSurface(body);
        if (body.Order.Length != page.Order.Length) throw new InvalidDataException("Lost a surface.");
        for (var i = 0; i < page.Order.Length; i += 3)
        {
            var a = page.Points[page.Order[i]];
            var b = page.Points[page.Order[i + 1]];
            var c = page.Points[page.Order[i + 2]];
            var normal = V.Normalize(V.Cross(b - a, c - a));
            for (var j = i; j < i + 3; j++)
            {
                var point = page.Order[j];
                var uv = page.Uvs[point];
                if (page.Points[point] != body.Points[body.Order[j]] || !(V.Dot(normal, page.Normals[point]) > 0) ||
                    !(uv.X >= 0 && uv.X <= 1 && uv.Y >= 0 && uv.Y <= 1))
                    throw new InvalidDataException($"Bad mapped corner {j} at {uv}.");
            }
        }
    }

    // Four observations of a stepped solid. A single view loses the front and back of the step.
    private static TacticsSilhouette Observe(int turn)
    {
        const int size = 64;
        var rgba = new byte[size * size * 4];
        var shape = new TacticsTileShape(new(4, 4, 4), 32, 52, size, size, TacticsTileKind.Object, TacticsMatter.Wood, 0);
        for (var x = -12f; x <= 12; x += .4f)
            for (var y = -9f; y <= 9; y += .4f)
                for (var z = 0f; z <= (x <= 2 && y >= -5 ? 22 : 10); z += .4f)
                {
                    var (u, d) = turn switch { 0 => (x, -y), 1 => (y, x), 2 => (-x, y), _ => (-y, -x) };
                    var pixel = (int)(32 + u) + size * (int)(40 + .5f * d - TacticsSilhouette.Vertical * z);
                    rgba[pixel * 4 + turn % 3] = 172;
                    rgba[pixel * 4 + 3] = 255;
                }
        return new(turn, new(shape, new(size, size, rgba)));
    }
}
