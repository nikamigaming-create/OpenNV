using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The gate of Vault City: two round towers with domes, an arch between them, a buttress on either outer side, and
/// wire over and beside all of it. The original cut it into fourteen slices; the slice in its middle carries it here.
/// </summary>
internal static class ClassicGreatGate
{
    internal const string Kind = "great gate";

    private const float Tower = 3.4f, Shaft = .64f, Shoulder = 2.42f, Beam = 2.5f, Deep = .34f, Wing = 1.55f, WingHigh = 1.85f, WingDeep = .26f, FenceEnd = 6.6f, FenceHigh = 2.2f, InTheGround = -.05f;

    private static readonly Color Clay = new(1.12f, .92f, .74f), Wire = new(.10f, .12f, .10f);

    internal static void Build(ClassicWallPlan plan, ClassicTownMesh into)
    {
        if (plan.Openings.FirstOrDefault()?.Shape is not { Kind: Kind } shape) return;
        ClassicTownCoat clay = new(ClassicTownStuff.Adobe, ClassicTownLie.Loose, Clay), wire = new(ClassicTownStuff.Steel, ClassicTownLie.Loose, Wire);
        var (number, middle, hole) = (plan.Number * 97, shape.Middle, shape.Holes[0]);
        Vector3 At(float along, float up, float out_ = 0) => plan.Line.Point(middle + along, up, out_);

        // The arch, with a ledge above it.
        float[] stops = [-Tower, .. hole.Stops.Select(along => along - middle), Tower];
        Slab(plan.Line, middle, stops, along => Math.Abs(along) < hole.To - middle ? hole.High(middle + along) : InTheGround, _ => Beam, Deep, clay, into);
        into.Dressed(At(0, Beam - .12f), plan.Line.Way * Tower, Vector3.Up * .15f, plan.Line.Front * (Deep + .10f), clay, number++);

        foreach (var hand in new[] { -1, 1 })
        {
            var tower = hand * Tower;
            into.Log(At(tower, InTheGround), At(tower, .24f), Shaft + .24f, Shaft + .20f, clay, number++, 28);
            into.Log(At(tower, .24f), At(tower, Shoulder), Shaft + .08f, Shaft - .04f, clay, number++, 28);
            into.Log(At(tower, Shoulder), At(tower, Shoulder + .16f), Shaft + .04f, Shaft + .06f, clay, number++, 28);
            into.Dome(At(tower, Shoulder + .16f), Shaft + .06f, clay, number++);
            float[] slope = [.. Enumerable.Range(0, 13).Select(step => tower + hand * Wing * step / 12f)];
            Slab(plan.Line, middle, hand < 0 ? [.. slope.Reverse()] : slope, _ => InTheGround, along => WingHigh * MathF.Sqrt(Math.Max(0, 1 - MathF.Pow((along - tower) / Wing, 2))), WingDeep, clay, into);
            Fence((along, up, out_) => At(along, up, out_), hand, wire, into, ref number);
        }
        Coil((along, up, out_) => At(along, up, out_), -Tower + Shaft, Tower - Shaft, Beam + .16f, wire, into, ref number);
    }

    // A wall whose foot and head may both be curves.
    private static void Slab(ClassicWallLine line, float middle, float[] stops, Func<float, float> low, Func<float, float> high, float deep, ClassicTownCoat coat, ClassicTownMesh into)
    {
        const float inside = .0005f;      // just within a stop, so that the edge of a hole counts to the side it is asked from
        for (var part = 0; part + 1 < stops.Length; part++)
        {
            float a = stops[part], b = stops[part + 1];
            if (b - a < 2 * inside) continue;
            float lowA = low(a + inside), lowB = low(b - inside), highA = high(a + inside), highB = high(b - inside);
            ClassicTownCorner Spot(float along, float up, float out_) => new(line.Point(middle + along, up, out_), new(along + out_, up + out_));
            foreach (var side in new[] { -deep, deep })
                into.Face(Spot(a, highA, side), Spot(b, highB, side), Spot(b, lowB, side), Spot(a, lowA, side), line.Front * Math.Sign(side), coat);
            Vector3 Lean(float rise, int up) => ((Vector3.Up * (b - a) - line.Way * rise) * up).Normalized();
            into.Face(Spot(a, highA, -deep), Spot(b, highB, -deep), Spot(b, highB, deep), Spot(a, highA, deep), Lean(highB - highA, 1), coat);
            if (lowA > 0) into.Face(Spot(a, lowA, -deep), Spot(b, lowB, -deep), Spot(b, lowB, deep), Spot(a, lowA, deep), Lean(lowB - lowA, -1), coat);
        }
    }

    // Diamond mesh between two posts, with a coil on top.
    private static void Fence(Func<float, float, float, Vector3> at, int hand, ClassicTownCoat wire, ClassicTownMesh into, ref int number)
    {
        const float mesh = .13f, thread = .005f, post = .055f;
        float from = Tower + Shaft * .8f, to = FenceEnd, long_ = to - from;
        for (var start = -FenceHigh; start < long_; start += mesh)
            foreach (var falling in new[] { false, true })
            {
                float first = Math.Max(0, start), last = Math.Min(long_, start + FenceHigh);
                if (last - first < mesh / 2) continue;
                float Up(float along) => falling ? FenceHigh - (along - start) : along - start;
                into.Log(at(hand * (from + first), Up(first), 0), at(hand * (from + last), Up(last), 0), thread, thread, wire, number++, 4);
            }
        into.Log(at(hand * from, FenceHigh, 0), at(hand * to, FenceHigh, 0), .02f, .02f, wire, number++, 6);
        into.Log(at(hand * (Tower + Wing + .1f), 0, 0), at(hand * (Tower + Wing + .1f), FenceHigh + .12f, 0), post, post, wire, number++, 9);
        Coil(at, Math.Min(hand * from, hand * to), Math.Max(hand * from, hand * to), FenceHigh, wire, into, ref number);
    }

    private static void Coil(Func<float, float, float, Vector3> at, float from, float to, float up, ClassicTownCoat wire, ClassicTownMesh into, ref int number)
    {
        const float round = .17f, pitch = .24f, thread = .006f;
        const int steps = 10;
        var count = (int)((to - from) / pitch * steps);
        Vector3 Spot(int step) => at(from + step * pitch / steps + .05f * MathF.Sin(step * .31f), up + round + round * MathF.Sin(MathF.Tau * step / steps), round * MathF.Cos(MathF.Tau * step / steps));
        for (var step = 0; step < count; step++) into.Log(Spot(step), Spot(step + 1), thread, thread, wire, number++, 4);
    }
}
