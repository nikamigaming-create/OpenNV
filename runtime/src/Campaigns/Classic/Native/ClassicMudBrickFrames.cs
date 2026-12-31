using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What frames the openings of a mud-brick wall: cut stone, tree trunks, an old wagon wheel, planks.</summary>
internal static class ClassicMudBrickFrames
{
    private static readonly Color Stone = new(.62f, .60f, .60f), Log = new(1.05f, .62f, .46f), Plank = new(1.15f, .84f, .62f), Rust = new(.62f, .46f, .4f);

    private readonly record struct Site(ClassicWallFeature Opening, ClassicWallPlan Plan, int Side, float Outside, float Inside, ClassicTownMesh Into)
    {
        internal Vector3 At(float along, float up, float out_) => Plan.Line.Point(Opening.Middle + along, up, Side * out_);
        internal Vector3 Along => Plan.Line.Way;
        internal Vector3 Out => Plan.Line.Front * Side;
        internal int Number => Plan.Number * 53;
    }

    internal static void Build(ClassicWallFeature opening, ClassicWallPlan plan, int side, float outside, float inside, ClassicTownMesh into)
    {
        var site = new Site(opening, plan, side, outside, inside, into);
        switch (opening.Kind)
        {
            case "arch":
                Arch(site, ClassicWallFeature.ArchHalf, 0, ClassicWallFeature.ArchSpring, ClassicWallFeature.ArchHalf, 9, 5);
                break;
            case "window":
                Arch(site, ClassicWallFeature.WindowHalf, ClassicWallFeature.WindowSill, ClassicWallFeature.WindowSpring, ClassicWallFeature.WindowRise, 9, 2);
                Sill(site);
                break;
            case "logs":
                Logs(site);
                break;
            case "doorway":
                Leaf(site);
                break;
            case "gate":
                Arch(site, ClassicWallFeature.GateHalf, 0, 0, ClassicWallFeature.GateHigh, 25, 0);
                break;
            case "post" or "corner":
                Post(site);
                break;
            case "lamps ahead" or "lamps behind":
                Lamps(site, opening.Kind == "lamps ahead" ? 1 : -1);
                break;
            case "wheel":
                Wheel(site);
                break;
            case "slots" or "slot":
                Planks(site);
                break;
        }
    }

    // Cut stones round the opening, each a little proud of the plaster and none quite like the next.
    private static void Arch(Site site, float half, float low, float spring, float rise, int stones, int courses)
    {
        const float wide = .19f, gap = .010f;
        var coat = new ClassicTownCoat(ClassicTownStuff.Adobe, ClassicTownLie.Loose, Stone);
        var deep = (site.Outside + .05f - .04f) / 2;
        var middle = site.Outside + .05f - deep;
        for (var stone = 0; stone < stones; stone++)
        {
            var angle = MathF.PI * (stone + .5f) / stones;
            Vector2 at = new((half + wide / 2 - .015f) * MathF.Cos(angle), (rise + wide / 2 - .015f) * MathF.Sin(angle));
            var outward = new Vector2(MathF.Cos(angle) / half, MathF.Sin(angle) / rise).Normalized();
            var length = MathF.PI * MathF.Sqrt(MathF.Pow((half + wide / 2) * MathF.Sin(angle), 2) + MathF.Pow((rise + wide / 2) * MathF.Cos(angle), 2)) / stones;
            var proud = .012f * (site.Plan.Dice(300 + stone) - .5f);
            site.Into.Dressed(site.At(at.X, spring + at.Y, middle + proud), site.Along * (outward.X * wide / 2) + Vector3.Up * (outward.Y * wide / 2),
                site.Along * (-outward.Y * (length - gap) / 2) + Vector3.Up * (outward.X * (length - gap) / 2), site.Out * deep, coat with { Tint = Stone * (.86f + .24f * site.Plan.Dice(320 + stone)) }, site.Number + stone);
        }
        var high = (spring - low) / courses;
        foreach (var hand in new[] { -1, 1 })
            for (var course = 0; course < courses; course++)
            {
                var number = 40 + course * 2 + (hand + 1) / 2;
                var broad = wide + ((course + (hand + 1) / 2) % 2) * .07f;
                site.Into.Dressed(site.At(hand * (half - .015f + broad / 2), low + high * (course + .5f), middle + .012f * (site.Plan.Dice(340 + number) - .5f)), site.Along * (broad / 2), Vector3.Up * ((high - gap) / 2), site.Out * deep,
                    coat with { Tint = Stone * (.86f + .24f * site.Plan.Dice(360 + number)) }, site.Number + number);
            }
    }

    // A slab under the window on two rough brackets, and two rods across it.
    private static void Sill(Site site)
    {
        var coat = new ClassicTownCoat(ClassicTownStuff.Adobe, ClassicTownLie.Loose, Stone * 1.05f);
        const float half = ClassicWallFeature.WindowHalf + .24f, sill = ClassicWallFeature.WindowSill;
        site.Into.Dressed(site.At(0, sill - .065f, site.Outside + .02f), site.Along * half, Vector3.Up * .062f, site.Out * .17f, coat, site.Number + 70);
        foreach (var hand in new[] { -1, 1 }) site.Into.Dressed(site.At(hand * (half - .2f), sill - .19f, site.Outside + .06f), site.Along * .09f, Vector3.Up * .062f, site.Out * .09f, coat, site.Number + 72 + hand);
        var iron = new ClassicTownCoat(ClassicTownStuff.Iron, ClassicTownLie.Loose, Rust);
        foreach (var up in new[] { .2f, .47f }) site.Into.Log(site.At(-ClassicWallFeature.WindowHalf - .02f, sill + up, .06f), site.At(ClassicWallFeature.WindowHalf + .02f, sill + up + .015f, .06f), .016f, .016f, iron, site.Number + 75, 6);
    }

    // Two trunks carry a third, and struts keep them square.
    private static void Logs(Site site)
    {
        var coat = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, Log);
        const float half = ClassicWallFeature.LogHalf, high = ClassicWallFeature.LogHigh;
        var out_ = site.Outside + .13f;
        float Dice(int throw_) => site.Plan.Dice(400 + throw_) - .5f;
        foreach (var hand in new[] { -1, 1 })
        {
            site.Into.Log(site.At(hand * (half + .07f + .03f * Dice(hand)), -.08f, out_ + .02f), site.At(hand * (half + .06f), high + .04f, out_), .115f, .098f, coat, site.Number + hand, 10);
            site.Into.Log(site.At(hand * (half - .01f), high - .42f, out_), site.At(hand * (half - .36f), high - .01f, out_), .042f, .036f, coat, site.Number + 4 + hand, 7);
            // The inner edge of the wall has a post of its own.
            site.Into.Log(site.At(hand * (half - .02f), -.05f, site.Inside + .07f), site.At(hand * (half - .02f), high, site.Inside + .07f), .06f, .055f, coat, site.Number + 8 + hand, 8);
        }
        site.Into.Log(site.At(-half - .42f, high + .10f + .05f * Dice(5), out_), site.At(half + .40f, high + .11f + .05f * Dice(6), out_ + .01f), .135f, .118f, coat, site.Number + 12, 11);
        site.Into.Log(site.At(-half, high + .01f, site.Inside + .06f), site.At(half, high + .01f, site.Inside + .06f), .07f, .065f, coat, site.Number + 13, 8);
    }

    // A wheel of a wagon let into the wall.
    private static void Wheel(Site site)
    {
        const int fellies = 12, spokes = 6;
        const float radius = ClassicWallFeature.WheelRadius, rim = .055f;
        var out_ = site.Outside - .06f;
        var wood = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, Plank);
        var iron = new ClassicTownCoat(ClassicTownStuff.Iron, ClassicTownLie.Loose, Rust);
        Vector3 Way(float angle) => site.Along * MathF.Cos(angle) + Vector3.Up * MathF.Sin(angle);
        var hub = site.At(0, ClassicWallFeature.WheelMiddle, out_);
        for (var part = 0; part < fellies; part++)
        {
            var angle = MathF.Tau * (part + .5f) / fellies;
            var across = Way(angle + MathF.PI / 2) * (radius * MathF.Tan(MathF.PI / fellies));
            site.Into.Block(hub + Way(angle) * (radius - rim), across, Way(angle) * rim, site.Out * .05f, wood, site.Number + part);
            site.Into.Block(hub + Way(angle) * (radius + .008f), across * 1.02f, Way(angle) * .010f, site.Out * .075f, iron, site.Number + 20 + part);
        }
        var turn = MathF.Tau * site.Plan.Dice(430);
        for (var spoke = 0; spoke < spokes; spoke++)
        {
            var way = Way(turn + MathF.Tau * spoke / spokes);
            site.Into.Log(hub + way * .05f, hub + way * (radius - rim * 1.6f), .030f, .024f, wood, site.Number + 40 + spoke, 7);
        }
        site.Into.Log(hub - site.Out * .07f, hub + site.Out * .10f, .085f, .070f, wood, site.Number + 50, 12);
        site.Into.Log(hub + site.Out * .10f, hub + site.Out * .125f, .040f, .034f, iron, site.Number + 51, 10);
    }

    // A grille on hinges that stands open against the wall behind it.
    private static void Leaf(Site site)
    {
        if (site.Side < 0) return;
        const float half = ClassicWallFeature.DoorwayHalf, wide = 2 * half - .06f, high = ClassicWallFeature.DoorwaySpring, bar = .012f, frame = .022f;
        var iron = new ClassicTownCoat(ClassicTownStuff.Iron, ClassicTownLie.Loose, Rust);
        var swing = 1.75f + .25f * site.Plan.Dice(440);
        var way = site.Along * MathF.Cos(swing) - site.Out * MathF.Sin(swing);
        var across = way.Cross(Vector3.Up);
        var hinge = site.At(-half + .03f, 0, 0);
        Vector3 At(float along, float up) => hinge + way * along + Vector3.Up * up;
        var number = site.Number + 100;
        foreach (var along in new[] { 0f, wide }) site.Into.Block(At(along, .05f + high / 2), Vector3.Up * (high / 2), way * frame, across * frame, iron, number++);
        foreach (var up in new[] { .06f, .62f, high + .04f }) site.Into.Block(At(wide / 2, up), way * (wide / 2), Vector3.Up * frame, across * (frame * .9f), iron, number++);
        site.Into.Block(At(wide / 2, .34f), way * (wide / 2), Vector3.Up * .27f, across * .004f, iron, number++);
        for (var up = .74f; up < high - .02f; up += .115f) site.Into.Log(At(0, up), At(wide, up), bar, bar, iron, number++, 6);
    }

    // A pillar beside a gate, with four floodlights one above the other that light whoever comes through.
    private static void Lamps(Site site, int way)
    {
        const int lamps = 4;
        const float half = ClassicWallFeature.PostHalf, thick = .13f, length = .30f;
        if (site.Side > 0) Post(site);
        // They hang from the end of the wall, which may reach out beyond the post.
        var wall = Math.Max(half, way > 0 ? site.Plan.To - site.Opening.Middle : site.Opening.Middle - site.Plan.From) + .02f;
        var can = new ClassicTownCoat(ClassicTownStuff.Steel, ClassicTownLie.Loose, new(.62f, .64f, .66f));
        var glass = new ClassicTownCoat(ClassicTownStuff.Lime, ClassicTownLie.Loose, new(1.9f, 1.55f, .8f));
        for (var lamp = 0; lamp < lamps && site.Side > 0; lamp++)
        {
            var up = .42f + .52f * lamp;
            Vector3 back = site.At(way * wall, up, 0), front = site.At(way * (wall + length), up + .03f, 0);
            site.Into.Log(back, front, thick * .72f, thick, can, site.Number + 110 + lamp, 12);
            site.Into.Log(front, front + site.Along * (way * .012f), thick * .88f, thick * .8f, glass, site.Number + 120 + lamp, 12);
        }
    }

    // A pillar with a slab on it and half a ball on that.
    private static void Post(Site site)
    {
        const float half = ClassicWallFeature.PostHalf, slab = .16f, ball = .25f;
        var high = site.Plan.Height + .10f;
        var coat = new ClassicTownCoat(ClassicTownStuff.Adobe, ClassicTownLie.Loose, Stone);
        site.Into.Dressed(site.At(0, high / 2 - .03f, 0), Vector3.Up * (high / 2 + .03f), site.Along * half, site.Out * half, coat, site.Number + 90);
        site.Into.Dressed(site.At(0, high + slab * .22f, 0), site.Along * (half + .04f), Vector3.Up * (slab * .24f), site.Out * (half + .04f), coat, site.Number + 91);
        site.Into.Dressed(site.At(0, high + slab * .68f, 0), site.Along * (half + .09f), Vector3.Up * (slab * .34f), site.Out * (half + .09f), coat, site.Number + 92);
        site.Into.Dome(site.At(0, high + slab, 0), ball, coat, site.Number + 93);
    }

    // Long low slots, each between two planks.
    private static void Planks(Site site)
    {
        var coat = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, Plank);
        var number = site.Number + 80;
        var (deep, middle) = ((site.Outside - site.Inside) / 2 + .035f, (site.Outside + site.Inside) / 2);
        foreach (var hole in site.Opening.Holes)
        {
            float half = site.Opening.Half, low = hole.Low(hole.Middle), high = hole.High(hole.Middle);
            site.Into.Block(site.At(0, low - .02f, middle), site.Along * (half + .07f), Vector3.Up * .028f, site.Out * (deep + .02f), coat, number++);
            site.Into.Block(site.At(0, high + .02f, middle), site.Along * (half + .07f), Vector3.Up * .028f, site.Out * deep, coat, number++);
            foreach (var hand in new[] { -1, 1 }) site.Into.Block(site.At(hand * (half + .012f), (low + high) / 2, middle), Vector3.Up * ((high - low) / 2), site.Along * .026f, site.Out * (deep - .008f), coat, number++);
            site.Into.Block(site.At(.04f, (low + high) / 2, middle), Vector3.Up * ((high - low) / 2), site.Along * .022f, site.Out * .03f, coat, number++);
        }
    }
}
