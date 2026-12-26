using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal static partial class ClassicRoofSurface
{
    // The hangar with the round roof. Its picture shows the roof, the windows under its high side and its front gable at once; each of
    // them stands where it belongs and wears its own part of the picture. What the picture hides wears plain sheet metal.
    private static ArrayMesh Barrel(ClassicVaultShape vault, int wide, int deep, Image sheet, Vector3 tone, ClassicFinish? finish, ClassicFinishes finishes, StandardMaterial3D lining, float radius)
    {
        const float thick = .07f;
        const int slices = 28;
        var column = Fo1HexMath.ColumnSpacingMeters * 2;
        float low = vault.Columns[0] * column, high = vault.Columns[1] * column, back = vault.Rows[0] * 2, front = vault.Rows[1] * 2;
        // Something higher up is drawn further up the picture, over ground that lies behind it.
        Vector2 Spot(Vector3 at) => new(Math.Clamp((-at.X - 1.555f * at.Y) / (wide * column), .002f, .998f), Math.Clamp((at.Z - 2.69f * at.Y) / (deep * 2f), .002f, .998f));
        Vector3 On(float share, float z, float lift = 0) => new(-Mathf.Lerp(high, low, share), vault.At(share) + lift, z);
        void Put(Faces into, Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 up) => into.Quad(a, b, c, d, up, Spot(a), Spot(b), Spot(c), Spot(d));
        Vector3 Up(float share)
        {
            var way = On(Math.Min(1, share + .02f), 0) - On(Math.Max(0, share - .02f), 0);
            return new Vector3(-way.Y, way.X, 0).Normalized() is var up && up.Y < 0 ? -up : up;
        }
        var above = new Faces();
        var below = new Faces();
        var plain = new Faces();
        var metal = new Faces();
        const float sill = -.12f, over = .45f;
        for (var slice = 0; slice < slices; slice++)
        {
            float a = slice / (float)slices, b = (slice + 1f) / slices;
            var up = Up((a + b) / 2);
            for (var z = back - over; z < front + over - .01f; z += 2)
            {
                var end = Math.Min(z + 2, front + over);
                Put(above, On(a, z, thick), On(b, z, thick), On(b, end, thick), On(a, end, thick), up);
                Put(below, On(a, z), On(b, z), On(b, end), On(a, end), -up);
            }
            foreach (var z in new[] { back - over, front + over }) Put(plain, On(a, z), On(b, z), On(b, z, thick), On(a, z, thick), new(0, 0, z < front ? -1 : 1));
            Vector3 Foot(float share, float z) => On(share, z) with { Y = sill };
            Put(above, Foot(a, front), Foot(b, front), On(b, front), On(a, front), Vector3.Back);
            Put(plain, Foot(a, front - .06f), Foot(b, front - .06f), On(b, front - .06f), On(a, front - .06f), Vector3.Forward);
            Put(plain, Foot(a, back), Foot(b, back), On(b, back), On(a, back), Vector3.Forward);
            Put(plain, Foot(a, back + .06f), Foot(b, back + .06f), On(b, back + .06f), On(a, back + .06f), Vector3.Back);
        }
        for (var z = back; z < front - .01f; z += 2)
            foreach (var share in new[] { 0f, 1f })
            {
                var end = Math.Min(z + 2, front);
                var side = share == 0 ? Vector3.Left : Vector3.Right;
                Vector3 p = On(share, z), q = On(share, end);
                if (p.Y <= sill + .02f) continue;
                Put(share == 0 ? above : plain, p with { Y = sill }, q with { Y = sill }, q, p, side);
                Put(plain, p with { Y = sill } - side * .06f, q with { Y = sill } - side * .06f, q - side * .06f, p - side * .06f, -side);
            }
        // Wind turns these to draw the heat out.
        foreach (var vent in vault.Vents ?? [])
        {
            var foot = On(vent[0], vent[1] * 2, thick - .05f);
            const int fins = 16, rings = 7;
            const float size = .62f;
            Vector3 Round(int fin, int ring, float grow)
            {
                var turn = Mathf.Tau * fin / fins;
                var tilt = Mathf.Lerp(-1.05f, 1.5f, ring / (float)rings);
                var wide_ = MathF.Cos(tilt) * size * grow;
                turn += ring * .09f;
                return foot + new Vector3(MathF.Cos(turn) * wide_, .72f + MathF.Sin(tilt) * size, MathF.Sin(turn) * wide_);
            }
            for (var fin = 0; fin < fins; fin++)
            {
                float turn = Mathf.Tau * fin / fins, next = Mathf.Tau * (fin + 1) / fins;
                Vector3 one = new(MathF.Cos(turn) * .36f, 0, MathF.Sin(turn) * .36f), two = new(MathF.Cos(next) * .36f, 0, MathF.Sin(next) * .36f);
                Put(metal, foot + one, foot + two, foot + two + Vector3.Up * .3f, foot + one + Vector3.Up * .3f, (one + two).Normalized());
                for (var ring = 0; ring < rings; ring++)
                {
                    // Every blade starts under the one before it.
                    Vector3 a = Round(fin, ring, 1), b = Round(fin + 1, ring, .84f), c = Round(fin + 1, ring + 1, .84f), d = Round(fin, ring + 1, 1);
                    var out_ = ((a + b + c + d) / 4 - foot - Vector3.Up * .72f).Normalized();
                    Put(metal, a, b, c, d, out_);
                }
            }
        }
        sheet.GenerateMipmaps();
        var skin = ClassicWallCutaway.From(NativeHold.Keep(new StandardMaterial3D { AlbedoTexture = NativeHold.Keep(ImageTexture.CreateFromImage(sheet)), Roughness = .75f }), radius, true);
        finishes.Apply(skin, finish);
        var sheetMetal = ClassicWallCutaway.From(NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new Color(tone.X, tone.Y, tone.Z), Roughness = .8f }), radius);
        finishes.Apply(sheetMetal, finish);
        var bare = ClassicWallCutaway.From(NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new Color(.27f, .33f, .33f), Roughness = .55f, Metallic = .4f }), radius);
        var mesh = NativeHold.Keep(new ArrayMesh());
        above.Close(mesh, skin);
        below.Close(mesh, sheetMetal);
        plain.Close(mesh, sheetMetal);
        metal.Close(mesh, bare);
        return mesh;
    }
}
