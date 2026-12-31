using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The wire fences of the old maps, made out of what such a fence is made of: round posts, a rail along the top, woven wire between them
/// and a coil of barbed wire above. The picture says where the posts stand, how high it is and where it is torn.
/// </summary>
internal sealed class ClassicWireFence
{
    // Every piece was drawn a little higher or lower than the next; one fence has one rail.
    private const float High = 2.42f, Weave = .36f, Post = .05f, Rail = .021f, Coil = .15f, Strand = .0045f, Tear = .055f;
    private readonly StandardMaterial3D _mesh, _steel;

    internal static bool Is(string picture)
    {
        var name = System.IO.Path.GetFileName(picture.Replace('\\', '/'));
        return name.StartsWith("fence", StringComparison.OrdinalIgnoreCase) || name.StartsWith("vgat0", StringComparison.OrdinalIgnoreCase);
    }

    internal ClassicWireFence()
    {
        // Two sets of wires crossing: over and under each other, a round back to the light.
        const int size = 256;
        const float count = 4, thick = .042f;
        using var colour = Image.CreateEmpty(size, size, false, Image.Format.Rgba8);
        using var normal = Image.CreateEmpty(size, size, false, Image.Format.Rgba8);
        for (var y = 0; y < size; y++)
            for (var x = 0; x < size; x++)
            {
                float u = (x + .5f) / size * count, v = (y + .5f) / size * count;
                float Off(float at)
                {
                    at -= MathF.Floor(at);
                    return at > .5f ? at - 1 : at;
                }
                float rising = Off(u + v), falling = Off(u - v);
                var over = (((int)MathF.Floor(u + v + .5f) + (int)MathF.Floor(u - v + .5f)) & 1) == 0;
                bool first = Math.Abs(rising) < thick, second = Math.Abs(falling) < thick;
                var one = first && second ? over : first || !second && Math.Abs(rising) < Math.Abs(falling);
                var off = (one ? rising : falling) / thick;
                var cover = Math.Clamp((1.12f - Math.Abs(off)) * 4, 0, 1);
                var lean = Math.Clamp(off, -1, 1) * .7f;
                var worn = .5f + .5f * MathF.Sin(x * MathF.Tau / size * 3 + 2 * MathF.Sin(y * MathF.Tau / size * 2));
                colour.SetPixel(x, y, new Color(.30f + .07f * worn, .29f + .03f * worn, .26f, cover));
                normal.SetPixel(x, y, new Color(.5f + lean * .5f * .7071f, .5f - (one ? 1 : -1) * lean * .5f * .7071f, .5f + .5f * MathF.Sqrt(1 - lean * lean)));
            }
        colour.GenerateMipmaps();
        normal.GenerateMipmaps(true);
        _mesh = new StandardMaterial3D
        {
            AlbedoTexture = NativeHold.Keep(ImageTexture.CreateFromImage(colour)),
            NormalEnabled = true,
            NormalTexture = NativeHold.Keep(ImageTexture.CreateFromImage(normal)),
            Metallic = .35f,
            Roughness = .6f,
            // Laid out by where it stands in the world, so that one piece carries on where the last one stopped.
            Uv1Triplanar = true,
            Uv1WorldTriplanar = true,
            Uv1TriplanarSharpness = 32,
            Uv1Scale = Vector3.One / Weave,
            CullMode = BaseMaterial3D.CullModeEnum.Disabled,
            Transparency = BaseMaterial3D.TransparencyEnum.AlphaDepthPrePass,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic
        };
        _steel = new StandardMaterial3D { AlbedoColor = new Color(.27f, .25f, .22f), Metallic = .4f, Roughness = .62f };
    }

    /// <summary>One piece. The picture is straightened, <paramref name="foot"/> is its row on the ground, and <paramref name="at"/> tells where a point of it is.</summary>
    internal ArrayMesh Build(Color[,] picture, float foot, float pixels, Func<float, float, Vector3> at)
    {
        int width = picture.GetLength(0), rows = picture.GetLength(1);
        bool Drawn(int x, int y) => x >= 0 && y >= 0 && x < width && y < rows && picture[x, y].A != 0;
        // The rail is the first line drawn right across. What rises above it is the coil.
        var rail = Enumerable.Range(0, Math.Max(1, rows / 3)).FirstOrDefault(y => Enumerable.Range(0, width).Count(x => Drawn(x, y)) >= width * .8f, Math.Min(12, rows - 1));
        var ground = Math.Min(rows - 1, (int)foot);
        const float high = High;
        Vector3 begin = at(0, foot) with { Y = 0 }, end = at(width, foot) with { Y = 0 };
        var length = begin.DistanceTo(end);
        var along = (end - begin) / length;
        var across = along.Cross(Vector3.Up);
        Vector3 Spot(float way, float height, float aside = 0) => begin + along * way + Vector3.Up * height + across * aside;
        var sheet = new Faces();
        var steel = new Faces();

        // Woven wire, but for where it is torn.
        bool Torn(float way, float height)
        {
            int x = (int)(way / length * width), y = (int)(foot - height * pixels), seen = 0, all = 0;
            for (var dx = -3; dx <= 3; dx++) for (var dy = -3; dy <= 3; dy++) if (x + dx >= 0 && x + dx < width && y + dy > rail + 2 && y + dy < ground - 2)
            {
                all++;
                if (Drawn(x + dx, y + dy)) seen++;
            }
            return all > 12 && seen < all * .12f;
        }
        int columns = Math.Max(1, (int)MathF.Round(length / Tear)), levels = Math.Max(1, (int)MathF.Round((high - .03f) / Tear));
        var level = (high - .03f) / levels;
        var step = length / columns;
        for (var column = 0; column < columns; column++)
            for (var from = 0; from < levels;)
            {
                if (Torn((column + .5f) * step, .03f + (from + .5f) * level))
                {
                    from++;
                    continue;
                }
                var to = from + 1;
                while (to < levels && !Torn((column + .5f) * step, .03f + (to + .5f) * level)) to++;
                // Whole stretches are one face.
                var last = column;
                if (from == 0 && to == levels) while (last + 1 < columns && Enumerable.Range(0, levels).All(row => !Torn((last + 1.5f) * step, .03f + (row + .5f) * level))) last++;
                sheet.Quad(Spot(column * step, .03f + to * level), Spot((last + 1) * step, .03f + to * level), Spot((last + 1) * step, .03f + from * level), Spot(column * step, .03f + from * level), across);
                if (last > column)
                {
                    column = last;
                    break;
                }
                from = to;
            }

        void Tube(Vector3 from, Vector3 to, float thick, int sides)
        {
            var way = (to - from).Normalized();
            var side = way.Cross(Math.Abs(way.Y) > .9f ? Vector3.Right : Vector3.Up).Normalized();
            var up = side.Cross(way);
            Vector3 Round(float turn) => side * MathF.Cos(turn * MathF.Tau / sides) + up * MathF.Sin(turn * MathF.Tau / sides);
            for (var turn = 0; turn < sides; turn++) steel.Quad(from + Round(turn) * thick, to + Round(turn) * thick, to + Round(turn + 1) * thick, from + Round(turn + 1) * thick, Round(turn + .5f));
        }
        Tube(Spot(0, high), Spot(length, high), Rail, 7);
        Tube(Spot(0, .05f), Spot(length, .05f), Strand, 3);
        Tube(Spot(0, high * .5f), Spot(length, high * .5f), Strand, 3);

        // Posts: where the picture is painted from top to bottom.
        for (var x = 0; x < width; x++)
        {
            bool Solid(int column) => column < width && Enumerable.Range(rail, Math.Max(1, ground - rail - 3)).Count(y => Drawn(column, y)) > (ground - rail - 3) * .9f;
            if (!Solid(x)) continue;
            var last = x;
            while (Solid(last + 1)) last++;
            if (last - x >= 2)
            {
                var way = (x + last + 1) / 2f / width * length;
                var top = high + .07f;
                Tube(Spot(way, -.1f), Spot(way, top), Post, 10);
                for (var turn = 0; turn < 10; turn++)
                {
                    Vector3 Edge(float at) => along * (MathF.Cos(at * MathF.Tau / 10) * Post) + across * (MathF.Sin(at * MathF.Tau / 10) * Post);
                    steel.Quad(Spot(way, top) + Edge(turn), Spot(way, top + .035f), Spot(way, top + .035f), Spot(way, top) + Edge(turn + 1), (Edge(turn + .5f).Normalized() + Vector3.Up).Normalized());
                }
            }
            x = last;
        }

        // The coil starts and ends on the rail of every piece, so that the next one takes it over.
        var turns = Math.Max(1, (int)MathF.Round(length / .27f));
        var parts = turns * 11;
        var before = Coiled(0);
        Vector3 Coiled(int part)
        {
            var turn = part / 11f * MathF.Tau;
            var wander = MathF.Sin(part / (float)parts * MathF.Tau) * .02f;
            return Spot(part / (float)parts * length + MathF.Sin(turn) * .05f, high + Rail + Coil - MathF.Cos(turn) * Coil + wander, MathF.Sin(turn) * Coil);
        }
        for (var part = 1; part <= parts; part++)
        {
            var next = Coiled(part);
            Tube(before, next, Strand, 3);
            if (part % 2 == 0)
            {
                var way = (next - before).Normalized();
                var out_ = way.Cross(Vector3.Up + along * .3f).Normalized();
                Tube(next - out_ * .02f, next + out_ * .02f, .0022f, 3);
                Tube(next + way * .008f - way.Cross(out_) * .02f, next + way * .008f + way.Cross(out_) * .02f, .0022f, 3);
            }
            before = next;
        }
        var mesh = NativeHold.Keep(new ArrayMesh());
        sheet.Close(mesh, _mesh);
        steel.Close(mesh, _steel);
        return mesh;
    }
}
