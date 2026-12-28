using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Those of the carved posts that are more than a post: the face with its crest, the man who carries the globe, and the lamps.</summary>
internal static partial class ClassicCarvedPost
{
    private static readonly ClassicTownCoat Flesh = Coat(ClassicTownStuff.Lime, new(.42f, .37f, .30f)), Milk = Coat(ClassicTownStuff.Lime, new(.80f, .70f, .58f));

    // A face as tall as a man, a crest of bronze from its brow to its neck, and bronze running down from its chin.
    private static void Face(Carving into, Vector3 outward)
    {
        const float middle = 1.68f, wide = .30f, tall = .56f, deep = .33f, before = .14f;
        const int plumes = 13, drops = 5;
        Vector3 ahead = outward.Normalized(), right = Vector3.Up.Cross(ahead);
        Vector3 At(float along, float up, float out_) => right * along + Vector3.Up * up + ahead * (before + out_);
        into.Post(InTheGround, .30f, Half + .04f, Carving.Stone);
        into.Post(.30f, Tall, Half - .06f, Carving.Stone);

        static float Bump(float across, float up, float atAcross, float atUp, float wide, float high) =>
            MathF.Exp(-MathF.Pow((across - atAcross) / wide, 2) - MathF.Pow((up - atUp) / high, 2));
        into.Shape((turn, high) =>
        {
            float angle = MathF.Tau * (turn - .5f), up = -MathF.Cos(MathF.PI * high), round = MathF.Sin(MathF.PI * high), side = MathF.Abs(angle);
            var jaw = up < -.1f ? 1 - .34f * MathF.Pow((-up - .1f) / .9f, 1.4f) : 1;
            var carved = .13f * Bump(side, up, 0, -.10f, .13f, .17f) + .06f * Bump(side, up, 0, .14f, .10f, .16f)                    // nose
                + .06f * Bump(side, up, .34f, .27f, .34f, .07f) - .08f * Bump(side, up, .42f, .10f, .20f, .10f)                       // brow and socket
                + .025f * Bump(side, up, .42f, .10f, .10f, .05f) + .05f * Bump(side, up, .62f, -.10f, .22f, .16f)                     // eye and cheek
                + .05f * Bump(side, up, 0, -.38f, .24f, .055f) - .06f * Bump(side, up, 0, -.46f, .28f, .028f) + .05f * Bump(side, up, 0, -.54f, .20f, .05f)
                + .07f * Bump(side, up, 0, -.76f, .24f, .10f);                                                                       // lips and chin
            return At(MathF.Sin(angle) * round * wide * jaw, middle + up * tall, MathF.Cos(angle) * round * deep * jaw + carved);
        }, 56, 48, Carving.Worn);

        // The crest lies in the plane that parts the face, from the brow over the crown to the neck.
        for (var plume = 0; plume < plumes; plume++)
        {
            var turn = Mathf.Lerp(.42f, 2.9f, plume / (plumes - 1f));
            float out_ = MathF.Cos(turn), up = MathF.Sin(turn);
            into.Rod(At(0, middle + up * tall * .97f, out_ * deep * .97f), At(0, middle + up * (tall + .10f), out_ * (deep + .10f)), .050f, .034f, Carving.Pale, 8);
        }
        for (var drop = 0; drop < drops; drop++)
        {
            float along = (drop - (drops - 1) / 2f) * .085f, end = .42f + .13f * (drop * 7 % 3);
            into.Rod(At(along, 1.32f, .10f), At(along, end, .10f), .032f, .016f, Carving.Bronze, 8);
        }
    }

    // One knee bent, both arms up, and the whole world on his neck.
    private static void Atlas(Carving into, Vector3 outward)
    {
        const float before = .20f;
        Vector3 ahead = outward.Normalized(), right = Vector3.Up.Cross(ahead);
        Vector3 At(float along, float up, float out_) => right * along + Vector3.Up * up + ahead * (before + out_);
        into.Post(InTheGround, Tall, Half - .08f, Carving.Stone);
        into.Round(InTheGround, .30f, Half + .16f, Half + .13f, Carving.Stone, 22);
        into.Ring(.32f, Half + .11f, .05f, Carving.Bronze);
        into.Ball(At(0, 1.90f, .16f), .37f, Milk, 28);
        // Trunk, neck and head, bent forward.
        into.Rod(At(0, .92f, .08f), At(0, 1.12f, .12f), .135f, .115f, Flesh, 12);
        into.Rod(At(0, 1.10f, .12f), At(0, 1.40f, .16f), .115f, .175f, Flesh, 12);
        into.Ball(At(0, 1.40f, .16f), .165f, Flesh, 14);
        into.Ball(At(0, 1.46f, .36f), .095f, Flesh, 14);
        foreach (var hand in new[] { -1, 1 })
        {
            Limb(into, [At(hand * .17f, 1.40f, .17f), At(hand * .37f, 1.42f, .27f), At(hand * .28f, 1.72f, .32f)], [.070f, .055f, .040f]);
            // The knee on his right is the one he kneels on.
            Vector3[] leg = hand > 0 ? [At(.08f, .92f, .08f), At(.16f, .96f, .46f), At(.13f, .38f, .36f), At(.13f, .36f, .50f)] : [At(-.08f, .92f, .08f), At(-.15f, .50f, .34f), At(-.13f, .40f, -.02f), At(-.13f, .36f, -.06f)];
            Limb(into, leg, [.100f, .075f, .045f, .035f]);
        }
    }

    // A limb goes from joint to joint, and every joint is round.
    private static void Limb(Carving into, Vector3[] joints, float[] thick)
    {
        for (var joint = 0; joint + 1 < joints.Length; joint++)
        {
            into.Rod(joints[joint], joints[joint + 1], thick[joint], thick[joint + 1], Flesh, 10);
            into.Ball(joints[joint + 1], thick[joint + 1] * 1.05f, Flesh, 10);
        }
    }

    // Two drums of milk glass between iron plates, bolted through, and a vent in the pipe above.
    private static void Lamp(Carving into)
    {
        const float plate = .39f, glass = .27f;
        const int bolts = 6;
        into.Post(InTheGround, Tall, .16f, Carving.Stone);
        foreach (var (low, high) in new[] { (InTheGround, .18f), (.26f, .42f), (.86f, 1.06f), (1.66f, 1.80f) })
        {
            into.Round(low, high - .03f, plate, plate, Carving.Stone, 24);
            into.Round(high - .03f, high, plate, plate - .04f, Carving.Worn, 24);
        }
        into.Round(.18f, .26f, glass + .04f, glass + .04f, Carving.Bronze, 24);
        into.Round(.42f, .86f, glass, glass, Milk, 24);
        into.Round(1.06f, 1.66f, glass, glass, Milk, 24);
        for (var bolt = 0; bolt < bolts; bolt++)
        {
            var turn = MathF.Tau * (bolt + .5f) / bolts;
            Vector3 at = new(MathF.Cos(turn) * (plate - .05f), 0, MathF.Sin(turn) * (plate - .05f));
            into.Rod(at + Vector3.Up * .42f, at + Vector3.Up * .86f, .034f, .034f, Carving.Bronze, 8);
            into.Rod(at + Vector3.Up * 1.06f, at + Vector3.Up * 1.14f, .045f, .040f, Carving.Bronze, 8);
        }
        into.Round(1.80f, Tall + .02f, .21f, .21f, Carving.Stone);
        Carving.Sides((out_, right) =>
        {
            into.Rod(out_ * .16f + Vector3.Up * 2.14f, out_ * .32f + Vector3.Up * 2.14f, .17f, .17f, Carving.Stone, 18);
            for (var bar = -2; bar <= 2; bar++)
            {
                var half = MathF.Sqrt(.13f * .13f - bar * bar * .05f * .05f);
                into.Rod(out_ * .325f + right * half + Vector3.Up * (2.14f + bar * .05f), out_ * .325f - right * half + Vector3.Up * (2.14f + bar * .05f), .014f, .014f, Carving.Pale, 6);
            }
        });
    }

    // A plain round corner on a wide foot.
    private static void Drum(Carving into)
    {
        into.Round(InTheGround, .30f, Half + .17f, Half + .15f, Carving.Stone, 24);
        into.Round(.30f, .46f, Half + .15f, Half + .03f, Carving.Worn, 24);
        into.Round(.46f, Tall, Half + .02f, Half + .02f, Carving.Stone, 24);
        into.Round(Tall - .16f, Tall + .02f, Half + .05f, Half + .05f, Carving.Worn, 24);
    }

    // A squared pier on a broad foot, two flutes on every side.
    private static void Pier(Carving into)
    {
        into.Post(InTheGround, .26f, Half + .13f, Carving.Worn);
        into.Post(.26f, .40f, Half + .06f, Carving.Stone);
        into.Post(.40f, Tall + .01f, Half, Carving.Stone);
        Carving.Sides((out_, right) =>
        {
            foreach (var hand in new[] { -1, 1 }) into.Rod(out_ * Half + right * hand * .12f + Vector3.Up * .40f, out_ * Half + right * hand * .12f + Vector3.Up * (Tall - .14f), .045f, .045f, Carving.Worn);
        });
    }
}
