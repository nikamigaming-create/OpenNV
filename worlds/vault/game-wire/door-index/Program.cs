using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;

// A local diagnostic inventory. Only references in the active source order
// are candidates, including blocked and non-teleporting doors in the totals.
if (args.Length is < 2 or > 256) throw new ArgumentException("Expected a world search and the active plugin paths.");
var paths = args[1..];
var names = paths.Select(path => Path.GetFileName(path)!).ToArray();
if (names.Distinct(StringComparer.OrdinalIgnoreCase).Count() != names.Length)
    throw new InvalidDataException("Duplicate active file.");
var worlds = new Dictionary<uint, string>();
var cells = new Dictionary<uint, Cell>();
var bases = new Dictionary<uint, Door>();
var refs = new Dictionary<uint, Placement>();

uint Id(FalloutFormKey key)
{
    int file = Array.IndexOf(names, key.OwnerPlugin);
    if (file < 0 || key.ObjectId >> 24 != 0) throw new InvalidDataException("Unresolved door identity.");
    return (uint)file << 24 | key.ObjectId;
}

static float[] Pose(ReadOnlySpan<byte> bytes)
{
    if (bytes.Length != 24) throw new InvalidDataException("Unexpected pose size.");
    float[] result = new float[6];
    for (int n = 0; n < result.Length; n++)
    {
        result[n] = BinaryPrimitives.ReadSingleLittleEndian(bytes[(4 * n)..]);
        if (!float.IsFinite(result[n])) throw new InvalidDataException("Non-finite door pose.");
    }
    return result;
}

for (int i = 0; i < paths.Length; ++i)
{
    using var plugin = FalloutPlugin.Open(paths[i]);
    var masters = plugin.Masters.Select(master => names.Single(n => n.Equals(master, StringComparison.OrdinalIgnoreCase)));
    plugin.SetLoadOrderContext(masters.ToArray(), i, names);
    uint Local(uint raw) => raw == 0 ? 0 : Id(plugin.AdjustFormId(raw));
    foreach (var r in plugin.Records.Where(r => r.Signature is "WRLD" or "CELL" or "DOOR" or "REFR"))
    {
        uint id = Id(r.FormKey);
        if (r.IsDeleted)
        {
            worlds.Remove(id);
            cells.Remove(id);
            bases.Remove(id);
            refs.Remove(id);
            continue;
        }
        var fields = r.ReadSubrecords().ToArray();
        ReadOnlySpan<byte> Get(string field) => fields.FirstOrDefault(f => f.Signature == field).Data.Span;
        string EditorId() => Encoding.ASCII.GetString(Get("EDID")).TrimEnd('\0');
        if (r.Signature == "WRLD") worlds[id] = EditorId();
        else if (r.Signature == "CELL")
            cells[id] = new(EditorId(), r.Groups.Where(g => g.Type == 1)
                .Select(g => Local(g.LabelAsUInt32)).SingleOrDefault());
        else if (r.Signature == "DOOR")
            bases[id] = new(EditorId(), !Get("SCRI").IsEmpty);
        else
        {
            refs.Remove(id);
            var form = Get("NAME");
            if (form.Length != 4) continue;
            uint type = Local(BinaryPrimitives.ReadUInt32LittleEndian(form));
            if (!bases.ContainsKey(type)) continue;
            var exit = Get("XTEL");
            if (exit.Length is not (0 or 32) || fields.Count(f => f.Signature == "XTEL") > 1)
                throw new InvalidDataException("Unexpected door destination.");
            uint target = exit.IsEmpty ? 0 : Local(BinaryPrimitives.ReadUInt32LittleEndian(exit));
            uint parent = Local(r.Groups.Single(g => g.Type == 6).LabelAsUInt32);
            if (parent == 0) throw new InvalidDataException("Door has no parent cell.");
            refs[id] = new(id, type, parent, Pose(Get("DATA")), target, exit.IsEmpty ? null : Pose(exit[4..28]),
                !Get("XLOC").IsEmpty, (r.Flags & 0x800) != 0, !Get("XESP").IsEmpty);
        }
    }
}

var matches = worlds.Where(w => w.Value.Contains(args[0], StringComparison.OrdinalIgnoreCase)).ToDictionary();
var selected = refs.Values.Where(r => cells.TryGetValue(r.Parent, out var c) && matches.ContainsKey(c.World))
    .OrderBy(r => r.Id).ToArray();
var joined = selected.Select(r => (Source: r, Other: refs.GetValueOrDefault(r.Target))).ToArray();
var places = joined.SelectMany(d => new[] { d.Source.Parent, d.Other?.Parent ?? 0 }).Where(p => p != 0).ToHashSet();
var types = joined.SelectMany(d => new[] { d.Source.Base, d.Other?.Base ?? 0 }).Where(p => p != 0).ToHashSet();
if (places.Except(cells.Keys).Any() || types.Except(bases.Keys).Any())
    throw new InvalidDataException("Missing winning door or cell.");
Console.WriteLine(JsonSerializer.Serialize(new
{
    Worlds = matches,
    Cells = places.ToDictionary(p => p, p => cells[p]),
    Doors = types.ToDictionary(p => p, p => bases[p]),
    Pairs = joined.Select(p => new { p.Source, p.Other }),
}, new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower }));

record Cell(string Name, uint World);
record Door(string Name, bool Scripted);
record Placement(uint Id, uint Base, uint Parent, float[] Pose, uint Target, float[]? Arrival,
    bool LockData, bool InitiallyDisabled, bool EnableParent);
