using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A solid stand-in for one object, made from its original picture and changing with its frames.</summary>
internal sealed partial class ClassicDrawnProp : MeshInstance3D
{
    private ClassicDrawnProps _shapes = null!;
    private string _path = "";
    private int _rotation;

    private Color? _veil;
    internal void Configure(ClassicDrawnProps shapes, string path, int rotation, int frame, uint flags = 0)
    {
        (_shapes, _path, _rotation) = (shapes, path, rotation);
        _veil = Veil(flags);
        Show(frame);
    }

    // The original draws some things as coloured light or glass over what is behind them.
    private static Color? Veil(uint flags) => (flags & 0xf4000) switch
    {
        0 => null,
        var kind when (kind & 0x4000) != 0 => new(1, .12f, .06f, .5f),
        var kind when (kind & 0x10000) != 0 => new(.78f, .84f, 1, .3f),
        var kind when (kind & 0x20000) != 0 => new(.3f, .9f, 1, .3f),
        var kind when (kind & 0x40000) != 0 => new(.95f, .95f, .95f, .22f),
        _ => new(.95f, 1, .25f, .38f),
    };

    /// <summary>
    /// Hangs a flat thing on the wall it was painted against. It slides along the original line of sight, so the
    /// picture stays where it was, until its back is in the wall and its face is clear of it.
    /// </summary>
    internal void Hang(ClassicDrawnWall walls, Vector3 anchor, int frame)
    {
        var shape = _shapes.Shape(_path, _rotation, frame);
        if (shape.Panel is { } panel && !shape.Flat) Hang(this, panel, walls, anchor);
    }

    /// <summary>The same for a model that stands for a flat thing.</summary>
    internal static void Hang(Node3D thing, ClassicPanel panel, ClassicDrawnWall walls, Vector3 anchor)
    {
        if (panel.Seat(walls, anchor) is not { } offset) return;
        thing.Position += offset;
        thing.SetMeta("hung_on_wall", offset.Y);
    }

    internal void Show(int frame)
    {
        var (mesh, flat, _) = _shapes.Shape(_path, _rotation, frame);
        Mesh = mesh;
        CastShadow = flat || _veil is not null ? ShadowCastingSetting.Off : ShadowCastingSetting.On;
        if (_veil is not { } veil || mesh.GetSurfaceCount() == 0 || mesh.SurfaceGetMaterial(0) is not StandardMaterial3D solid) return;
        MaterialOverride = NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoTexture = solid.AlbedoTexture,
            AlbedoColor = veil,
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            EmissionEnabled = true,
            Emission = new Color(veil.R, veil.G, veil.B) * .25f,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmaps,
        });
    }
}

/// <summary>A picture that is one upright board: the way it runs, where its face is, its middle, and whether it is off the ground, and half its length.</summary>
internal readonly record struct ClassicPanel(bool AlongX, float Face, float Middle, bool Raised, float Half = 0, float Depth = 0)
{
    /// <summary>Translate a hanging along its original sightline until its back enters the wall.</summary>
    internal Vector3? Seat(ClassicDrawnWall walls, Vector3 anchor)
    {
        var along = (AlongX ? anchor.X : anchor.Z) + Middle;
        var across = (AlongX ? anchor.Z : anchor.X) + Face;
        // A drawn panel gives its front. A finished mesh gives the centre of its thickness.
        var proud = Depth > 0 ? Depth / 2 - Math.Min(.015f, Depth * .17f) : .055f;
        float? front = null;
        for (var part = -1; part <= 1; part++)
            if (walls.Face(AlongX, along + part * Half * .85f, across, 1.25f, proud) is { } face &&
                (front is not { } best || (AlongX ? face > best : face < best))) front = face;
        if (front is not { } wall) return null;
        var gap = AlongX ? across - wall : wall - across;
        if (Math.Abs(proud - gap) < .001f || gap > proud && !Raised) return null;
        // These are the same horizontal and vertical pixel slopes as the drawn wall.
        var direction = walls.Sightline;
        return direction * ((proud - gap) / (AlongX ? direction.Z : -direction.X));
    }
}

/// <summary>
/// Finds the simplest box on the ground whose outline in the original view is the picture's own, cuts everything
/// away that the picture does not show, and lays the picture back over what is left. Pictures with no height to them
/// lie on the ground. The result is closed all round and looks as it always did from the original view.
/// </summary>
internal sealed class ClassicDrawnProps(ClassicArtCache art, ClassicBlockoutPolicy policy, ClassicOwnedWorldAssets? assets = null, bool second = false)
{
    // Pixels of the original view covered by one metre along each ground axis.
    private static readonly float AcrossX = 16 * MathF.Sqrt(3), AcrossZ = 16;
    private const float DownX = .25f, DownZ = .75f;
    // Lower than this it lies on the ground; higher above its own hex than this it hangs.
    private const int Lying = 7, Hanging = 40;
    private const float Panel = .16f, Patch = .012f;
    private const int Finest = 48;
    private readonly Dictionary<(string, int, int), (ArrayMesh Mesh, bool Flat, ClassicPanel? Panel)> _shapes = [];

    internal (ArrayMesh Mesh, bool Flat, ClassicPanel? Panel) Shape(string path, int rotation, int frame)
    {
        var key = (path.ToLowerInvariant(), rotation, frame);
        if (!_shapes.TryGetValue(key, out var shape)) _shapes.Add(key, shape = Make(path, art.Frame(path, rotation, frame), assets is null ? null : ClassicOwnedWorldAssets.Pile(path, second)));
        return shape;
    }

    private static NoiseTexture2D? _ripples;
    private static NoiseTexture2D Ripples => _ripples ??= new() { Width = 256, Height = 256, Seamless = true, AsNormalMap = true, BumpStrength = 5, Noise = NativeHold.Keep(new FastNoiseLite { Frequency = .014f, FractalOctaves = 2 }) };
    private static ClassicSpill Kind(string path)
    {
        var name = path[(path.LastIndexOfAny(['/', '\\']) + 1)..];
        return name.StartsWith("blood", StringComparison.OrdinalIgnoreCase) ? ClassicSpill.Blood :
            name.StartsWith("slim", StringComparison.OrdinalIgnoreCase) || name.StartsWith("goop", StringComparison.OrdinalIgnoreCase) ? ClassicSpill.Sludge : ClassicSpill.None;
    }

    // Blood, slime and standing liquid shine.
    private static bool Wet(string path)
    {
        var name = path[(path.LastIndexOfAny(['/', '\\']) + 1)..];
        return new[] { "blood", "slim", "goop", "water", "cavwater" }.Any(kind => name.StartsWith(kind, StringComparison.OrdinalIgnoreCase));
    }

    private static Vector3 Ground(float x, float y)
    {
        var point = ClassicMapProjection.World(4816 + x, 11 + y);
        return new((float)point.X, 0, (float)point.Z);
    }

    private (ArrayMesh, bool, ClassicPanel?) Make(string path, (ImageTexture Texture, Fallout1NativeFrmFrame Frame) picture, string? pile = null)
    {
        var frame = picture.Frame;
        int width = frame.Width, height = frame.Height;
        var mask = Unshadowed(picture.Texture, frame);
        bool Solid(int x, int y) => x >= 0 && y >= 0 && x < width && y < height && mask[y * width + x];
        int left = width, right = -1, top = height, low = -1;
        for (var y = 0; y < height; y++)
            for (var x = 0; x < width; x++)
                if (Solid(x, y))
                {
                    left = Math.Min(left, x);
                    right = Math.Max(right, x);
                    top = Math.Min(top, y);
                    low = Math.Max(low, y);
                }
        var mesh = NativeHold.Keep(new ArrayMesh());
        if (right < 0) return (mesh, true, null);
        if (pile is not null)
        {
            var (surface, grain) = assets!.PileSurface(pile);
            var foot = -height + frame.DirectionY + frame.FrameY + low + 1;
            ClassicPile.Build(mesh, pile, surface, grain, picture.Texture, frame, mask, foot < -Hanging ? -foot : 0, Ground, policy.PixelsPerMeter);
            return (mesh, false, null);
        }
        // Screen position of the picture's corner, measured from the object's own hex.
        var originX = -width / 2f + frame.DirectionX + frame.FrameX;
        var originY = -height + frame.DirectionY + frame.FrameY;
        int wide = right - left + 1, tall = low - top + 1;
        var sums = new int[wide, tall + 1];
        for (var x = 0; x < wide; x++) for (var y = 0; y < tall; y++) sums[x, y + 1] = sums[x, y] + (Solid(left + x, top + y) ? 1 : 0);
        var filled = Enumerable.Range(0, wide).Sum(x => sums[x, tall]);
        // The nearest corner stands somewhere along the foot of the picture. Each place gives one possible box.
        float best = 0, rise = 0;
        var corner = -1;
        // Something mostly open, such as a gate, a frame or a pole, is one upright panel.
        var open = filled < .42f * wide * tall;
        for (var at = 0; at <= wide; at += open ? wide : 1)
        {
            var up = tall - DownZ * at - DownX * (wide - at);
            if (up < 0) continue;
            float inside = 0, area = 0;
            for (var x = 0; x < wide; x++)
            {
                var foot = tall - (x >= at ? (x - at) * DownX : (at - x) * DownZ);
                var far = wide - at;
                var roof = tall - DownZ * at - up - (x < far ? DownX * x : DownX * far - DownZ * (x - far));
                int from = Math.Clamp((int)MathF.Round(roof), 0, tall), to = Math.Clamp((int)MathF.Round(foot), from, tall);
                area += to - from;
                inside += sums[x, to] - sums[x, from];
            }
            var match = inside / Math.Max(1, area + filled - inside);
            if (match > best) (best, rise, corner) = (match, up, at);
        }
        var foot0 = originY + top + tall;
        var hung = foot0 < -Hanging ? -foot0 : 0;
        var material = NativeHold.Keep(new StandardMaterial3D
        {
            Roughness = .9f,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
            TextureRepeat = false,
        });
        if (corner < 0 || rise < Lying || Kind(path) != ClassicSpill.None)
        {
            // Everything drawn lies on the ground, or on whatever holds it up.
            Vector3 Lay(float x, float y) => Ground(originX + x, originY + y + hung) + Vector3.Up * (hung / policy.PixelsPerMeter + Patch);
            var patch = new Faces();
            patch.Quad(Lay(left, top), Lay(right + 1, top), Lay(right + 1, low + 1), Lay(left, low + 1), Vector3.Up,
                new(left / (float)width, top / (float)height), new((right + 1) / (float)width, top / (float)height),
                new((right + 1) / (float)width, (low + 1) / (float)height), new(left / (float)width, (low + 1) / (float)height));
            material.AlbedoTexture = new ClassicPictureCloth(picture.Texture, frame, mask, Wet(path) ? 1.25f : .7f, Kind(path)).Sheet();
            material.Transparency = BaseMaterial3D.TransparencyEnum.Alpha;
            if (Wet(path))
            {
                material.Roughness = path.Contains("blood", StringComparison.OrdinalIgnoreCase) ? .42f : .12f;
                material.MetallicSpecular = .45f;
            }
            if (Kind(path) == ClassicSpill.Sludge)
            {
                // Sludge gives off a little light of its own and ripples slowly.
                material.EmissionEnabled = true;
                material.EmissionTexture = material.AlbedoTexture;
                material.EmissionOperator = BaseMaterial3D.EmissionOperatorEnum.Multiply;
                material.Emission = new(.35f, .55f, .2f);
                material.EmissionEnergyMultiplier = .5f;
                material.NormalEnabled = true;
                material.NormalTexture = Ripples;
                material.NormalScale = .5f;
                material.Uv1Scale = Vector3.One;
            }
            material.CullMode = BaseMaterial3D.CullModeEnum.Disabled;
            patch.Close(mesh, material);
            return (mesh, true, null);
        }
        using (var sheet = Spread(picture.Texture, frame, mask)) material.AlbedoTexture = ClassicPictureCloth.Smooth(sheet);
        var near = Ground(originX + left + corner, foot0 + hung) + Vector3.Up * (hung / policy.PixelsPerMeter);
        var span = new Vector3(Math.Max(Panel, (wide - corner) / AcrossX), rise / policy.PixelsPerMeter, Math.Max(Panel, corner / AcrossZ));
        var step = Math.Max(.035f, Math.Max(span.X, Math.Max(span.Y, span.Z)) / Finest);
        var count = new Vector3I(Math.Max(1, (int)MathF.Round(span.X / step)), Math.Max(1, (int)MathF.Round(span.Y / step)), Math.Max(1, (int)MathF.Round(span.Z / step)));
        var from0 = near + Vector3.Forward * span.Z;
        var solid = new ClassicSolid(from0, span, count, policy.PixelsPerMeter);
        // Most made things have a matching far side. A picture mirrored through the middle of the box shows that side.
        ClassicSolidView View(bool acrossX, bool acrossZ)
        {
            var middle = from0 + span / 2;
            var turn = new Transform3D(Basis.FromScale(new(acrossX ? -1 : 1, 1, acrossZ ? -1 : 1)), new(acrossX ? 2 * middle.X : 0, 0, acrossZ ? 2 * middle.Z : 0));
            return new(turn, mask, width, height, new(originX, originY), new(Vector2.Zero, Vector2.One));
        }
        var seen = View(false, false);
        ClassicSolidView[] views = [seen, View(false, true), View(true, false), View(true, true)];
        // Depth added to a panel does not show in its picture.
        var panel = corner == 0 || corner == wide;
        var kept = solid.Carve([seen], panel ? 1 : 2);
        if (!panel)
        {
            var whole = solid.Covered(kept, seen);
            var lengthwise = span.X >= span.Z ? 1 : 2;
            foreach (var sides in new int[][] { [0, 1, 2, 3], [0, lengthwise], [0, 3 - lengthwise] })
            {
                var closer = solid.Carve([.. sides.Select(side => views[side])], 2);
                if (solid.Covered(closer, seen) < whole * .96f) continue;
                kept = closer;
                break;
            }
        }
        // A flat board or frame, with the plane its picture is on.
        ClassicPanel? board = corner == wide || corner == 0 ? corner == 0 ? new(true, near.Z, near.X + span.X / 2, foot0 < -10, span.X / 2) : new(false, near.X, near.Z - span.Z / 2, foot0 < -10, span.Z / 2) : null;
        return (mesh, !solid.Close(mesh, kept, views, material), board);
    }

    // The drawn shadow beside a thing is as good as black and reaches its outline. The light throws a real one.
    internal static bool[] Unshadowed(ImageTexture texture, Fallout1NativeFrmFrame frame)
    {
        using var image = texture.GetImage();
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgba8);
        return Unshadowed(image.GetData(), frame);
    }

    /// <summary>The same from the picture's colours, four bytes for each pixel.</summary>
    internal static bool[] Unshadowed(byte[] data, Fallout1NativeFrmFrame frame)
    {
        int width = frame.Width, height = frame.Height;
        var mask = frame.PaletteIndexes.Select(index => index != 0).ToArray();
        bool Dark(int index) => mask[index] && .2126f * data[index * 4] + .7152f * data[index * 4 + 1] + .0722f * data[index * 4 + 2] < 20;
        var state = new byte[mask.Length];
        var edge = new Queue<int>();
        var result = mask.ToArray();
        var drawn = mask.Count(solid => solid);
        IEnumerable<int> Beside(int index)
        {
            if (index % width > 0) yield return index - 1;
            if (index % width < width - 1) yield return index + 1;
            if (index >= width) yield return index - width;
            if (index < mask.Length - width) yield return index + width;
        }
        for (var start = 0; start < mask.Length; start++)
        {
            if (state[start] != 0 || !Dark(start) || !(start % width == 0 || start % width == width - 1 || start < width || start >= mask.Length - width || Beside(start).Any(next => !mask[next]))) continue;
            var patch = new List<int>();
            edge.Enqueue(start);
            state[start] = 1;
            while (edge.TryDequeue(out var index))
            {
                patch.Add(index);
                foreach (var next in Beside(index)) if (state[next] == 0 && Dark(next))
                {
                    state[next] = 1;
                    edge.Enqueue(next);
                }
            }
            if (patch.Count >= Math.Max(12, drawn * .02f)) foreach (var index in patch) result[index] = false;
        }
        // Dark places inside a thing, such as the space under a car, belong to it.
        var inner = result.ToArray();
        for (var index = 0; index < mask.Length; index++)
        {
            if (result[index] || !mask[index]) continue;
            bool Found(int step, int steps)
            {
                for (var at = 1; at <= steps; at++) if (result[index + at * step]) return true;
                return false;
            }
            int x = index % width, y = index / width;
            inner[index] = Found(-1, x) && Found(1, width - 1 - x) || Found(-width, y) && Found(width, height - 1 - y);
        }
        var kept = result.Count(solid => solid) >= drawn * .45f ? inner : mask;
        // A stray dot far from the thing itself would stretch it.
        var most = kept.Count(solid => solid);
        var parts = ClassicPile.Parts(kept, width, height);
        if (parts.Any(part => part.Count > most / 2)) foreach (var part in parts.Where(part => part.Count <= 3)) foreach (var index in part) kept[index] = false;
        return kept;
    }

    // Carries the colours at the outline outwards, so that nothing beside the picture shows on the solid.
    internal static Image Spread(ImageTexture texture, Fallout1NativeFrmFrame frame, bool[]? mask = null)
    {
        int width = frame.Width, height = frame.Height;
        using var image = texture.GetImage();
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgba8);
        var from = Enumerable.Range(0, width * height).Select(index => (mask is null ? frame.PaletteIndexes[index] != 0 : mask[index]) ? index : -1).ToArray();
        var edge = new Queue<int>(Enumerable.Range(0, from.Length).Where(index => from[index] >= 0));
        while (edge.TryDequeue(out var index))
            foreach (var (x, y) in new[] { (index % width - 1, index / width), (index % width + 1, index / width), (index % width, index / width - 1), (index % width, index / width + 1) })
                if (x >= 0 && y >= 0 && x < width && y < height && from[y * width + x] < 0)
                {
                    from[y * width + x] = from[index];
                    edge.Enqueue(y * width + x);
                }
        var data = image.GetData();
        var spread = new byte[width * height * 4];
        for (var index = 0; index < from.Length; index++)
        {
            if (from[index] < 0) continue;
            Array.Copy(data, from[index] * 4, spread, index * 4, 3);
            spread[index * 4 + 3] = 255;
        }
        return NativeHold.Keep(Image.CreateFromData(width, height, false, Image.Format.Rgba8, spread));
    }
}

/// <summary>Four-sided faces gathered into one surface of a mesh.</summary>
internal sealed class Faces
{
    private readonly List<Vector3> _points = [], _normals = [];
    private readonly List<Vector2> _picture = [];
    private readonly List<int> _order = [];

    internal void Triangle(Vector3 a, Vector3 b, Vector3 c, Vector3 normal, Vector2 at, Vector2 bt, Vector2 ct)
    {
        var face = (c - a).Cross(b - a);
        if (face.LengthSquared() <= 1e-16f) return;
        var start = _points.Count;
        _points.AddRange([a, b, c]);
        _normals.AddRange([normal, normal, normal]);
        _picture.AddRange([at, bt, ct]);
        _order.AddRange(face.Dot(normal) > 0 ? [start, start + 1, start + 2] : [start, start + 2, start + 1]);
    }

    internal void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, Vector2 at = default, Vector2 bt = default, Vector2 ct = default, Vector2 dt = default)
    {
        var start = _points.Count;
        _points.AddRange([a, b, c, d]);
        _normals.AddRange([normal, normal, normal, normal]);
        _picture.AddRange([at, bt, ct, dt]);
        _order.AddRange((c - a).Cross(b - a).Dot(normal) > 0
            ? [start, start + 1, start + 2, start, start + 2, start + 3] : [start, start + 2, start + 1, start, start + 3, start + 2]);
    }

    internal void Close(ArrayMesh mesh, Material material)
    {
        if (_points.Count == 0) return;
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = _points.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = _normals.ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = _picture.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = _order.ToArray();
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
    }
}
