using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed class ClassicArtCache(Func<string, byte[]> read)
{
    private readonly byte[] _palette = read("color.pal");
    private readonly Dictionary<string, byte[]> _bytes = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, (ImageTexture Texture, Fallout1NativeFrmFrame Frame)> _frames = [];
    private readonly Dictionary<string, ImageTexture> _floors = [];
    private readonly Dictionary<string, ImageTexture> _floorNormals = [];
    internal int DecodedFrames => _frames.Count;

    internal byte[] Read(string path)
    {
        if (_bytes.TryGetValue(path, out var bytes)) return bytes;
        try { bytes = read(path); }
        catch (Exception error) when (error is IOException or InvalidDataException && Child(path))
        {
            // Some releases left the pictures of the children out, though every child is still there and speaks. A small grown-up stands in.
            bytes = read(Grown(path));
            _small.Add(path);
        }
        _bytes.Add(path, bytes);
        return bytes;
    }
    private readonly HashSet<string> _small = new(StringComparer.OrdinalIgnoreCase);
    private static bool Child(string path) => path[(path.LastIndexOfAny(['/', '\\']) + 1)..].StartsWith("nachld", StringComparison.OrdinalIgnoreCase);
    private static string Grown(string path)
    {
        var at = path.LastIndexOfAny(['/', '\\']) + 1;
        return path[..at] + "nmpeas" + path[(at + 6)..];
    }
    private static Fallout1NativeFrmFrame Shrink(Fallout1NativeFrmFrame frame)
    {
        const float share = .68f;
        int width = Math.Max(1, (int)(frame.Width * share)), height = Math.Max(1, (int)(frame.Height * share));
        var pixels = new byte[width * height];
        for (var y = 0; y < height; y++) for (var x = 0; x < width; x++) pixels[y * width + x] = frame.PaletteIndexes[Math.Min(frame.Height - 1, (int)((y + .5f) / share)) * frame.Width + Math.Min(frame.Width - 1, (int)((x + .5f) / share))];
        return frame with { Width = (ushort)width, Height = (ushort)height, PaletteIndexes = pixels };
    }

    /// <summary>Whether the archive holds only a coloured card with a few words on it where this picture should be.</summary>
    internal bool Placeholder(string path)
    {
        if (_placeholders.TryGetValue(path, out var known)) return known;
        var (_, frame) = Frame(path);
        if (frame.Width > 48 || frame.Height > 24 || frame.PaletteIndexes.Contains((byte)0)) return _placeholders[path] = false;
        var (index, count) = frame.PaletteIndexes.CountBy(value => value).MaxBy(pair => pair.Value);
        int red = _palette[index * 3], green = _palette[index * 3 + 1], blue = _palette[index * 3 + 2];
        return _placeholders[path] = count > frame.PaletteIndexes.Length * .4f && Math.Max(red, green) > 36 && Math.Min(red, green) < 3 && blue < 3;
    }
    private readonly Dictionary<string, bool> _placeholders = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>How far a model of this picture is turned. Most scenery has one picture, whichever way its map row faces.</summary>
    internal int Turn(string path, int rotation)
    {
        if (rotation == 0 || !path.EndsWith(".frm", StringComparison.OrdinalIgnoreCase)) return rotation;
        var bytes = Read(path);
        for (var side = 1; side < 6; side++)
            if (System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(34 + side * 4)) != System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(34))) return rotation;
        return 0;
    }

    internal (ImageTexture Texture, Fallout1NativeFrmFrame Frame) Frame(string path, int rotation = 0, int index = 0)
    {
        var extension = Path.GetExtension(path);
        if (extension.Length == 4 && extension.StartsWith(".fr", StringComparison.OrdinalIgnoreCase) && extension[3] is >= '0' and <= '5')
            path = path[..^1] + rotation.ToString(System.Globalization.CultureInfo.InvariantCulture);
        var key = $"{path.ToLowerInvariant()}:{rotation}:{index}";
        if (_frames.TryGetValue(key, out var result)) return result;
        var frame = Fallout1NativeFrmReader.ReadFrame(Read(path), rotation, index);
        if (_small.Contains(path)) frame = Shrink(frame);
        using var image = Decode(frame);
        result = (NativeHold.Keep(ImageTexture.CreateFromImage(image)), frame);
        _frames.Add(key, result);
        return result;
    }

    // Keep the changing pixels of a source animation over an owned 3D base.
    // Compare in the shared FRM anchor space, including trimmed frame edges.
    internal (ImageTexture Texture, Vector2 Offset)[] AnimatedOverlay(string path, int rotation)
    {
        var first = Frame(path, rotation).Frame;
        var frames = Enumerable.Range(0, first.FramesPerDirection).Select(i => Frame(path, rotation, i).Frame).ToArray();
        static int Left(Fallout1NativeFrmFrame f) => f.DirectionX + f.FrameX - f.Width / 2;
        static int Top(Fallout1NativeFrmFrame f) => f.DirectionY + f.FrameY - f.Height;
        var stable = new Dictionary<(int X, int Y), byte>();
        for (var i = 0; i < first.PaletteIndexes.Length; i++)
            if (first.PaletteIndexes[i] != 0)
                stable.Add((Left(first) + i % first.Width, Top(first) + i / first.Width), first.PaletteIndexes[i]);
        foreach (var frame in frames.Skip(1))
            foreach (var (point, color) in stable.ToArray())
            {
                var x = point.X - Left(frame);
                var y = point.Y - Top(frame);
                if (x < 0 || x >= frame.Width || y < 0 || y >= frame.Height || frame.PaletteIndexes[y * frame.Width + x] != color)
                    stable.Remove(point);
            }
        if (stable.Count == 0) throw new NotSupportedException($"Animation has no stable base: {path}");
        var center = (stable.Keys.Min(point => point.X) + stable.Keys.Max(point => point.X) + 1) * 0.5f;
        var bottom = int.MinValue;
        var changes = frames.Select(frame =>
        {
            var pixels = frame.PaletteIndexes.ToArray();
            foreach (var point in stable.Keys)
                pixels[(point.Y - Top(frame)) * frame.Width + point.X - Left(frame)] = 0;
            var last = Array.FindLastIndex(pixels, value => value != 0);
            if (last >= 0) bottom = Math.Max(bottom, Top(frame) + last / frame.Width + 1);
            return frame with { PaletteIndexes = pixels };
        }).ToArray();
        if (bottom == int.MinValue) throw new NotSupportedException($"Animation has no changing pixels: {path}");
        return changes.Select(frame =>
        {
            using var image = Decode(frame);
            var offset = new Vector2(Left(frame) + frame.Width * 0.5f - center, bottom - Top(frame) - frame.Height * 0.5f);
            return (NativeHold.Keep(ImageTexture.CreateFromImage(image)), offset);
        }).ToArray();
    }

    /// <summary>A full-screen picture, in the colors of its own palette when it has one.</summary>
    internal ImageTexture Picture(string path)
    {
        byte[]? palette = null;
        try { palette = Read(Path.ChangeExtension(path, ".pal")); }
        catch (FileNotFoundException) { }
        using var image = Decode(Fallout1NativeFrmReader.ReadFrame(Read(path), 0, 0), palette);
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }

    /// <summary>The colour a picture has from far away, and how much of its frame it fills. Needs no renderer.</summary>
    internal Color Mean(string path, int rotation = 0)
    {
        var key = $"{path}:{rotation}";
        if (_means.TryGetValue(key, out var known)) return known.Colour;
        var frame = Fallout1NativeFrmReader.ReadFrame(Read(path), path.EndsWith(".frm", StringComparison.OrdinalIgnoreCase) ? rotation : 0, 0);
        var sum = Vector3.Zero;
        var count = 0;
        foreach (var index in frame.PaletteIndexes)
        {
            if (index == 0) continue;
            count++;
            var colour = new Color(Math.Min(1, _palette[index * 3] / 63f), Math.Min(1, _palette[index * 3 + 1] / 63f), Math.Min(1, _palette[index * 3 + 2] / 63f)).SrgbToLinear();
            sum += new Vector3(colour.R, colour.G, colour.B);
        }
        sum /= Math.Max(1, count);
        _means[key] = (new(sum.X, sum.Y, sum.Z, count / (float)Math.Max(1, frame.PaletteIndexes.Length)), frame.Height);
        return _means[key].Colour;
    }
    internal int Tall(string path, int rotation = 0)
    {
        Mean(path, rotation);
        return _means[$"{path}:{rotation}"].Tall;
    }
    private readonly Dictionary<string, (Color Colour, int Tall)> _means = [];

    internal Image Decode(Fallout1NativeFrmFrame frame, byte[]? own = null)
    {
        // A full picture with its own colours covers everything; in the shared colours the first one is see-through.
        var rgba = Colours(frame, own is { Length: >= 768 } ? own : _palette, seeThrough: own is null);
        // What is not drawn takes the colour beside it, or it would shine through at every outline.
        var image = Image.CreateFromData(frame.Width, frame.Height, false, Image.Format.Rgba8, rgba);
        image.FixAlphaEdges();
        return NativeHold.Keep(image);
    }

    /// <summary>The colours of a picture, four bytes for each pixel.</summary>
    internal static byte[] Colours(Fallout1NativeFrmFrame frame, byte[] palette, bool seeThrough = true)
    {
        if (palette.Length < 768) throw new InvalidDataException("Classic COLOR.PAL is truncated.");
        var rgba = new byte[frame.PaletteIndexes.Length * 4];
        for (var pixel = 0; pixel < frame.PaletteIndexes.Length; pixel++)
        {
            var color = frame.PaletteIndexes[pixel];
            for (var channel = 0; channel < 3; channel++)
                rgba[pixel * 4 + channel] = (byte)Math.Min(255, palette[color * 3 + channel] * 4);
            rgba[pixel * 4 + 3] = color == 0 && seeThrough ? (byte)0 : (byte)255;
        }
        return rgba;
    }

    internal ImageTexture Floor(string path, int size, bool extendPadding = true)
    {
        var key = $"{path.ToLowerInvariant()}:{size}:{extendPadding}";
        if (_floors.TryGetValue(key, out var cached)) return cached;
        using var result = FloorImage(path, size, extendPadding);
        cached = NativeHold.Keep(ImageTexture.CreateFromImage(result));
        _floors.Add(key, cached);
        return cached;
    }

    internal Image FloorImage(string path, int size, bool extendPadding = true, bool speckled = true)
    {
        if (size < 4) throw new InvalidDataException("Classic floor sampling extent is invalid.");
        using var source = Decode(Frame(path).Frame);
        if (!speckled)
        {
            // Shadows were drawn as a pattern of single dots. They are not part of what throws them.
            using var before = (Image)source.Duplicate();
            int across = before.GetWidth(), down = before.GetHeight();
            bool Drawn(int x, int y) => x >= 0 && y >= 0 && x < across && y < down && before.GetPixel(x, y).A > .5f;
            for (var x = 0; x < across; x++)
                for (var y = 0; y < down; y++)
                    if (Drawn(x, y) && (Drawn(x - 1, y) ? 1 : 0) + (Drawn(x + 1, y) ? 1 : 0) + (Drawn(x, y - 1) ? 1 : 0) + (Drawn(x, y + 1) ? 1 : 0) < 2 && before.GetPixel(x, y).Luminance < .16f) source.SetPixel(x, y, Colors.Transparent);
        }
        // Some decoded diamonds omit the bottom padding row. Keep the
        // 80 by 36 projection and sample the last stored texel at the tip.
        var lastRow = source.GetHeight() - 1;
        var marker = source.GetWidth() == 42 && source.GetHeight() == 18;
        if (marker) extendPadding = false;
        else if (source.GetWidth() != 80 || source.GetHeight() is not (35 or 36))
            throw new InvalidDataException($"Source floor has an unsupported projection extent: {path}");
        var result = Image.CreateEmpty(size, size, false, Image.Format.Rgba8);
        var filled = new bool[size * size];
        var queue = new Queue<int>();
        // The source diamond's four tips map to the world quad's four corners.
        // Drawing its bounding rectangle would leave holes between every tile.
        for (var y = 0; y < size; y++)
            for (var x = 0; x < size; x++)
            {
                var u = x / (float)(size - 1);
                var v = y / (float)(size - 1);
                var sample = ClassicMapProjection.FloorSample(u, v);
                var column = Math.Clamp((int)Math.Round(sample.X), 0, 79);
                var row = Math.Clamp((int)Math.Round(sample.Y), 0, 35);
                // Retain the diagnostic art in its own pixel rectangle. Do
                // not stretch text or fill its transparent raster borders.
                if (marker && (column >= source.GetWidth() || row > lastRow)) continue;
                var color = source.GetPixel(column, Math.Min(row, lastRow));
                result.SetPixel(x, y, color);
                if (color.A > 0.99f)
                {
                    filled[y * size + x] = true;
                    queue.Enqueue(y * size + x);
                }
            }
        // An all-transparent source tile is valid (for example fom1000 in
        // HALLDED's roof layer). It contributes no pixels and needs no padding.
        // Extend edge texels through rasterization padding. MAP floor IDs own
        // occupancy; this in-memory sampling repair never changes walkability.
        while (extendPadding && queue.TryDequeue(out var pixel))
        {
            var x = pixel % size;
            var y = pixel / size;
            foreach (var neighbor in new[] { new Vector2I(x - 1, y), new Vector2I(x + 1, y), new Vector2I(x, y - 1), new Vector2I(x, y + 1) })
            {
                if (neighbor.X < 0 || neighbor.X >= size || neighbor.Y < 0 || neighbor.Y >= size) continue;
                var at = neighbor.Y * size + neighbor.X;
                if (filled[at]) continue;
                result.SetPixel(neighbor.X, neighbor.Y, result.GetPixel(x, y));
                filled[at] = true;
                queue.Enqueue(at);
            }
        }
        result.GenerateMipmaps();
        return NativeHold.Keep(result);
    }

    internal ImageTexture FloorNormal(string path, int size)
    {
        var key = $"{path.ToLowerInvariant()}:{size}";
        if (_floorNormals.TryGetValue(key, out var cached)) return cached;
        using var albedo = FloorImage(path, size);
        using var normals = Image.CreateEmpty(size, size, false, Image.Format.Rgba8);
        float Height(int x, int y)
        {
            var color = albedo.GetPixel(Math.Clamp(x, 0, size - 1), Math.Clamp(y, 0, size - 1));
            return color.R * 0.2126f + color.G * 0.7152f + color.B * 0.0722f;
        }
        // A restrained relief interpretation of the original floor paint,
        // never a replacement tile or a navigation height field. Clamp at the
        // edge: neighboring MAP tiles need not use this same art.
        for (var y = 0; y < size; y++)
            for (var x = 0; x < size; x++)
            {
                var normal = new Vector3((Height(x - 2, y) - Height(x + 2, y)) * 3,
                    (Height(x, y - 2) - Height(x, y + 2)) * 3, 1).Normalized();
                normals.SetPixel(x, y, new Color(normal.X * 0.5f + 0.5f, normal.Y * 0.5f + 0.5f, normal.Z * 0.5f + 0.5f));
            }
        normals.GenerateMipmaps();
        cached = NativeHold.Keep(ImageTexture.CreateFromImage(normals));
        _floorNormals.Add(key, cached);
        return cached;
    }

    internal (string Path, int Frame) Critter(uint fid, int storedFrame)
        => ResolveCritter(Read, fid, storedFrame);

    internal static (string Path, int Frame) ResolveCritter(Func<string, byte[]> read, uint fid, int storedFrame)
    {
        const string weapons = "adefghijklm";
        var index = (int)(fid & 0xfff);
        var animation = (int)((fid >> 16) & 0xff);
        var weapon = (int)((fid >> 12) & 0xf);
        var splitDirection = (int)(fid >> 28);
        if (splitDirection > 6 || weapon >= weapons.Length)
            throw new NotSupportedException($"Classic critter FID {fid:x8} has unsupported packed art fields.");
        var entries = System.Text.Encoding.ASCII.GetString(read("art/critters/critters.lst"))
            .Replace("\r", "", StringComparison.Ordinal).Split('\n');
        if (index >= entries.Length) throw new InvalidDataException($"Critter FID {fid:x8} exceeds critters.lst.");
        // The picture for aimed attacks belongs to the targeting window. A body stored with it stands.
        if (animation == 63) animation = 0;
        var terminal = animation is >= 48 and <= 62;
        if (animation is >= 48 and <= 60) animation = animation - 48 + 20;
        else if (animation is 61 or 62) animation = animation - 61 + 34;
        // Falls have ordinary art; what is left of a body afterwards has its own.
        var fallen = terminal ? 'r' : 'b';
        string Suffix() => animation switch
        {
            13 when weapon != 0 => $"{weapons[weapon]}e",
            13 => "an",
            18 when weapon is 1 or 4 => $"{weapons[weapon]}m",
            18 => "as",
            0 or 1 => $"{weapons[weapon]}{(char)('a' + animation)}",
            < 20 => $"a{(char)('a' + animation)}",
            >= 20 and <= 35 => $"{fallen}{(char)('a' + animation - 20)}",
            36 => "ch",
            37 => "cj",
            >= 38 and <= 47 => $"{weapons[weapon]}{(char)('c' + animation - 38)}",
            _ => throw new NotSupportedException($"Classic critter animation {animation} is unsupported."),
        };
        var fields = entries[index].Split(',');
        var extension = splitDirection == 0 ? ".frm" : $".fr{splitDirection - 1}";
        bool Exists(string candidate)
        {
            try
            {
                read(candidate);
                return true;
            }
            catch (FileNotFoundException) { return false; }
        }
        bool Aliased() => fields.Length > 1 && int.TryParse(fields[1], out var other) && other >= 0 && other < entries.Length && other != index && Exists(PathFor(entries[other]));
        string PathFor(string entry) => $"art/critters/{entry.Split(',')[0].Trim()}{Suffix()}{extension}";
        var path = PathFor(entries[index]);
        if (fallen == 'b' && animation is >= 20 and <= 35 && !Exists(path) && !Aliased()) fallen = 'r';
        // A few animals were only ever drawn lying on their backs.
        if (terminal && animation == 35 && !Exists(PathFor(entries[index])) && !Aliased()) animation = 34;
        path = PathFor(entries[index]);
        try { read(path); }
        catch (FileNotFoundException) when (fields.Length > 1 && int.TryParse(fields[1], out var alias) &&
            alias >= 0 && alias < entries.Length && alias != index)
        {
            path = PathFor(entries[int.Parse(fields[1], System.Globalization.CultureInfo.InvariantCulture)]);
            read(path);
        }
        return (path, terminal ? -1 : storedFrame);
    }
}
