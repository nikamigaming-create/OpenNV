using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The dark stone of the Cathedral where it is not a plain wall: slim piers under arches, the doorways of the old tiled houses, and thick round columns with rough blocks between them.</summary>
internal static class ClassicCloisterWall
{
    private const float Half = .15f, InTheGround = -.05f, Beam = .34f, Spring = 1.52f, Reach = .72f, PorchColumn = .55f;

    private static readonly Color Stone = new(.060f, .062f, .070f), Worn = new(.095f, .098f, .108f), Copper = new(.24f, .10f, .06f);

    internal static void Build(ClassicWallPlan plan, ClassicTownMesh into)
    {
        var number = plan.Number * 79;
        var kind = plan.Openings.FirstOrDefault()?.Shape;
        ClassicTownCoat stone = new(ClassicTownStuff.Ashlar, plan.Line.Lie, Stone);
        void Wall(float from, float to, float low, float high)
        {
            if (to - from < .02f) return;
            into.Block(plan.Line.Point((from + to) / 2, (low + high) / 2, 0), plan.Line.Way * ((to - from) / 2), Vector3.Up * ((high - low) / 2), plan.Line.Front * Half, stone, number++);
        }
        switch (kind?.Kind)
        {
            case "pier" or "pier before a wall" or "pier behind a wall":
                Wall(plan.From, plan.To, plan.Height - Beam, plan.Height);
                Pier(plan, kind.Middle, into, number);
                if (kind.Kind == "pier before a wall") Wall(kind.Middle, plan.To, InTheGround, plan.Height - Beam);
                else Bow(plan, kind.Middle, 1, into, number + 30);
                if (kind.Kind == "pier behind a wall") Wall(plan.From, kind.Middle, InTheGround, plan.Height - Beam);
                else Bow(plan, kind.Middle, -1, into, number + 40);
                break;
            case "house door":
                const float top = ClassicWallFeature.PortalHigh, frame = .09f, proud = .035f;
                Wall(plan.From, kind.From, InTheGround, plan.Height);
                Wall(kind.To, plan.To, InTheGround, plan.Height);
                Wall(kind.From, kind.To, top, plan.Height);
                ClassicTownCoat worn = new(ClassicTownStuff.Ashlar, ClassicTownLie.Loose, Worn);
                foreach (var side in new[] { kind.From - frame, kind.To + frame })
                    into.Dressed(plan.Line.Point(side, top / 2, 0), plan.Line.Way * frame, Vector3.Up * (top / 2), plan.Line.Front * (Half + proud), worn, number++);
                into.Dressed(plan.Line.Point(kind.Middle, top + frame, 0), plan.Line.Way * (kind.Half + 2 * frame), Vector3.Up * frame, plan.Line.Front * (Half + proud * 1.5f), worn, number++);
                break;
            case "porch":
                Wall(plan.From, kind.From - PorchColumn, InTheGround, plan.Height);
                Wall(kind.To + PorchColumn, plan.To, InTheGround, plan.Height);
                Wall(plan.From, plan.To, plan.Height - .22f, plan.Height + .10f);
                foreach (var along in new[] { kind.From - PorchColumn, kind.To + PorchColumn }) Column(plan, along, into, number += 20, PorchColumn);
                Teeth(plan, into, number + 40);
                break;
            case "column alone":
                Column(plan, kind.Middle, into, number);
                break;
            default:
                Wall(plan.From, plan.To, InTheGround, plan.Height);
                if (kind is not null && kind.Middle >= plan.From && kind.Middle < plan.To) Column(plan, kind.Middle, into, number + 1);
                break;
        }
    }

    // Four slim shafts bound together, on a foot and under a cap.
    private static void Pier(ClassicWallPlan plan, float along, ClassicTownMesh into, int number)
    {
        const float shaft = .055f, apart = .065f, foot = .14f;
        ClassicTownCoat worn = new(ClassicTownStuff.Ashlar, ClassicTownLie.Loose, Worn);
        foreach (var (over, out_) in new[] { (-apart, -apart), (-apart, apart), (apart, -apart), (apart, apart) })
            into.Log(plan.Line.Point(along + over, InTheGround, out_), plan.Line.Point(along + over, Spring, out_), shaft, shaft, worn, number++, 8);
        foreach (var (up, high) in new[] { (.06f, .11f), (Spring, .06f) })
            into.Dressed(plan.Line.Point(along, up, 0), plan.Line.Way * foot, Vector3.Up * high, plan.Line.Front * foot, worn, number++);
        // Above the cap the pier goes on to the beam, as thick as the wall.
        into.Block(plan.Line.Point(along, (Spring + plan.Height - Beam) / 2, 0), Vector3.Up * ((plan.Height - Beam - Spring) / 2), plan.Line.Way * .10f, plan.Line.Front * (Half - .01f), worn, number);
    }

    // Half an arch from the cap up to the beam, and copper in the corner behind it.
    private static void Bow(ClassicWallPlan plan, float along, int way, ClassicTownMesh into, int number)
    {
        const int parts = 5;
        const float thick = .05f;
        var rise = plan.Height - Beam - Spring;
        ClassicTownCoat worn = new(ClassicTownStuff.Ashlar, ClassicTownLie.Loose, Worn), copper = new(ClassicTownStuff.Steel, ClassicTownLie.Loose, Copper);
        Vector2 At(int part)
        {
            var turn = MathF.PI / 2 * part / parts;
            return new(along + way * (.08f + Reach * (1 - MathF.Cos(turn))), Spring + rise * MathF.Sin(turn));
        }
        for (var part = 0; part < parts; part++)
        {
            Vector2 a = At(part), b = At(part + 1), middle = (a + b) / 2, ahead = (b - a) / 2, across = ahead.Orthogonal().Normalized() * (thick / 2);
            Vector3 Turned(Vector2 flat) => plan.Line.Way * flat.X + Vector3.Up * flat.Y;
            into.Block(plan.Line.Point(middle.X, middle.Y, 0), Turned(ahead * 1.06f), Turned(across), plan.Line.Front * (Half * .8f), worn, number + part);
            foreach (var side in new[] { -1, 1 })
            {
                ClassicTownCorner Spot(float x, float up) => new(plan.Line.Point(x, up, side * Half * .4f), new(x, up));
                into.Face(Spot(a.X, plan.Height - Beam), Spot(b.X, plan.Height - Beam), Spot(b.X, b.Y), Spot(a.X, a.Y), plan.Line.Front * side, copper);
            }
        }
    }

    // The beam over the porch: a row of blocks that lean out, and a keystone in the middle.
    private static void Teeth(ClassicWallPlan plan, ClassicTownMesh into, int number)
    {
        const float pitch = .19f, out_ = Half + .12f;
        ClassicTownCoat worn = new(ClassicTownStuff.Ashlar, ClassicTownLie.Loose, Worn);
        var teeth = (int)(plan.Length / pitch);
        for (var tooth = 0; tooth < teeth; tooth++)
            into.Dressed(plan.Line.Point(plan.From + (tooth + .5f) * plan.Length / teeth, plan.Height - .02f, 0), plan.Line.Way * (pitch * .40f), Vector3.Up * .15f, plan.Line.Front * out_, worn, number++);
        into.Dressed(plan.Line.Point(plan.Middle, plan.Height - .04f, 0), plan.Line.Way * .34f, Vector3.Up * .24f, plan.Line.Front * (out_ + .10f), worn, number);
    }

    // Drums one on the other, a wide round foot and a rounded cap.
    private static void Column(ClassicWallPlan plan, float along, ClassicTownMesh into, int number, float radius = .37f)
    {
        const float step = .30f, joint = .012f;
        float foot = radius * 1.4f, cap = radius * 1.22f;
        const int drums = 4, sides = 20;
        ClassicTownCoat worn = new(ClassicTownStuff.Ashlar, ClassicTownLie.Loose, Worn);
        Vector3 At(float up) => plan.Line.Point(along, up, 0);
        into.Log(At(InTheGround), At(step), foot, foot * .97f, worn, number, sides);
        into.Log(At(step), At(step + .10f), foot * .88f, radius * 1.04f, worn, number + 1, sides);
        float low = step + .10f, high = plan.Height - .30f, tall = (high - low) / drums;
        for (var drum = 0; drum < drums; drum++)
            into.Log(At(low + tall * drum + joint), At(low + tall * (drum + 1)), radius * (1 - .006f * (drum % 2)), radius * .985f, worn, number + 2 + drum, sides);
        into.Log(At(low), At(high), radius * .955f, radius * .955f, worn, number + 8, sides);
        into.Log(At(high), At(high + .07f), radius * .98f, cap, worn, number + 9, sides);
        into.Log(At(high + .07f), At(plan.Height + .02f), cap, cap * .96f, worn, number + 10, sides);
    }
}
