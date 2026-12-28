using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Walls of steel plate: riveted ones, as on a ship and at the Enclave, and the pressed panels of military bases and vaults.</summary>
internal static class ClassicSteelWall
{
    internal const float Half = .07f, InTheGround = -.03f;
    private const float PortalTop = ClassicWallFeature.PortalHigh - .14f;

    private static readonly Color Rust = new(1.20f, .60f, .24f), Bare = new(.52f, .52f, .52f), Pressed = new(.44f, .47f, .47f), Raised = new(.56f, .60f, .59f), Dark = new(.26f, .28f, .28f),
        Brass = new(1.1f, .82f, .46f), Lamp = new(1.35f, .32f, .22f);

    /// <summary>The wall being built, and places on it counted along it, up, and out from one of its sides.</summary>
    internal readonly record struct Site(ClassicWallPlan Plan, ClassicTownMesh Into, Color Paint)
    {
        internal Vector3 At(float along, float up, float out_, int side) => Plan.Line.Point(along, up, side * (Half + out_));
        internal Vector3 Out(int side) => Plan.Line.Front * side;
        internal Vector3 Along => Plan.Line.Way;
        internal int Number => Plan.Number * 73;

        /// <summary>A strip or plate laid on one side.</summary>
        internal void Lay(float from, float to, float low, float high, float thick, int side, ClassicTownCoat coat, int number)
        {
            if (to - from < .005f || high - low < .005f) return;
            Into.Block(At((from + to) / 2, (low + high) / 2, thick / 2, side), Along * ((to - from) / 2), Vector3.Up * ((high - low) / 2), Out(side) * (thick / 2), coat, Number + number);
        }

        /// <summary>A rod lying on one side.</summary>
        internal void Rod(float fromAlong, float fromUp, float toAlong, float toUp, float thick, int side, ClassicTownCoat coat, int number) =>
            Into.Log(At(fromAlong, fromUp, thick * .4f, side), At(toAlong, toUp, thick * .4f, side), thick, thick, coat, Number + number, 7);
    }

    /// <summary>Plates riveted to one another over straps, and round every hatch a raised frame to step over.</summary>
    internal static void Plates(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into, bool rusty)
    {
        const float strap = .17f, thick = .014f, pitch = .24f;
        var site = new Site(plan, into, wall.Paint);
        var holes = Holes(plan);
        var stuff = rusty ? ClassicTownStuff.Steel : ClassicTownStuff.Panel;
        var (plate, band) = (new ClassicTownCoat(stuff, plan.Line.Lie, Bare * wall.Paint), new ClassicTownCoat(stuff, ClassicTownLie.Loose, (rusty ? Rust : Bare) * wall.Paint));
        Skin(site, holes, plate);
        foreach (var side in new[] { -1, 1 })
        {
            Straps(plan.From, Math.Min(plan.From + strap, plan.To));
            foreach (var (low, high) in new[] { (InTheGround, strap), (plan.Height - strap, plan.Height) })
                foreach (var (from, to) in Free(plan, holes, (low + high) / 2))
                {
                    site.Lay(from, to, low, high, thick * .9f, side, band, (int)(low * 10) + 3);
                    for (var along = plan.From + pitch / 2 + strap; along < plan.To; along += pitch)
                        if (along > from && along < to) Rivet(site, along, (Math.Max(low, 0) + high) / 2, thick, side, band);
                }

            // The upright strap covers the joint with the plate before.
            void Straps(float from, float to)
            {
                if (holes.Any(hole => hole.From < to && hole.To > from)) return;
                site.Lay(from, to, InTheGround, plan.Height, thick, side, band, 1);
                for (var up = strap * 1.4f; up < plan.Height - strap; up += pitch) Rivet(site, (from + to) / 2, up, thick, side, band);
            }
        }
        foreach (var door in plan.Openings.Select(opening => opening.Shape!).Where(shape => shape.Middle >= plan.From && shape.Middle < plan.To))
        {
            Collar(site, door, .055f, Half + .035f, new(ClassicTownStuff.Steel, ClassicTownLie.Loose, door.Kind == "hatch" ? Brass : Raised));
            if (door.Kind == "portal") Lift(site, door);
            if (door.Kind == "bay") Bay(site, door);
        }
    }

    // A door that is drawn up: a pillar on either side, and over it the two drums its cables run on.
    private static void Lift(Site site, ClassicWallFeature door)
    {
        const float pillar = .10f, drum = .15f;
        var (steel, dark) = (new ClassicTownCoat(ClassicTownStuff.Panel, ClassicTownLie.Loose, Raised * site.Paint), new ClassicTownCoat(ClassicTownStuff.Panel, ClassicTownLie.Loose, Dark * site.Paint));
        foreach (var side in new[] { -1, 1 })
            foreach (var hand in new[] { -1, 1 })
            {
                var along = door.Middle + hand * (door.Half + pillar);
                site.Into.Log(site.At(along, 0, pillar, side), site.At(along, PortalTop, pillar, side), pillar, pillar, steel, site.Number + 40 + hand + side * 3, 12);
                Ball(site, site.At(along, PortalTop, pillar, side), pillar * 1.35f, steel);
                var hung = door.Middle + hand * door.Half * .5f;
                site.Into.Log(site.At(hung - drum * .5f, PortalTop + .08f, drum, side), site.At(hung + drum * .5f, PortalTop + .08f, drum, side), drum, drum, steel, site.Number + 50 + hand + side * 3, 14);
                site.Into.Log(site.At(hung, PortalTop + .08f, drum, side), site.At(along, PortalTop + .02f, pillar, side), .035f, .035f, dark, site.Number + 60 + hand + side * 3, 7);
            }
    }

    // The gate of a hangar. On either side of it a steel ball stands out of the wall.
    private static void Bay(Site site, ClassicWallFeature gate)
    {
        const float beside = 2.48f, up = 1.68f, radius = .50f;
        site.Into.Block(site.Plan.Line.Point(gate.Middle, .01f, 0), site.Along * gate.Half, Vector3.Up * .012f, site.Out(1) * .42f, new(ClassicTownStuff.Panel, ClassicTownLie.Loose, Bare * site.Paint), site.Number + 40);
        foreach (var hand in new[] { -1, 1 }) Ball(site, site.Plan.Line.Point(gate.Middle + hand * beside, up, 0), radius, new(ClassicTownStuff.Panel, ClassicTownLie.Loose, Raised * site.Paint));
    }

    private static void Ball(Site site, Vector3 middle, float radius, ClassicTownCoat coat)
    {
        const int around = 16, rows = 8;
        Vector3 Way(int row, int step)
        {
            float rise = MathF.PI * row / rows, turn = MathF.Tau * step / around;
            return Vector3.Up * MathF.Cos(rise) + (site.Along * MathF.Cos(turn) + site.Out(1) * MathF.Sin(turn)) * MathF.Sin(rise);
        }
        ClassicTownCorner Spot(int row, int step) => new(middle + Way(row, step) * radius, new(MathF.Tau * radius * step / around, MathF.PI * radius * row / rows));
        for (var row = 0; row < rows; row++)
            for (var step = 0; step < around; step++)
                site.Into.Face(Spot(row, step), Spot(row, step + 1), Spot(row + 1, step + 1), Spot(row + 1, step), (Way(row, step) + Way(row + 1, step + 1)).Normalized(), coat);
    }

    /// <summary>Panels as they left the press: a cornice on top, a joint at every end, and in each what its picture shows.</summary>
    internal static void Base(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        const float cornice = .24f, foot = .13f, joint = .035f;
        var site = new Site(plan, into, wall.Paint);
        var holes = Holes(plan);
        var (plate, raised, dark) = (new ClassicTownCoat(ClassicTownStuff.Panel, plan.Line.Lie, Pressed * wall.Paint), new ClassicTownCoat(ClassicTownStuff.Panel, ClassicTownLie.Loose, Raised * wall.Paint), new ClassicTownCoat(ClassicTownStuff.Panel, ClassicTownLie.Loose, Dark * wall.Paint));
        Skin(site, holes, plate);
        foreach (var side in new[] { -1, 1 })
        {
            site.Lay(plan.From, plan.To, plan.Height - cornice, plan.Height, .045f, side, raised with { Tint = Pressed * 1.1f * wall.Paint }, 1);
            site.Lay(plan.From, plan.To, plan.Height - cornice - .03f, plan.Height - cornice, .022f, side, raised, 2);
            foreach (var (from, to) in Free(plan, holes, foot / 2)) site.Lay(from, to, InTheGround, foot, .02f, side, dark, 3);
            if (!holes.Any(hole => hole.From < plan.From + joint && hole.To > plan.From)) site.Lay(plan.From, plan.From + joint, foot, plan.Height - cornice, .016f, side, raised, 4);
        }
        foreach (var shape in plan.Openings.Select(opening => opening.Shape!))
        {
            var mine = shape.Middle >= plan.From && shape.Middle < plan.To;
            switch (shape.Kind)
            {
                case "pane" or "glass":
                    Pane(site, shape, raised);
                    break;
                case "entrance" when mine:
                    Collar(site, shape, .06f, Half + .03f, raised);
                    foreach (var hand in new[] { -1, 1 })
                        foreach (var side in new[] { -1, 1 }) into.Dressed(site.At(shape.Middle + hand * (shape.Half + .10f), .24f, .05f, side), site.Along * .13f, Vector3.Up * .26f, site.Out(side) * .07f, raised, site.Number + 40 + hand + side * 3);
                    break;
                case "lift door" when mine:
                    Striped(site, shape, raised, dark);
                    break;
                case "round door" when mine:
                    Collar(site, shape, .22f, Half + .10f, dark with { Tint = Pressed * wall.Paint });
                    Collar(site, shape, .10f, Half + .17f, raised);
                    break;
                case "emitter":
                    Emitter(site, shape.Middle, raised, dark);
                    break;
                case "guard":
                    Guard(site, shape.Middle, raised);
                    break;
                case "brace" when mine:
                    Brace(site, shape, raised, dark);
                    break;
                case "louvres" when mine:
                    foreach (var side in new[] { -1, 1 })
                        foreach (var (low, rows) in new[] { (plan.Height - cornice - .42f, 3), (foot + .10f, 4) })
                            for (var row = 0; row < rows; row++) site.Lay(shape.From, shape.To, low + row * .085f, low + row * .085f + .045f, .03f, side, row % 2 == 0 ? raised : dark, 50 + row);
                    break;
                case "signal" when mine:
                    foreach (var side in new[] { -1, 1 })
                    {
                        var low = plan.Height - cornice - .46f;
                        site.Lay(shape.From, shape.To, low, low + .36f, .02f, side, dark, 60);
                        for (var bar = 0; bar < 4; bar++) site.Lay(shape.Middle + bar * .075f, shape.Middle + bar * .075f + .035f, low + .06f, low + .30f, .04f, side, raised, 61 + bar);
                        into.Log(site.At(shape.Middle - .17f, low + .18f, 0, side), site.At(shape.Middle - .17f, low + .18f, .07f, side), .085f, .07f, new(ClassicTownStuff.Lime, ClassicTownLie.Loose, Lamp), site.Number + 66, 12);
                    }
                    break;
            }
        }
    }

    // The frame of a big lift, in blocks painted light and dark by turns.
    private static void Striped(Site site, ClassicWallFeature shape, ClassicTownCoat light, ClassicTownCoat dark)
    {
        const float wide = .17f, block = .30f, high = ClassicWallFeature.PortalHigh;
        void Block(float along, float up, float half, float rise, int number) =>
            site.Into.Dressed(site.Plan.Line.Point(along, up, 0), site.Along * half, Vector3.Up * rise, site.Out(1) * (Half + .05f), number % 2 == 0 ? light : dark, site.Number + 30 + number);
        var rows = (int)MathF.Round(high / block);
        foreach (var hand in new[] { -1, 1 })
            for (var row = 0; row < rows; row++) Block(shape.Middle + hand * (shape.Half - wide / 2), (row + .5f) * high / rows, wide / 2, high / rows / 2 - .004f, row);
        var columns = 2 * (int)MathF.Round(shape.Half / (block * 1.6f)) + 1;
        for (var column = 0; column < columns; column++) Block(shape.From + (column + .5f) * 2 * shape.Half / columns, high, shape.Half / columns - .004f, wide / 2, column + rows);
    }

    // Where a wall of force begins: two insulators point at one another, and only a hand's breadth of air is between them.
    private static void Emitter(Site site, float along, ClassicTownCoat steel, ClassicTownCoat dark)
    {
        const int sides = 18;
        const float tip = 1.12f, gap = .07f;
        void Part(float from, float to, float thick, float thin, ClassicTownCoat coat, int number)
        {
            foreach (var (one, two, half) in new[] { (from, to, 0), (2 * tip - from, 2 * tip - to, 1) })
                site.Into.Log(site.Plan.Line.Point(along, one, 0), site.Plan.Line.Point(along, two, 0), thick, thin, coat, site.Number + 200 + number * 2 + half, sides);
        }
        Part(InTheGround, .26f, .19f, .19f, steel, 0);
        Part(.26f, .30f, .27f, .29f, steel, 1);
        Part(.30f, .62f, .29f, .29f, steel, 2);
        Part(.44f, .47f, .297f, .297f, dark, 3);
        Part(.62f, .74f, .29f, .15f, steel, 4);
        for (var disc = 0; disc < 3; disc++) Part(.75f + disc * .06f, .79f + disc * .06f, .10f - disc * .02f, .09f - disc * .02f, dark, 5 + disc);
        Part(.74f, tip - gap, .035f, .012f, steel, 8);
        Part(-(site.Plan.Height - 2 * tip) , InTheGround, .21f, .21f, dark, 9);
    }

    // A bent bar that keeps passers-by out of the field.
    private static void Guard(Site site, float along, ClassicTownCoat steel)
    {
        const float bar = .030f, low = .34f, high = 1.92f, lean = .16f;
        Vector3 At(float up, float out_) => site.Plan.Line.Point(along + out_, up, 0);
        var way = along > site.Plan.Middle ? 1 : -1;
        site.Into.Log(At(low, 0), At(high, 0), bar, bar, steel, site.Number + 230, 9);
        site.Into.Log(At(high, 0), At(high + .24f, way * lean), bar, bar, steel, site.Number + 231, 9);
        site.Into.Log(At(low, 0), At(low - .24f, way * lean), bar, bar, steel, site.Number + 232, 9);
        foreach (var up in new[] { low + .1f, high - .1f }) site.Into.Log(At(up, 0), At(up, -way * .16f), bar * .8f, bar * .8f, steel, site.Number + 233, 7);
    }

    // Two crossed braces one above the other in a sunk frame, held by a boss in the middle of each.
    private static void Brace(Site site, ClassicWallFeature shape, ClassicTownCoat raised, ClassicTownCoat dark)
    {
        const float low = .20f, rim = .06f;
        var high = site.Plan.Height - .34f;
        foreach (var side in new[] { -1, 1 })
        {
            site.Lay(shape.From, shape.To, low, high, .006f, side, dark, 10);
            foreach (var (from, to, under, over) in new[] { (shape.From, shape.From + rim, low, high), (shape.To - rim, shape.To, low, high), (shape.From, shape.To, low, low + rim), (shape.From, shape.To, high - rim, high), (shape.From, shape.To, (low + high - rim) / 2, (low + high + rim) / 2) })
                site.Lay(from, to, under, over, .035f, side, raised, 11);
            for (var half = 0; half < 2; half++)
            {
                float bottom = half == 0 ? low + rim : (low + high + rim) / 2, top = half == 0 ? (low + high - rim) / 2 : high - rim;
                site.Rod(shape.From + rim, bottom, shape.To - rim, top, .022f, side, raised, 20 + half);
                site.Rod(shape.From + rim, top, shape.To - rim, bottom, .022f, side, raised, 22 + half);
                site.Into.Log(site.At(shape.Middle, (bottom + top) / 2, 0, side), site.At(shape.Middle, (bottom + top) / 2, .06f, side), .085f, .065f, raised, site.Number + 24 + half, 12);
            }
        }
    }

    // A long window that goes on through its neighbours: a rounded rail below and above, and a post at its ends.
    private static void Pane(Site site, ClassicWallFeature shape, ClassicTownCoat raised)
    {
        var (from, to) = (Math.Max(shape.From, site.Plan.From), Math.Min(shape.To, site.Plan.To));
        if (to <= from) return;
        var hole = shape.Holes[0];
        foreach (var up in new[] { hole.Low(hole.Middle), hole.High(hole.Middle) })
            site.Into.Block(site.Plan.Line.Point((from + to) / 2, up, 0), site.Along * ((to - from) / 2), Vector3.Up * .035f, site.Out(1) * (Half + .035f), raised, site.Number + 30 + (int)(up * 4));
        foreach (var along in new[] { shape.From, shape.To })
            if (along >= site.Plan.From - .001f && along <= site.Plan.To + .001f)
                site.Into.Block(site.Plan.Line.Point(along, (hole.Low(hole.Middle) + hole.High(hole.Middle)) / 2, 0), Vector3.Up * ((hole.High(hole.Middle) - hole.Low(hole.Middle)) / 2 + .035f), site.Along * .035f, site.Out(1) * (Half + .035f), raised, site.Number + 36 + (along > shape.Middle ? 1 : 0));
    }

    // A frame all round an opening, right through the wall and proud of it on both sides.
    internal static void Collar(Site site, ClassicWallFeature shape, float wide, float deep, ClassicTownCoat coat)
    {
        var hole = shape.Holes[0];
        var stops = hole.Stops.ToArray();
        var round = stops.Select(along => new Vector2(along, hole.High(along))).Append(new(hole.To, hole.Low(hole.To)));
        if (hole.Low(hole.Middle) > 0) round = round.Concat(stops.Reverse().Select(along => new Vector2(along, hole.Low(along))));
        Vector2[] ring = [.. round.Prepend(new(hole.From, Math.Max(0, hole.Low(hole.From))))];
        for (var part = 0; part + 1 < ring.Length; part++)
        {
            Vector2 a = ring[part], b = ring[part + 1], way = b - a;
            if (way.Length() < .01f) continue;
            var middle = (a + b) / 2;
            var ahead = way.Normalized();
            Vector3 Turned(Vector2 flat) => site.Along * flat.X + Vector3.Up * flat.Y;
            site.Into.Block(site.Plan.Line.Point(middle.X, middle.Y, 0), Turned(ahead) * (way.Length() / 2 + .008f), Turned(ahead.Orthogonal()) * (wide / 2), site.Out(1) * deep, coat, site.Number + 80 + part);
        }
    }

    private static void Rivet(Site site, float along, float up, float out_, int side, ClassicTownCoat coat)
    {
        const float radius = .021f, high = .011f;
        const int sides = 6;
        Vector3 Edge(int step, float wide, float raised) => site.At(along + wide * MathF.Cos(MathF.Tau * step / sides), up + wide * MathF.Sin(MathF.Tau * step / sides), out_ + raised, side);
        for (var step = 0; step < sides; step++)
        {
            var outward = (Edge(step, 1, 0) + Edge(step + 1, 1, 0) - 2 * site.At(along, up, out_, side)).Normalized();
            ClassicTownCorner Spot(Vector3 at) => new(at, new(along + (at - site.At(along, up, 0, side)).Dot(site.Along), at.Y));
            var top = site.At(along, up, out_ + high, side);
            site.Into.Face(Spot(Edge(step, radius * .6f, high)), Spot(Edge(step + 1, radius * .6f, high)), Spot(Edge(step + 1, radius, 0)), Spot(Edge(step, radius, 0)), (outward + site.Out(side)).Normalized(), coat);
            site.Into.Face(Spot(top), Spot(Edge(step, radius * .6f, high)), Spot(Edge(step + 1, radius * .6f, high)), Spot(Edge(step + 1, radius * .6f, high)), site.Out(side), coat);
        }
    }

    // Both sides of the wall, its top and its ends.
    internal static void Skin(Site site, ClassicWallHole[] holes, ClassicTownCoat coat)
    {
        const float hair = .003f;
        var plan = site.Plan;
        float from = plan.From - (plan.Left is ClassicWallEnd.Outer or ClassicWallEnd.Inner ? Half : plan.Left == ClassicWallEnd.Straight ? hair : 0);
        float to = plan.To + (plan.Right is ClassicWallEnd.Outer or ClassicWallEnd.Inner ? Half : plan.Right == ClassicWallEnd.Straight ? hair : 0);
        var lines = ClassicWallSkin.Lines(from, to, .6f, holes);
        foreach (var side in new[] { -1, 1 })
            foreach (var patch in ClassicWallSkin.Patches(lines, holes, InTheGround, plan.Height, .8f))
            {
                ClassicTownCorner Spot(int line, float up) => new(site.At(lines[line], up, 0, side), new(lines[line], up));
                site.Into.Face(Spot(patch.Line, patch.HighA), Spot(patch.Line + 1, patch.HighB), Spot(patch.Line + 1, patch.LowB), Spot(patch.Line, patch.LowA), site.Out(side), coat);
            }
        void Across(float a, float upA, float b, float upB, Vector3 look)
        {
            ClassicTownCorner Spot(float along, float up, int side) => new(site.At(along, up, 0, side), new(along + up, side * Half));
            site.Into.Face(Spot(a, upA, 1), Spot(b, upB, 1), Spot(b, upB, -1), Spot(a, upA, -1), look, coat);
        }
        Across(from, plan.Height, to, plan.Height, Vector3.Up);
        if (plan.Left != ClassicWallEnd.Straight) Across(from, InTheGround, from, plan.Height, -site.Along);
        if (plan.Right != ClassicWallEnd.Straight) Across(to, InTheGround, to, plan.Height, site.Along);
    }

    internal static ClassicWallHole[] Holes(ClassicWallPlan plan) => [.. plan.Openings.SelectMany(opening => opening.Shape!.Holes)];

    // The stretches of the wall that no hole interrupts at this height.
    internal static IEnumerable<(float From, float To)> Free(ClassicWallPlan plan, ClassicWallHole[] holes, float up)
    {
        var from = plan.From;
        foreach (var hole in holes.Where(hole => hole.Low(hole.Middle) < up && hole.High(hole.Middle) > up).OrderBy(hole => hole.From))
        {
            if (hole.From > from) yield return (from, Math.Min(hole.From, plan.To));
            from = Math.Max(from, hole.To);
        }
        if (from < plan.To) yield return (from, plan.To);
    }
}
