using System.IO.Compression;
using System.Text;
using Godot;
using K4os.Compression.LZ4.Streams;

internal sealed class Archives : IDisposable
{
    private readonly record struct Entry(BinaryReader File, long Start, int Size, int Expanded, bool Prefix, bool Lz4,
        int Width = 0, int Height = 0, int Format = 0);
    private readonly List<BinaryReader> readers = [];
    private readonly Dictionary<string, Entry> entries = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, Texture2D?> textures = new(StringComparer.OrdinalIgnoreCase);
    public int MissingTextures;
    public int LoadedTextures;

    public Archives(string master)
    {
        var root = Path.GetDirectoryName(Path.GetFullPath(master))!;
        var prefix = Path.GetFileNameWithoutExtension(master);
        if (prefix is "FalloutNV" or "Fallout3") prefix = "Fallout";
        try
        {
            foreach (var path in Directory.EnumerateFiles(root, prefix + " - *").Order())
            {
                string kind = Path.GetFileName(path).Split(" - ")[1];
                if (!kind.StartsWith("Meshes") && !kind.StartsWith("Textures") && !kind.StartsWith("Materials")) continue;
                if (Path.GetExtension(path).ToLowerInvariant() is not (".bsa" or ".ba2")) continue;
                var file = new BinaryReader(File.OpenRead(path));
                readers.Add(file);
                if (file.ReadUInt32() == 0x58445442) IndexBa2(file);
                else IndexBsa(file);
            }
            if (entries.Count == 0) throw new InvalidDataException($"No archives for {master}");
        }
        catch { Dispose(); throw; }
    }

    public void ReleaseTextures() => textures.Clear();

    public void Dispose()
    {
        foreach (var file in readers) file.Dispose();
    }

    private void IndexBsa(BinaryReader r)
    {
        uint version = r.ReadUInt32();
        if (version is not (103 or 104 or 105)) throw new InvalidDataException("BSA version");
        long directory = r.ReadUInt32();
        uint flags = r.ReadUInt32();
        int folders = r.ReadInt32(), files = r.ReadInt32();
        if ((uint)folders > 1_000_000 || (uint)files > 4_000_000) throw new InvalidDataException("Directory count");
        r.BaseStream.Position = directory;
        int[] counts = new int[folders];
        for (int i = 0; i < folders; i++)
        {
            r.ReadUInt64();
            counts[i] = r.ReadInt32();
            r.BaseStream.Position += version == 105 ? 12 : 4;
        }
        var locations = new List<(string Folder, Entry Entry)>(files);
        foreach (int count in counts)
        {
            string folder = Encoding.Latin1.GetString(r.ReadBytes(r.ReadByte())).TrimEnd('\0');
            for (int i = 0; i < count; i++)
            {
                r.ReadUInt64();
                int size = r.ReadInt32();
                bool compressed = ((flags & 4) != 0) ^ ((size & 0x40000000) != 0);
                locations.Add((folder, new(r, r.ReadUInt32(), size & 0x3fffffff, compressed ? -1 : 0,
                    version >= 104 && (flags & 256) != 0, version == 105)));
            }
        }
        if (files != locations.Count) throw new InvalidDataException("BSA count");
        foreach (var (folder, entry) in locations)
        {
            var name = new StringBuilder(folder).Append('\\');
            while (r.ReadByte() is byte b && b != 0) name.Append((char)b);
            entries[name.ToString()] = entry;
        }
    }

    private void IndexBa2(BinaryReader r)
    {
        if (r.ReadInt32() != 1) throw new InvalidDataException("BA2 version");
        string type = Encoding.ASCII.GetString(r.ReadBytes(4));
        int count = r.ReadInt32();
        long names = r.ReadInt64();
        if ((uint)count > 4_000_000) throw new InvalidDataException("BA2 count");
        var records = new Entry[count];
        for (int i = 0; i < count; i++)
        {
            r.BaseStream.Position += 12;
            if (type == "GNRL")
            {
                r.ReadUInt32();
                long offset = r.ReadInt64();
                int packed = r.ReadInt32(), full = r.ReadInt32();
                r.ReadUInt32();
                records[i] = new(r, offset, packed == 0 ? full : packed, packed == 0 ? 0 : full, false, false);
            }
            else if (type == "DX10")
            {
                r.ReadByte();
                int chunks = r.ReadByte();
                if (r.ReadUInt16() != 24) throw new InvalidDataException("Texture chunk");
                int height = r.ReadUInt16(), width = r.ReadUInt16();
                r.ReadByte();
                int format = r.ReadByte();
                r.ReadUInt16();
                for (int c = 0; c < chunks; c++)
                {
                    long offset = r.ReadInt64();
                    int packed = r.ReadInt32(), full = r.ReadInt32(), first = r.ReadUInt16();
                    r.ReadUInt16();
                    r.ReadUInt32();
                    // Prefer an authored lower mip for miniature surfaces.
                    if (records[i].Width == 0 || records[i].Width > 1024 && (width >> first) >= 512)
                        records[i] = new(r, offset, packed == 0 ? full : packed, packed == 0 ? 0 : full,
                            false, false, width >> first, height >> first, format);
                }
            }
            else throw new InvalidDataException(type);
        }
        r.BaseStream.Position = names;
        foreach (var record in records)
            entries[Encoding.Latin1.GetString(r.ReadBytes(r.ReadUInt16())).Replace('/', '\\')] = record;
    }

    internal static string Key(string folder, string name)
    {
        string path = name.TrimEnd('\0').Replace('/', '\\').TrimStart('\\');
        int start = path.IndexOf(folder + "\\", StringComparison.OrdinalIgnoreCase);
        return start < 0 ? folder + "\\" + path : path[start..];
    }

    public byte[] Read(string path)
    {
        var e = entries[path];
        var r = e.File;
        r.BaseStream.Position = e.Start;
        int size = e.Size, expanded = e.Expanded;
        if (e.Prefix)
        {
            int n = r.ReadByte();
            r.BaseStream.Position += n;
            size -= n + 1;
        }
        if (expanded == -1) { expanded = r.ReadInt32(); size -= 4; }
        if ((uint)size > 128 << 20 || (uint)expanded > 128 << 20) throw new InvalidDataException(path);
        byte[] bytes = r.ReadBytes(size);
        if (bytes.Length != size) throw new EndOfStreamException(path);
        if (expanded == 0) return bytes;
        using var input = new MemoryStream(bytes);
        using Stream decoder = e.Lz4 ? LZ4Stream.Decode(input) : new ZLibStream(input, CompressionMode.Decompress);
        var result = new byte[expanded];
        decoder.ReadExactly(result);
        return result;
    }

    public Texture2D? Texture(string path)
    {
        if (path.EndsWith(".bgsm", StringComparison.OrdinalIgnoreCase))
        {
            if (textures.TryGetValue(path, out var known)) return known;
            try
            {
                string diffuse = Scenery.Material(this, path);
                if (diffuse.EndsWith(".dds", StringComparison.OrdinalIgnoreCase)) return textures[path] = Texture(diffuse);
            }
            catch (Exception ex) when (ex is IOException or InvalidDataException or KeyNotFoundException or ArgumentException)
            {
                GD.Print($"Unsupported terrain material {path}: {ex.Message}");
            }
            MissingTextures++;
            return textures[path] = null;
        }
        var key = Path.ChangeExtension(Key("textures", path), "dds");
        if (textures.TryGetValue(key, out var existing)) return existing;
        if (!entries.ContainsKey(key) && entries.ContainsKey(@"textures\landscape\" + path))
            key = @"textures\landscape\" + path;
        if (entries.TryGetValue(key, out var e))
        {
            byte[] data = Read(key);
            using var image = Decode(e, data);
            if (image != null && !image.IsEmpty())
            {
                if (!image.HasMipmaps() || image.GetWidth() > 1024 || image.GetHeight() > 1024)
                {
                    if (image.IsCompressed() && image.Decompress() != Error.Ok)
                    {
                        MissingTextures++;
                        return textures[key] = null;
                    }
                    while (image.GetWidth() > 1024 || image.GetHeight() > 1024)
                        image.Resize(Math.Max(1, image.GetWidth() / 2), Math.Max(1, image.GetHeight() / 2));
                    image.GenerateMipmaps();
                }
                LoadedTextures++;
                return textures[key] = ImageTexture.CreateFromImage(image);
            }
        }
        MissingTextures++;
        return textures[key] = null;
    }

    private static Image? Decode(Entry e, byte[] data)
    {
        if (e.Width == 0)
        {
            if (data.Length < 128) return null;
            BitConverter.TryWriteBytes(data.AsSpan(28), 1);
            var image = new Image();
            if (image.LoadDdsFromBuffer(data) == Error.Ok) return image;
            image.Dispose();
            return null;
        }
        var format = e.Format switch
        {
            71 or 72 => Image.Format.Dxt1,
            74 or 75 => Image.Format.Dxt3,
            77 or 78 => Image.Format.Dxt5,
            98 or 99 => Image.Format.BptcRgba,
            _ => Image.Format.Max
        };
        int n = ((e.Width + 3) / 4) * ((e.Height + 3) / 4) * (format == Image.Format.Dxt1 ? 8 : 16);
        if (format == Image.Format.Max || n > data.Length) return null;
        return Image.CreateFromData(e.Width, e.Height, false, format, data[..n]);
    }
}
