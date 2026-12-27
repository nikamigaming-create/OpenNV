using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicSetGeometry
{
    private void Siding()
    {
        Slab(-120, -138, 632, 491, 5.65f);
        foreach (var (left, right, z) in new (int, int, float)[] { (-73, 7, 4.04f), (6, 72, 4.13f), (69, 164, 4.23f), (161, 223, 4.17f), (219, 292, 4.35f), (286, 317, 4.56f), (311, 477, 4.99f) })
        {
            Flutes(left, right, -38, 246, z, 3);
            Rod(left + 2, -25, left + 6, 232, z - .031f, 1.21f);
            foreach (var y in new[] { 18, 102, 190 })
                Rail(Ray(left + 2, y, z), Ray(left + 2, y, z - .066f), .012f, 6);
        }
        Rail(Ray(18, -43, 3.88f), Ray(2, 24, 3.61f), .064f);
        Rail(Ray(53, -34, 3.87f), Ray(68, 165, 3.76f), .038f);
    }

    private void Panelling()
    {
        Wall(-109, -82, 284, 4.15f, 161, -78, 278, 4.38f, .13f);
        Wall(160, -78, 284, 4.39f, 597, -86, 297, 4.72f, .14f);
        Slab(150, -72, 20, 379, 4.33f, .21f);
        foreach (var x in new[] { 151, 160, 168 })
            Rod(x, -72, x, 279, 4.3f, 1.35f);
        foreach (var x in new[] { -9, 415 })
        {
            Slab(x, -69, 8, 336, 4.02f, .59f);
            Rod(x, -67, x, 280, 4, 1.69f);
        }
        Deck(212, -90, 611, 4.03f, 280, -212, 717, 2);
    }

    private void Tent()
    {
        // Hide stretched around a curved frame, with changing tension and long folds.
        static Vector3 Skin(float u, float v)
        {
            var a = (u - 194) / 331;
            var z = 3.87f - a * a * 1.44f + MathF.Sin(u / 22 + .005f * v) * .038f;
            z += .009f * MathF.Sin(u / 5.4f + .012f * v) + .013f * MathF.Cos((u + v) * .061f) + .034f * MathF.Sin(.031f * v);
            return Ray(u, v, z);
        }
        for (var i = -10; i < 89; i++)
        {
            for (var j = -8; j < 48; j++)
            {
                var x = 5 * i;
                var y = 5 * j;
                Face(Skin(x, y), Skin(x + 5, y), Skin(x + 5, y + 5), Skin(x, y + 5));
            }
        }
        Solids++;
        foreach (var x in new[] { -13, 407 })
        {
            Rail(Skin(x, -12) + Vector3.UnitZ * .044f, Skin(x, 210) + Vector3.UnitZ * .044f, .04f);
            for (var i = -2; i < 24; i++)
                Rail(Skin(x, i * 10) + Vector3.UnitZ * .08f, Skin(x + 6, i * 10 + 3) + Vector3.UnitZ * .08f, .006f, 6);
        }
    }

    private void Cavern()
    {
        // Lobes are staggered so that the passage continues behind the central pillars.
        Vector3 Section(int j, int k)
        {
            var a = MathF.Tau * (k % 72) / 72;
            var z = 2.65f + j * .46f;
            var w = 2.02f + .15f * MathF.Sin(j * .59f + a * 2) + .084f * MathF.Sin(7 * a + j * .17f);
            var y = MathF.Max(-1.42f, MathF.Sin(a) * 1.61f + .22f * MathF.Sin(j * .42f + a * 3));
            return new Vector3(w * MathF.Cos(a) + .12f * MathF.Sin(j * .81f), y, -z);
        }
        for (var j = 0; j < 45; j++) for (var k = 0; k < 72; k++)
            Face(Section(j, k), Section(j, k + 1), Section(j + 1, k + 1), Section(j + 1, k));
        Slab(116, 43, 149, 112, 24);
        foreach (var (x, v, z) in new[] { (232, 122, 7.56f), (193, 130, 13.1f) })
        {
            var p = Ray(x - 12, 8, z);
            for (var j = 0; j < 14; j++)
            {
                var q = Ray(x + Sway(1.3f), 19 + j * 11, z + Sway(.055f));
                Rail(p, q, .077f + .000014f * MathF.Pow(q.Y + v / 500f, 4) * 200 + Sway(.009f), 11);
                p = q;
            }
        }
    }
}
