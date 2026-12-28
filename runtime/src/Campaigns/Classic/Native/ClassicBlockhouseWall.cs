using Godot;
using static OpenNV.Runtime.Campaigns.Classic.Native.ClassicSteelWall;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The guard house over the military base: blocks painted white on a tarred foot, steel boxes let down over the
/// windows, and a red steel door. In the second game somebody has blown his own way in beside it.
/// </summary>
internal static class ClassicBlockhouseWall
{
    private const float Foot = .34f, BoxLow = .74f, BoxHigh = 1.58f, BoxHalf = .70f, BoxDeep = .24f;

    private static readonly Color White = new(.95f, .94f, .90f), Tar = new(.13f, .13f, .13f), Box = new(.24f, .24f, .24f), Red = new(.34f, .10f, .07f), Rust = new(.95f, .50f, .26f);

    internal static void Build(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        var site = new Site(plan, into, wall.Paint);
        var holes = Holes(plan);
        Skin(site, holes, new(ClassicTownStuff.Ashlar, plan.Line.Lie, White));
        foreach (var side in new[] { -1, 1 })
            foreach (var (from, to) in Free(plan, holes, Foot / 2)) site.Lay(from, to, InTheGround, Foot, .018f, side, Coat(ClassicTownStuff.Concrete, Tar), 1);
        if (plan.Openings.FirstOrDefault()?.Shape is not { } shape || shape.Middle < plan.From || shape.Middle >= plan.To) return;
        switch (shape.Kind)
        {
            case "window box":
                Shut(site, shape.Middle);
                break;
            case "bunker door":
                Collar(site, shape, .20f, ClassicSteelWall.Half + .05f, Coat(ClassicTownStuff.Steel, Red));
                break;
            case "breach":
                Breach(site, shape);
                break;
        }
    }

    // A box of plate over the window, with a hinged lid, straps and bolts.
    private static void Shut(Site site, float middle)
    {
        const float strap = .05f, bolt = .022f;
        var (plate, rust) = (Coat(ClassicTownStuff.Steel, Box), Coat(ClassicTownStuff.Steel, Box * 1.5f));
        site.Lay(middle - BoxHalf, middle + BoxHalf, BoxLow, BoxHigh, BoxDeep, 1, plate, 10);
        site.Lay(middle - BoxHalf - .03f, middle + BoxHalf + .03f, BoxHigh, BoxHigh + .035f, BoxDeep + .04f, 1, rust, 11);
        foreach (var along in new[] { middle - BoxHalf * .62f, middle + BoxHalf * .62f })
        {
            site.Lay(along - strap / 2, along + strap / 2, BoxLow, BoxHigh, BoxDeep + .012f, 1, rust, 12);
            foreach (var up in new[] { BoxLow + .10f, (BoxLow + BoxHigh) / 2, BoxHigh - .10f })
                site.Into.Log(site.At(along, up, BoxDeep, 1), site.At(along, up, BoxDeep + .026f, 1), bolt, bolt * .7f, plate, site.Number + 13, 8);
        }
    }

    // Broken blocks lie before the hole, and the steel that held them hangs out of its edge.
    private static void Breach(Site site, ClassicWallFeature shape)
    {
        const int blocks = 16, bars = 9;
        var (stone, steel) = (Coat(ClassicTownStuff.Ashlar, White * .62f), Coat(ClassicTownStuff.Steel, Rust * .6f));
        var hole = shape.Holes[0];
        for (var block = 0; block < blocks; block++)
        {
            float along = Mathf.Lerp(shape.From, shape.To, site.Plan.Dice(500 + block)), out_ = (site.Plan.Dice(520 + block) - .4f) * 1.4f, size = .06f + .12f * site.Plan.Dice(540 + block);
            var turned = new Basis(Vector3.Up, site.Plan.Dice(560 + block) * Mathf.Tau) * new Basis(Vector3.Right, (site.Plan.Dice(580 + block) - .5f) * .9f);
            site.Into.Block(site.Plan.Line.Point(along, size * .45f, out_), turned.X * size * 1.5f, turned.Y * size * .7f, turned.Z * size, stone, site.Number + 100 + block);
        }
        for (var bar = 0; bar < bars; bar++)
        {
            float along = Mathf.Lerp(hole.From, hole.To, (bar + .5f) / bars), up = hole.High(along), reach = .16f + .24f * site.Plan.Dice(600 + bar);
            site.Into.Log(site.Plan.Line.Point(along, up + .06f, 0), site.Plan.Line.Point(along + (site.Plan.Dice(620 + bar) - .5f) * .2f, up - reach, (site.Plan.Dice(640 + bar) - .5f) * .24f), .012f, .010f, steel, site.Number + 130 + bar, 6);
        }
    }

    private static ClassicTownCoat Coat(ClassicTownStuff stuff, Color tint) => new(stuff, ClassicTownLie.Loose, tint with { A = 1 });
}
