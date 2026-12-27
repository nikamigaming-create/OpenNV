using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicSetGeometry
{
    // The landscape in a full-frame performance has no separate clean plate. Sample only the
    // exposed sky, ridges, thorn bush and ledge. No part of the sitter is used as scenery.
    private void DryWash()
    {
        Vector2 Sample(float x, float y) => new(x + .5f, y + .5f);
        // Repeat a patch of open sky past the horizon, keeping the cloud at upper left.
        for (var k = -1; k < 4; k++)
        {
            var a = k * 145f;
            var b = a + 145;
            var l = k % 2 == 0 ? 0 : 145;
            var r = 145 - l;
            Sky(a, -23, b, 0, l, 23, r, 0);
            Sky(a, 0, b, 73, l, 0, r, 73);
            Sky(a, 73, b, 166, l, 73, r, 8);
        }
        // Fold each ridge in depth as well as in elevation. Keep its texture continuous on both sides of a fold.
        for (var row = 0; row < 3; row++)
        {
            var z = 106f - row * 28;
            var next = 102f + row * 9;
            for (var i = 0; i < 240; i++)
            {
                var x = -65 + i * 2.25f;
                var y = 103 + row * 9 + 4.1f * MathF.Sin(x * .056f + row) + 3 * MathF.Cos(x * .092f - row)
                    + 1.64f * MathF.Sin(x * .184f + row) + Sway(.74f);
                var depth = z + 3.4f * MathF.Cos(i * .25f + row);
                var depth2 = z + 3.4f * MathF.Cos((i + 1) * .25f + row);
                var top = 110.6f + row * 2.4f;
                float U(int j) => 351f + Math.Abs((j * 2 + 5 * row) % 70 - 35);
                Patch(Ray(x, next, depth), Ray(x + 2.25f, y, depth2),
                    Ray(x + 2.25f, 154, depth2 - 11), Ray(x, 154, depth - 11),
                    U(i), top, U(i + 1), 123.2f, 1.08f - row * .041f, .34f);
                next = y;
            }
        }
        // A dry river bed, then the narrow seam between ledge and loose stones.
        for (var i = 0; i < 16; i++)
        {
            var x = -64 + 34 * i;
            var l = i % 2 == 0 ? 3.2f : 55.7f;
            var r = 58.9f - l;
            Patch(Ray(x, 128, 31), Ray(x + 34, 128, 31), Ray(x + 34, 201, 5.85f), Ray(x, 201, 5.85f),
                l, 116.1f, r, 135.1f, .88f, .14f);
            Patch(Ray(x, 195, 5.91f), Ray(x + 34, 195, 5.91f), Ray(x + 34, 218, 3.81f), Ray(x, 218, 3.81f),
                l, 170.6f, r, 182.4f, .97f, .19f);
        }
        for (var i = 0; i < 12; i++)
        {
            var x = -91 + i * 50;
            var top = 169 + MathF.Sin(i * 2.51f) * 2;
            var right = 169 + MathF.Sin((i + 1) * 2.51f) * 2;
            var l = i % 2 == 0 ? 2 : 54;
            var r = 56 - l;
            Patch(Ray(x, top, 5.04f), Ray(x + 50, right, 5.04f), Ray(x + 50, right + 5, 4.76f), Ray(x, top + 5, 4.76f),
                l, 169.63f, r, 173.3f, .96f, .07f);
            Patch(Ray(x, top + 5, 4.76f), Ray(x + 50, right + 5, 4.76f), Ray(x + 50, right + 23, 4.72f), Ray(x, top + 23, 4.72f),
                l, 173.3f, r, 182.7f, .778f, .02f);
            Patch(Ray(x, top + 23, 4.72f), Ray(x + 50, right + 23, 4.72f), Ray(x + 50, right + 30, 4.78f), Ray(x, top + 30, 4.78f),
                l, 181, r, 182.4f, .21f, .013f);
        }

        Stone(24, 166, 31, 21, 7.85f);
        Stone(359, 194, 32, 15, 4.51f);
        Stone(330, 201, 12, 9, 4.38f);
        Branch(new(15, 147), -1.92f, 32.2f, .096f, 5);
        Branch(new(24, 145), -1.54f, 26.4f, .082f, 4);

        void Stone(float x, float y, float width, float height, float depth)
        {
            const int edges = 15;
            var outline = new float[edges];
            for (var i = 0; i < edges; i++) outline[i] = 1 + Sway(.095f);
            Vector3 Shell(int i, float ring)
            {
                var a = i * MathF.Tau / edges;
                var r = ring * outline[i % edges];
                return Ray(x + width * MathF.Cos(a) * r, y + height * MathF.Sin(a) * r, depth - .25f * MathF.Sqrt(1 - ring * ring));
            }
            for (var i = 0; i < edges; i++)
            {
                var a = i * MathF.Tau / edges;
                var u = 20.3f + 12 * MathF.Cos(a);
                var v = 155.6f + 5 * MathF.Sin(a);
                Tri(Shell(i, 0), Shell(i, .38f), Shell(i + 1, .38f), .97f, 0, Sample(19, 152));
                Patch(Shell(i, .38f), Shell(i + 1, .38f), Shell(i + 1, .82f), Shell(i, .82f),
                    17, 152, u, v, .93f, .03f);
                Patch(Shell(i, .82f), Shell(i + 1, .82f), Shell(i + 1, 1), Shell(i, 1),
                    u, v, 21, 165, .76f, .02f);
            }
            Solids++;
        }

        void Patch(Vector3 a, Vector3 b, Vector3 c, Vector3 d, float u, float v, float s, float t, float shade, float glow)
        {
            Point(a, shade, glow, new(u, v));
            Point(b, shade, glow, new(s, v));
            Point(c, shade, glow, new(s, t));
            Point(a, shade, glow, new(u, v));
            Point(c, shade, glow, new(s, t));
            Point(d, shade, glow, new(u, t));
        }

        void Branch(Vector2 a, float angle, float length, float radius, int order)
        {
            var b = a + new Vector2(MathF.Cos(angle), MathF.Sin(angle)) * length;
            var z = 15.41f + Sway(.28f);
            Rail(Ray(a.X, a.Y, z), Ray(b.X, b.Y, z), radius, 7, .96f + Sway(.14f), 0, Sample(25, 114));
            if (order <= 2)
            {
                for (var j = 0; j < 6; j++)
                {
                    var tip = b + new Vector2(Sway(3.36f), Sway(2.3f));
                    var leaf = tip + new Vector2(1.1f + Sway(2.39f), Sway(1.96f));
                    Rail(Ray(tip.X, tip.Y, z), Ray(leaf.X, leaf.Y, z), .031f, 4, .68f + Sway(.14f), 0,
                        Sample(18 + Sway(12), 125 + Sway(3)));
                }
            }
            if (order == 0) return;
            Branch(b, angle + .51f + Sway(.37f), length * .82f, radius * .69f, order - 1);
            Branch(b, angle - .47f + Sway(.42f), length * .72f, radius * .63f, order - 1);
        }

        void Sky(float l, float t, float r, float b, float u, float v, float s, float w)
        {
            Vertex(l, t, u, v);
            Vertex(r, t, s, v);
            Vertex(r, b, s, w);
            Vertex(l, t, u, v);
            Vertex(r, b, s, w);
            Vertex(l, b, u, w);
            void Vertex(float x, float y, float px, float py) =>
                Point(Ray(x, y, 155), .92f, .83f, new Vector2(px, py));
        }
    }
}
