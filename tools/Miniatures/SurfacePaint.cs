using System.Text;
using System.Text.RegularExpressions;

// Resolve material selections before batching. Two references can use identical geometry
// with different color rows or different material substitutions.
internal sealed class SurfacePaint
{
    internal readonly record struct Model(string Path, uint Swap, float? Color, uint Emittance = 0);
    internal readonly Dictionary<uint, uint> Emittance = [];
    internal readonly record struct Rule(string Target, float? Color);

    private readonly Dictionary<uint, Dictionary<string, Rule>> swaps = [];
    private sealed record Pattern(Regex Match, Rule Rule);
    private readonly Dictionary<uint, Pattern[]> patterns = [];
    private readonly Dictionary<uint, uint> bindings = [];
    private readonly Dictionary<uint, float> colors = [];
    private readonly HashSet<uint> staticBases = [], doors = [];
    public bool Door(uint id) => doors.Contains(id);

    public Model Select(Landscape.Placement placement, string path)
    {
        uint swap = bindings.GetValueOrDefault(placement.Reference, bindings.GetValueOrDefault(placement.Base));
        return new(path, swap, colors.TryGetValue(placement.Base, out float row) ? row : null,
            Emittance.GetValueOrDefault(placement.Reference));
    }

    public bool Static(uint id) => staticBases.Contains(id);

    internal Rule Resolve(Model model, string name)
    {
        string path = Archives.Key("materials", name);
        if (model.Swap != 0)
        {
            if (!swaps.TryGetValue(model.Swap, out var table)) throw new InvalidDataException($"Missing MSWP {model.Swap:X8}");
            if (table.TryGetValue(path, out var rule)) return rule with { Color = rule.Color ?? model.Color };
            if (patterns.TryGetValue(model.Swap, out var candidates))
            {
                foreach (var candidate in candidates)
                {
                    var match = candidate.Match.Match(path);
                    if (!match.Success) continue;
                    var parts = candidate.Rule.Target.Split('*');
                    var result = new StringBuilder(parts[0]);
                    if (parts.Length > match.Groups.Count) throw new InvalidDataException($"Unbound MSWP wildcard {candidate.Rule.Target}");
                    for (int i = 1; i < parts.Length; i++) result.Append(match.Groups[i].Value).Append(parts[i]);
                    return new(result.ToString(), candidate.Rule.Color ?? model.Color);
                }
            }
        }
        return new(path, model.Color);
    }

    internal void Read(uint id, string tag, string field, ReadOnlySpan<byte> bytes)
    {
        if (tag is "STAT" or "SCOL" && field == "MODL") staticBases.Add(id);
        if (tag == "DOOR" && field == "MODL") doors.Add(id);
        if (field is "XMSP" or "MODS" && bytes.Length == 4)
        {
            var swap = BitConverter.ToUInt32(bytes);
            if (swap != 0) bindings[id] = swap;
        }
        if (field == "MODC" && bytes.Length == 4) colors[id] = ColorRow(bytes);
    }

    private static float ColorRow(ReadOnlySpan<byte> bytes)
    {
        float row = BitConverter.ToSingle(bytes);
        if (!float.IsFinite(row) || row < 0 || row > 1) throw new InvalidDataException("Invalid material color");
        return row;
    }

    internal void ReadSwap(uint id, byte[] data)
    {
        var table = swaps[id] = new(StringComparer.OrdinalIgnoreCase);
        string? source = null;
        for (int p = 0; p < data.Length;)
        {
            var key = Encoding.ASCII.GetString(data, p, 4);
            var size = BitConverter.ToUInt16(data, p + 4);
            var field = data.AsSpan(p + 6, size);
            p += 6 + size;
            if (key == "BNAM") source = Archives.Key("materials", Encoding.Latin1.GetString(field));
            if (key == "SNAM" && source != null)
                table[source] = new(Archives.Key("materials", Encoding.Latin1.GetString(field)), null);
            if (key == "CNAM" && source != null && size == 4 && table.TryGetValue(source, out var rule))
                table[source] = rule with { Color = ColorRow(field) };
        }
        // Compile after CNAM has supplied the row. Exact substitutions take
        // precedence. Each wildcard may copy part of one path component.
        patterns.Remove(id);
        var wildcard = table.Where(row => row.Key.Contains('*')).Select(row =>
        {
            var expression = @"\A" + string.Join(@"([^\\]*)", row.Key.Split('*').Select(Regex.Escape)) + @"\z";
            var match = new Regex(expression, RegexOptions.CultureInvariant | RegexOptions.IgnoreCase | RegexOptions.NonBacktracking);
            return new Pattern(match, row.Value);
        }).ToArray();
        if (wildcard.Length > 0) patterns.Add(id, wildcard);
    }
}
