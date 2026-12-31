using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Houses of plastered mud brick, as in Shady Sands: a thick foot, walls that lean in a little, and shoulders that round over into
/// the roof. Doors and windows go right through and have the frame they were drawn with.
/// </summary>
internal static class ClassicMudBrickWall
{
    private const float InTheGround = -.05f, Step = .3f, Rise = .4f;
    private const int Turns = 3, Bends = 5;
    // Each wall goes round half of a corner, and a hair further.
    private const float Half = MathF.PI / 4 * 1.05f;

    /// <summary>A line cut across a wall: how far out, how high, and which way it looks there.</summary>
    private readonly record struct Cut(float Out, float Up, Vector2 Way);

    /// <summary>
    /// What a wall is like cut through, in metres. Out is counted from its middle towards the open air. The plain face runs from
    /// the top of the foot to the shoulder; Corner is how round the wall goes about a corner.
    /// </summary>
    private sealed record Section(float Inside, float Outside, float Widest, float Lean, float Corner, float Shoulder, Cut[] FootCuts, Cut[] TopCuts, bool Room)
    {
        internal float FootTop => FootCuts[^1].Up;
    }

    // A house: a thick foot with a worn edge, and a shoulder that rounds over into the roof.
    private static Section House(float height)
    {
        const float outside = .20f, foot = .36f, inside = -.09f, lean = .02f, round = .30f;
        var shoulder = height - round;
        return new(inside, outside, foot, lean, .30f, shoulder,
            [new(foot + .01f, InTheGround, Vector2.Right), new(foot, .56f, new(.98f, .2f)), new(foot - .025f, .63f, new(.75f, .66f)), new(foot - .08f, .665f, new(.25f, .97f)), new(outside - .02f, .70f, new(.1f, .99f))],
            [.. Enumerable.Range(0, Bends + 1).Select(step =>
            {
                var angle = MathF.PI / 2 * step / Bends;
                Vector2 way = new(MathF.Cos(angle), MathF.Sin(angle));
                return new Cut(outside - lean - round + round * way.X, shoulder + round * way.Y, way);
            })], Room: true);
    }

    // One half of a wall round a yard, with a rounded coping that keeps the rain off.
    private static Section Yard(float height)
    {
        const float outside = .15f;
        var under = height - .26f;
        return new(0, outside, .17f, 0, .10f, under,
            [new(.17f, InTheGround, Vector2.Right), new(.165f, .08f, new(.9f, .43f)), new(outside, .13f, new(.8f, .6f))],
            [new(outside, under, Vector2.Up), new(.225f, under + .005f, new(.7f, -.7f)), new(.235f, under + .07f, Vector2.Right), new(.20f, under + .16f, new(.75f, .66f)), new(.11f, height - .02f, new(.3f, .95f)), new(0, height, Vector2.Down)], Room: false);
    }

    /// <summary>The colour of the smoothed mud, on the walls and on the roof.</summary>
    internal static readonly Color Plaster = new(.71f, .67f, .655f);
    /// <summary>How far the roof lies under the top of the shoulders, and how far within the middle of the wall it begins.</summary>
    internal const float RoofBelow = .012f, RoofWithin = .10f;

    private static readonly Color Base = new(.60f, .56f, .54f), Room = new(.74f, .70f, .67f);

    // One half of a wall between two rooms, with a ledge where chairs would rub it.
    private static Section Partition(float height)
    {
        const float outside = .10f, ledge = .125f;
        return new(0, outside, ledge, 0, .06f, height,
            [new(outside, InTheGround, Vector2.Right), new(outside, .74f, Vector2.Right), new(ledge, .755f, new(.8f, -.6f)), new(ledge, .80f, new(.95f, .3f)), new(outside, .82f, new(.4f, .9f))],
            [new(outside, height, Vector2.Up), new(0, height, Vector2.Down)], Room: false);
    }

    /// <summary>One upright line of the wall. At a corner the lines fan out round it.</summary>
    private readonly record struct Upright(float Along, float Turn = 0, float Mitre = 0)
    {
        internal (float Along, float Out) At(float out_, Section section)
        {
            if (Mitre != 0) return (Along + Mitre * out_, out_);
            if (Turn == 0) return (Along, out_);
            var reach = Math.Max(0, section.Corner + out_ - section.Outside);
            return (Along + reach * MathF.Sin(Turn), section.Outside - section.Corner + reach * MathF.Cos(Turn));
        }
    }

    internal static void Build(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        if (wall.Build is "yard" or "partition")
        {
            var section = wall.Build == "yard" ? Yard(plan.Height) : Partition(plan.Height);
            Raise(section, plan, 1, into);
            Raise(section, plan with { Left = Turned(plan.Left), Right = Turned(plan.Right) }, -1, into);
        }
        else Raise(House(plan.Height), plan, wall.Outside == "back" ? -1 : 1, into);
    }

    // What turns away on one side of a wall turns towards you on the other.
    private static ClassicWallEnd Turned(ClassicWallEnd end) => end switch { ClassicWallEnd.Outer => ClassicWallEnd.Inner, ClassicWallEnd.Inner => ClassicWallEnd.Outer, _ => end };

    private static void Raise(Section section, ClassicWallPlan plan, int side, ClassicTownMesh into)
    {
        var (inside, outside, shoulder) = (section.Inside, section.Outside, section.Shoulder);
        var lie = plan.Line.Lie;
        ClassicTownCoat plaster = new(ClassicTownStuff.Adobe, lie, Plaster), foot = new(ClassicTownStuff.Adobe, lie, Base), room = new(ClassicTownStuff.Adobe, lie, Room);

        Vector3 Point(Upright upright, float out_, float up)
        {
            var (along, away) = upright.At(out_, section);
            return plan.Line.Point(along, up, side * away);
        }
        // Laid by hand: no stretch is quite flat. Corners are, so that both walls meet there; a short stretch is back to its full sway where the next one goes on.
        var calm = Math.Clamp(plan.To - plan.From, .001f, .8f);
        float Hand(Upright upright, float up)
        {
            var near = Math.Min(plan.Left == ClassicWallEnd.Straight ? 1 : (upright.Along - plan.From) / calm, plan.Right == ClassicWallEnd.Straight ? 1 : (plan.To - upright.Along) / calm);
            var world = plan.World + upright.Along;
            return Math.Clamp(near, 0, 1) * .011f * (MathF.Sin(world * 1.7f + up * 2.1f) + .6f * MathF.Sin(world * 4.1f - up * 1.3f));
        }
        float Face(float up) => outside - section.Lean * (up - section.FootTop) / (shoulder - section.FootTop);
        Vector3 Wall(Upright upright, float up) => Point(upright, Face(up) + Hand(upright, up), up);
        Vector3 Inner(Upright upright, float up) => Point(upright, inside, up);
        Vector3 Outward(Upright upright) => (Point(upright, 1, 0) - Point(upright, .5f, 0)).Normalized();

        var openings = plan.Openings.Select(opening => opening.Shape!).ToArray();
        var uprights = Uprights(section, plan, openings);
        var straight = Straight(section, plan, openings);

        void Quad(Func<Upright, float, Vector3> at, Upright a, Upright b, float highA, float highB, float lowB, float lowA, ClassicTownCoat coat, Vector3 look)
        {
            ClassicTownCorner Spot(Upright upright, float up) => new(at(upright, up), new(upright.Along + upright.Turn * section.Corner, up));
            Vector3 Normal(Upright upright, float up)
            {
                const float hair = .02f;
                if (upright.Turn != 0 || upright.Mitre != 0) return look == Vector3.Zero ? Outward(upright) : look;
                var normal = (at(upright with { Along = upright.Along + hair }, up) - at(upright with { Along = upright.Along - hair }, up)).Cross(at(upright, up + hair) - at(upright, up - hair)).Normalized();
                var ahead = look == Vector3.Zero ? Outward(upright) : look;
                return normal.Dot(ahead) < 0 ? -normal : normal;
            }
            into.Face(Spot(a, highA), Spot(b, highB), Spot(b, lowB), Spot(a, lowA), Normal(a, highA), Normal(b, highB), Normal(b, lowB), Normal(a, lowA), coat);
        }

        // The upright faces, outside and in, round every opening.
        void Sheet(IReadOnlyList<Upright> lines, Func<Upright, float, Vector3> at, float bottom, float top, ClassicTownCoat coat, Vector3 look)
        {
            foreach (var patch in ClassicWallSkin.Patches([.. lines.Select(line => line.Along)], openings.SelectMany(opening => opening.Holes), bottom, top, Rise))
                Quad(at, lines[patch.Line], lines[patch.Line + 1], patch.HighA, patch.HighB, patch.LowB, patch.LowA, coat, look);
        }
        Sheet(uprights, Wall, section.FootTop, shoulder, plaster, Vector3.Zero);
        if (section.Room) Sheet(straight, Inner, InTheGround, plan.Height, room, -Outward(new(plan.Middle)));

        void Sweep(Cut[] profile, ClassicTownCoat coat, Func<float, bool> stands)
        {
            for (var line = 0; line + 1 < uprights.Count; line++)
            {
                Upright a = uprights[line], b = uprights[line + 1];
                if (!stands((a.Along + b.Along) / 2)) continue;
                var run = profile[0].Up;
                for (var band = 0; band + 1 < profile.Length; band++)
                {
                    var (one, two) = (profile[band], profile[band + 1]);
                    var next = run + new Vector2(two.Out - one.Out, two.Up - one.Up).Length();
                    ClassicTownCorner At(Upright upright, Cut place, float height) =>
                        new(Point(upright, place.Out + (place.Way.X > .3f ? Hand(upright, place.Up) : 0), place.Up), new(upright.Along + upright.Turn * section.Corner, height));
                    Vector3 Normal(Upright upright, Vector2 way) => (Outward(upright) * way.X + Vector3.Up * way.Y).Normalized();
                    into.Face(At(a, two, next), At(b, two, next), At(b, one, run), At(a, one, run), Normal(a, two.Way), Normal(b, two.Way), Normal(b, one.Way), Normal(a, one.Way), coat);
                    run = next;
                }
            }
        }
        bool Closed(float along) => !openings.Any(opening => opening.Door && along > opening.From && along < opening.To);
        Sweep(section.TopCuts, plaster, _ => true);
        Sweep(section.FootCuts, foot, Closed);

        // Where the wall simply stops, and where the foot makes room for a door.
        void End(float along, float way, Cut[] profile, ClassicTownCoat coat)
        {
            var normal = plan.Line.Way * way;
            for (var band = 0; band + 1 < profile.Length; band++)
            {
                ClassicTownCorner At(float out_, float up) => new(plan.Line.Point(along, up, side * out_), new(out_, up));
                var (one, two) = (profile[band], profile[band + 1]);
                into.Face(At(inside, two.Up), At(two.Out, two.Up), At(one.Out, one.Up), At(inside, one.Up), normal, coat);
            }
        }
        Cut[] whole = [.. section.FootCuts, .. section.TopCuts];
        if (plan.Left == ClassicWallEnd.Free) End(plan.From, -1, whole, plaster);
        if (plan.Right == ClassicWallEnd.Free) End(plan.To, 1, whole, plaster);
        foreach (var door in openings.Where(opening => opening.Door))
        {
            if (door.From > plan.From && door.From < plan.To) End(door.From, 1, section.FootCuts, foot);
            if (door.To > plan.From && door.To < plan.To) End(door.To, -1, section.FootCuts, foot);
        }

        // The thickness of the wall, seen in the opening.
        foreach (var hole in openings.SelectMany(opening => opening.Holes))
        {
            var lines = straight.Where(line => line.Along >= hole.From - .001f && line.Along <= hole.To + .001f).ToArray();
            void Reveal(Upright a, float upA, Upright b, float upB, Vector3 look) =>
                into.Face(new(Inner(a, upA), new(inside, a.Along)), new(Wall(a, upA), new(outside, a.Along)), new(Wall(b, upB), new(outside, b.Along)), new(Inner(b, upB), new(inside, b.Along)), look, new(ClassicTownStuff.Adobe, ClassicTownLie.Loose, Base));
            for (var line = 0; line + 1 < lines.Length; line++)
            {
                Upright a = lines[line], b = lines[line + 1];
                Reveal(a, hole.High(a.Along), b, hole.High(b.Along), Vector3.Down);
                if (hole.Low(hole.Middle) > 0) Reveal(a, hole.Low(a.Along), b, hole.Low(b.Along), Vector3.Up);
            }
            void Jamb(float along, float way)
            {
                if (along < plan.From - .001f || along > plan.To + .001f) return;
                Upright line = new(along);
                Reveal(line, Math.Max(InTheGround, hole.Low(along)), line, hole.High(along), plan.Line.Way * way);
            }
            Jamb(hole.From, 1);
            Jamb(hole.To, -1);
        }
        foreach (var opening in openings.Where(opening => opening.Kind == "corner" ? side > 0 : opening.Middle >= plan.From && opening.Middle < plan.To))
            ClassicMudBrickFrames.Build(opening, plan, side, outside, inside, into);
    }

    // The upright lines on the outside: on round half of every corner, where the next wall takes over.
    private static List<Upright> Uprights(Section section, ClassicWallPlan plan, ClassicWallFeature[] openings)
    {
        float from = plan.Left switch { ClassicWallEnd.Outer => plan.From - section.Outside + section.Corner, ClassicWallEnd.Inner => plan.From + section.Widest + .06f, _ => plan.From };
        float to = plan.Right switch { ClassicWallEnd.Outer => plan.To + section.Outside - section.Corner, ClassicWallEnd.Inner => plan.To - section.Widest - .06f, _ => plan.To };
        // Neighbours reach a hair into one another, so that no light comes through between them.
        const float hair = .012f;
        if (plan.Left == ClassicWallEnd.Straight) from -= hair;
        if (plan.Right == ClassicWallEnd.Straight) to += hair;
        var lines = new List<Upright>();
        if (plan.Left == ClassicWallEnd.Outer) for (var turn = Turns; turn > 0; turn--) lines.Add(new(from, -Half * turn / Turns));
        if (plan.Left == ClassicWallEnd.Inner) lines.Add(new(plan.From, Mitre: 1));
        lines.AddRange(Places(from, to, openings));
        if (plan.Right == ClassicWallEnd.Inner) lines.Add(new(plan.To, Mitre: -1));
        if (plan.Right == ClassicWallEnd.Outer) for (var turn = 1; turn <= Turns; turn++) lines.Add(new(to, Half * turn / Turns));
        return lines;
    }

    // Those inside, where walls meet at a sharp edge.
    private static List<Upright> Straight(Section section, ClassicWallPlan plan, ClassicWallFeature[] openings) => [.. Places(
        plan.From + (plan.Left == ClassicWallEnd.Outer ? -section.Inside : plan.Left == ClassicWallEnd.Inner ? section.Inside : 0),
        plan.To + (plan.Right == ClassicWallEnd.Outer ? section.Inside : plan.Right == ClassicWallEnd.Inner ? -section.Inside : 0), openings)];

    private static IEnumerable<Upright> Places(float from, float to, ClassicWallFeature[] openings) =>
        ClassicWallSkin.Lines(from, to, Step, openings.SelectMany(opening => opening.Holes)).Select(place => new Upright(place));
}
