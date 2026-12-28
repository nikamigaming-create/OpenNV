using Godot;
using static OpenNV.Runtime.Campaigns.Classic.Native.ClassicSteelWall;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The service stations of before the war: white stucco on a dark foot, a long window that somebody boarded up, a
/// shutter that was let down for the last time, and brick where no customer would look.
/// </summary>
internal static class ClassicShopWall
{
    private const float Foot = .52f, Coping = .12f;

    private static readonly Color White = new(.92f, .89f, .82f), Dirt = new(.42f, .36f, .27f), Masonry = new(.80f, .92f, 1.0f), Cap = new(.72f, .66f, .56f),
        Enamel = new(.30f, .38f, .33f), Rust = new(.95f, .48f, .22f), Iron = new(.55f, .32f, .18f), Board = new(.62f, .42f, .30f), Dark = new(.10f, .09f, .08f),
        Paper = new(.62f, .44f, .16f), Red = new(.42f, .05f, .03f), Yellow = new(.90f, .62f, .16f);

    internal static void Build(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        var site = new Site(plan, into, wall.Paint);
        var shape = plan.Openings.FirstOrDefault()?.Shape;
        var holes = Holes(plan);
        var brick = shape?.Kind is "brick" or "round window";
        Skin(site, holes, new(brick ? ClassicTownStuff.Brick : ClassicTownStuff.Lime, plan.Line.Lie, brick ? Masonry * wall.Paint : White));
        ClassicTownCoat cap = Coat(ClassicTownStuff.Ashlar, Cap), foot = Coat(ClassicTownStuff.Concrete, Dirt);
        foreach (var side in new[] { -1, 1 })
        {
            site.Lay(plan.From, plan.To, plan.Height - Coping, plan.Height + .01f, .045f, side, cap, 1);
            if (!brick) foreach (var (from, to) in Free(plan, holes, Foot / 2)) site.Lay(from, to, InTheGround, Foot, .022f, side, foot, 2);
        }
        switch (shape?.Kind)
        {
            case "shop front" or "shop window":
                foreach (var hole in shape.Holes) Glazed(site, hole);
                break;
            case "shutter":
                Shutter(site, shape);
                break;
            case "poster" when shape.Middle >= plan.From && shape.Middle < plan.To:
                Poster(site, shape);
                break;
            case "round window" when shape.Middle >= plan.From && shape.Middle < plan.To:
                Wheel(site, shape);
                break;
            case "engine":
                Engine(site);
                break;
        }
    }

    // A frame of green enamel. Whatever is no door has been nailed up with what was at hand.
    private static void Glazed(Site site, ClassicWallHole hole)
    {
        const float rim = .035f, proud = .03f, board = .17f;
        var (from, to) = (Math.Max(hole.From, site.Plan.From), Math.Min(hole.To, site.Plan.To));
        if (to - from < .01f) return;
        float low = hole.Low(hole.Middle), high = hole.High(hole.Middle);
        var enamel = Coat(ClassicTownStuff.Panel, Enamel);
        void Bar(float a, float b, float under, float over, int number) =>
            site.Into.Block(site.Plan.Line.Point((a + b) / 2, (under + over) / 2, 0), site.Along * ((b - a) / 2), Vector3.Up * ((over - under) / 2), site.Out(1) * (ClassicSteelWall.Half + proud), enamel, site.Number + number);
        Bar(from, to, high - rim, high + rim, 10);
        if (low > 0) Bar(from, to, low - rim, low + rim, 11);
        foreach (var end in new[] { hole.From, hole.To })
            if (end >= site.Plan.From - .001f && end <= site.Plan.To + .001f) Bar(end - rim, end + rim, Math.Max(low, InTheGround), high, 12);
        if (low <= 0) return;
        site.Into.Block(site.Plan.Line.Point((from + to) / 2, (low + high) / 2, 0), site.Along * ((to - from) / 2), Vector3.Up * ((high - low) / 2), site.Out(1) * .012f, Coat(ClassicTownStuff.Panel, Dark), site.Number + 13);
        var rows = (int)((high - low) / board);
        for (var row = 0; row < rows; row++)
        {
            float under = low + rim + row * (high - low - rim) / rows, tilt = .02f * (site.Plan.Dice(300 + row) - .5f);
            var iron = site.Plan.Dice(330 + row) > .6f;
            foreach (var side in new[] { -1, 1 })
                site.Into.Block(site.Plan.Line.Point((from + to) / 2, under + board / 2, side * .028f), site.Along * ((to - from) / 2) + Vector3.Up * tilt, Vector3.Up * (board * .47f), site.Out(side) * .012f,
                    iron ? Coat(ClassicTownStuff.Iron, Rust) : Coat(ClassicTownStuff.Boards, Board * (.8f + .4f * site.Plan.Dice(360 + row))), site.Number + 20 + row * 2 + (side + 1) / 2);
        }
    }

    // Slats of rusted steel between two rails.
    private static void Shutter(Site site, ClassicWallFeature shape)
    {
        const float slat = .105f, thick = .022f, rail = .05f;
        var hole = shape.Holes[0];
        var (from, to) = (Math.Max(hole.From, site.Plan.From), Math.Min(hole.To, site.Plan.To));
        if (to <= from) return;
        var (steel, iron) = (Coat(ClassicTownStuff.Iron, Rust), Coat(ClassicTownStuff.Steel, Iron));
        var high = hole.High(hole.Middle);
        var rows = (int)MathF.Round(high / slat);
        for (var row = 0; row < rows; row++)
            site.Into.Block(site.Plan.Line.Point((from + to) / 2, (row + .5f) * high / rows, row % 2 * .006f), site.Along * ((to - from) / 2), Vector3.Up * (high / rows * .46f), site.Out(1) * thick, steel, site.Number + 20 + row);
        site.Into.Block(site.Plan.Line.Point((from + to) / 2, high / 2, 0), site.Along * ((to - from) / 2), Vector3.Up * (high / 2), site.Out(1) * (thick * .7f), iron, site.Number + 60);
        foreach (var end in new[] { hole.From, hole.To })
            if (end >= site.Plan.From - .001f && end <= site.Plan.To + .001f)
                site.Into.Block(site.Plan.Line.Point(end, high / 2, 0), Vector3.Up * (high / 2), site.Along * rail, site.Out(1) * (ClassicSteelWall.Half + .03f), iron, site.Number + 61);
        // The box the shutter is wound up in.
        site.Into.Block(site.Plan.Line.Point((from + to) / 2, high + .02f, 0), site.Along * ((to - from) / 2), Vector3.Up * .07f, site.Out(1) * (ClassicSteelWall.Half + .05f), iron, site.Number + 62);
    }

    // A sun going down over red hills. The rest of it has faded.
    private static void Poster(Site site, ClassicWallFeature shape)
    {
        const float low = .92f, high = 1.92f, rim = .035f, thick = .012f;
        var iron = Coat(ClassicTownStuff.Steel, Iron);
        site.Lay(shape.From, shape.To, low, high, thick, 1, Coat(ClassicTownStuff.Lime, Paper), 10);
        site.Lay(shape.From, shape.To, low, low + .34f, thick + .002f, 1, Coat(ClassicTownStuff.Lime, Red), 11);
        site.Into.Log(site.At(shape.Middle, low + .52f, thick, 1), site.At(shape.Middle, low + .52f, thick + .003f, 1), .20f, .20f, Coat(ClassicTownStuff.Lime, Yellow), site.Number + 12, 24);
        foreach (var (from, to, under, over) in new[] { (shape.From - rim, shape.To + rim, high, high + rim), (shape.From - rim, shape.To + rim, low - rim, low), (shape.From - rim, shape.From, low, high), (shape.To, shape.To + rim, low, high) })
            site.Lay(from, to, under, over, .03f, 1, iron, 13);
    }

    // A great wheel of iron stands in the hole, with black glass behind it.
    private static void Wheel(Site site, ClassicWallFeature shape)
    {
        const int spokes = 10, fellies = 28;
        const float hub = .26f, rim = .045f, radius = ClassicWallFeature.RoundWindowHalf;
        ClassicTownCoat iron = Coat(ClassicTownStuff.Steel, Iron * .8f), dark = Coat(ClassicTownStuff.Panel, Dark * .5f);
        Vector3 At(float turn, float out_) => site.Plan.Line.Point(shape.Middle + MathF.Cos(turn) * out_, ClassicWallFeature.RoundWindowMiddle + MathF.Sin(turn) * out_, 0);
        var middle = At(0, 0);
        site.Into.Log(middle - site.Out(1) * .008f, middle + site.Out(1) * .008f, radius, radius, dark, site.Number + 100, fellies);
        for (var part = 0; part < fellies; part++)
        {
            float one = MathF.Tau * part / fellies, two = MathF.Tau * (part + 1) / fellies;
            foreach (var (ring, wide, deep) in new[] { (radius + rim, rim * 1.5f, ClassicSteelWall.Half + .06f), (radius - rim * .6f, rim * .7f, .05f), (hub, rim * .7f, .05f) })
            {
                Vector3 a = At(one, ring), b = At(two, ring);
                site.Into.Block((a + b) / 2, (b - a) * .52f, ((a + b) / 2 - middle).Normalized() * wide, site.Out(1) * deep, iron, site.Number + 110 + part, ends: false);
            }
        }
        for (var spoke = 0; spoke < spokes; spoke++) site.Into.Log(At(MathF.Tau * spoke / spokes, hub), At(MathF.Tau * spoke / spokes, radius), .024f, .024f, iron, site.Number + 170 + spoke, 8);
        site.Into.Log(middle - site.Out(1) * .07f, middle + site.Out(1) * .07f, .09f, .09f, iron, site.Number + 190, 14);
    }

    // The pumps behind the house: cabinets of rusted steel with slots, valves and a pipe along the top.
    private static void Engine(Site site)
    {
        const float deep = .24f, low = .10f, high = 1.72f, pipe = .07f;
        var (from, to) = (site.Plan.From, site.Plan.To);
        var (rust, iron) = (Coat(ClassicTownStuff.Steel, Rust), Coat(ClassicTownStuff.Steel, Iron));
        site.Lay(from + .03f, to - .03f, low, high, deep, 1, rust, 20);
        site.Lay(from, to, 0, low, deep + .04f, 1, iron, 21);
        for (var slot = 0; slot < 5; slot++) site.Lay(from + .14f, to - .14f, 1.18f + slot * .085f, 1.22f + slot * .085f, deep + .02f, 1, iron, 22 + slot);
        site.Into.Log(site.At(from, high + pipe, deep / 2, 1), site.At(to, high + pipe, deep / 2, 1), pipe, pipe, rust, site.Number + 30, 12);
        var valve = Mathf.Lerp(from, to, .3f + .4f * site.Plan.Dice(410));
        site.Into.Log(site.At(valve, .62f, deep, 1), site.At(valve, .62f, deep + .09f, 1), .13f, .11f, iron, site.Number + 31, 16);
        site.Into.Log(site.At(valve, .62f, deep + .09f, 1), site.At(valve, .62f, deep + .12f, 1), .05f, .04f, rust, site.Number + 32, 12);
    }

    private static ClassicTownCoat Coat(ClassicTownStuff stuff, Color tint) => new(stuff, ClassicTownLie.Loose, tint with { A = 1 });
}
