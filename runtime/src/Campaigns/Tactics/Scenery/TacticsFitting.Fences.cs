using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

internal sealed partial class TacticsFitting
{
    private void Screen(float length, float height)
    {
        // Stamped foot, two uprights, bottom rail and crossed steel mesh.
        for (int i = -1; i <= 1; i += 2)
        {
            float z = i * (length * .5f - .09f);
            Box(0, z, 0, .12f, .94f, .32f, .04f);
            Box(0, z, .12f, height, .27f, .25f, .05f);
        }
        Box(0, 0, .12f, 1.02f, .08f, length - .28f, shade: .51f);
        Box(0, 0, height - .12f, height, .14f, length - .29f);
        // Each diagonal ends at its intersection with the frame.
        float reach = length * .5f - .145f;
        for (int sign = -1; sign <= 1; sign += 2)
            for (float y = 1 - reach; y < height + reach; y += .43f)
            {
                float a = Math.Max(1, y - reach), b = Math.Min(height - .1f, y + reach);
                if (b <= a + .04f) continue;
                Rod(new(sign * .026f, a, sign * (a - y)), new(sign * .026f, b, sign * (b - y)), .067f, 6);
            }
    }

    private void Fence(float length, TacticsShape shape)
    {
        if (shape == TacticsShape.ElectricCorner)
        {
            Turned(0, 0, 10, (0, 1.095f), (.23f, 1.09f), (.43f, 1.055f), (11.6f, 1.07f), (11.86f, 1.12f), (12, 1.03f));
            for (int i = 0; i < 6; i++) Turned(0, 0, 10, (i * 2 + .68f, 1.13f), (i * 2 + .84f, 1.13f));
            return;
        }

        // Armour stops below the conductors. A full-height wall here
        // would hide the insulators as well as the space between wires.
        float thickness = length <= 1 ? .68f : .96f;
        Box(0, 0, 0, 7.65f, length, thickness);
        Box(0, 0, 7.64f, 7.81f, length, thickness + .09f);
        foreach (int sign in new[] { -1, 1 })
            foreach (float h in new[] { 1.09f, 3.68f, 6.53f })
                Box(0, sign * (.5f * thickness + .045f), h, h + .57f, length, .14f);
        for (int i = 0; i < 3; i++)
        {
            float h = 9.31f + i;
            Rod(new(length * -.5f, h, 0), new(length * .5f, h, 0), .063f);
        }
        if (shape != TacticsShape.ElectricPost) return;
        Box(0, -.64f, 0, 8.24f, .69f, .48f, .075f);
        Box(0, -.7f, 0, 1.12f, 1.12f, .57f, .18f);
        Box(0, -.24f, 7.81f, 12.01f, .37f, .73f, .13f);
        for (int i = 0; i < 3; i++)
        {
            float h = 9.31f + i;
            Turned(0, -.06f, 8, (h - .28f, .30f), (h - .11f, .48f), (h + .06f, .48f), (h + .19f, .32f));
            Box(0, -.60f, h - .21f, h + .15f, 1.14f, .42f, .08f);
        }
    }

    private void Tower()
    {
        Turned(0, 0, 16, (0, 2.53f), (.54f, 2.59f), (1.03f, 2.41f),
            (11.16f, 2.31f), (11.84f, 2.73f), (12.19f, 2.77f),
            (12.24f, 2.47f), (14.08f, 2.42f), (14.32f, 2.51f), (14.63f, 2.19f),
            (15.63f, 1.65f), (16.16f, .96f), (16.38f, .27f));
        foreach (var y in new[] { 2.83f, 9.34f, 10.34f, 11.34f })
            Turned(0, 0, 16, (y - .09f, 2.46f), (y + .13f, 2.46f));
        for (int i = 0; i < 8; i++)
        {
            float a = Mathf.Tau * i / 8;
            Vector3 At(float r, float y) => new(r * MathF.Cos(a), y, r * MathF.Sin(a));
            Rod(At(2.39f, 0), At(2.39f, 12.05f), .21f);
            Rod(At(2.24f, 14.31f), At(.73f, 16.49f), .12f);
            if ((i & 1) != 0) continue;
            Rod(At(2.47f, 14.28f), At(2.45f, 21.64f), .062f);
            Rod(At(1.42f, 15.61f), At(1.42f, 17.44f), .123f);
        }
        // The two buttresses face adjacent sides. The other orientations
        // show the upright rear wall rather than a second pair of braces.
        foreach (int side in new[] { 0, 1 })
        {
            Vector3[] Base(float y, float distance, float span, float length)
            {
                var x = side == 0 ? -distance : -1.06f;
                var z = side == 1 ? -distance : -1.06f;
                return Rect(new(x, y, z), side == 0 ? length : span, side == 1 ? length : span, .16f);
            }
            Sweep([Base(0, 3.32f, 1.04f, 2.31f), Base(.36f, 3.28f, .99f, 2.28f),
                Base(4.38f, 2.41f, .69f, 1.01f), Base(7.02f, 2.34f, .62f, .81f),
                Base(7.31f, 2.28f, .41f, .54f)]);
        }
        Rod(new(0, 16.12f, 0), new(0, 22.76f, 0), .08f);
    }
}
