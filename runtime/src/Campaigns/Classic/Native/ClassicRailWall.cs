using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What one looks through: steel railings of welded tube, and field fences of split logs.</summary>
internal static class ClassicRailWall
{
    private const float InTheGround = -.3f;

    /// <summary>Tubes that go on in one line, and at every end bend down into a post with a foot plate.</summary>
    internal static void Tubes(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        const float tube = .024f, post = .030f, plate = .075f;
        var steel = new ClassicTownCoat(ClassicTownStuff.Steel, ClassicTownLie.Loose, wall.Paint);
        var number = plan.Number * 67;
        float[] rails = [plan.Height * .36f, plan.Height * .68f, plan.Height];
        Vector3 At(float along, float up) => plan.Line.Point(along, up, 0);
        foreach (var up in rails) into.Log(At(plan.From, up), At(plan.To, up), tube, tube, steel, number++, 9);
        foreach (var along in Posts(plan))
        {
            into.Log(At(along, 0), At(along, plan.Height), post, post, steel, number++, 10);
            into.Dome(At(along, plan.Height), post, steel, number++);
            into.Log(At(along, 0), At(along, .02f), plate, plate, steel, number++, 12);
            into.Log(At(along, .02f), At(along, .10f), post * 1.5f, post * 1.2f, steel, number++, 10);
        }
    }

    /// <summary>Split logs let into posts. No log is quite straight, and none lies quite level.</summary>
    internal static void Logs(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        const float rail = .05f, post = .085f, above = .14f;
        var wood = new ClassicTownCoat(ClassicTownStuff.Timber, ClassicTownLie.Loose, wall.Paint);
        var number = plan.Number * 71;
        var top = plan.Height - above;
        // Where two stretches meet, both have to hold the log equally high, so its sway comes from the place.
        float Sway(float along, int log) => .035f * MathF.Sin((plan.World + along) * 1.9f + log * 2.4f);
        foreach (var (up, log) in new[] { (top * .30f, 0), (top * .64f, 1), (top, 2) })
        {
            var parts = Math.Max(1, (int)MathF.Round((plan.To - plan.From) / .5f));
            for (var part = 0; part < parts; part++)
            {
                float from = Mathf.Lerp(plan.From, plan.To, part / (float)parts), to = Mathf.Lerp(plan.From, plan.To, (part + 1f) / parts);
                into.Log(plan.Line.Point(from, up + Sway(from, log), Sway(from, log + 3) * .5f), plan.Line.Point(to, up + Sway(to, log), Sway(to, log + 3) * .5f), rail, rail, wood, number++, 7);
            }
        }
        foreach (var along in Posts(plan))
        {
            float lean = (plan.Dice(600) - .5f) * .07f, high = plan.Height + (plan.Dice(601) - .5f) * .12f;
            into.Log(plan.Line.Point(along, InTheGround, 0), plan.Line.Point(along + lean, high, lean * .6f), post, post * .84f, wood, number++, 9);
        }
    }

    // A post at each end that does not go on, and one where the picture shows it.
    private static IEnumerable<float> Posts(ClassicWallPlan plan)
    {
        if (plan.Left != ClassicWallEnd.Straight) yield return plan.From;
        if (plan.Right != ClassicWallEnd.Straight) yield return plan.To;
        foreach (var opening in plan.Openings.Where(opening => opening.Shape is { } post && post.Middle >= plan.From && post.Middle < plan.To)) yield return opening.Shape!.Middle;
    }
}
