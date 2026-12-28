using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;
using TacticsFabric = OpenNV.Runtime.Campaigns.Tactics.Scenery.TacticsFabric;

internal static class TacticsSceneryProbe
{
    internal static void Check()
    {
        if (TacticsRods.SegmentDistanceSquared(new(2, 3), default, new(5, 0)) != 9 ||
            TacticsRods.SegmentDistanceSquared(new(2, 3), new(3, 1), new(3, 1)) != 5 ||
            TacticsRods.SegmentDistanceSquared(new(2, 3), new(1, 1), default) != 5)
            throw new InvalidDataException("A projected rod lost its shaft or end.");
        Roots();
        CheckPaint(false);
        CheckPaint(true);
    }

    private static void Roots()
    {
        var box = new Aabb(new(-1, -1, -1), new(2, 8, 2));
        var row = new TacticsThingRow([], ["oak"], Fit: TacticsFit.Height, Loose: true, Plant: true);
        var tree = new TacticsStandingThing("oak", row, new(6, 2, 3), new(1, 3.5f, 1), false, 78, 1);
        var pose = TacticsCrowds.Place(box, tree);
        var rooted = pose * box;
        var loose = TacticsCrowds.Place(box, tree with { Row = row with { Plant = false } }) * box;
        if (pose.Origin.DistanceTo(tree.Foot) > .00001f || Math.Abs(rooted.Position.Y - 1.5f) > .00001f ||
            Math.Abs(rooted.End.Y - 5.5f) > .00001f || Math.Abs(loose.Position.Y - 2) > .00001f)
            throw new InvalidDataException("A root lifted the trunk or a loose solid sank below the mission.");
    }

    private static void CheckPaint(bool left)
    {
        TacticsPoint At(int x, int y, int z) => left ? new(z, y, x) : new(x, y, z);
        Vector3 Point(int x, int y, int z)
        {
            var p = At(x, y, z);
            return TacticsWorldShape.Metres(p.X, p.Y, p.Z);
        }
        var normal = left ? Vector3.Left : Vector3.Back;
        TacticsPlacement writing = new(1, TacticsTraits.Ethereal, At(2, 1, 4), At(8, 6, 5), 0);
        var paint = new TacticsWallPaint();
        TacticsSheetPlace picture = new(2, new(100, 100), new Rect2(left ? 72 : 99, 46, 31, 51));
        paint.Add(writing, picture);
        var fabric = new TacticsFabric();
        void Wall(int start, int end, int z, Vector3 facing)
        {
            var first = fabric.CornerCount;
            int Dot(int x, int y) => fabric.Point(Point(x, y, z), facing, Vector2.Zero, 0);
            fabric.Square(Dot(start, 0), Dot(start, 9), Dot(end, 9), Dot(end, 0));
            paint.On(new(4, 0, At(start, 0, z), At(end, 9, z + 2), 0), fabric, first);
        }

        Wall(0, 9, 7, normal);
        Wall(0, 9, 5, -normal);
        if (paint.Has(writing)) throw new InvalidDataException("A distant or backwards wall received paint.");
        Wall(0, 4, 5, normal);
        var mark = paint.Marks.Single();
        var firstCount = mark.Surface.Corners.Count;
        Wall(6, 9, 5, normal);
        if (!paint.Has(writing) || firstCount == 0 || mark.Surface.Corners.Count <= firstCount || mark.Sheet != picture.Sheet)
            throw new InvalidDataException("A mark did not carry across two wall pieces.");
        for (var i = 0; i < mark.Surface.Corners.Count; i++)
        {
            var vertex = mark.Surface.Corners[i];
            var u = left ? -vertex.Z : vertex.X;
            if (u is > 1.001f and < 1.499f || !picture.Picture.HasPoint(mark.Surface.Dots[i] * TacticsSheets.Side) ||
                !Mathf.IsEqualApprox(vertex.Dot(normal), Point(0, 0, 5).Dot(normal) + .003f))
                throw new InvalidDataException("Paint escaped its atlas region or bridged a hole.");
        }
        var separate = new TacticsWallPaint.Mark(writing, picture);
        TacticsPlacement wall = new(9, 0, At(0, 0, 5), At(9, 9, 6), 0);
        var model = new TacticsStandingThing("test", new([], ["test"]), Vector3.Zero, Vector3.One, left, 0, 1, wall);
        var receiver = new TacticsModelPaint();
        if (!receiver.Track(separate, "writing", TacticsLook.Card, [model]) || !receiver.Needs(wall) || !receiver.Pending(writing))
            throw new InvalidDataException("Deferred model mark lost its owner.");
        Vector3[] triangle = [Point(0, 0, 5), Point(0, 9, 5), Point(9, 9, 5)];
        if ((triangle[2] - triangle[0]).Cross(triangle[1] - triangle[0]).Dot(normal) < 0) Array.Reverse(triangle);
        var pose = new Transform3D(Basis.Identity, normal * -.1f);
        receiver.Place(wall, new(Basis.Identity, normal * -1), triangle);
        receiver.Place(wall, pose, triangle.Reverse().ToArray());
        if (separate.Surface.Corners.Count != 0) throw new InvalidDataException("A distant or reversed mesh received paint.");
        receiver.Place(wall, pose, triangle);
        var output = receiver.Finish(message => throw new InvalidDataException(message)).Single();
        if (output.Look != TacticsLook.WallPaint || output.Surface.Corners.Count == 0 ||
            output.Surface.Corners.Any(point => Math.Abs((point - triangle[0] - pose.Origin).Dot(normal) - .003f) > .0001f))
            throw new InvalidDataException("A model moved without its paint.");
        try { paint.Add(new(7, 0, default, new(2, 2, 2), 0), picture); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("Paint on an ambiguous plane was accepted.");
    }
}
