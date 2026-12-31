using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicSetGeometry
{
    private void Cathedral()
    {
        // The red glow is beyond the leading, not painted on the ribs in front.
        Slab(-91, -65, 345, 323, 9.5f, .3f, 1, 1);
        Wall(-70, -52, 248, 3.06f, 33, -5, 201, 4.59f, .59f);
        Wall(182, -44, 166, 8.2f, 492, -44, 181, 9.27f);
        Deck(156, 185, 409, 8.7f, 263, -199, 693, 2.73f);
        for (var i = 0; i < 6; i++)
        {
            var u = 39 + 25 * i;
            var z = 4.67f + .45f * i;
            var y = 182 - 6 * i;
            Wall(u - 3, -47, y, z + .32f, u + 25, -47, y - 7, z + .77f, .08f, 1, .78f);
            var w = i % 2 == 0 ? 5 : 9;
            Slab(u - w, -28, w * 1.27f, 42 + y, z, .48f);
            Wall(u - 1, y, y + 39, z, u + 26, y - 7, y + 32, z + .45f, .3f);
            Wall(u - 1, 7 + i * 6, 26 + i * 6, z - .02f, u + 27, 13 + i * 6, 32 + i * 6, z + .39f);
            for (var v = -8; v < y; v += 27)
            {
                Rail(Ray(u, v, z + .17f), Ray(u + 20, v + 22, z + .51f), .02f, 6);
                Rail(Ray(u + 20, v + 22, z + .51f), Ray(u + 8, v + 29, z + .36f), .02f, 6);
            }
        }
        foreach (var x in new[] { 202, 308, 411 })
        {
            Rod(x, 47, x, 160, 5.8f, 11);
            foreach (var y in new[] { 44, 51, 58, 149, 153, 158 }) Rod(x, y, x, y + 4, 5.79f, 15);
            var p = Ray(x, 54, 5.83f);
            for (var i = 1; i <= 22; i++)
            {
                var t = MathF.PI * i / 22;
                var q = Ray(x + 53 - 53 * MathF.Cos(t), 54 - 28 * MathF.Sin(t), 5.84f);
                Rail(p, q, .136f, 11);
                p = q;
            }
        }
        for (var i = 0; i < 6; i++)
        {
            var y = 58 + 13 * i;
            Rod(251, y, 266, y + 6, 8.1f, 1.24f);
            Rod(266, y + 6, 250, y + 13, 8.1f, 1.24f);
        }
        for (var i = 0; i < 5; i++) Slab(211 - 5 * i, 140 + i * 4, 89 + i * 10, 4, 7.93f - i * .16f);
    }

    private void Brick()
    {
        Wall(-129, -62, 299, 3.16f, 240, -31, 223, 6.98f, .46f);
        for (var j = -2; j < 11; j++)
        {
            var y = 99 + (j - 4) * 23;
            for (var i = -2; i < 7; i++)
            {
                var u = i * 45 + (j % 2) * 21;
                var v = Math.Min(239, u + 44);
                if (u >= v) continue;
                static float Row(float u, float y) => 100 + (y - 100) * (1.31f - u * .0024f);
                static float Depth(float u) => 1 / (.253f - .00043f * u);
                var d = Sway(.014f);
                Wall(u, Row(u, y), Row(u, y + 22), Depth(u) - .099f + d, v, Row(v, y), Row(v, y + 22), Depth(v) - .099f + d, .24f);
            }
        }
        Ring(53, 91, 58, 93, 3.66f, 4.15f, 60);
        Ring(53, 91, 52, 86, 3.67f, 1.56f, 60);
        Rod(56, 2, 61, 183, 3.61f, 3.12f);
        Rod(0, 94, 109, 91, 3.62f, 3.91f);
        Ring(59, 91, 7, 12, 3.56f, 2);
        Slab(239, -80, 264, 358, 9.51f, .7f);
        Slab(243, -58, 14, 258, 6.71f, .6f);
        Slab(310, -58, 19, 258, 6.88f, .57f);
        Ring(290, 25, 19, 23, 7.14f, 6.2f);
        Rod(289, 55, 285, 170, 7.17f, 5.15f);
        Deck(181, 239, 357, 8.3f, 238, 201, 475, 3.61f);
        for (var i = 0; i < 31; i++)
        {
            var x = 358 + Sway(15);
            Rail(Ray(356 + Sway(2), 201, 3.76f), Ray(x, 186 + Sway(14), 3.76f + Sway(.1f)), .005f, 4);
        }
    }

    private void Ruin()
    {
        Slab(-200, -82, 792, 313, 13.6f);
        Deck(133, -184, 242, 10.9f, 254, -189, 599, 2.1f);
        Deck(23, -69, 553, 9.12f, -39, -180, 732, 3.38f);
        for (var i = 0; i < 12; i++)
        {
            var x = 4.6f + i * 15;
            Rail(Ray(x, 4 + Sway(6), 5.83f), Ray(x - 8, -28, 3.62f), .035f, 7);
        }
        Wall(170, 18, 190, 5.64f, 432, 26, 157, 4.23f);
        for (var i = 0; i < 14; i++)
        {
            var y = 51 + i * 9.51f;
            var u = 119 + Sway(25);
            Wall(u, y, y + 8.28f, 5.42f, 338, y - 6, y + 1.6f, 4.61f, .23f);
            Rail(Ray(u, y, 5.38f), Ray(100 + Sway(31), y + Sway(14), 5.19f), .013f);
        }
        // Exposed reinforcement left in the broken stair wall.
        var last = Ray(189, 176, 4.99f);
        for (var i = 0; i < 21; i++)
        {
            var x = 196 + 12 * i;
            var y = x < 310 ? 167 - (x - 196) * .52f + Sway(5) : 24 + Sway(4);
            var p = Ray(x, y, 5.06f - i * .052f);
            Solid([last, p, Ray(x, 187, -p.Z), Ray(x - 12, 187, -last.Z)], .27f);
            Rail(last, p, .018f, 7);
            last = p;
        }
        Rail(Ray(106, 65, 4.35f), Ray(94, 185, 4.14f), .013f, 9);
        Rail(Ray(101, 66, 4.3f), Ray(87, 78, 4.21f), .01f);
        for (var i = 0; i < 11; i++)
        {
            var y = 30 + i * 13;
            Rod(150, y, 122 + Sway(35), y + Sway(20), 4.24f, .87f);
        }
    }

    private void Adobe()
    {
        // A thick wall with a rounded entrance. The illuminated barrel vault continues into the next chamber.
        Slab(-109, -93, 379, 380, 3.84f, .73f);
        Wall(320, -33, 242, 3.97f, 515, -86, 262, 3.31f);
        Wall(268, 22, 193, 3.93f, 296, 40, 176, 5.67f);
        Slab(289, 5, 79, 237, 7);
        Deck(170, 294, 344, 6.66f, 236, 227, 393, 3.14f);
        for (var i = 0; i < 18; i++)
        {
            var t = MathF.PI * i / 18;
            var s = MathF.PI * (i + 1) / 18;
            static Vector3 Arc(float t, float z, float x, float y, float r) => Ray(x - r * MathF.Cos(t), y - r * MathF.Sin(t), z);
            var a = Arc(t, 3.78f, 302, 29, 34);
            var b = Arc(s, 3.78f, 302, 29, 34);
            Face(a, b, Arc(s, 6.5f, 312, 46, 17), Arc(t, 6.5f, 312, 46, 17));
            Face(a, b, new(b.X, 2, b.Z), new(a.X, 2, a.Z));
        }
        Slab(318, 40, 11, 112, 5.58f, .36f);
        for (var y = 49; y < 152; y += 12) Slab(319, y, 9, 6, 5.45f, .2f);
    }
}
