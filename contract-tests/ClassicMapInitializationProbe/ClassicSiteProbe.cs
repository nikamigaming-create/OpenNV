using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicSiteProbe
{
    internal static void Run()
    {
        var pier = ClassicSiteThing.Read("=architecture/pier@0,1,2+own:road 0,0");
        var plain = ClassicSiteThing.Read("architecture/pier 0,0");
        var street = new ClassicCountrySite(new("block", "", ["=own:house 18,3,90,0,1.5"]), new(5, 4), 0, 0);
        var foundation = street.Measure(new Dictionary<string, ClassicFoundation> { ["=own:house"] = new(12, 24, Z: -12) }).Single();
        var mark = ClassicCountryMap.Ground(street.At) + new Vector2(18, 3);
        if (!foundation.Centre.IsEqualApprox(mark - new Vector2(18, 0)) ||
            !Mathf.IsEqualApprox(foundation.Outside(mark - new Vector2(40, 0)), 4) ||
            !Mathf.IsEqualApprox(foundation.Outside(mark - new Vector2(18, 11)), 2) ||
            !street.Holds(ClassicCountryMap.Map(mark - new Vector2(35, 7)), .3f))
            throw new InvalidDataException("The tilted street frontage lost its rotation, scale or depth.");
        if (pier.Model != "=meshes/architecture/pier.nif@0,1,2+own:road" || plain.Model != "meshes/architecture/pier.nif")
            throw new InvalidDataException("The datum of a native assembly was not preserved.");
        ClassicSiteSurface support = new(new(new(-1, 0, -1), new(2, 4, 2)), [new(-1, 0, 0), new(1, 0, 0), new(.2f, 3, 0)]);
        var upsideDown = new Basis(Vector3.Forward, Mathf.Pi).Scaled(Vector3.One * 2);
        if (!Mathf.IsEqualApprox(support.Foot(ClassicSiteThing.Read("thing 0,0,0,0,2,0,180"), Vector2.Zero, upsideDown, _ => 10), 16) ||
            support.Foot(pier, Vector2.Zero, upsideDown, _ => 10) != 10 ||
            support.Foot(ClassicSiteThing.Read("thing 0,0,0,.2,2,0,180"), Vector2.Zero, upsideDown, _ => 10) != 10)
            throw new InvalidDataException("An overturned object lost its measured resting point or its authored pivot.");

        // The feet and roof of the triangle are both clear. Only its section through the walker blocks.
        var blocked = support.Solid(Transform3D.Identity, (_, _) => 0);
        if (!blocked.Contains((0, 0)) || blocked.Any(cell => cell.Item2 is < -1 or > 0) ||
            support.Solid(new(Basis.Identity, new(0, 20, 0)), (_, _) => 0).Length != 0 ||
            support.Solid(Transform3D.Identity, (_, _) => 4).Length != 0)
            throw new InvalidDataException("A wall, overhead bridge or buried structure obstructs the wrong cells.");

        // This ground is not coplanar. Both halves must follow the diagonal of the rendered patch.
        static int Height(int x, int y) => x == 1 && y == 1 ? 3 : 0;
        static Vector3 At(int x, int y, float lift)
        {
            var spot = ClassicCountryMap.Ground(new(x, y));
            return new(spot.X, Height(x, y) + lift, spot.Y);
        }
        static ClassicSiteSurface Floor(float h) => new(new(new(-2, 0, 0), new(5, 6, 5)),
            [At(0, 0, h), At(1, 0, h), At(0, 1, h), At(1, 1, h), At(0, 1, h), At(1, 0, h)]);
        foreach (var h in new[] { .2f, 1f, 2f })
        {
            var cells = Floor(h).Solid(Transform3D.Identity, (x, y) => Height(x, y));
            if (h == 1f ? cells.Length < 144 : cells.Length != 0)
                throw new InvalidDataException($"Contact across a rising diagonal at {h}m produced {cells.Length} blocked cells.");
        }
        Console.WriteLine($"Classic site ground: assembly pivot, inverted support, vertical wall ({blocked.Length} cells), clear deck and both terrain triangles.");
    }
}
