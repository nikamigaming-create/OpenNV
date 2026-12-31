namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicSetGeometry
{
    private void Ceiling()
    {
        // Recess the light tray between two steel coffers. The fan slots open into a plenum.
        Deck(-48, -159, 547, 3.18f, 310, -298, 686, 10.84f);
        Deck(8, 3, 383, 3.36f, 64, 34, 354, 3.87f);
        for (var i = 0; i < 4; i++)
        {
            var v = 25 + i * 9.4f;
            Deck(v, 15 + 2 * i, 373 - 2 * i, 3.42f + .096f * i, v + 8.9f, 18 + 2 * i, 370 - 2 * i, 3.51f + .096f * i, 1, 1);
        }
        foreach (var x in new[] { 21, 114, 207, 300 }) Slab(x, 19, 79, 6, 3.34f, .22f, .85f);
        for (var i = 0; i < 2; i++)
        {
            var l = i == 0 ? -46 : 353;
            // The reveal is steel, even where the coffer crosses the fluorescent diffuser.
            Deck(5, l, l + 81, 3.21f, 74, i == 0 ? 10 : 347, i == 0 ? 42 : 380, 4.01f, edgePaint: new(i == 0 ? 9 : 379, 39));
            Rail(Ray(i == 0 ? 0 : 388, 4, 3.2f), Ray(i == 0 ? 37 : 351, 67, 3.85f), .018f);
        }
        Deck(61, 29, 359, 3.88f, 73, 37, 351, 4.02f);
        Deck(68, 25, 363, 4.05f, 119, 55, 333, 4.91f);
        for (var i = 0; i < 10; i++)
        {
            var v = 85 + i * 1.4f;
            Rod(43, v, 345, v, 4.05f + i * .014f, .29f);
        }
        for (var i = 0; i < 14; i++)
        {
            var v = 135 + i * 3.8f;
            var z = 5.06f + .14f * i;
            for (var j = 0; j < 3; j++)
            {
                var a = 72 + j * 84 + i * (1 - j) * 2;
                var b = a + 79 - i * 2;
                Deck(v, a, b, z, v + 2.4f, a + .47f, b - .47f, z + .08f);
            }
        }
        foreach (var x in new[] { -5, 86, 177, 209, 300, 393 })
            Rail(Ray(x, 122, 4.88f), Ray(194 + (x - 194) * .67f, 228, 7.3f), .042f);
    }

    private void Basin()
    {
        // From firm ground under the camera almost to the horizon. Wind-ridged hardpan.
        // Range grows with 1/(v-horizon), so the bottom of the shot has real near parallax.
        Slab(-180, -180, 748, 319, 149);
        float[] heights = [41, 43, 45, 38, 42, 44, 44, 48, 46, 42, 43, 40, 43];
        for (var k = 2; k >= 0; k--)
        {
            for (var i = -17; i < 148; i++)
            {
                (float X, float Y, float Z) Hill(int j)
                {
                    var s = Math.Clamp(j * 3f / 388 * 12, 0, 11.99f);
                    var t = (int)s;
                    var h = heights[t] + (heights[t + 1] - heights[t]) * (s - t);
                    return (j * 3, h + (2 - k) * 13 + 1.12f * MathF.Sin(j * .7f + k) + .86f * MathF.Cos(j * 1.44f),
                        57 + k * 24 + 5.1f * MathF.Cos(j / 9f + k) + 1.26f * MathF.Cos(j / 2f));
                }
                var l = Hill(i);
                var r = Hill(i + 1);
                Face(Ray(l.X, l.Y, l.Z), Ray(r.X, r.Y, r.Z), Ray(r.X, 96, r.Z - 13), Ray(l.X, 96, l.Z - 13));
            }
        }
        for (var i = 0; i < 92; i++)
        {
            var a = 88 + i * 2f;
            var b = a + 2;
            for (var j = -9; j < 86; j++)
            {
                static System.Numerics.Vector3 Ground(float x, float y)
                {
                    var z = 581 / (y - 74f);
                    var p = Ray(x, y, z);
                    p.Y += .006f * MathF.Sin(4.8f * p.X + .55f * z) * MathF.Cos(z * 18.1f);
                    return p;
                }
                Face(Ground(j * 5, a), Ground(j * 5 + 5, a), Ground(j * 5 + 5, b), Ground(j * 5, b));
            }
        }
    }
}
