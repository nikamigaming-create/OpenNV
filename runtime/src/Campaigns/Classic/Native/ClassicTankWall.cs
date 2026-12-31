using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The round water tanks. The original cut one into ten slices; the slice nearest to the viewer carries all of it here.</summary>
internal static class ClassicTankWall
{
    private const float Radius = 3.5f, Foot = .30f, Rim = .10f, Sunk = .14f, InTheGround = -.03f;
    private const int Sides = 64, Seams = 12;

    // From the point of the ring nearest to the viewer of the original to the middle of it.
    private static readonly Vector3 Inward = new Vector3(16, 0, -27.7f).Normalized();

    internal static void Build(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        if (plan.Openings.FirstOrDefault()?.Shape is not { Kind: "tank" } shape) return;
        ClassicTownCoat steel = new(ClassicTownStuff.Steel, ClassicTownLie.Loose, wall.Paint), pale = steel with { Tint = wall.Paint * 1.35f }, water = steel with { Tint = wall.Paint * .3f };
        var middle = plan.Line.Point(shape.Middle, 0, 0) + Inward * Radius;
        var number = plan.Number * 89;
        void Ring(float low, float high, float below, float above, ClassicTownCoat coat) =>
            into.Log(middle + Vector3.Up * low, middle + Vector3.Up * high, below, above, coat, number++, Sides);
        Ring(InTheGround, Foot, Radius + .05f, Radius + .05f, steel);
        Ring(Foot, Foot + .09f, Radius + .09f, Radius + .03f, pale);
        Ring(Foot, plan.Height - Sunk, Radius, Radius, water);
        // The rim is a wall of its own, so that one looks down upon the water and not upon a lid.
        for (var side = 0; side < Sides; side++)
        {
            Vector3 one = Out(side, Sides), two = Out(side + 1, Sides), across = (one + two) / 2, way = (two - one) / 2;
            into.Block(middle + across * (Radius - .03f) + Vector3.Up * ((Foot + plan.Height) / 2), way * (Radius + .03f), Vector3.Up * ((plan.Height - Foot) / 2), across.Normalized() * .05f, steel, plan.Number * 89, ends: false);
            into.Block(middle + across * (Radius - .02f) + Vector3.Up * (plan.Height - Rim / 2), way * (Radius + .06f), Vector3.Up * (Rim / 2), across.Normalized() * .08f, pale, plan.Number * 89, ends: false);
        }
        for (var seam = 0; seam < Seams; seam++)
        {
            var out_ = Out(seam, Seams);
            into.Block(middle + out_ * (Radius + .025f) + Vector3.Up * ((Foot + plan.Height) / 2), out_.Cross(Vector3.Up) * .045f, Vector3.Up * ((plan.Height - Foot) / 2 - .02f), out_ * .02f, pale, number++);
        }
    }

    private static Vector3 Out(int part, int parts) => Vector3.Right.Rotated(Vector3.Up, part * Mathf.Tau / parts);
}
