using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The carved posts of the old tiled houses. A post stands where the walls of a corner meet, or in the middle of a
/// straight wall, and looks the same from all four sides: whatever is not seen is within the walls. Only a face and
/// the man with the globe look one way, out from their corner.
/// </summary>
internal static partial class ClassicCarvedPost
{
    private const float Half = .27f, Tall = 2.50f, InTheGround = -.03f, Foot = .42f, Proud = .035f;

    private static readonly Color Stone = new(.07f, .07f, .08f), Worn = new(.11f, .11f, .12f), Bronze = new(.40f, .18f, .07f), Pale = new(.40f, .28f, .18f), Glass = new(.05f, .05f, .06f);

    private static readonly Dictionary<string, Action<Carving>> Kinds = new()
    {
        ["idol"] = Idol,
        ["fan"] = Fan,
        ["eye"] = Eye,
        ["bound"] = Bound,
        ["slats"] = Slats,
        ["banded"] = Banded,
        ["ribbed"] = Ribbed,
        ["lamp"] = Lamp,
        ["drum"] = Drum,
        ["pier"] = Pier,
        ["face wn"] = into => Face(into, new(-1, 0, 1)),
        ["face en"] = into => Face(into, new(1, 0, 1)),
        ["face ws"] = into => Face(into, new(-1, 0, -1)),
        ["atlas wn"] = into => Atlas(into, new(-1, 0, 1)),
        ["atlas en"] = into => Atlas(into, new(1, 0, 1)),
        ["atlas ws"] = into => Atlas(into, new(-1, 0, -1))
    };

    private sealed class Carving(ClassicTownMesh into)
    {
        private int _number = 7;

        internal static readonly ClassicTownCoat Stone = Coat(ClassicTownStuff.Ashlar, ClassicCarvedPost.Stone), Worn = Coat(ClassicTownStuff.Ashlar, ClassicCarvedPost.Worn),
            Bronze = Coat(ClassicTownStuff.Panel, ClassicCarvedPost.Bronze), Pale = Coat(ClassicTownStuff.Panel, ClassicCarvedPost.Pale), Glass = Coat(ClassicTownStuff.Panel, ClassicCarvedPost.Glass);

        internal void Box(Vector3 middle, Vector3 half, ClassicTownCoat coat) => into.Dressed(middle, Vector3.Right * half.X, Vector3.Up * half.Y, Vector3.Back * half.Z, coat, _number++);

        internal void Post(float low, float high, float half, ClassicTownCoat coat) => Box(new(0, (low + high) / 2, 0), new(half, (high - low) / 2, half), coat);

        internal void Round(float low, float high, float thick, float thin, ClassicTownCoat coat, int sides = 18) => Rod(new(0, low, 0), new(0, high, 0), thick, thin, coat, sides);

        internal void Rod(Vector3 from, Vector3 to, float thick, float thin, ClassicTownCoat coat, int sides = 10) => into.Log(from, to, thick, thin, coat, _number++, sides);

        /// <summary>A closed shape given by where it is at every turn round it and every step from its foot to its crown, both from 0 to 1.</summary>
        internal void Shape(Func<float, float, Vector3> at, int round, int up, ClassicTownCoat coat)
        {
            const float near = .004f;
            Vector3 Out(float turn, float high)
            {
                high = Math.Clamp(high, .02f, .98f);
                return (at(turn + near, high) - at(turn - near, high)).Cross(at(turn, high + near) - at(turn, high - near)).Normalized();
            }
            ClassicTownCorner Spot(float turn, float high) => new(at(turn, high), new(turn * 1.2f, high));
            for (var step = 0; step < round; step++)
                for (var row = 0; row < up; row++)
                {
                    float a = step / (float)round, b = (step + 1f) / round, low = row / (float)up, high = (row + 1f) / up;
                    into.Face(Spot(a, high), Spot(b, high), Spot(b, low), Spot(a, low), Out(a, high), Out(b, high), Out(b, low), Out(a, low), coat);
                }
        }

        internal void Ball(Vector3 middle, float radius, ClassicTownCoat coat, int round = 20) =>
            Shape((turn, high) => middle + new Vector3(MathF.Sin(MathF.PI * high) * MathF.Sin(MathF.Tau * turn), -MathF.Cos(MathF.PI * high), MathF.Sin(MathF.PI * high) * MathF.Cos(MathF.Tau * turn)) * radius, round, round / 2, coat);

        /// <summary>A bead round the post: thin, thick, thin again.</summary>
        internal void Ring(float up, float radius, float high, ClassicTownCoat coat)
        {
            Round(up - high, up, radius - high * .6f, radius, coat);
            Round(up, up + high, radius, radius - high * .6f, coat);
        }

        /// <summary>The same on all four sides: what is given stands before the side that looks along the first way, with the second to its right.</summary>
        internal static void Sides(Action<Vector3, Vector3> carve)
        {
            foreach (var out_ in new[] { Vector3.Back, Vector3.Right, Vector3.Forward, Vector3.Left }) carve(out_, Vector3.Up.Cross(out_));
        }

        /// <summary>A knob on a flat side.</summary>
        internal void Knob(Vector3 at, Vector3 out_, float radius, ClassicTownCoat coat)
        {
            Rod(at, at + out_ * radius * .45f, radius, radius * .85f, coat, 14);
            Rod(at + out_ * radius * .45f, at + out_ * radius * .75f, radius * .85f, radius * .35f, coat, 14);
        }
    }

    internal static bool Knows(string kind) => Kinds.ContainsKey(kind);

    internal static Mesh Build(string kind, Material surface)
    {
        var mesh = new ClassicTownMesh();
        Kinds[kind](new(mesh));
        return mesh.Close(surface);
    }

    // A squared post on a block, with a bronze eye under the cap and a knob between two bullets at the foot.
    private static void Eye(Carving into)
    {
        const float eye = .15f, up = 1.98f;
        into.Post(InTheGround, Foot, Half + .05f, Carving.Stone);
        into.Post(Foot, Tall - .12f, Half - .02f, Carving.Stone);
        into.Post(Tall - .14f, Tall + .02f, Half + .03f, Carving.Worn);
        Carving.Sides((out_, right) =>
        {
            Vector3 At(float along, float high, float before) => right * along + Vector3.Up * high + out_ * before;
            var face = Half - .02f;
            into.Rod(At(0, up, face), At(0, up, face + .08f), eye * 1.12f, eye, Carving.Bronze, 18);
            into.Rod(At(0, up, face + .08f), At(0, up, face + .10f), eye * .66f, eye * .60f, Carving.Glass, 18);
            foreach (var hand in new[] { -1, 1 })
            {
                into.Rod(At(hand * eye, up + .05f, face), At(hand * (Half + .02f), up + .15f, face - .02f), .035f, .012f, Carving.Bronze);
                into.Rod(At(hand * .11f, Foot, face), At(hand * .11f, Foot + .13f, face), .060f, .055f, Carving.Pale);
                into.Rod(At(hand * .11f, Foot + .13f, face), At(hand * .11f, Foot + .25f, face), .055f, .012f, Carving.Pale);
            }
            into.Knob(At(0, .20f, Half + .05f), out_, .085f, Carving.Pale);
        });
    }

    // Fluting between two borders, a bronze fan over it, and a claw round a bright stone at the foot.
    private static void Fan(Carving into)
    {
        const int blades = 9;
        const float low = 1.62f, reach = .34f;
        into.Post(InTheGround, .20f, Half + .03f, Carving.Worn);
        into.Post(.20f, Tall - .16f, Half - .02f, Carving.Stone);
        into.Post(Tall - .18f, Tall + .01f, Half + .02f, Carving.Stone);
        Carving.Sides((out_, right) =>
        {
            Vector3 At(float along, float high, float before) => right * along + Vector3.Up * high + out_ * before;
            var face = Half - .02f;
            foreach (var hand in new[] { -1, 1 }) into.Rod(At(hand * .22f, .22f, face), At(hand * .22f, Tall - .18f, face), .030f, .030f, Carving.Worn);
            foreach (var flute in new[] { -.10f, 0, .10f }) into.Rod(At(flute, .52f, face), At(flute, low, face), .034f, .034f, Carving.Worn);
            for (var blade = 0; blade < blades; blade++)
            {
                var turn = MathF.PI * (blade + .5f) / blades;
                Vector2 way = new(MathF.Cos(turn), MathF.Sin(turn));
                into.Rod(At(way.X * .05f, low + way.Y * .05f, face + .02f), At(way.X * .21f, low + way.Y * reach, face + .07f), .018f, .044f, Carving.Bronze, 7);
            }
            into.Knob(At(0, low + .03f, face), out_, .075f, Carving.Bronze);
            foreach (var claw in new[] { -.10f, -.035f, .035f, .10f }) into.Rod(At(claw * 1.2f, .50f, face), At(claw * .8f, .30f, face + .05f), .026f, .014f, Carving.Bronze, 7);
            into.Knob(At(0, .30f, face + .02f), out_, .055f, Carving.Pale);
        });
    }

    // A round column of rings with a long carved shell on each side, ribs folded round it.
    private static void Idol(Carving into)
    {
        const float shell = .115f, middle = 1.22f, half = .38f;
        const int rows = 6;
        into.Round(InTheGround, .20f, Half + .09f, Half + .07f, Carving.Stone);
        into.Ring(.27f, Half + .05f, .07f, Carving.Bronze);
        into.Round(.20f, Tall, Half - .01f, Half - .01f, Carving.Stone);
        foreach (var up in new[] { .42f, 1.92f, 2.08f, 2.24f }) into.Ring(up, Half + .03f, .055f, Carving.Worn);
        into.Round(Tall - .10f, Tall + .02f, Half + .02f, Half - .03f, Carving.Worn);
        Carving.Sides((out_, right) =>
        {
            Vector3 At(float along, float high, float before) => right * along + Vector3.Up * high + out_ * before;
            var face = Half - .05f;
            float Wide(int row) => shell * MathF.Sin(MathF.PI * (row + .25f) / (rows + .5f));
            for (var row = 0; row < rows; row++)
                into.Rod(At(0, middle - half + 2 * half * row / rows, face), At(0, middle - half + 2 * half * (row + 1) / rows, face), Wide(row), Wide(row + 1), Carving.Worn, 12);
            into.Knob(At(0, middle + half + .05f, face + .02f), out_, .06f, Carving.Worn);
            into.Knob(At(0, middle - half - .05f, face + .02f), out_, .05f, Carving.Worn);
            foreach (var hand in new[] { -1, 1 })
                for (var rib = 0; rib < 4; rib++)
                    into.Rod(At(hand * .23f, middle + .27f - rib * .17f, face - .10f), At(hand * .10f, middle + .20f - rib * .17f, face + .06f), .026f, .012f, Carving.Bronze, 7);
        });
    }

    // Stone like a bundle of roots, tied in the middle, on a swollen foot.
    private static void Bound(Carving into)
    {
        const int roots = 9;
        into.Round(InTheGround, .16f, Half + .11f, Half + .10f, Carving.Stone);
        into.Round(.16f, .34f, Half + .10f, Half - .04f, Carving.Worn);
        into.Round(.30f, Tall - .30f, Half - .07f, Half - .07f, Carving.Stone);
        for (var root = 0; root < roots; root++)
        {
            float turn = MathF.Tau * root / roots, twist = turn + .55f;
            Vector3 At(float angle, float up, float out_) => new(MathF.Cos(angle) * out_, up, MathF.Sin(angle) * out_);
            into.Rod(At(turn, .34f, Half - .05f), At((turn + twist) / 2, 1.22f, Half - .09f), .070f, .050f, Carving.Stone, 8);
            into.Rod(At((turn + twist) / 2, 1.22f, Half - .09f), At(twist, 2.05f + .12f * (root % 3), Half - .01f), .050f, .035f, Carving.Stone, 8);
        }
        foreach (var up in new[] { 1.08f, 1.22f, 1.36f }) into.Ring(up, Half + .01f, .035f, Carving.Worn);
        into.Ring(Tall - .30f, Half + .01f, .06f, Carving.Worn);
        into.Round(Tall - .22f, Tall + .02f, Half + .01f, Half + .03f, Carving.Worn);
    }

    // A tower in steps with a ball at its foot; above it three rows of bronze slats, leaning out.
    private static void Slats(Carving into)
    {
        const float row = .27f, lowest = 1.52f;
        into.Post(InTheGround, .10f, Half + .09f, Carving.Worn);
        into.Post(.10f, .48f, Half + .05f, Carving.Stone);
        into.Post(.48f, Tall, Half - .05f, Carving.Stone);
        Carving.Sides((out_, right) =>
        {
            Vector3 At(float along, float high, float before) => right * along + Vector3.Up * high + out_ * before;
            into.Knob(At(0, .28f, Half + .05f), out_, .12f, Carving.Pale);
            foreach (var hand in new[] { -1, 1 })
                foreach (var (high, wide) in new[] { (.66f, .065f), (.82f, .045f), (.98f, .022f) })
                    into.Box(At(hand * (Half - .05f), (.46f + high) / 2, Half - .04f), new(wide, (high - .46f) / 2, wide), Carving.Worn);
            for (var step = 0; step < 3; step++)
                foreach (var slat in new[] { -.165f, -.055f, .055f, .165f })
                    into.Rod(At(slat, lowest + step * row, Half - .05f), At(slat, lowest + (step + .82f) * row, Half + .03f), .052f, .056f, Carving.Pale, 8);
        });
        for (var step = 0; step <= 3; step++) into.Post(lowest + step * row - .035f, lowest + step * row + .015f, Half + .04f, Carving.Stone);
    }

    // Slim shafts standing round a core, held by copper bands.
    private static void Banded(Carving into)
    {
        const int shafts = 12, bands = 5;
        Shafts(into, shafts, Half - .05f, .058f);
        for (var band = 0; band < bands; band++) into.Ring(.10f + band * (Tall - .30f) / (bands - 1), Half + Proud, .030f, Carving.Bronze);
        into.Round(Tall - .08f, Tall + .01f, Half + .02f, Half, Carving.Worn);
    }

    // Slim shafts, and beside them on every side a panel of gold behind small bars.
    private static void Ribbed(Carving into)
    {
        const int bars = 6;
        const float low = .16f, high = Tall - .20f;
        Shafts(into, 14, Half - .04f, .050f);
        Carving.Sides((out_, right) =>
        {
            Vector3 At(float along, float up, float before) => right * along + Vector3.Up * up + out_ * before;
            foreach (var hand in new[] { -1, 1 })
            {
                Vector3 wide = (right.Abs() * .09f) + (out_.Abs() * .02f);
                into.Box(At(hand * .40f, (low + high) / 2, .225f), wide + Vector3.Up * ((high - low) / 2), Carving.Pale);
                for (var bar = 0; bar <= bars; bar++) into.Rod(At(hand * .30f, low + bar * (high - low) / bars, .25f), At(hand * .50f, low + bar * (high - low) / bars, .25f), .018f, .018f, Carving.Stone, 6);
            }
        });
        into.Round(Tall - .08f, Tall + .01f, Half + .01f, Half - .01f, Carving.Worn);
    }

    private static void Shafts(Carving into, int count, float out_, float thick)
    {
        into.Round(InTheGround, Tall, out_, out_, Carving.Stone);
        for (var shaft = 0; shaft < count; shaft++)
        {
            var turn = MathF.Tau * shaft / count;
            Vector3 at = new(MathF.Cos(turn) * out_, 0, MathF.Sin(turn) * out_);
            into.Rod(at + Vector3.Up * InTheGround, at + Vector3.Up * Tall, thick, thick, Carving.Worn, 8);
        }
    }

    private static ClassicTownCoat Coat(ClassicTownStuff stuff, Color tint) => new(stuff, ClassicTownLie.Loose, tint);
}
