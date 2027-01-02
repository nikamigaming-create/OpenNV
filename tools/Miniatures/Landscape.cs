extern alias Native;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using System.IO.Compression;
using System.Text;

internal sealed class Landscape
{
    public readonly List<string> Masters = [];
    public readonly Dictionary<string, string> Regions = new(StringComparer.OrdinalIgnoreCase);
    public readonly Dictionary<(int, int), string> CellNames = [];
    public readonly Dictionary<(int X, int Y), float[]> Tiles = new();
    public readonly Dictionary<string, (float X, float Y)> Places = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<uint, string> Paths = new();
    public Dictionary<uint, string> TreePaths = new();
    public Dictionary<uint, string> Diffuse = new();
    public Dictionary<uint, uint> LandSets = new();
    public readonly Dictionary<(int, int), byte[]> VertexColors = [];
    public readonly Dictionary<(int, int), byte[]> VertexNormals = [];
    public readonly Dictionary<(int, int), uint[]> BaseLayers = new();
    internal sealed record PaintLayer(uint Id, byte Quarter, short Order, float[] Alpha);
    public readonly Dictionary<(int, int), List<PaintLayer>> Overlays = new();
    public SurfacePaint Paints = new();
    internal FalloutMultiReferenceLod Aggregates { get; private set; } = new();
    private readonly List<(uint Source, uint Keyword, uint Target)> aggregateLinks = [];
    private readonly Dictionary<uint, (int X, int Y)> drawOwners = [];

    internal (int X, int Y) DrawCell(Placement item) =>
        drawOwners.TryGetValue(Aggregates.Owner(item.Reference), out var cell)
            ? cell : ((int)MathF.Floor(item.Position.X / 4096), (int)MathF.Floor(item.Position.Y / 4096));
    public uint Parent;
    internal ushort ParentFlags;
    internal int InheritedTiles;

    // PNAM bit zero gives the parent ownership of the complete LAND sample.
    // Do not combine old child heights with parent textures or retain stale
    // VCLR/ATXT rows if the effective parent has none. CELL and REFR stay local.
    internal void BindTerrain(Landscape parent)
    {
        if (parent == this || parent.Side != Side) throw new InvalidDataException("Invalid terrain parent");
        Surroundings = parent;
        var footprint = References.Select(p => ((int)Math.Floor(p.Position.X / 4096), (int)Math.Floor(p.Position.Y / 4096))).ToHashSet();
        if ((ParentFlags & 1) != 0)
        {
            footprint.UnionWith(Tiles.Keys);
            footprint.UnionWith(CellForms.Keys);
            Tiles.Clear();
            VertexColors.Clear();
            VertexNormals.Clear();
            BaseLayers.Clear();
            Overlays.Clear();
        }
        foreach (var key in footprint)
        {
            if (Tiles.ContainsKey(key) || !parent.Tiles.TryGetValue(key, out var height)) continue;
            Tiles.Add(key, height);
            if (parent.VertexColors.TryGetValue(key, out var color)) VertexColors.Add(key, color);
            if (parent.VertexNormals.TryGetValue(key, out var normal)) VertexNormals.Add(key, normal);
            if (parent.BaseLayers.TryGetValue(key, out var layers)) BaseLayers.Add(key, layers);
            if (parent.Overlays.TryGetValue(key, out var overlays)) Overlays.Add(key, overlays);
            InheritedTiles++;
        }
    }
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
    internal uint WaterId;
    internal Dictionary<uint, WaterSource> Waters = [];
    internal readonly Dictionary<(int, int), (uint Type, float? Height)> WetCells = [];
    public readonly Dictionary<(int X, int Y), uint> CellForms = [];
    public uint PersistentCell;
    public readonly IslandRecords Island = new();
    internal OblivionRecords? Cyrodiil;
    internal ModernCast? Cast;
    internal readonly Dictionary<uint, OblivionRecords.Row> PathGrids = [];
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

    internal static Landscape FromRoom(FalloutPluginStack stack, FalloutCellScene scene, FalloutPlacedReference subject)
    {
        if ((scene.Cell.Flags & FalloutCellSceneReader.InteriorCellFlag) == 0 || scene.Cell.Worldspace != null)
            throw new InvalidDataException($"Not an interior cell {scene.Cell.FormKey}");
        var map = new Landscape { Side = 33, Name = scene.Cell.EditorId };
        map.Places.Add(map.Name, (subject.Position[0] / 4096, subject.Position[1] / 4096));
        foreach (var placed in scene.References)
        {
            uint id = stack.RuntimeFormId(placed.FormKey), form = stack.RuntimeFormId(placed.Base);
            var source = scene.BaseObjects[placed.Base];
            if (placed.Emittance is { } emission) map.Paints.Emittance.Add(id, stack.RuntimeFormId(emission));
            if (source.Signature is not ("NPC_" or "CREA") && source.ModelPath is { } model && model.EndsWith(".nif", StringComparison.OrdinalIgnoreCase))
                map.Paths[form] = Archives.Key("meshes", model);
            if (source.Signature is "NPC_" or "CREA") map.Actors.Add(id);
            var p = placed.Position;
            var r = placed.RotationRadians;
            map.References.Add(new(id, form, placed.Flags, placed.Scale, new(p[0], p[1], p[2]), new(r[0], r[1], r[2])));
            map.enable.Add(id, ((placed.Flags & 0x800) != 0, placed.EnableParent is { } parent ? stack.RuntimeFormId(parent) : 0, placed.EnableParentOpposite));
        }
        return map;
    }

    public static List<Landscape> Read(string path, FalloutPluginStack? stack = null, string? owner = null,
        bool expansions = false, ScriptInventory? inventory = null)
    {
        using var first = File.OpenRead(path);
        using var reader = new BinaryReader(first);
        FileStream file = first;
        BinaryReader r = reader;
        int textureOffset = 0;
        string Tag() => Encoding.ASCII.GetString(r.ReadBytes(4));
        var format = Tag();
        bool old = format == "TES3";
        if (!old && format != "TES4") throw new InvalidDataException("Expected TES3 or TES4 master");
        int header = old ? 16 : Path.GetFileName(path).Equals("Oblivion.esm", StringComparison.OrdinalIgnoreCase) ? 20 : 24;
        file.Position = 0;
        bool fo4 = Path.GetFileName(path).Equals("Fallout4.esm", StringComparison.OrdinalIgnoreCase);
        OblivionRecords? oblivion = header == 20 ? new() : null;
        ModernCast? cast = fo4 || Path.GetFileName(path).Equals("Skyrim.esm", StringComparison.OrdinalIgnoreCase)
            ? new ModernCast(fo4) : null;
        var paints = new SurfacePaint();
        uint multiRef = 0;
        Dictionary<uint, uint> staticFlags = [];
        var waters = new Dictionary<uint, WaterSource>();
        Dictionary<uint, string> paths = new(), diffuse = new(), treePaths = new();
        // A zero LAND texture form requests the installation's default diffuse map.
        // The native Fallout stack supplies its configured value in BeginResidents.
        if (!old)
        {
            string? fallback = Path.GetFileNameWithoutExtension(path).ToLowerInvariant() switch
            {
                "fallout4" => @"ground\CommonwealthDefault01_d.dds",
                "skyrim" => "Dirt02.dds",
                "oblivion" => "Default.dds",
                _ => null
            };
            var install = Directory.GetParent(Path.GetDirectoryName(Path.GetFullPath(path))!)!;
            foreach (var ini in install.EnumerateFiles("*.ini").OrderBy(f => f.Name))
            {
                bool landscape = false;
                foreach (var line in File.ReadLines(ini.FullName))
                {
                    string item = line.Trim();
                    if (item.StartsWith('[')) landscape = item.Equals("[Landscape]", StringComparison.OrdinalIgnoreCase);
                    if (landscape && item.Split('=', 2) is [var k, var value] && k.Trim().Equals("SDefaultLandDiffuseTexture", StringComparison.OrdinalIgnoreCase))
                        fallback = value.Trim();
                }
            }
            if (!string.IsNullOrWhiteSpace(fallback)) diffuse[0] = Archives.Key("textures", fallback.Contains("landscape\\", StringComparison.OrdinalIgnoreCase) ? fallback : @"landscape\" + fallback);
        }
        var centers = new Dictionary<string, List<(int X, int Y)>>();
        Dictionary<uint, uint> landSets = new();
        Dictionary<uint, (bool, uint, bool)> enable = new();
        Dictionary<uint, List<uint>> packages = new();
        Dictionary<uint, Landscape> maps = new();
        Dictionary<uint, (int, int)> cells = new();
        Landscape Map(uint id)
        {
            if (!maps.TryGetValue(id, out var map))
                maps[id] = map = new() { Cyrodiil = oblivion, Cast = cast, Waters = waters, Paints = paints, Paths = paths, TreePaths = treePaths, enable = enable, Packages = packages, Diffuse = diffuse, LandSets = landSets, Side = old ? 65 : 33, Name = old ? Path.GetFileNameWithoutExtension(path) : $"{id:X8}" };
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
                    string group = Encoding.ASCII.GetString(BitConverter.GetBytes(label));
                    if (inventory != null || id == 0 && cast != null && ModernCast.Uses(group) ||
                        id == 0 && fo4 && group == "KYWD" || id == 0 && oblivion != null && OblivionRecords.Uses(group) ||
                        (id == 0 && group is "WRLD" or "WATR" or "NPC_" or "CREA" or "TXST" or "LTEX" or "STAT" or "MSTT" or "ACTI" or "DOOR" or "FURN" or "CONT" or "TREE" or "FLOR" or "SCOL" or "MSWP") || id is 1 or 4 or 5 or 6 or 8 or 9 or 10)
                        Scan(next, id == 1 ? label : world, id == 6 ? label : cell, depth + 1);
                }
                else if (inventory != null && (old || (label & 32) == 0) || cast != null && (label & 32) == 0 && ModernCast.Uses(tag) ||
                         fo4 && tag == "KYWD" && (label & 32) == 0 || oblivion != null && (label & 32) == 0 && OblivionRecords.Uses(tag) ||
                         (old || (label & 32) == 0) && tag is "WRLD" or "WATR" or "NPC_" or "CREA" or "CELL" or "LAND" or "REFR" or "ACHR" or "ACRE" or "LTEX" or "TXST" or "STAT" or "MSTT" or "ACTI" or "DOOR" or "FURN" or "CONT" or "TREE" or "FLOR" or "SCOL" or "MSWP" ||
                         old && tag is "REGN" or "SOUN" or "BODY" or "RACE" or "PGRD" or "CLOT" or "STAT" or "DOOR" or "CONT" or "ACTI" or "LIGH" or "MISC" or "WEAP" or "BOOK" or "ALCH" or "APPA" or "INGR" or "ARMO" or "REPA" or "LOCK" or "PROB" or "NPC_" or "CREA" or "LEVC" or "LEVI")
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
                    if (inventory != null) inventory.Read(tag, data, old);
                    else Interpret(tag, id, label, data, start, world, cell, null);
                }
                file.Position = next;
            }
        }

        void Interpret(string tag, uint id, uint label, byte[] data, long start, uint? world, uint? cell, FalloutPluginRecord? source)
        {
            uint Form(ReadOnlySpan<byte> value)
            {
                uint raw = BitConverter.ToUInt32(value);
                return source == null || raw == 0 ? raw : stack!.RuntimeFormId(source.Plugin.AdjustFormId(raw));
            }
            if (!old && tag == "WATR")
            {
                var water = WaterSource.Decode(data);
                if (water != null) waters.Add(id, water);
                return;
            }
            if (fo4 && tag == "MSWP") paints.ReadSwap(id, data);
            if (fo4 && tag == "STAT") staticFlags.Add(id, label);
            var map = Map(tag == "WRLD" ? id : world ?? 0);
            if (old && tag is "REGN" or "SOUN" or "BODY" or "CLOT" or "ARMO" or "NPC_" or "PGRD" or "RACE")
                map.Island.Read(tag, data);
            if (old && tag is "REGN" or "SOUN") return;
            (int X, int Y)? xy = null;
            string title = "", editor = "", region = "";
            byte[]? heights = null, colors = null, normals = null;
            ushort[]? paint = null;
            int texture = -1;
            uint[]? baseLayers = null;
            List<PaintLayer>? overlays = null;
            uint waterType = 0;
            bool wet = false;
            float? level = null;
            bool marker = false;
            (float, float)? point = null;
            string? reference = null;
            float scale = 1;
            uint baseId = 0, enableParent = 0;
            bool opposite = false;
            bool placed = !old && tag is "REFR" or "ACHR" or "ACRE";
            var actorSource = (oblivion != null && OblivionRecords.Uses(tag)) || (cast != null && ModernCast.Uses(tag))
                ? new OblivionRecords.Row(id, tag) : null;
            int extended = 0;
            for (int p = 0; p < data.Length;)
            {
                string key = Encoding.ASCII.GetString(data, p, 4);
                int n = old ? BitConverter.ToInt32(data, p + 4) : extended != 0 ? extended : BitConverter.ToUInt16(data, p + 4);
                p += old ? 8 : 6;
                if ((uint)n > data.Length - p) throw new InvalidDataException($"{tag} {start} {key} {p} {n} {data.Length}");
                var field = data.AsSpan(p, n);
                if (fo4 && actorSource == null && key is "MODL" or "MODC" or "MODS" or "XMSP" || !old && key == "MODL" && tag is "STAT" or "SCOL" or "DOOR")
                    paints.Read(id, tag, key, field);
                if (placed && source != null && key == "XEMI")
                {
                    if (n != 4) throw new InvalidDataException($"Invalid XEMI on {id:X8}");
                    paints.Emittance.Add(id, Form(field));
                }
                extended = key == "XXXX" ? BitConverter.ToInt32(field) : 0;
                if (actorSource != null)
                {
                    if (key != "XXXX") actorSource.Add(new(key, data.AsMemory(p, n)));
                    if (key == "PKID" && tag is "NPC_" or "CREA")
                    {
                        if (!packages.TryGetValue(id, out var list)) packages[id] = list = [];
                        list.Add(Form(field));
                    }
                    p += n;
                    continue;
                }
                if (old && tag == "CELL" && key == "RGNN" && reference == null) region = Encoding.Latin1.GetString(field).TrimEnd('\0');
                if (old && tag == "CELL" && xy.HasValue && (key == "MVRF" || key == "FRMR" && (n != 4 || field[3] != 0) || key == "DELE")) throw new NotSupportedException("TES3 exterior reference overrides need a master-relative merge");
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
                if (!old && tag == "WRLD" && key == "WNAM") map.Parent = Form(field);
                if (!old && tag == "WRLD" && key == "PNAM")
                {
                    if (n != 2) throw new InvalidDataException($"Invalid terrain inheritance flags on {id:X8}");
                    map.ParentFlags = BitConverter.ToUInt16(field);
                }
                if (!old && tag == "WRLD" && key == "NAM2" && n == 4)
                {
                    map.WaterId = Form(field);
                    if (header == 20) map.Water = 0;
                }
                if (!old && tag == "CELL")
                {
                    if (key == "DATA" && n > 0) wet = (field[0] & 2) != 0;
                    if (key == "XCWT" && n == 4) waterType = Form(field);
                    if (key == "XCLW" && n == 4)
                    {
                        var altitude = BitConverter.ToSingle(field);
                        if (!float.IsFinite(altitude)) throw new InvalidDataException($"Invalid XCLW {id:X8}");
                        if (altitude != float.MaxValue && altitude != float.MinValue) level = altitude / 4096;
                    }
                }
                if (!old && tag == "WRLD" && key == "DNAM" && n == 8)
                    map.Water = BitConverter.ToSingle(field[4..]) / 4096;
                if (tag == "LAND" && key is "VNML" or "VCLR")
                {
                    if (n != map.Side * map.Side * 3) throw new InvalidDataException($"Invalid LAND {key} length {n}");
                    if (key == "VCLR") colors = field.ToArray();
                    else normals = field.ToArray();
                }
                if (!old && tag == "LAND" && key == "BTXT" && n == 8)
                {
                    baseLayers ??= new uint[4];
                    baseLayers[field[4]] = Form(field);
                }
                if (!old && tag == "LAND" && key == "ATXT" && n == 8)
                {
                    overlays ??= [];
                    overlays.Add(new(Form(field), field[4], BitConverter.ToInt16(field[6..]), new float[289]));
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
                if (!old && tag == "LTEX" && key == "TNAM" && n == 4) landSets[id] = Form(field);
                if (!old && ((tag == "TXST" && key is "TX00" or "MNAM") || (tag == "LTEX" && key == "ICON")))
                    diffuse[id] = Encoding.Latin1.GetString(field).TrimEnd('\0');
                if (!old && key == "MODL" && n > 1 && !placed && tag is not ("WRLD" or "CELL" or "NPC_" or "CREA"))
                {
                    string model = Encoding.Latin1.GetString(field).TrimEnd('\0');
                    if (model.EndsWith(".nif", StringComparison.OrdinalIgnoreCase)) paths[id] = Archives.Key("meshes", model);
                    else if (source != null && tag == "TREE" && model.EndsWith(".spt", StringComparison.OrdinalIgnoreCase))
                        treePaths[id] = FalloutCellSceneReader.NormalizeModelPath(model, tag);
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
                if (old && tag == "LTEX" && key == "INTV") texture = checked(textureOffset + BitConverter.ToInt32(field) + 1);
                if (old && tag == "LTEX" && key == "DATA") map.Ground[texture] = Encoding.Latin1.GetString(field).TrimEnd('\0');
                if (old && tag == "LAND" && key == "VTEX" && n == 512)
                {
                    paint = System.Runtime.InteropServices.MemoryMarshal.Cast<byte, ushort>(field).ToArray();
                    if (textureOffset != 0) for (int i = 0; i < paint.Length; i++) if (paint[i] != 0) paint[i] = checked((ushort)(paint[i] + textureOffset));
                }
                if (key == "VHGT") heights = field.ToArray();
                if (key == "XMRK") marker = true;
                if (!old && tag is "NPC_" or "CREA" && key == "PKID" && n == 4)
                {
                    if (!packages.TryGetValue(id, out var entries)) packages[id] = entries = [];
                    entries.Add(Form(field));
                }
                if (fo4 && placed && key == "XLKR") FalloutMultiReferenceLod.Decode(id, field, map.aggregateLinks);
                if (placed && key == "XESP" && n == 8)
                {
                    enableParent = Form(field);
                    opposite = (field[4] & 1) != 0;
                }
                if (placed && key == "NAME") baseId = Form(field);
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
            if (fo4 && tag == "KYWD")
            {
                if (editor.Equals("MultirefLOD", StringComparison.OrdinalIgnoreCase))
                {
                    if (multiRef != 0) throw new InvalidDataException("Duplicate MultirefLOD keyword");
                    multiRef = id;
                }
                return;
            }
            if (actorSource != null)
            {
                if (cast != null)
                    cast.Records.Add(actorSource);
                else if (tag == "PGRD")
                    map.PathGrids.Add(cell ?? throw new InvalidDataException("Path grid without cell"), actorSource);
                else
                    oblivion!.Add(actorSource);
                return;
            }
            if (old && title.Length > 0 && tag is not ("CELL" or "LTEX")) map.Kinds[title] = tag;
            if (tag == "WRLD" && editor.Length > 0) map.Name = editor;
            if (title.Length == 0) title = editor;
            if (!old && tag == "CELL" && (label & 0x400) != 0 && world.HasValue) map.PersistentCell = id;
            if (tag == "CELL" && xy is { } c)
            {
                if (!old) map.CellForms[c] = id;
                if (wet) map.WetCells[c] = (waterType, level);
                if (!old) cells[id] = c;
                if (old && title.Length > 0)
                {
                    if (!centers.TryGetValue(title, out var locations)) centers[title] = locations = new();
                    if (!locations.Contains(c)) locations.Add(c);
                    map.CellNames[c] = title;
                    if (region.Length > 0) map.Regions.TryAdd(title, region);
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
                    if (colors != null) map.VertexColors.Add(xy.Value, colors);
                    if (normals != null) map.VertexNormals.Add(xy.Value, normals);
                    if (overlays != null) map.Overlays[xy.Value] = overlays;
                    if (!old) map.BaseLayers[xy.Value] = baseLayers ?? new uint[4];
                    if (paint != null) map.Paint.Add(xy.Value, paint);
                }
            }
        }
        if (stack == null)
        {
            Scan(file.Length, null, null, 0);
            if (old)
            {
                var map = Map(0);
                map.Masters.Add(path);
                if (expansions)
                    foreach (var name in new[] { "Tribunal.esm", "Bloodmoon.esm" })
                    {
                        var additional = Path.Combine(Path.GetDirectoryName(path)!, name);
                        if (!File.Exists(additional)) continue;
                        using var source = File.OpenRead(additional);
                        using var extra = new BinaryReader(source);
                        file = source; r = extra;
                        if (Tag() != "TES3") throw new InvalidDataException($"Invalid TES3 expansion {name}");
                        file.Position = 0;
                        textureOffset = map.Ground.Keys.DefaultIfEmpty().Max();
                        Scan(file.Length, null, null, 0);
                        map.Masters.Add(additional);
                    }
            }
        }
        else
        {
            // Walk the same winning records that own actor state. ESM indices inside subrecords and
            // group labels are plugin-relative even when the record itself is an override.
            foreach (string signature in new[] { "WATR", "TXST", "LTEX", "STAT", "MSTT", "ACTI", "DOOR", "FURN", "CONT", "TREE", "FLOR", "NPC_", "CREA", "WRLD", "CELL", "LAND", "REFR", "ACHR", "ACRE" })
                foreach (var record in stack.EffectiveRecords(signature))
                {
                    uint? Group(int type)
                    {
                        foreach (var parent in record.Groups)
                            if (parent.Type == type) return stack.RuntimeFormId(record.Plugin.AdjustFormId(parent.LabelAsUInt32));
                        return null;
                    }
                    uint? world = Group(1);
                    if (signature is "CELL" or "LAND" or "REFR" or "ACHR" or "ACRE" && world == null) continue;
                    var key = record.FormKey;
                    if (owner != null && world.HasValue && !stack.RuntimeFormKey(world.Value).OwnerPlugin.Equals(owner, StringComparison.OrdinalIgnoreCase)) continue;
                    Interpret(signature, stack.RuntimeFormId(key), record.Flags, record.ReadUncachedData(), record.HeaderOffset, world, Group(6), record);
                }
        }
        if (inventory != null) return [];
        foreach (var (name, list) in centers)
            Map(0).Places[name] = ((float)list.Average(c => c.X) + .5f, (float)list.Average(c => c.Y) + .5f);
        foreach (var m in maps.Values)
        {
            if (m.aggregateLinks.Any(link => link.Keyword == multiRef))
            {
                m.Aggregates = FalloutMultiReferenceLod.Resolve(multiRef, m.aggregateLinks,
                    m.References.ToDictionary(x => x.Reference, x => x.Base), staticFlags);
                foreach (var shell in m.References.Where(x => m.Aggregates.IsShell(x.Reference)))
                    m.drawOwners.Add(shell.Reference, m.DrawCell(shell));
            }
            m.aggregateLinks.Clear();
            if (m.Parent != 0 && maps.TryGetValue(m.Parent, out var parent))
            {
                m.BindTerrain(parent);
                m.Water ??= parent.Water;
                if (m.WaterId == 0) m.WaterId = parent.WaterId;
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
