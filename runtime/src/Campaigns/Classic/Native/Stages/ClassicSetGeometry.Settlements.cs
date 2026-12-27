using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicSetGeometry
{
    private void Hub()
    {
        // Pitched plaster room. Work out the jambs along a receding wall, using reciprocal depth.
        static float Side(float x) => 1 / (1 / 7.8f + (x - 143) * .00063f);
        static float Top(float x) => 34 - (x - 143) * .12f;
        static float Floor(float x) => 160 + (x - 143) * .208f;
        Wall(-140, 25, 185, 6.6f, 38, 33, 169, 7.26f);
        Wall(119, 35, 162, 7.66f, 144, 33, 160, 7.83f);
        Wall(34, 26, 43, 7.26f, 124, 29, 45, 7.66f);
        Deck(35, -104, 177, 7.85f, -63, -211, 861, 2.82f);
        Deck(159, -88, 146, 7.85f, 278, -322, 910, 2.67f);
        // Narrow boards, including chamfered returns where the floor meets the plaster.
        for (var i = 0; i < 15; i++)
        {
            var y = 161 + i * 3.87f;
            var d = 477 / (y - 100);
            Deck(y, -83, 143 + (y - 159) * 4.84f, d, y + 3.77f, -85, 161 + (y - 159) * 4.84f, 477 / (y - 96.23f), 1 + Sway(.035f));
        }
        // Recessed timbers and panelled door. Broad moulding in front of the stiles and rails.
        Wall(37, 34, 171, 7.34f, 122, 34, 163, 7.78f, .28f);
        Wall(46, 43, 166, 7.3f, 103, 45, 162, 7.6f, .18f);
        foreach (var (x, w) in new (float, float)[] { (33, 5), (39, 8), (48, 5), (92, 6), (100, 4), (105, 8), (115, 4) })
        {
            var z = 7.04f + (x - 33) * .0052f;
            Slab(x, 34, w, 136 - (x - 33) * .088f, z, .29f);
            Rod(x + .6f, 36, x + .6f, 164, z - .02f, .49f);
        }
        Wall(31, 33, 41, 6.96f, 118, 35, 43, 7.41f, .19f);
        Slab(53, 49, 39, 23, 7.25f, .19f);
        Slab(53, 127, 39, 35, 7.27f, .15f);
        foreach (var x in new[] { 4, 15, 21, 26, 127, 134 })
            Slab(x, 31, 2.3f, 132, 6.97f + x * .0047f, .13f);
        // Long wall, with two real openings and the thickness of the returns.
        foreach (var (a, b) in new (float, float)[] { (142, 154), (164, 177), (216, 304), (396, 620) })
        {
            Wall(a, Top(a), Floor(a), Side(a), b, Top(b), Floor(b), Side(b), .37f);
            Wall(a, Floor(a) - 5, Floor(a) + 1, Side(a) - .05f, b, Floor(b) - 5, Floor(b) + 1, Side(b) - .05f);
        }
        foreach (var (a, b, top, foot) in new (float, float, float, float)[] { (153, 165, 35, 110), (177, 216, 32, 151) })
        {
            Wall(a, Top(a) - 1, top, Side(a), b, Top(b) - 1, top - 3, Side(b));
            Wall(a, foot, Floor(a), Side(a), b, foot + 3, Floor(b), Side(b));
            Wall(a, top, foot, Side(a) + .35f, b, top - 4, foot + 4, Side(b) + .35f);
            foreach (var u in new[] { a, b - 3 })
                Slab(u, top, 3, foot - top, Side(u) - .025f, .39f);
        }
        // Exterior behind the broken window. Each iron runs through the reveal to the jamb.
        Wall(250, -45, 91, 13, 574, -68, 120, 12);
        Wall(252, 80, 236, 8.8f, 562, 67, 272, 8.7f);
        Wall(306, 6, 185, Side(306), 316, 5, 190, Side(316), .24f);
        foreach (var x in new[] { 324, 363, 372, 384 })
            Slab(x, 4, x == 324 ? 6 : 3, 198, Side(x) + .067f, .18f);
        for (var i = 0; i < 8; i++)
        {
            var h = 23 + i * 20.5f;
            Rail(Ray(314, h + 4, Side(314) + .16f), Ray(420, h - 3, Side(420) + .16f), .018f);
        }
        // Successive shallow triangular fractures in the stucco edge and the twisted steel lath.
        float[] torn = [300, 307, 302, 314, 291, 312, 308, 329, 319, 344, 322, 333, 349, 334, 355, 344, 363, 343, 363, 379, 358, 387];
        for (var i = 0; i < torn.Length - 1; i++)
        {
            var a = torn[i];
            var b = torn[i + 1];
            var y = -3 + i * 10.1f;
            var r = Ray(a, y, Side(a) - .07f);
            var s = Ray(b, y + 10.1f, Side(b) - .07f);
            Solid([Ray(289, y, Side(289)), r, s, Ray(289, y + 10.1f, Side(289))], .19f);
            Rail(r, s, .026f + Sway(.009f), 7, .81f);
        }
        for (var x = 130; x < 475; x += 36)
            Wall(x, Top(x) - 8, Top(x) + 1, Side(x), x + 37, Top(x + 37) - 8, Top(x + 37) + 1, Side(x + 37));
    }

    private void Raider()
    {
        Wall(-118, -6, 222, 3.9f, 119, 24, 178, 7);
        Wall(119, 24, 178, 7, 574, -31, 256, 3.2f);
        Deck(26, -40, 176, 7, -18, -109, 516, 3.2f);
        Deck(176, -99, 121, 7, 267, -204, 610, 3.24f);
        Slab(115, 23, 10, 161, 6.83f, .28f);
        for (var x = -9; x < 122; x += 27) Slab(x, 14, 3, 177, 5.1f + x / 80f, .24f);
    }

    private void Junktown()
    {
        // The sky, gap behind the siding, and roof sheeting live at three distinct ranges.
        Slab(-90, -68, 581, 308, 21);
        Wall(-50, 8, 228, 4.4f, 125, 30, 183, 6.64f, .14f);
        Wall(112, 27, 192, 6.6f, 463, -2, 234, 4.21f);
        Deck(21, 111, 356, 6.8f, -20, -163, 578, 2.98f);
        Deck(180, 74, 168, 6.78f, 265, -337, 565, 3);
        Rail(Ray(-21, -4, 3.82f), Ray(112, 27, 6.18f), .049f, 8);
        Rail(Ray(105, 24, 6.2f), Ray(356, 6, 4.48f), .056f, 8);
        foreach (var (left, right, top, bottom, z, lean) in new (int, int, int, int, float, int)[]
        {
            (-10, 16, 6, 206, 4.1f, 2), (22, 48, 14, 212, 4.28f, 10), (48, 82, 59, 209, 3.96f, 6),
            (48, 106, 25, 191, 5.25f, 0), (110, 139, 26, 196, 6.19f, 9), (114, 149, 68, 196, 5.68f, 3),
            (188, 230, 26, 220, 5.39f, -4), (224, 271, 22, 220, 5.12f, 0), (266, 310, 17, 214, 4.8f, -3),
            (304, 352, 22, 226, 4.52f, -6), (357, 385, 14, 228, 4.21f, 0)
        })
            Flutes(left, right, top, bottom, z, lean);
        // The bowed exhaust and its split coupling.
        var tube = new[] { Ray(181, 57, 5.98f), Ray(169, 72, 5.79f), Ray(165, 97, 5.71f), Ray(165, 207, 5.66f) };
        for (var i = 1; i < tube.Length; i++) Rail(tube[i - 1], tube[i], .129f, 19);
        foreach (var y in new[] { 78, 132, 169, 194 }) Rail(Ray(165, y, 5.68f), Ray(165, y + 2, 5.68f), .144f, 20);
        Rod(146, 44, 190, 44, 6.02f, 2.5f);
        Solid([Ray(327, 99, 3.47f), Ray(379, 78, 3.6f), Ray(443, 190, 3.22f), Ray(359, 206, 3.1f)], .11f);
        Rail(Ray(331, 98, 3.42f), Ray(365, 208, 3.09f), .031f);
    }

    private void Flutes(int left, int right, int top, int bottom, float z, int lean)
    {
        var seeds = 13.8f + Sway(1.6f);
        var count = (right - left) * 2;
        var n = 12;
        Vector3 At(int i, int j)
        {
            var u = left + i * .5f;
            var t = (float)j / n;
            var deflect = t * lean + 1.1f * MathF.Sin(u * .23f + t * 6) + .68f * MathF.Cos(u * .08f + t * 13);
            var y = top + t * (bottom - top) + (1 - t) * MathF.Sin(u * 1.38f);
            return Ray(u + deflect, y, z + .032f * MathF.Sin((u - left) * MathF.Tau / seeds) + .023f * MathF.Cos(t * 8) + i * .00014f);
        }
        for (var i = 0; i < count; i++) for (var j = 0; j < n; j++)
            Face(At(i, j), At(i + 1, j), At(i + 1, j + 1), At(i, j + 1));
        Solids++;
    }

    private void Shady()
    {
        Slab(-100, -68, 604, 335, 8);
        foreach (var col in new[] { -37, 4, 45, 84, 119, 156 }) Rod(0, col, 430, col, 4.95f, 2, .81f);
        for (var j = -1; j < 6; j++) for (var i = -2; i < 6; i++)
        {
            var u = 77 * i + (j % 2) * 35 - 23;
            var v = j * 39 + 4;
            var z = 4.74f + Sway(.035f);
            for (var k = 0; k < 8; k++)
            {
                var x = u + k * 9.59f;
                var r = MathF.Abs(x + 4.7f - 100);
                var radius = MathF.Sqrt(Math.Max(0, 49 * 49 - r * r));
                var high = 82 - radius;
                var low = 82 + radius;
                if (r >= 49 || v + 39 < high || v > low) Slab(x, v, 9.65f, 38, z, .34f);
                else
                {
                    if (v < high) Slab(x, v, 9.65f, high - v, z, .34f);
                    if (v + 38 > low) Slab(x, low, 9.65f, v + 38 - low, z, .34f);
                }
            }
        }
        Ring(100, 82, 54, 54, 4.68f, 6);
        Ring(100, 82, 46.5f, 46.5f, 4.93f, 2.8f);
        Rod(99, 34, 101, 131, 4.81f, 2.8f);
        Rod(54, 81, 146, 78, 4.78f, 2.2f);
        Ring(100, 80, 5, 5, 4.72f, 1.2f);
        for (var i = 0; i < 16; i++)
        {
            var x = 100 + 54 * MathF.Cos(MathF.Tau * i / 16);
            var y = 82 + 54 * MathF.Sin(MathF.Tau * i / 16);
            Rod(x, y, x + .1f, y + .1f, 4.58f, 1.1f);
        }
    }
}
