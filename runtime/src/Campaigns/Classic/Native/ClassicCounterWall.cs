using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The counter of a bar: boards in front, a kick board below, and a worn top with a metal edge that stands out over the guests' knees.</summary>
internal static class ClassicCounterWall
{
    private const float Deep = .52f, Over = .12f, Top = .045f, Kick = .11f, Back = .05f, Board = .19f;

    private static readonly Color Wood = new(.82f, .56f, .40f), Dark = new(.36f, .27f, .22f), Cover = new(.66f, .63f, .50f), Edge = new(.66f, .66f, .62f);

    internal static void Build(ClassicWallPlan plan, ClassicTownMesh into)
    {
        var number = plan.Number * 83;
        ClassicTownCoat wood = new(ClassicTownStuff.Timber, ClassicTownLie.Loose, Wood), dark = wood with { Tint = Dark },
            cover = new(ClassicTownStuff.Panel, ClassicTownLie.Loose, Cover), edge = new(ClassicTownStuff.Panel, ClassicTownLie.Loose, Edge);
        void Box(float from, float to, float low, float high, float back, float front, ClassicTownCoat coat, bool upright = false)
        {
            Vector3 middle = plan.Line.Point((from + to) / 2, (low + high) / 2, (back + front) / 2), along = plan.Line.Way * ((to - from) / 2), up = Vector3.Up * ((high - low) / 2), out_ = plan.Line.Front * ((front - back) / 2);
            into.Block(middle, upright ? up : along, upright ? along : up, out_, coat, number++);
        }
        // At a corner the tops of both counters lie on one another; one of them a hair higher.
        var high = plan.Height + (plan.Line.AlongX ? 0 : .002f);
        float Reach(ClassicWallEnd end) => end switch { ClassicWallEnd.Outer or ClassicWallEnd.Free => Over, ClassicWallEnd.Inner => -Over, _ => 0 };
        float from = plan.From - Reach(plan.Left), to = plan.To + Reach(plan.Right);
        Box(plan.From, plan.To, 0, Kick, -Deep, -Back, dark);
        Box(plan.From, plan.To, Kick, high - Top, -Deep, -.02f, dark);
        var boards = Math.Max(1, (int)MathF.Round(plan.Length / Board));
        for (var board = 0; board < boards; board++)
        {
            float left = Mathf.Lerp(plan.From, plan.To, board / (float)boards), right = Mathf.Lerp(plan.From, plan.To, (board + 1f) / boards);
            Box(left + .003f, right - .003f, Kick, high - Top - .10f, -.02f, .002f * (board % 2), wood with { Tint = Wood * (.9f + .2f * plan.Dice(700 + board)) }, upright: true);
        }
        Box(plan.From, plan.To, high - Top - .10f, high - Top, -.02f, .012f, dark);
        Box(from, to, high - Top, high, -Deep - .03f, Over, cover);
        Box(from, to, high - Top - .006f, high + .004f, Over, Over + .012f, edge);
        if (plan.Left is ClassicWallEnd.Free or ClassicWallEnd.Outer) Box(from - .012f, from, high - Top - .006f, high + .004f, -Deep - .03f, Over + .012f, edge);
        if (plan.Right is ClassicWallEnd.Free or ClassicWallEnd.Outer) Box(to, to + .012f, high - Top - .006f, high + .004f, -Deep - .03f, Over + .012f, edge);
    }
}
