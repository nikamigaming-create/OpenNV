using System.Buffers.Binary;
using OpenNV.Runtime.Content;

// Disposable, post-exit evidence only. The game never reads this file.
// Compare complete sparse tables against independently decoded source records.
try
{
    Audit(args);
    return 0;
}
catch (Exception error)
{
    Console.Error.WriteLine($"Cell audit failed. {error.Message}");
    return 1;
}

static (int X, int Y) Coordinates(IEnumerable<FalloutPluginSubrecord> fields, string tag)
{
    var data = fields.Single(f => f.Signature == tag).Data.Span;
    if (data.Length != 8) throw new InvalidDataException("Unknown extent format.");
    return (checked((int)BinaryPrimitives.ReadSingleLittleEndian(data)) >> 12,
        checked((int)BinaryPrimitives.ReadSingleLittleEndian(data[4..])) >> 12);
}

static void Audit(string[] args)
{
    if (args.Length < 2) throw new ArgumentException("Expected an audit path and the active plugins in order.");
    using var input = new BinaryReader(File.OpenRead(args[0]));
    if (input.ReadUInt32() != 0x50414D4F || input.ReadUInt32() != 1)
        throw new InvalidDataException("Unrecognized cell lookup audit.");
    uint expectedTables = input.ReadUInt32();
    if (expectedTables == 0) throw new InvalidDataException("No published tables.");
    int checkedTables = 0, checkedCells = 0, exterior = 0, worlds = 0, stored = 0;
    for (int file = 0; file < args.Length - 1; file++)
    {
        using var plugin = FalloutPlugin.Open(args[file + 1]);
        var roots = plugin.Records.Where(r => r.Signature == "WRLD").ToDictionary(r => r.HeaderOffset);
        worlds += roots.Count;
        stored += roots.Values.Count(w => w.ReadSubrecords().Any(s => s.Signature == "OFST"));
        var groups = plugin.Records.Where(r => r.Signature == "CELL" && r.Groups.Any(g => g.Type == 5))
            .ToLookup(r => r.Groups.Single(g => g.Type == 1).LabelAsUInt32);
        exterior += groups.Sum(g => g.Count());
        uint tables = input.ReadUInt32();
        if (tables > roots.Count) throw new InvalidDataException("Excess world count.");
        for (int table = 0; table < tables; ++table)
        {
            if (!roots.Remove(input.ReadUInt32(), out var root)) throw new InvalidDataException("Unknown or repeated world.");
            uint baseOffset = input.ReadUInt32();
            int x0 = input.ReadInt32(), y0 = input.ReadInt32(), x1 = input.ReadInt32(), y1 = input.ReadInt32();
            var fields = root.ReadSubrecords();
            if (baseOffset != root.HeaderOffset || Coordinates(fields, "NAM0") != (x0, y0)
                || Coordinates(fields, "NAM9") != (x1, y1))
                throw new InvalidDataException("World base or extents differ from the source.");
            int width = checked(x1 - x0 + 1), height = checked(y1 - y0 + 1);
            int size = input.ReadInt32();
            if (width < 1 || height < 1 || checked(width * height) != size ||
                size * 4L > input.BaseStream.Length - input.BaseStream.Position)
                throw new InvalidDataException("Invalid world bounds.");
            var offsets = new Dictionary<int, uint>();
            foreach (var cell in groups[root.RawFormId])
            {
                var field = cell.ReadSubrecords().Single(s => s.Signature == "XCLC").Data.Span;
                if (field.Length is not (8 or 12)) throw new InvalidDataException("Unknown coordinate layout.");
                int x = BinaryPrimitives.ReadInt32LittleEndian(field);
                int y = BinaryPrimitives.ReadInt32LittleEndian(field[4..]);
                if (x < x0 || y < y0 || x > x1 || y > y1 || cell.HeaderOffset <= baseOffset)
                    throw new InvalidDataException("Source cell outside table.");
                int slot = checked((y - y0) * width + x - x0);
                offsets.Add(slot, checked((uint)(cell.HeaderOffset - baseOffset)));
            }
            if (offsets.Count == 0) throw new InvalidDataException("No cells for world.");
            for (int i = 0; i < size; ++i)
                if (input.ReadUInt32() != offsets.GetValueOrDefault(i))
                    throw new InvalidDataException($"Incorrect relative offset in file {file}, table {table}, slot {i}.");
            checkedTables++;
            checkedCells += offsets.Count;
        }
    }
    if (checkedTables != expectedTables || input.BaseStream.Position != input.BaseStream.Length)
        throw new InvalidDataException("Incomplete or surplus cell lookup audit.");
    Console.WriteLine($"Verified {checkedTables} tables and {checkedCells} cells including all empty slots. " +
                      $"Active sources contain {exterior} exterior records, {worlds} worlds and {stored} OFST fields in {args.Length - 1} files.");
}
