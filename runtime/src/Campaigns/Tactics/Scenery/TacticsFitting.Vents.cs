using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

internal sealed partial class TacticsFitting
{
    // Two sizes of roof ventilator share a pressed square apron, a round
    // throat and a dome. Each louvre has its own curved, overlapping vane.
    private void RotaryVent(float width, float height)
    {
        float w = width * .5f;
        if (width < 4) height *= 1.09f;
        Box(0, 0, 0, .025f * height, w * 2.065f, w * 2.065f, w * .03f);
        Sweep([Rect(new(0, .024f * height, 0), .92f * w, .92f * w, .12f * w),
            Rect(new(0, .23f * height, 0), .58f * w, .58f * w, .24f * w)]);
        Turned(0, 0, 28, (.19f * height, w * .61f), (.28f * height, w * .62f),
            (.31f * height, w * .72f), (.34f * height, w * .73f));
        Turned(0, 0, 32, (.33f * height, w * .68f), (.49f * height, w * .84f),
            (.64f * height, w * .88f), (.79f * height, w * .80f), (.89f * height, w * .66f));
        Turned(0, 0, 32, (.865f * height, w * .76f), (.916f * height, w * .69f), (.946f * height, w * .13f));
        Turned(0, 0, 12, (.94f * height, w * .12f), (height, w * .083f));
        const int vanes = 28;
        for (int i = 0; i < vanes; i++)
        {
            Vector3 At(float angle, float h, float r) =>
                new(MathF.Cos(angle) * w * r, h * height, MathF.Sin(angle) * w * r);
            Vector3[] Blade(float h, float r)
            {
                float theta = i * Mathf.Tau / vanes + h * .36f;
                return [At(theta, h, r), At(theta + .12f, h, r + .067f),
                    At(theta + .12f, h, r - .02f), At(theta, h, r - .084f)];
            }
            Sweep([Blade(.33f, .695f), Blade(.49f, .89f), Blade(.64f, .93f),
                Blade(.79f, .862f), Blade(.89f, .695f)]);
        }
    }

    private void Breather()
    {
        // Feet, raised boss, socket and the faceted mushroom cap.
        Turned(0, 0, 12, (0, 1.01f), (.24f, 1.17f), (.31f, .97f), (1.43f, .97f), (1.68f, 1.02f));
        for (int i = 0; i < 4; i++)
        {
            float theta = i * Mathf.Tau / 4;
            float x = MathF.Cos(theta), z = MathF.Sin(theta);
            Turned(1.19f * x, 1.19f * z, 8, (0, .46f), (.2f, .39f), (.32f, .22f));
            Rod(new(.92f * x, .22f, .92f * z), new(.82f * x, 1.49f, .82f * z), .14f);
            Turned(.97f * x, .97f * z, 8, (.65f, .43f), (.77f, .57f), (.89f, .38f));
        }
        Turned(0, 0, 16, (1.50f, 1.13f), (1.63f, 1.28f), (1.84f, 1.29f),
            (2.35f, 1.14f), (2.75f, .82f), (2.96f, .38f), (3.05f, .19f));
        Turned(0, 0, 12, (1.41f, .95f), (1.52f, 1.29f), (1.60f, 1.29f));
    }

    private void Grille()
    {
        Box(0, 0, 0, .09f, 7.81f, 5.77f, .16f);
        Sweep([Rect(new(0, .08f, 0), 3.52f, 2.56f, .23f),
            Rect(new(0, .96f, 0), 2.93f, 1.83f, .16f)], .55f);
        Box(0, 0, .91f, 1.08f, 6.27f, 4.13f, .16f);
        for (int i = -4; i <= 4; i++) Box(i * .53f, 0, 1.075f, 1.15f, .29f, 2.60f, .04f, .28f);
        foreach (int x in new[] { -1, 1 })
            foreach (int z in new[] { -1, 1 })
                Turned(x * 3.58f, z * 2.6f, 6, (.085f, .16f), (.19f, .13f));
    }

    private void Blower()
    {
        Box(0, 0, 0, .12f, 6.38f, 4.36f, .04f);
        Box(0, 0, .1f, 3.14f, 6.06f, 4.16f, .29f);
        Box(0, 0, 3.14f, 3.32f, 6.06f, 4.05f, .27f);
        foreach (int sign in new[] { -1, 1 })
        {
            Turned(1.31f * sign, 0, 16, (3.3f, 1.22f), (3.51f, 1.21f), (3.72f, .92f), (3.82f, .84f));
            Turned(1.31f * sign, 0, 8, (3.82f, .37f), (3.94f, .27f));
            Box(sign * 3.06f, 0, .59f, 2.83f, .09f, 2.84f, .017f, .51f);
            for (int i = -2; i <= 2; i++)
                Box(sign * 3.15f, i * .53f, .71f, 2.72f, .18f, .18f, .03f);
        }
        for (int i = -1; i <= 1; i++)
        {
            var x = i * .52f;
            Rod(new(x, .07f, -2.15f), new(x, 3.05f, -2.15f), .122f);
            Rod(new(x, 3.05f, -2.15f), new(x, 3.39f, -1.57f), .122f);
            Rod(new(x, 3.39f, -1.57f), new(x, 3.39f, 1.57f), .122f);
            Rod(new(x, 3.39f, 1.57f), new(x, 3.05f, 2.15f), .122f);
            Rod(new(x, 3.05f, 2.15f), new(x, .07f, 2.15f), .122f);
        }
    }

    private void Hood(float width, float height)
    {
        // Square ventilation elbow. The outlet looks towards local -Z.
        float y = height * .299f;
        Box(0, .018f * width, 0, .034f * height, width * .76f, width * .79f, .02f * width);
        Box(0, .032f * width, .03f * height, y, width * .68f, width * .65f);
        Vector3[] Cross(float angle)
        {
            var ahead = new Vector3(0, MathF.Sin(angle), MathF.Cos(angle));
            var centre = new Vector3(0, y, -.42f * width);
            Vector3 At(float x, float r) => centre + Vector3.Right * (width * x) + ahead * (r * width);
            return [At(.34f, .778f), At(-.34f, .778f), At(-.34f, .128f), At(.34f, .128f)];
        }
        var rings = Enumerable.Range(0, 13).Select(i => Cross(i * Mathf.Pi / 24)).ToList();
        rings.Add(rings[^1].Select(v => v + Vector3.Forward * (.09f * width)).ToArray());
        Sweep([.. rings]);
        Box(0, -.511f * width, y + width * .13f, y + width * .75f, .636f * width, .022f * width, shade: .16f);
        for (var i = 0; i < 7; i++)
        {
            float h = y + width * (.175f + i * .09f);
            Sweep([Rect(new(0, h, -.552f * width), .31f * width, .009f * width),
                Rect(new(0, h + .061f * width, -.506f * width), .31f * width, .009f * width)]);
        }
    }
}
