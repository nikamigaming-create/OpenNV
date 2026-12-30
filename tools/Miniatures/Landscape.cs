using System.IO.Compression;
using System.Text;

internal sealed class Landscape
{
    public readonly Dictionary<(int X, int Y), float[]> Tiles = new();
    public readonly Dictionary<string, (float X, float Y)> Places = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<uint, string> Paths = new();
    public Dictionary<uint, string> Diffuse = new();
    public Dictionary<uint, uint> LandSets = new();
    public readonly Dictionary<(int, int), uint[]> BaseLayers = new();
    internal sealed record PaintLayer(uint Id, byte Quarter, short Order, float[] Alpha);
    public readonly Dictionary<(int, int), List<PaintLayer>> Overlays = new();
    public uint Parent;
    public Landscape? Surroundings;
    private Dictionary<uint, (bool Disabled, uint Parent, bool Opposite)> enable = new();
    public readonly HashSet<uint> Actors = new();
    public Dictionary<uint, List<uint>> Packages = new();

    public bool? Enabled(uint reference)
    {
        bool invert = false;
        var seen = new HashSet<uint>();
        while (seen.Add(reference) && enable.TryGetValue(reference, out var state))
        {
            if (state.Parent == 0) return !state.Disabled ^ invert;
            reference = state.Parent;
            invert ^= state.Opposite;
        }
        return null;
    }
    public float? Water;
    public readonly IslandRecords Island = new();
    public int Side;
    public string Name = "";
    public int Missing;
    public readonly record struct Placement(uint Reference, uint Base, uint Flags, float Scale,
        System.Numerics.Vector3 Position, System.Numerics.Vector3 Rotation);
    public readonly List<Placement> References = new();
    public int MissingTransforms;
    public readonly Dictionary<int, string> Ground = new();
    public readonly Dictionary<(int, int), ushort[]> Paint = new();
    public readonly Dictionary<string, string> Kinds = new(StringComparer.OrdinalIgnoreCase);
    public readonly Dictionary<string, string> Models = new(StringComparer.OrdinalIgnoreCase);
    public readonly List<(string Id, float Scale, float[] Pose)> Objects = new();

    public static List<Landscape> Read(string path)
    {
        using var file = File.OpenRead(path);
        using var r = new BinaryReader(file);
        string Tag() => Encoding.ASCII.GetString(r.ReadBytes(4));
        var signature = Tag();
        bool old = signature == "TES3";
        if (!old && signature != "TES4") throw new InvalidDataException("Expected TES3 or TES4 master");
        int header = old ? 16 : Path.GetFileName(path).Equals("Oblivion.esm", StringComparison.OrdinalIgnoreCase) ? 20 : 24;
        file.Position = 0;
        var centers = new Dictionary<string, List<(int X, int Y)>>();
        Dictionary<uint, string> paths = new(), diffuse = new();
        Dictionary<uint, uint> landSets = new();
        Dictionary<uint, (bool, uint, bool)> enable = new();
        Dictionary<uint, List<uint>> packages = new();
        Dictionary<uint, Landscape> maps = new();
        Dictionary<uint, (int, int)> cells = new();
        Landscape Map(uint id)
        {
            if (!maps.TryGetValue(id, out var map))
                maps[id] = map = new() { Paths = paths, enable = enable, Packages = packages, Diffuse = diffuse, LandSets = landSets, Side = old ? 65 : 33, Name = old ? Path.GetFileNameWithoutExtension(path) : $"{id:X8}" };
            return map;
        }
        void Scan(long end, uint? world, uint? cell, int depth)
        {
            if (depth > 12) throw new InvalidDataException("Excessive group nesting");
            while (file.Position < end)
            {
                long start = file.Position;
                string tag = Tag();
                uint size = r.ReadUInt32();
                uint label = r.ReadUInt32(), id = r.ReadUInt32();
                long next = start + size + (tag == "GRUP" ? 0 : header);
                if (next > end || next < start + header) throw new InvalidDataException($"{tag} at {start}");
                file.Position = start + header;
                if (tag == "GRUP")
                {
                    if ((id == 0 && Encoding.ASCII.GetString(BitConverter.GetBytes(label)) is "WRLD" or "NPC_" or "CREA" or "TXST" or "LTEX" or "STAT" or "MSTT" or "ACTI" or "DOOR" or "FURN" or "CONT" or "TREE" or "FLOR" or "SCOL") || id is 1 or 4 or 5 or 6 or 8 or 9 or 10)
                        Scan(next, id == 1 ? label : world, id == 6 ? label : cell, depth + 1);
                }
                else if ((old || (label & 32) == 0) && tag is "WRLD" or "NPC_" or "CREA" or "CELL" or "LAND" or "REFR" or "ACHR" or "ACRE" or "LTEX" or "TXST" or "STAT" or "MSTT" or "ACTI" or "DOOR" or "FURN" or "CONT" or "TREE" or "FLOR" or "SCOL" ||
                         old && tag is "BODY" or "RACE" or "PGRD" or "CLOT" or "STAT" or "DOOR" or "CONT" or "ACTI" or "LIGH" or "MISC" or "WEAP" or "BOOK" or "ALCH" or "APPA" or "INGR" or "ARMO" or "REPA" or "LOCK" or "PROB" or "NPC_" or "CREA" or "LEVC" or "LEVI")
                {
                    if (size > 64000000) throw new InvalidDataException(tag);
                    byte[] data = r.ReadBytes((int)size);
                    if (!old && (label & 0x40000) != 0)
                    {
                        if (data.Length < 10 || data[4] != 0x78 || (data[4] * 256 + data[5]) % 31 != 0) throw new InvalidDataException($"Invalid compression at {start}");
                        using var stream = new MemoryStream(data, 6, data.Length - 10);
                        using var z = new DeflateStream(stream, CompressionMode.Decompress);
                        int length = BitConverter.ToInt32(data);
                        if (length is < 0 or > 64000000) throw new InvalidDataException(tag);
                        data = new byte[length];
                        z.ReadExactly(data);
                        if (z.ReadByte() != -1) throw new InvalidDataException($"Size mismatch at {start}");
                    }
                    var map = Map(tag == "WRLD" ? id : world ?? 0);
                    if (old && tag is "BODY" or "CLOT" or "ARMO" or "NPC_" or "PGRD" or "RACE")
                        map.Island.Read(tag, data);
                    (int X, int Y)? xy = null;
                    string title = "", editor = "";
                    byte[]? heights = null;
                    ushort[]? paint = null;
                    int texture = -1;
                    uint[]? baseLayers = null;
                    List<PaintLayer>? overlays = null;
                    bool marker = false;
                    (float, float)? point = null;
                    string? reference = null;
                    float scale = 1;
                    uint baseId = 0, enableParent = 0;
                    bool opposite = false;
                    bool placed = !old && tag is "REFR" or "ACHR" or "ACRE";
                    int extended = 0;
                    for (int p = 0; p < data.Length;)
                    {
                        string key = Encoding.ASCII.GetString(data, p, 4);
                        int n = old ? BitConverter.ToInt32(data, p + 4) : extended != 0 ? extended : BitConverter.ToUInt16(data, p + 4);
                        p += old ? 8 : 6;
                        if ((uint)n > data.Length - p) throw new InvalidDataException($"{tag} {start} {key} {p} {n} {data.Length}");
                        var field = data.AsSpan(p, n);
                        extended = key == "XXXX" ? BitConverter.ToInt32(field) : 0;
                        if (old && key == "FRMR")
                        {
                            if (!xy.HasValue) break;
                            reference = "";
                            scale = 1;
                        }
                        if (reference != null)
                        {
                            if (key == "NAME") reference = Encoding.Latin1.GetString(field).TrimEnd('\0');
                            if (key == "XSCL") scale = BitConverter.ToSingle(field);
                            if (key == "DATA" && n == 24)
                                map.Objects.Add((reference, scale, System.Runtime.InteropServices.MemoryMarshal.Cast<byte, float>(field).ToArray()));
                            p += n;
                            continue;
                        }
                        if (!old && tag == "WRLD" && key == "WNAM") map.Parent = BitConverter.ToUInt32(field);
                        if (!old && tag == "WRLD" && key == "NAM2" && header == 20) map.Water = 0;
                        if (!old && tag == "WRLD" && key == "DNAM" && n == 8)
                            map.Water = BitConverter.ToSingle(field[4..]) / 4096;
                        if (!old && tag == "LAND" && key == "BTXT" && n == 8)
                        {
                            baseLayers ??= new uint[4];
                            baseLayers[field[4]] = BitConverter.ToUInt32(field);
                        }
                        if (!old && tag == "LAND" && key == "ATXT" && n == 8)
                        {
                            overlays ??= [];
                            overlays.Add(new(BitConverter.ToUInt32(field), field[4], BitConverter.ToInt16(field[6..]), new float[289]));
                        }
                        if (!old && tag == "LAND" && key == "VTXT")
                        {
                            if (overlays == null || n % 8 != 0) throw new InvalidDataException("LAND VTXT");
                            for (int i = 0; i < n; i += 8)
                            {
                                int vertex = BitConverter.ToUInt16(field[i..]);
                                float alpha = BitConverter.ToSingle(field[(i + 4)..]);
                                if (vertex >= 289 || !float.IsFinite(alpha)) throw new InvalidDataException("LAND vertex");
                                overlays[^1].Alpha[vertex] = Math.Clamp(alpha, 0, 1);
                            }
                        }
                        if (!old && tag == "LTEX" && key == "TNAM" && n == 4) landSets[id] = BitConverter.ToUInt32(field);
                        if (!old && ((tag == "TXST" && key is "TX00" or "MNAM") || (tag == "LTEX" && key == "ICON")))
                            diffuse[id] = Encoding.Latin1.GetString(field).TrimEnd('\0');
                        if (!old && key == "MODL" && n > 1 && !placed && tag is not ("WRLD" or "CELL" or "NPC_" or "CREA"))
                        {
                            string model = Encoding.Latin1.GetString(field).TrimEnd('\0');
                            if (model.EndsWith(".nif", StringComparison.OrdinalIgnoreCase)) paths[id] = Archives.Key("meshes", model);
                        }
                        if (old && key == "MODL" && n > 1 && tag is not ("NPC_" or "CREA" or "BODY" or "CLOT" or "RACE"))
                            map.Models[title] = Encoding.Latin1.GetString(field).TrimEnd('\0');
                        if (key == "EDID") editor = Encoding.Latin1.GetString(field).TrimEnd('\0');
                        if ((old && key == "NAME") || (key == "FULL" && n != 4)) title = Encoding.Latin1.GetString(field).TrimEnd('\0');

                        if ((key == "INTV" && tag == "LAND") || key == "XCLC" || (old && key == "DATA" && tag == "CELL"))
                        {
                            int offset = key == "DATA" ? 4 : 0;
                            if (offset == 0 || (BitConverter.ToInt32(field) & 1) == 0)
                                xy = (BitConverter.ToInt32(field[offset..]), BitConverter.ToInt32(field[(offset + 4)..]));
                        }
                        if (old && tag == "LTEX" && key == "INTV") texture = BitConverter.ToInt32(field) + 1;
                        if (old && tag == "LTEX" && key == "DATA") map.Ground[texture] = Encoding.Latin1.GetString(field).TrimEnd('\0');
                        if (old && tag == "LAND" && key == "VTEX" && n == 512)
                            paint = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, ushort>(field).ToArray();
                        if (key == "VHGT") heights = field.ToArray();
                        if (key == "XMRK") marker = true;
                        if (!old && tag is "NPC_" or "CREA" && key == "PKID" && n == 4)
                        {
                            if (!packages.TryGetValue(id, out var entries)) packages[id] = entries = [];
                            entries.Add(BitConverter.ToUInt32(field));
                        }
                        if (placed && key == "XESP" && n == 8)
                        {
                            enableParent = BitConverter.ToUInt32(field);
                            opposite = (field[4] & 1) != 0;
                        }
                        if (placed && key == "NAME") baseId = BitConverter.ToUInt32(field);
                        if (placed && key == "XSCL") scale = BitConverter.ToSingle(field);
                        if (placed && key == "DATA" && n == 24)
                        {
                            var values = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, float>(field);
                            point = (values[0] / 4096, values[1] / 4096);
                            map.References.Add(new(id, baseId, label, scale, new(values[0], values[1], values[2]),
                                new(values[3], values[4], values[5])));
                        }
                        p += n;
                    }
                    if (old && title.Length > 0 && tag is not ("CELL" or "LTEX")) map.Kinds[title] = tag;
                    if (tag == "WRLD" && editor.Length > 0) map.Name = editor;
                    if (title.Length == 0) title = editor;
                    if (tag == "CELL" && xy is { } c)
                    {
                        if (!old) cells[id] = c;
                        if (old && title.Length > 0)
                        {
                            if (!centers.TryGetValue(title, out var locations)) centers[title] = locations = new();
                            locations.Add(c);
                        }
                        if (title.Length > 0) map.Places.TryAdd(title, (c.X + .5f, c.Y + .5f));
                    }
                    if (placed) enable[id] = ((label & 0x800) != 0, enableParent, opposite);
                    if (tag is "ACRE" or "ACHR") map.Actors.Add(id);
                    if (placed && !point.HasValue) map.MissingTransforms++;
                    if (marker && point.HasValue && title.Length > 0) map.Places[title] = point.Value;
                    if (tag == "LAND")
                    {
                        if (!old && cell.HasValue && cells.TryGetValue(cell.Value, out var coords)) xy = coords;
                        if (xy == null || heights == null) map.Missing++;
                        else
                        {
                            map.Tiles.Add(xy.Value, Decode(heights, map.Side));
                            if (overlays != null) map.Overlays[xy.Value] = overlays;
                            if (baseLayers != null) map.BaseLayers[xy.Value] = baseLayers;
                            if (paint != null) map.Paint.Add(xy.Value, paint);
                        }
                    }
                }
                file.Position = next;
            }
        }
        Scan(file.Length, null, null, 0);
        foreach (var (name, list) in centers)
            Map(0).Places[name] = ((float)list.Average(c => c.X) + .5f, (float)list.Average(c => c.Y) + .5f);
        foreach (var m in maps.Values)
        {
            if (m.Parent != 0 && maps.TryGetValue(m.Parent, out var parent))
            {
                m.Surroundings = parent;
                foreach (var c in m.References.Select(p => ((int)Math.Floor(p.Position.X / 4096), (int)Math.Floor(p.Position.Y / 4096))).Distinct())
                {
                    if (!m.Tiles.ContainsKey(c) && parent.Tiles.TryGetValue(c, out var heights))
                    {
                        m.Tiles.Add(c, heights);
                        if (parent.BaseLayers.TryGetValue(c, out var layers)) m.BaseLayers[c] = layers;
                        if (parent.Overlays.TryGetValue(c, out var overlay)) m.Overlays[c] = overlay;
                    }
                }
            }
            if (!old && m.Tiles.Count > 0 && m.Name.Length > 0)
            {
                double x = m.Tiles.Keys.Average(p => p.X), y = m.Tiles.Keys.Average(p => p.Y);
                var middle = m.Tiles.Keys.MinBy(p => Math.Pow(p.X - x, 2) + Math.Pow(p.Y - y, 2));
                m.Places.TryAdd(m.Name, (middle.X + .5f, middle.Y + .5f));
            }
        }
        return maps.Values.Where(m => m.Tiles.Count > 0 || m.Missing > 0).OrderByDescending(m => m.Tiles.Count).ToList();
    }

    internal static float[] Decode(byte[] data, int side)
    {
        var result = new float[side * side];
        if (data.Length != result.Length + 7) throw new InvalidDataException($"VHGT length {data.Length}");
        float row = BitConverter.ToSingle(data);
        if (!float.IsFinite(row)) throw new InvalidDataException("Invalid base height");
        for (int y = 0; y < side; y++)
        {
            float h = row;
            for (int x = 0; x < side; x++)
            {
                int i = y * side + x;
                h += unchecked((sbyte)data[4 + i]);
                if (x == 0) row = h;
                result[i] = h / (16 * (side - 1));
            }
        }
        return result;
    }
}
