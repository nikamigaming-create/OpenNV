using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicSetGeometry
{
    private void Vault()
    {
        // The corridor is off centre. Keep the unequal left and right returns to the bulkhead.
        Slab(74, 66, 157, 99, 13.6f, .41f);
        Slab(105, 86, 104, 52, 13.1f, .45f);
        foreach (var x in new[] { 111, 148 }) Slab(x, 79, x == 111 ? 23 : 51, 5, 13, .24f, 1, .92f);
        for (var j = 0; j < 3; j++)
            Slab(107, 143 + 3 * j, 110, 2, 12.6f - .24f * j, .28f);
        Deck(149, 88, 222, 12.6f, 268, -116, 554, 3.04f);
        Deck(73, 93, 214, 12.6f, -38, -199, 522, 2.84f);
        for (var i = -7; i <= 38; i++)
            Rail(Ray(92 + i * 4, 150, 12.37f), Ray(-4 + i * 9, 231, 4.02f), .0115f, 5);
        for (var i = 0; i < 21; i++)
        {
            var z = 11.94f - i * .37f;
            var v = 104 + 552 / z;
            Rod(94 - (v - 150), v, 221 + (v - 150), v, z, .67f, .95f);
        }
        foreach (var (u1, u2, l1, l2, z1, z2) in new (float, float, float, float, float, float)[]
        {
            (-92, 4, -26, 23, 2.7f, 4.02f), (4, 37, 23, 42, 4.02f, 5.16f),
            (37, 71, 42, 57, 5.16f, 7.23f), (71, 97, 57, 73, 7.23f, 12.6f),
            (210, 240, 73, 56, 12.6f, 8.23f), (240, 279, 56, 38, 8.23f, 6.01f),
            (279, 348, 38, 3, 6.01f, 3.97f), (348, 495, 3, -66, 3.97f, 2.34f)
        })
        {
            var b1 = 100 + 633 / z1;
            var b2 = 100 + 633 / z2;
            Wall(u1, l1 - 26, b1 + 15, z1, u2, l2 - 24, b2 + 15, z2, .34f);
            var side = u1 > 150 ? -1 : 1;
            for (var i = 0; i < 2; i++)
            {
                var t = i * .77f + .07f;
                var x = u1 + t * (u2 - u1);
                var h = l1 + t * (l2 - l1);
                var z = 1 / ((1 - t) / z1 + t / z2);
                Rail(Ray(x, h - 15, z - .08f), Ray(x, 104 + 610 / z, z - .08f), .056f);
            }
            // Raised crossed braces on the panels.
            Rail(Ray(u1 + 5, l1 + 13, z1 - .10f), Ray(u2 - 7, b2 - 43, z2 - .1f), .026f, 7);
            Rail(Ray(u1 + 5, b1 - 39, z1 - .10f), Ray(u2 - 7, l2 + 12, z2 - .1f), .026f, 7);
            var d = u1 == 279 || u1 < 50 ? 9 : 4.9f;
            if (u1 != 210)
                Wall(u1 + 2, l1, l1 + d, z1 - .22f, u2 - 5, l2 + 1, l2 + d, z2 - .22f, .21f, 1, .85f);
            var x0 = u1 + side;
            Rail(Ray(x0, l1 - 6, z1 - .21f), Ray(u2, l2 - 6, z2 - .21f), .065f);
        }
        foreach (var x in new[] { 103, 206, 223, 246 })
        {
            var curve = new[] { Ray(x, 41, 7.24f), Ray(x + 8, 103, 7.16f), Ray(x + 13, 115, 7.23f), Ray(x + 21, 108, 7.31f), Ray(x + 29, 49, 7.66f) };
            for (var i = 1; i < curve.Length; i++) Rail(curve[i - 1], curve[i], .032f, 8);
        }
        foreach (var v in new[] { 7, 20, 35, 48, 60, 73 })
            Rod(66 + v * .45f, v, 273 - v * .89f, v, 3.98f + v * .097f, 2.2f);
        foreach (var (u, v, z, r) in new[] { (151, 40, 6.81f, 4), (154, 69, 10.23f, 2) })
        {
            Ring(u, v, r + 2, r + 2, z, 1.7f, 19);
            Rod(u, v, u, v + .25f, z - .02f, r, 1, 1);
        }
    }

    private void Enclave()
    {
        Slab(162, 51, 226, 124, 12);
        Wall(39, 10, 194, 3.69f, 209, 54, 154, 10.11f, .27f);
        Wall(343, 48, 152, 8.3f, 511, -2, 246, 3.22f, .31f);
        Deck(54, 184, 355, 10, -60, -80, 626, 2.81f);
        Deck(146, 193, 341, 10.6f, 271, -208, 644, 3.02f);
        for (var i = 0; i < 34; i++)
            Rail(Ray(196 + i * 4.16f, 149, 10), Ray(-88 + i * 12, 247, 3.3f), .012f, 6);
        foreach (var k in new[] { 0, 1 })
        {
            var z = k == 0 ? 3.42f : 9.2f;
            var a = k == 0 ? 46 : 233;
            var b = k == 0 ? 339 : 331;
            var top = k == 0 ? 14 : 69;
            var foot = k == 0 ? 211 : 148;
            var t = k == 0 ? 48 : 16;
            var edge = new (int U, int V)[] { (a + t / 2, foot), (a, foot - t), (a, top + t), (a + t / 2, top), (b, top - 13), (b + t / 2, top + t), (b + t / 2, foot - t), (b, foot) };
            for (var i = 1; i < edge.Length; i++)
            {
                var (x, y) = edge[i - 1];
                var (u, v) = edge[i];
                Rod(x, y, u, v, z, k == 0 ? 5 : 1.7f);
                if (i < 4) Rod(x + 1, y, u + 1, v, z - .072f, k == 0 ? 2.45f : .57f, 1, 1);
            }
        }
        Wall(-128, -71, 248, 2.86f, 41, 0, 213, 3.58f, .68f);
        Wall(344, -4, 236, 3.33f, 515, -58, 276, 2.6f, .78f);
        foreach (var x in new[] { 64, 112, 142, 174, 198 })
        {
            var z = 3.7f + (x - 64) * .033f;
            Rod(x, 23 + x * .1f, x + 6, 122, z, 2.94f);
            Rod(x + 6, 122, x + 30, 197 - x * .22f, z, 2.92f);
        }
    }

    private void Bunker()
    {
        // Circular pressure hatch beneath the fluted far wall; inset fan on the return.
        Wall(-64, 17, 184, 5.62f, 298, 31, 150, 7.52f, .29f);
        Wall(296, 31, 151, 7.44f, 583, 8, 230, 3.42f, .29f);
        Deck(154, 59, 302, 7.51f, 245, -319, 682, 2.61f);
        Deck(34, 96, 299, 7.48f, -55, -307, 619, 2.41f);
        for (var i = 0; i < 14; i++)
        {
            var y = 37 + 8.27f * i;
            Rail(Ray(-30, y - 4, 5.63f), Ray(285, y, 7.26f), .039f, 7, .94f);
            Rail(Ray(311, y, 7.34f), Ray(457, y + (y - 88) * .31f, 4.89f), .038f, 7, .91f);
        }
        Rail(Ray(106, 97, 6.46f), Ray(106, 97, 5.49f), .925f, 72);
        Ring(106, 97, 65, 65, 5.37f, 5.33f, 58);
        Ring(106, 97, 57.1f, 58, 5.47f, 1.89f);
        foreach (var t in new[] { -1.67f, .89f, 2.89f })
            Rod(106, 97, 106 + 62 * MathF.Cos(t), 97 + 62 * MathF.Sin(t), 5.32f, 3.28f);
        foreach (var x in new[] { 220, 387 })
        {
            Slab(x - 9, 30, 18, 130, 4.86f, .21f);
            for (var i = 0; i < 22; i++)
                Slab(x - 6, 38 + i * 4, 13, 2, 4.82f, .08f, 1, 1);
            Ring(x, 147, 5.6f, 7.2f, 4.77f, 1.24f, 20);
        }
        for (var j = 0; j < 6; j++)
            Slab(284, 30 + j * 21, 26.1f, 20.9f, 6.97f + .025f * (j % 2), .47f);
        Ring(356, 86, 25, 43, 4.95f, 4);
        Ring(356, 86, 21, 39, 4.92f, 1.4f);
        for (var i = 0; i < 6; i++)
            Rod(356, 86, 356 + 20 * MathF.Sin(i * 1.047f), 86 + 37 * MathF.Cos(i * 1.047f), 4.98f, 3.64f);
        Rod(49, 213, 49, 54, 3.19f, 20.8f);
        Rod(48, 55, 81, 48, 3.19f, 19.3f);
        foreach (var y in new[] { 116, 136, 158 })
            Rod(49, y - 4, 49, y + 5, 3.16f, 22.61f);
        for (var i = -7; i < 36; i++) Rail(Ray(16 + i * 9, 162, 5.91f), Ray(-29 + i * 14, 233, 3.07f), .018f, 4);
    }

    private void Military()
    {
        Wall(-95, -11, 199, 4.36f, 203, 8, 161, 6.31f);
        Wall(195, 4, 163, 6.38f, 493, -46, 222, 3.82f);
        Deck(162, 98, 245, 6.27f, 266, -532, 662, 2.57f);
        Deck(11, 158, 283, 6.3f, -53, -382, 795, 3.84f);
        for (var i = 0; i < 2; i++)
        {
            var x = i == 0 ? 10 : 104;
            var z = i == 0 ? 4.81f : 5.42f;
            var w = i == 0 ? 61 : 52;
            Slab(x, 22 + i * 8, w, 49 - i * 9, z, .45f);
            Slab(x + 8, 27 + i * 7, w - 14, 39 - i * 8, z - .042f, .12f, 1, .45f);
            Deck(96, x, x + w - 4, z, 110, x + 4, x + w, z - .48f);
            Slab(x + 4, 109, w - 2, 4, z - .49f);
            for (var k = 0; k < 7; k++) Rod(x + 4 + 7 * k, 67, x + 6 + 7 * k, 106, z, .81f);
            for (var k = 0; k < 3; k++) Rod(x + 9 + 16 * k, 108, x + 10 + 16 * k, 138, z + .02f, 2.01f);
        }
        for (var i = 0; i < 2; i++)
        {
            var x = 201 + 98 * i;
            var z = 4.08f - i * .79f;
            Wall(x, 126 + i * 11, 190 + i * 26, z, x + 62, 131 + i * 12, 202 + i * 35, z + .09f, .85f);
            Deck(95, x + 43, x + 112, z + .65f, 131 + 12 * i, x, x + 64, z);
            Wall(x + 43, 55 - i * 5, 98, z + .68f, x + 113, 49 - i * 6, 97, z + .76f, .31f);
            Wall(x + 62, 131 + i * 12, 204 + i * 27, z + .09f, x + 117, 53 - i * 7, 185 + 18 * i, z + .79f);
            for (var k = 0; k < 3; k++)
                Slab(x + 53 + k * 18, 69, 15, 22, z + .57f, .14f, 1, .5f);
            for (var k = 0; k < 4; k++)
                Deck(101 + k * 5, x + 37 - k * 6, x + 92 - k * 6, z + .51f - k * .092f,
                    105 + k * 5, x + 33 - k * 6, x + 88 - k * 6, z + .43f - k * .092f);
            Ring(x + 38, 174 + i * 13, 12, 23, z - .08f, 4, 29);
            foreach (var a in new[] { 6, 18, 54 }) Rod(x + a, 137 + i * 17, x + a - 2, 211, z - .09f, 2.9f);
        }
        Wall(-32, -5, 12, 3.62f, 200, 13, 25, 5.03f, .21f, 1, 1);
        Wall(244, 15, 26, 5.37f, 407, -21, 1, 3.79f, .27f, 1, 1);
    }

    private void Terminal()
    {
        // The living machinery is a rig. Only build the room and the cable trays behind it.
        Slab(-78, -101, 515, 398, 5.8f, .37f, .78f, 0, new Vector2(98, 93));
        foreach (var x in new[] { -20, 11, 48, 113, 170, 225, 329, 389 })
            Slab(x, -55, 4, 363, 5.33f, .21f, .67f, 0, new Vector2(52, 54));
        Wall(54, -45, 48, 5.11f, 247, -39, 38, 5.11f, .24f);
        Rod(55, 6, 104, 48, 5.01f, 2.3f);
        Rod(54, 47, 108, 1, 5.01f, 2.3f);
        Ring(82, 25, 6, 6, 4.92f, 1.46f, 19);
        // Both cable banks sit on a continuous dark rack. The overhead bell and
        // the right return continue past the last conduit.
        Slab(-50, -35, 103, 171, 5.48f, .16f);
        Slab(272, -31, 160, 172, 5.48f, .16f);
        Slab(202, -25, 79, 74, 5.26f, .18f);
        Slab(43, 110, 85, 28, 5.36f, .17f);
        Slab(238, 110, 87, 27, 5.36f, .17f);
        foreach (var x in new[] { -53, 0, 15, 30, 47, 281, 297, 312, 345, 390 })
        {
            Slab(x, -31, 18, 194, 5.19f, .31f);
            Rod(x + 1, -15, x + 1, 153, 4.96f, 2.45f);
            for (var i = 0; i < 11; i++) Rod(x + 1, 45 + i * 5, x + 1, 46 + i * 5, 4.91f, 3.51f);
        }
        foreach (var x in new[] { 61, 217 })
        {
            Slab(x, 50, 74, 62, 4.79f, .87f);
            Rod(x + 4, 54, x + 69, 54, 4.77f, 4.2f);
            Rod(x + 4, 109, x + 69, 109, 4.77f, 4.2f);
        }
        Deck(136, -102, 513, 4.28f, 233, -284, 680, 2.13f);
        for (var i = 0; i < 14; i++)
        {
            var x = -12 + 28 * i;
            var z = 3.21f + .21f * MathF.Cos(i * .51f);
            Rail(Ray(x, 221, z), Ray(x - 10, 172, z + .36f), .051f);
            Rail(Ray(x - 10, 172, z + .36f), Ray(x + 27, 144, z + .98f), .051f);
        }
    }
}
