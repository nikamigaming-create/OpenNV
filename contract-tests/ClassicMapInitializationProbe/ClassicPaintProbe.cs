using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Tools.SharedContent;

internal static class ClassicPaintProbe
{
    internal static void Run()
    {
        Rays();
        Socket();
        Twin();
        var misaligned = new WorldPaintClip(new(2, 1, 2), .35f);
        static WorldPaintClip.Corner On(float x, float z, float y = 0) =>
            new(new Vector3(x, y + x / 8, z), new Vector3(-.125f, 1, 0).Normalized());
        misaligned.Add(On(-3, -3), On(3, 3), On(3, -3)); // back
        misaligned.Add(On(-3, -3, 4), On(3, -3, 4), On(3, 3, 4)); // out of range
        misaligned.Add(On(-2, -2), On(2, -2), On(0, -2, 1)); // floor
        if (misaligned.Positions.Count != 0) throw new InvalidDataException("Paint crossed a surface boundary.");
        misaligned.Add(On(-3, -3), On(3, -3), On(3, 3));
        misaligned.Add(On(-3, -3), On(3, 3), On(-3, 3));
        Verify(misaligned, 4);

        // A doorway between two walls must stay empty.
        var door = new WorldPaintClip(new(2, 1, 2), .35f);
        foreach (var (a, b) in new[] { (-1f, -.3f), (.3f, 1f) })
        {
            door.Add(On(a, -2), On(b, -2), On(b, 2));
            door.Add(On(a, -2), On(b, 2), On(a, 2));
        }
        Verify(door, 2.8f);
        for (var i = 0; i < door.Positions.Count; i += 3)
        {
            var x = door.Positions.Skip(i).Take(3).Select(p => p.X).ToArray();
            if (x.Min() < .299f && x.Max() > -.299f) throw new InvalidDataException("Paint bridged an opening.");
        }
        var shallow = new WorldPaintClip(new(2, .125f, 2), .35f);
        shallow.Add(On(-3, -3), On(3, -3), On(3, 3));
        shallow.Add(On(-3, -3), On(3, 3), On(-3, 3));
        Verify(shallow, 2);
    }

    private static void Twin()
    {
        Vector3 a = new(-.32f, 1.7f, 0), b = new(.32f, 1.22f, 0);
        var pose = new Transform3D(Basis.FromScale(new(-1, 1, 1)), new(.2f, 0, .4f));
        List<Vector3> faces = [new(-1, 0, 0), new(-1, 2, 0), new(1, 2, 0), new(-1, 0, 0), new(1, 2, 0), new(1, 0, 0)];
        if (ClassicTwinMount.Fit(pose, a, b, .55f, faces) is not { } seated ||
            Math.Abs((seated * a).Z) > 1e-5f || Math.Abs((seated * b).Z) > 1e-5f ||
            Math.Abs((seated * a).DistanceTo(seated * b) - a.DistanceTo(b)) > 1e-5f ||
            ClassicTwinMount.Fit(pose, a, b, .55f, [.. faces.Select(p => p with { X = p.X * .2f })]) is not null)
            throw new InvalidDataException("The two cable plugs need independent contact without stretching.");
    }

    private static void Socket()
    {
        // A tilted bezel seen in the opposite direction has to accept the mirrored insert.
        var n = new Vector3(-.97f, .22f, 0).Normalized();
        var h = Vector3.Up.Cross(n).Normalized();
        var v = n.Cross(h);
        var middle = new Vector3(-42, 1.2f, 3.5f);
        Vector3 At(float x, float y, float z = 0) => middle + h * x + v * y + n * z;
        var inset = new Aabb(new(-.5f, -.25f, -.02f), new(1, .5f, .04f));
        Vector3[] corners = [At(-.4f, -.22f), At(.4f, -.22f), At(.4f, .22f), At(-.4f, .22f), At(-.9f, .5f, -.03f)];
        int[] faces = [0, 1, 2, 0, 2, 3, 2, 3, 4];
        if (ClassicSurfaceSocket.Fit(inset, corners, faces, Vector3.Left, true) is not { } fit ||
            fit.Pose.Basis.Determinant() >= 0 || Math.Abs(fit.Area - .352f) > 1e-5f ||
            (fit.Pose * new Vector3(-.5f, .25f, .02f)).DistanceTo(At(.4f, .22f, .003f)) > .0001f ||
            ClassicSurfaceSocket.Fit(inset, corners, faces, Vector3.Up, false) is not null)
            throw new InvalidDataException("A display lost contact with the inclined glass or used the bevel.");
    }

    private static void Rays()
    {
        var walls = new ClassicDrawnWall(new("probe", 40, 1, 4, "ffffff", 1, 10, 45, 45, 64), (source, _) => source);
        walls.Stand(new(new(0, 0, .9f), new(1, 3, .1f)));
        walls.Stand(new(new(-1, 0, -1), new(.1f, 3, 1)));
        if (walls.Face(true, 1.38f, 0) != null || walls.PaintedFace(true, 0, [new(1.38f, 1)], new(-1 / MathF.Sqrt(3), .6f)) != 1 ||
            walls.PaintedFace(false, 0, [new(-2.3f, 1)], new(-MathF.Sqrt(3), -1)) != -1 ||
            walls.Face(false, -.2f, 0) != -1 || walls.PaintedFace(false, 0, [new(-.2f, 1)], new(-MathF.Sqrt(3), -1)) != null ||
            walls.PaintedFace(true, 0, [new(1.38f, 1)], new(-1 / MathF.Sqrt(3), .6f), .9f) != null)
            throw new InvalidDataException("The projection must intersect the real wall span on each axis.");
        // The nearer of these two walls is below the picture's line of sight.
        walls.Stand(new(new(0, 0, -.55f), new(1, 3, .1f)));
        var front = walls.PaintedFace(true, 0, [new(.65f, -.35f), new(.8f, -.15f)], new(-.58f, .6f));
        if (front != 1 || walls.PaintedFace(true, 0, [new(.65f, -3)], new(-.58f, .6f)) is not null)
            throw new InvalidDataException("Paint was placed below the floor or above the wall.");
        var bracket = new ClassicPanel(true, 0, 1.38f, true, .1f, .38f);
        var isolated = new ClassicDrawnWall(new("probe", 40, 1, 4, "ffffff", 1, 10, 45, 45, 64), (source, _) => source);
        isolated.Stand(new(new(0, 0, .9f), new(1, 3, .1f)));
        if (bracket.Seat(isolated, Vector3.Zero) is not { } shift ||
            Math.Abs(shift.Z - .38f / 2 - .985f) > .00001f ||
            Math.Abs(shift.X * 16 * MathF.Sqrt(3) + 16 * shift.Z) > .00001f ||
            Math.Abs(-shift.X * 4 * MathF.Sqrt(3) + 12 * shift.Z - shift.Y * 40) > .00001f)
            throw new InvalidDataException("A raised wall fitting lost either support or screen registration.");
        Console.WriteLine("Classic wall paint rays reached both oblique faces and rejected the missed span.");
    }

    private static void Verify(WorldPaintClip clip, float expected)
    {
        var area = 0f;
        var pts = clip.Positions;
        for (int i = 0; i < pts.Count; i += 3)
        {
            var face = (pts[i + 2] - pts[i]).Cross(pts[i + 1] - pts[i]);
            if (face.Y <= 0) throw new InvalidDataException("Paint face lost orientation or collapsed.");
            area += face.Y / 2;
        }
        if (MathF.Abs(area - expected) > .0001f) throw new InvalidDataException("Paint lost projected coverage.");
        for (int i = 0; i < pts.Count; ++i)
        {
            var p = pts[i];
            var uv = clip.Coordinates[i];
            if (Math.Abs(p.Y - (.0008f + p.X / 8)) > .00001f ||
                Math.Abs(uv.X * 2 - 1 - p.X) > .00001f || Math.Abs(uv.Y * 2 - 1 - p.Z) > .00001f ||
                clip.Normals[i].Y < .98f || clip.Opacity[i] < .97f)
                throw new InvalidDataException("Paint lost the receiver depth, orientation or shading.");
        }
    }
}
