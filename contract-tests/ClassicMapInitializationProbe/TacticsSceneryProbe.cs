using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

internal static class TacticsSceneryProbe
{
    internal static void Check()
    {
        CheckPaint(false);
        CheckPaint(true);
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
        try { paint.Add(new(7, 0, default, new(2, 2, 2), 0), picture); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("Paint on an ambiguous plane was accepted.");
    }
}
