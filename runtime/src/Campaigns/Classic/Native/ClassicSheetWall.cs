using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The shacks of the wasteland: corrugated iron nailed to a frame of old timber, mended with boards and scraps of whatever
/// was at hand. The iron is on one side and the timbers are on the other.
/// </summary>
internal static class ClassicSheetWall
{
    /// <summary>How far the iron stands out from the middle of the wall.</summary>
    internal const float Skin = .05f;

    // A fold is 7.7 cm wide. A step of the map holds a whole number of them, so the folds run on from wall to wall.
    private const float FoldAlongX = .8660254f / 11, FoldAlongZ = 1f / 13;
    private const int FoldsOfSheet = 13, FacesOfFold = 6;
    private const float FoldDepth = .010f;
    private const float InTheGround = -.03f;

    // The rails lie where the nails of the painted sheets are.
    private static readonly float[] Rails = [.2f, 1.4f, 2.55f];
    private const float RailHigh = .09f, RailDeep = .06f, PostWide = .10f, PostDeep = .09f;

    internal static void Build(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        Iron(wall, plan, into);
        Frame(wall, plan, into);
        Openings(wall, plan, into);
        if (plan.Openings.Length == 0 && plan.Dice(9) > .62f) Patch(wall, plan, into);
    }

    /// <summary>A fence or front of upright boards, no two of a length, with daylight between some of them.</summary>
    internal static void Boards(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        var side = wall.Framed ? -1 : 1;
        var place = plan.From;
        for (var number = 0; place < plan.To - .03f; number++)
        {
            var wide = Math.Min(.13f + .09f * plan.Dice(20 + number), plan.To - place);
            var middle = place + wide / 2;
            foreach (var (_, _, low, high) in plan.Strips([], InTheGround).Where(strip => strip.Left <= middle && strip.Right > middle))
                Board(wall, plan, into, side, middle, wide, low, high, number);
            place += wide;
        }
        Frame(wall, plan, into);
        Openings(wall, plan, into);
    }

    private static void Board(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into, int side, float along, float wide, float low, float high, int number)
    {
        const float halfThick = .012f;
        var gap = plan.Dice(60 + number) > .7f ? .018f : .004f;
        var missing = high >= plan.Height - .01f ? .22f * plan.Dice(100 + number) * plan.Dice(140 + number) : 0;
        var top = high - missing;
        var up = (Vector3.Up + plan.Line.Way * ((plan.Dice(180 + number) - .5f) * .016f)).Normalized();
        var across = up.Cross(plan.Line.Front).Normalized();
        var tint = wall.Paint * (.8f + .4f * plan.Dice(220 + number));
        var coat = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, tint);
        var middle = plan.Line.Point(along, (low + top) / 2, side * (Skin - .005f * (number & 1)));
        into.Block(middle, up * ((top - low) / 2), across * ((wide - gap) / 2), plan.Line.Front * halfThick, coat, plan.Number * 31 + number);
    }

    /// <summary>Iron underneath, and over it what somebody dragged home: building board, plate, the side of a car.</summary>
    internal static void Panels(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        Iron(wall with { Tint = null }, plan, into);
        Frame(wall, plan, into);
        Openings(wall, plan, into);
        if (plan.Openings.Length > 0) return;
        var place = plan.From + .01f;
        for (var number = 0; place < plan.To - .1f; number++)
        {
            var wide = Math.Min(.55f + .5f * plan.Dice(30 + number), plan.To - .01f - place);
            var split = plan.Height * (.42f + .2f * plan.Dice(40 + number));
            var along = place + wide / 2;
            Panel(wall, plan, into, along, split / 2 + .02f, wide / 2, split / 2, number * 2);
            Panel(wall, plan, into, along, (split + plan.Height) / 2 - .06f, wide / 2 + .01f, (plan.Height - split) / 2, number * 2 + 1);
            place += wide;
        }
    }

    // One panel, a hair askew and never in one plane with the next, held by its nails.
    private static void Panel(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into, float along, float up, float halfWide, float halfHigh, int number)
    {
        const float halfThick = .006f;
        var side = wall.Framed ? -1 : 1;
        var above = (Vector3.Up + plan.Line.Way * ((plan.Dice(70 + number) - .5f) * .03f)).Normalized();
        var right = above.Cross(plan.Line.Front).Normalized();
        var steel = plan.Dice(50 + number) > .68f;
        var stuff = steel ? ClassicTownStuff.Steel : ClassicTownStuff.Ply;
        var tint = steel ? Scrap(plan.Dice(80 + number)) : wall.Paint * (.8f + .3f * plan.Dice(90 + number));
        var coat = new ClassicTownCoat(stuff, ClassicTownLie.Loose, tint);
        var middle = plan.Line.Point(along, up, side * (Skin + FoldDepth + .008f + .004f * (number % 4)));
        into.Block(middle, right * halfWide, above * halfHigh, plan.Line.Front * halfThick, coat, plan.Number * 17 + number);
        Nails(plan, into, middle + plan.Line.Front * side * halfThick, right * (halfWide - .04f), above * (halfHigh - .05f), side);
    }

    // What was once a door, a sign or a machine still shows a little of its paint.
    private static Color Scrap(float dice) => dice switch
    {
        < .3f => new Color(.62f, .74f, .72f),
        < .55f => new Color(.95f, .62f, .48f),
        < .8f => new Color(.78f, .72f, .58f),
        _ => new Color(.66f, .66f, .66f),
    };

    private static void Nails(ClassicWallPlan plan, ClassicTownMesh into, Vector3 middle, Vector3 right, Vector3 above, int side)
    {
        const float head = .009f;
        var coat = new ClassicTownCoat(ClassicTownStuff.Iron, ClassicTownLie.Loose, new Color(.7f, .55f, .5f));
        foreach (var across in new[] { -1, 1 })
            foreach (var up in new[] { -1, 0, 1 })
                into.Block(middle + right * across + above * up, right.Normalized() * head, Vector3.Up * head, plan.Line.Front * side * .003f, coat, plan.Number + across * 3 + up);
    }

    // The folded sheets themselves. Every sheet is cut a little crooked and stands a hair before or behind the next.
    private static void Iron(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        var fold = plan.Line.AlongX ? FoldAlongX : FoldAlongZ;
        var side = wall.Framed ? -1 : 1;
        var stand = side * (Skin + .004f * (plan.Number & 1));
        var cut = .05f * plan.Dice(1) - .035f;
        var crooked = (plan.Dice(2) - .5f) * .03f;
        var first = MathF.Round(plan.From / fold);
        // A painted sheet has its lap half a metre in, and there are three of them.
        var painted = .5f + (int)(plan.Dice(3) * 3);
        var coat = new ClassicTownCoat(ClassicTownStuff.Iron, ClassicTownLie.Loose, wall.Paint);

        float Top(float along) => plan.Height + cut + crooked * (along - plan.Middle);
        Vector3 Out(float along)
        {
            var steep = -FoldDepth * MathF.Tau / fold * MathF.Sin(along / fold * MathF.Tau);
            return (plan.Line.Front - plan.Line.Way * steep).Normalized() * side;
        }
        ClassicTownCorner At(float along, float up)
        {
            var out_ = stand + FoldDepth * MathF.Cos(along / fold * MathF.Tau);
            return new(plan.Line.Point(along, up, out_), new(painted + (along / fold - first) / FoldsOfSheet, up));
        }

        var step = fold / FacesOfFold;
        var from = (int)MathF.Ceiling(plan.From / step);
        var count = Math.Max(0, (int)MathF.Floor(plan.To / step) - from + 1);
        var places = Enumerable.Range(from, count).Select(place => place * step);
        foreach (var (left, right, low, high) in plan.Strips(places, InTheGround))
        {
            var upper = high >= plan.Height - .01f;
            var highLeft = upper ? Top(left) : high;
            var highRight = upper ? Top(right) : high;
            var one = Out(left);
            var two = Out(right);
            into.Face(At(left, highLeft), At(right, highRight), At(right, low), At(left, low), one, two, two, one, coat);
        }
    }

    // Rails across the sheets, and a post that carries the roof.
    private static void Frame(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        var side = wall.Framed ? 1 : -1;
        var iron = -side * Skin;
        var coat = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, new Color(1.0f, .84f, .72f), .85f);
        var number = plan.Number * 13;
        foreach (var rail in Rails.Where(rail => rail < plan.Height - .05f))
            foreach (var (from, to) in plan.Level(rail))
            {
                var sag = (ClassicCountryMap.Hash(number, 5, 613) - .5f) * .02f;
                var middle = plan.Line.Point((from + to) / 2, rail + sag, iron + side * (FoldDepth + RailDeep / 2 + .002f));
                into.Block(middle, plan.Line.Way * ((to - from) / 2), Vector3.Up * (RailHigh / 2), plan.Line.Front * (RailDeep / 2), coat, number++, ends: plan.Openings.Length > 0);
            }
        // One post to every stretch, unless there is a hole where it would stand.
        var post = plan.Middle + (plan.Dice(6) - .5f) * .1f;
        if (plan.Length < .7f || plan.Openings.Any(opening => post > opening.From - PostWide && post < opening.To + PostWide)) return;
        var high = plan.Height - .04f;
        var stands = plan.Line.Point(post, high / 2, iron + side * (FoldDepth + PostDeep / 2 + .004f));
        into.Block(stands, Vector3.Up * (high / 2), plan.Line.Way * (PostWide / 2), plan.Line.Front * (PostDeep / 2), coat, number);
    }

    // Timber lining round every doorway and window, right through the wall.
    private static void Openings(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        const float lining = .05f, halfDeep = .085f;
        var coat = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, new Color(.92f, .74f, .62f));
        var number = plan.Number * 19;
        foreach (var opening in plan.Openings)
        {
            var low = Math.Max(0, opening.Low);
            void Upright(float along)
            {
                var middle = plan.Line.Point(along, (low + opening.High) / 2, 0);
                into.Block(middle, Vector3.Up * ((opening.High - low) / 2 + lining), plan.Line.Way * (lining / 2), plan.Line.Front * halfDeep, coat, number++);
            }
            void Level(float up, float deep)
            {
                var middle = plan.Line.Point((opening.From + opening.To) / 2, up, 0);
                into.Block(middle, plan.Line.Way * ((opening.To - opening.From) / 2), Vector3.Up * (lining / 2), plan.Line.Front * deep, coat, number++);
            }
            if (opening.LeftSide) Upright(opening.From + lining / 2);
            if (opening.RightSide) Upright(opening.To - lining / 2);
            Level(opening.High - lining / 2, halfDeep - .004f);
            if (opening.Door) continue;
            Level(opening.Low + lining / 2, halfDeep + .03f);
            if (wall.Grille) Grille(plan, opening, into);
        }
    }

    // Rods welded crosswise into the window. Each climbs at 45 degrees and is cut where it meets the lining.
    private static void Grille(ClassicWallPlan plan, ClassicWallOpening opening, ClassicTownMesh into)
    {
        const float apart = .11f, half = .005f;
        var coat = new ClassicTownCoat(ClassicTownStuff.Iron, ClassicTownLie.Loose, new Color(.75f, .62f, .55f));
        var tall = opening.High - opening.Low;
        foreach (var lean in new[] { -1, 1 })
        {
            var start = MathF.Floor((opening.From - tall) / apart) * apart;
            for (var foot = start; foot < opening.To + tall; foot += apart)
            {
                var low = Math.Max(0, lean > 0 ? opening.From - foot : foot - opening.To);
                var high = Math.Min(tall, lean > 0 ? opening.To - foot : foot - opening.From);
                if (high - low < .04f) continue;
                var one = plan.Line.Point(foot + lean * low, opening.Low + low, lean * half);
                var two = plan.Line.Point(foot + lean * high, opening.Low + high, lean * half);
                var way = (two - one).Normalized();
                into.Block((one + two) / 2, (two - one) / 2, way.Cross(plan.Line.Front) * half, plan.Line.Front * half, coat, 3, ends: false);
            }
        }
    }

    // A piece nailed over a hole.
    private static void Patch(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        if (plan.Length < .8f) return;
        var halfWide = .2f + .14f * plan.Dice(10);
        var halfHigh = .18f + .22f * plan.Dice(11);
        var along = Mathf.Lerp(plan.From + halfWide + .03f, plan.To - halfWide - .03f, plan.Dice(12));
        var up = .5f + 1.4f * plan.Dice(13);
        Panel(wall, plan, into, along, up, halfWide, halfHigh, 7 + (int)(20 * plan.Dice(14)));
    }
}
