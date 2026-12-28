using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The screens that part the rooms of Shady Sands: dyed hides laced into a frame of poles, two one above the other.</summary>
internal static class ClassicScreenWall
{
    private const float Pole = .032f, Post = .046f, Low = .07f, Between = .95f, PostAbove = .10f, Sag = .02f, Lace = .24f;
    private static readonly Color Bark = new(.82f, .66f, .52f), Ochre = new(1.18f, .74f, .36f), Red = new(1.0f, .46f, .40f), Grey = new(.86f, .86f, .90f), Thong = new(.55f, .42f, .32f);

    internal static void Build(ClassicWallPlan plan, ClassicTownMesh into)
    {
        var wood = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, Bark);
        var number = plan.Number * 61;
        var top = plan.Height - Pole;
        Vector3 At(float along, float up, float out_ = 0) => plan.Line.Point(along, up, out_);
        foreach (var up in new[] { Low, Between, top })
            into.Log(At(plan.From, up + .008f * (plan.Dice(500) - .5f)), At(plan.To, up), Pole, Pole * .92f, wood, number++, 7);
        if (plan.Left != ClassicWallEnd.Straight) into.Log(At(plan.From, -.05f), At(plan.From, plan.Height + PostAbove), Post, Post * .86f, wood, number++, 8);
        if (plan.Right != ClassicWallEnd.Straight) into.Log(At(plan.To, -.05f), At(plan.To, plan.Height + PostAbove), Post, Post * .86f, wood, number++, 8);

        var (above, below) = plan.Line.AlongX ? (Ochre, Red) : (Red, Grey);
        Hide(Low, Between, below);
        Hide(Between, top, above);

        // Stretched from pole to pole, a little slack in the middle, and laced over the poles.
        void Hide(float low, float high, Color tint)
        {
            const int rows = 4;
            var columns = Math.Max(1, (int)MathF.Ceiling((plan.To - plan.From) / .3f));
            var coat = new ClassicTownCoat(ClassicTownStuff.Hide, plan.Line.Lie, tint);
            float Slack(float along, float up) => Sag * MathF.Sin(MathF.PI * (up - low) / (high - low)) * MathF.Sin((plan.World + along) * 3.7f + low * 5);
            foreach (var side in new[] { -1, 1 })
                for (var column = 0; column < columns; column++)
                    for (var row = 0; row < rows; row++)
                    {
                        float from = Mathf.Lerp(plan.From, plan.To, column / (float)columns), to = Mathf.Lerp(plan.From, plan.To, (column + 1f) / columns);
                        float under = Mathf.Lerp(low, high, row / (float)rows), over = Mathf.Lerp(low, high, (row + 1f) / rows);
                        ClassicTownCorner Spot(float along, float up) => new(At(along, up, side * .004f + Slack(along, up)), new(along, up));
                        into.Face(Spot(from, over), Spot(to, over), Spot(to, under), Spot(from, under), plan.Line.Front * side, coat);
                    }
            var lace = new ClassicTownCoat(ClassicTownStuff.Hide, ClassicTownLie.Loose, Thong);
            for (var along = plan.From + Lace / 2; along < plan.To; along += Lace)
                foreach (var (pole, inward) in new[] { (low, 1), (high, -1) })
                    foreach (var side in new[] { -1, 1 })
                        into.Log(At(along, pole + inward * .075f, side * .006f), At(along + .03f, pole + inward * .01f, side * (Pole + .004f)), .007f, .007f, lace, number++, 4);
        }
    }
}
