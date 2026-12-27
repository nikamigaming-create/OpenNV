using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicCanvasProbe
{
    internal static void Run()
    {
        var roof = new ClassicCanvasCover();
        Vector3 a = new(-1, 2, -.5f), b = new(-1, 2, 1), c = new(1, 3, 1), d = new(1, 2, -.5f);
        roof.Add(a, b, c);
        roof.Add(a, c, d);
        roof.Add(a, a, c);
        if (roof.Under(new(0, .25f)) is not { } h || Math.Abs(h - 2.5f) > 1e-5f ||
            roof.Under(new(0, -1)) != null ||
            roof.Tie(new(.3f, 0, -1), Vector3.Back) is not { } tie ||
            tie.X != .3f || tie.Z < -.5f || tie.Y is < 2 or > 3 ||
            roof.Tie(new(.3f, 0, -2.8f), Vector3.Back) != null ||
            roof.Tie(new(.3f, 0, -1), Vector3.Right) != null)
            throw new InvalidDataException("A canopy tied to empty space, reached across a passage or lost its triangle slope.");
        var foot = new Vector3(.3f, 0, -1);
        var mid = ClassicCanvasCover.Draped(foot, tie, Vector3.Back, .5f);
        if (ClassicCanvasCover.Draped(foot, tie, Vector3.Back, 0) != tie ||
            ClassicCanvasCover.Draped(foot, tie, Vector3.Back, 1).Y != foot.Y ||
            !mid.IsFinite() || mid.X != foot.X || mid == foot.Lerp(tie, .5f))
            throw new InvalidDataException("A cloth lost its fastening or its fullness.");
        Console.WriteLine("OPENNV_CLASSIC_CANVAS_PASS diagonal=true edge=true remote=false fold=true");
    }
}
