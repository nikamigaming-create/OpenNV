extern alias Native;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using System.IO.Compression;
using System.Text;
using Godot;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Presentation.Rendering;
using K4os.Compression.LZ4.Streams;

internal sealed class Archives : IDisposable
{
    private readonly record struct Entry(BinaryReader? File, long Start, int Size, int Expanded, bool Prefix, bool Lz4,
        Fallout4TextureLayout? Layout = null, FalloutBsaArchive? Legacy = null);
    private readonly List<FalloutBsaArchive> legacy = [];
    private readonly RuntimeLiveContentSource? native;
    private readonly List<BinaryReader> readers = [];
    private readonly Dictionary<string, Entry> entries = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, Texture2D?> textures = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, Fallout4Material> materials = new(StringComparer.OrdinalIgnoreCase);
    internal IEnumerable<string> MaterialKeys => entries.Keys.Where(k => k.EndsWith(".bgsm", StringComparison.OrdinalIgnoreCase));
    internal bool Contains(string key) => native?.TryResolve(key, null, out _) ?? entries.ContainsKey(key);
    internal readonly HashSet<string> MissingSwaps = new(StringComparer.OrdinalIgnoreCase);
    public int PaintVariants;
    public int MatchedDuplicates, NormalMapped, UnboundSurfaces, ValidatedLevels;
    public int FullResolution;
    public int LitSurfaces, Effects, NoRenderShapes, EditorBranches, VertexAlpha, Translucent;
    public long TextureBytes;
    public int ArchivePyramids { get; private set; }
    public int ArchiveCubes { get; private set; }
    public int MissingTextures;
    public int LoadedTextures;
    public int SceneryControllerBlocks;

    public Archives(string master)
    {
        var root = Path.GetDirectoryName(Path.GetFullPath(master))!;
        var prefix = Path.GetFileNameWithoutExtension(master);
        if (prefix is "FalloutNV" or "Fallout3")
        {
            native = RuntimeLiveContentSource.Current;
            if (native != null) return;
            prefix = "Fallout";
        }
        try
        {
            foreach (var path in InstalledArchives(root, prefix))
            {
                if (prefix.Equals("Oblivion", StringComparison.OrdinalIgnoreCase))
                {
                    var source = FalloutBsaArchive.OpenOblivion(path);
                    legacy.Add(source);
                    var slot = new Entry(null, 0, 0, 0, false, false, Legacy: source);
                    foreach (string member in source.MemberPaths) entries[member] = slot;
                    continue;
                }
                var file = new BinaryReader(File.OpenRead(path));
                readers.Add(file);
                if (file.ReadUInt32() == 0x58445442) IndexBa2(file);
                else IndexBsa(file);
            }
            if (entries.Count == 0) throw new InvalidDataException($"No archives for {master}");
        }
        catch { Dispose(); throw; }
    }

    internal static IEnumerable<string> ArchiveNames(IEnumerable<string> lines)
    {
        bool archive = false;
        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (string line in lines)
        {
            string row = line.Split(';')[0].Trim();
            if (row.StartsWith('['))
            {
                archive = row.Equals("[Archive]", StringComparison.OrdinalIgnoreCase);
                continue;
            }
            if (!archive) continue;
            int split = row.IndexOf('=');
            if (split <= 0) continue;
            string key = row[..split].Trim().ToLowerInvariant();
            if (key is not ("sresourceindexfilelist" or "sresourcestartuparchivelist" or "sresourcearchivelist" or "sresourcearchivelist2") &&
                !(key.StartsWith("smaster", StringComparison.Ordinal) && key.Contains("archivefilename", StringComparison.Ordinal))) continue;
            foreach (string name in row[(split + 1)..].Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
            {
                if (name.IndexOfAny(['/', '\\', ':']) >= 0 || Path.GetExtension(name).ToLowerInvariant() is not (".bsa" or ".ba2"))
                    throw new InvalidDataException($"Invalid resource archive name {name}");
                if (names.Add(name)) yield return name;
            }
        }
    }

    // A normal may be in the interface archive, even if the matching diffuse
    // and specular maps came from the numbered texture archives.
    private static IEnumerable<string> InstalledArchives(string root, string prefix)
    {
        var install = Directory.GetParent(root)?.FullName ?? throw new DirectoryNotFoundException(root);
        var ini = new[] { prefix + ".ini", prefix + "_default.ini" }.Select(n => Path.Combine(install, n)).FirstOrDefault(File.Exists);
        var listed = ini == null ? [] : ArchiveNames(File.ReadLines(ini, Encoding.Latin1)).ToArray();
        if (listed.Length == 0)
        {
            foreach (string file in Directory.EnumerateFiles(root, prefix + " - *").Order())
                if (Path.GetExtension(file).ToLowerInvariant() is ".bsa" or ".ba2") yield return file;
            yield break;
        }
        foreach (string archive in listed)
        {
            string path = Path.Combine(root, archive);
            if (!File.Exists(path))
            {
                GD.Print($"Missing listed archive {archive}");
                continue;
            }
            yield return path;
        }
    }

    private readonly HashSet<NativePartialMipTexture> partialUploads = [];
    public void ReleaseTextures()
    {
        // Keep a single shared upload for textures still owned by the visible meshes.
        foreach (var (name, texture) in textures.ToArray())
        {
            if (texture != null && GodotObject.IsInstanceValid(texture) && texture.GetReferenceCount() > 1) continue;
            textures.Remove(name);
            if (texture is NativePartialMipTexture partial && partialUploads.Remove(partial)) partial.Dispose();
        }
    }

    public void Dispose()
    {
        // Release our RenderingDevice allocations while the rendering server is alive.
        // The native runtime owns its own cache and can outlive this scene.
        foreach (var texture in partialUploads) texture.Dispose();
        partialUploads.Clear();
        textures.Clear();
        foreach (var file in readers) file.Dispose();
        foreach (var bsa in legacy) bsa.Dispose();
    }

    private void IndexBsa(BinaryReader r)
    {
        uint version = r.ReadUInt32();
        if (version is not (104 or 105)) throw new InvalidDataException("BSA version");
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
                int levels = r.ReadByte();
                int format = r.ReadByte();
                bool cube = (r.ReadUInt16() & 1) != 0;
                var parts = new Fallout4TextureChunk[chunks];
                for (int c = 0; c < chunks; c++)
                {
                    long position = r.ReadInt64();
                    int packed = r.ReadInt32(), full = r.ReadInt32(), first = r.ReadUInt16(), last = r.ReadUInt16();
                    r.ReadUInt32();
                    parts[c] = new(position, packed == 0 ? full : packed, full, first, last, packed != 0);
                }
                var layout = new Fallout4TextureLayout(width, height, format, levels, cube, parts.OrderBy(p => p.First).ToArray());
                int bytes = layout.Validate(r.BaseStream.Length);
                records[i] = new(r, 0, bytes, 0, false, false, layout);
                if (cube) ArchiveCubes++;
                else if (levels == layout.FullCount) ArchivePyramids++;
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

    internal IEnumerable<string> DistantFiles(string world)
    {
        string folder = native == null ? $@"meshes\terrain\{world}\objects" : $@"meshes\landscape\lod\{world}\blocks";
        if (native != null) return native.ResourcePathsUnder(folder);
        if (entries.Count == 0) return [];
        return entries.Keys.Where(k => k.StartsWith(folder + "\\", StringComparison.OrdinalIgnoreCase));
    }

    public byte[] Read(string path)
    {
        if (native != null) return native.TryRead(path, null, out var payload, out _) ? payload.ToArray() : throw new FileNotFoundException(path);
        var e = entries[path];
        if (e.Legacy != null) return e.Legacy.Read(path);
        var r = e.File ?? throw new InvalidDataException("Archive reader unavailable");
        if (e.Layout is { } layout)
        {
            if (layout.Cube) throw new NotSupportedException($"BA2 cubemap requested as a flat texture: {path}");
            byte[] chain = new byte[e.Size];
            int dest = 0;
            foreach (var block in layout.Chunks)
            {
                r.BaseStream.Position = block.Offset;
                var section = chain.AsSpan(dest, block.Expanded);
                if (!block.Compressed) r.BaseStream.ReadExactly(section);
                else
                {
                    var compressed = r.ReadBytes(block.Stored);
                    if (compressed.Length != block.Stored) throw new EndOfStreamException(path);
                    using var source = new MemoryStream(compressed);
                    using var z = new ZLibStream(source, CompressionMode.Decompress);
                    z.ReadExactly(section);
                    if (z.ReadByte() != -1) throw new InvalidDataException($"Oversized BA2 mip chain {path}");
                }
                dest += section.Length;
            }
            return chain;
        }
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

    public Fallout4Material ReadMaterial(string path)
    {
        var key = Key("materials", path);
        if (!materials.TryGetValue(key, out var material))
            materials[key] = material = Fallout4Material.Read(Read(key));
        return material;
    }

    internal Image SourceImage(string path)
    {
        string key = Key("textures", path);
        if (!entries.TryGetValue(key, out var source)) throw new InvalidDataException($"Missing source image {key}");
        var data = Read(key);
        // A colour lookup samples level zero. Some original DDS files end
        // at 2x2. Validate the declared chain, then use just the first plane.
        if (source.Layout == null && FalloutDdsMipChain.ReadPartial(data) is { } chain)
        {
            var top = chain.Levels[0];
            return Image.CreateFromData(top.Width, top.Height, false, BlockFormat(chain.Format),
                data.AsSpan(top.Offset, top.Bytes).ToArray());
        }
        return Decode(source, data) ?? throw new InvalidDataException($"Unreadable source image {key}");
    }

    private static Image.Format BlockFormat(string name) => name switch
    {
        "BC1" => Image.Format.Dxt1,
        "BC2" => Image.Format.Dxt3,
        "BC3" => Image.Format.Dxt5,
        _ => throw new NotSupportedException(name)
    };

    public Texture2D? Painted(Fallout4Material material)
    {
        if (material.Palette.Length == 0) return Texture(material.Diffuse);
        var colors = Path.ChangeExtension(Key("textures", material.Palette), "dds");
        var mask = Path.ChangeExtension(Key("textures", material.Diffuse), "dds");
        var key = $"{mask}|{colors}|{BitConverter.SingleToInt32Bits(material.PaletteRow):X8}";
        if (textures.TryGetValue(key, out var existing)) return existing;
        if (!entries.TryGetValue(colors, out var colorEntry) || !entries.TryGetValue(mask, out var maskEntry))
            throw new InvalidDataException($"Missing palette or mask {colors} {mask}");
        using var palette = Decode(colorEntry, Read(colors)) ?? throw new InvalidDataException($"Unsupported palette {colors} {colorEntry.Layout?.Format}");
        using var source = Decode(maskEntry, Read(mask)) ?? throw new InvalidDataException($"Unsupported mask {mask} {maskEntry.Layout?.Format}");
        static byte[] Rgba(Image image)
        {
            if (image.IsCompressed() && image.Decompress() != Error.Ok) throw new InvalidDataException("Palette decompression");
            if (image.HasMipmaps()) image.ClearMipmaps();
            image.Convert(Image.Format.Rgba8);
            return image.GetData();
        }
        byte[] pixels = Rgba(source);
        Fallout4Material.ApplyPalette(pixels, Rgba(palette), palette.GetWidth(), palette.GetHeight(), material.PaletteRow);
        using var result = Image.CreateFromData(source.GetWidth(), source.GetHeight(), false, Image.Format.Rgba8, pixels);
        result.GenerateMipmaps();
        PaintVariants++;
        LoadedTextures++;
        return textures[key] = ImageTexture.CreateFromImage(result);
    }

    public Texture2D? Texture(string path)
    {
        if (path.EndsWith(".bgsm", StringComparison.OrdinalIgnoreCase))
        {
            if (textures.TryGetValue(path, out var known)) return known;
            try
            {
                var material = ReadMaterial(path);
                if (material.Diffuse.EndsWith(".dds", StringComparison.OrdinalIgnoreCase)) return textures[path] = Painted(material);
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
        if (!Contains(key) && Contains(@"textures\landscape\" + path))
            key = @"textures\landscape\" + path;
        if (native != null && native.TryRead(key, null, out var payload, out var source))
        {
            var result = NativeDdsTexture.LoadCached(native, payload, source, logicalPath: key);
            LoadedTextures++;
            return textures[key] = result;
        }
        if (entries.TryGetValue(key, out var e))
        {
            byte[] data = Read(key);
            if (e.Layout == null && FalloutDdsMipChain.ReadPartial(data) is { } chain)
            {
                LoadedTextures++;
                if (DisplayServer.GetName() == "headless")
                {
                    // The dummy renderer has no RenderingDevice. Check every stored
                    // level independently; the first supplies dimensions to the survey.
                    var format = BlockFormat(chain.Format);
                    ImageTexture? top = null;
                    foreach (var level in chain.Levels)
                    {
                        using var plane = Image.CreateFromData(level.Width, level.Height, false, format,
                            data.AsSpan(level.Offset, level.Bytes).ToArray());
                        if (plane == null || plane.IsEmpty() || plane.GetDataSize() != level.Bytes)
                            throw new InvalidDataException($"Invalid authored mip level in {key}");
                        top ??= NativeDdsTexture.Create(plane);
                        ValidatedLevels++;
                    }
                    return textures[key] = top;
                }
                var upload = NativeDdsTexture.Load(data, key);
                if (upload is NativePartialMipTexture partial) partialUploads.Add(partial);
                return textures[key] = upload;
            }
            using var image = Decode(e, data);
            if (image != null && !image.IsEmpty())
            {
                if (!image.HasMipmaps() && Math.Max(image.GetWidth(), image.GetHeight()) > 1)
                {
                    if (image.IsCompressed() && image.Decompress() != Error.Ok)
                    {
                        MissingTextures++;
                        return textures[key] = null;
                    }
                    if (image.GenerateMipmaps() != Error.Ok) throw new InvalidDataException($"Cannot generate mips for {key}");
                }
                LoadedTextures++;
                if (Math.Max(image.GetWidth(), image.GetHeight()) > 1024) FullResolution++;
                TextureBytes += image.GetDataSize();
                return textures[key] = NativeDdsTexture.Create(image);
            }
        }
        GD.Print($"Unresolved texture {key}");
        MissingTextures++;
        return textures[key] = null;
    }

    private static Image? Decode(Entry e, byte[] data)
    {
        if (e.Layout is not { } layout)
        {
            if (data.Length < 128) return null;
            data = FalloutDdsMipChain.ForImageDecoder(data);
            var image = new Image();
            if (image.LoadDdsFromBuffer(data) == Error.Ok) return image;
            image.Dispose();
            return null;
        }
        if (layout.Levels != 1 && layout.Levels != layout.FullCount)
            throw new NotSupportedException($"Partial BA2 chain {layout.Levels}/{layout.FullCount}");
        if (layout.Format is 87 or 91)
            for (int i = 0; i < data.Length; i += 4) (data[i], data[i + 2]) = (data[i + 2], data[i]);
        var format = layout.Format switch
        {
            28 or 29 or 87 or 91 => Image.Format.Rgba8,
            61 => Image.Format.R8,
            71 or 72 => Image.Format.Dxt1,
            74 or 75 => Image.Format.Dxt3,
            77 or 78 => Image.Format.Dxt5,
            80 => Image.Format.RgtcR,
            83 => Image.Format.RgtcRg,
            98 or 99 => Image.Format.BptcRgba,
            _ => throw new NotSupportedException($"DX10 texture format {layout.Format}")
        };
        return Image.CreateFromData(layout.Width, layout.Height, layout.Levels > 1, format, data);
    }
}
