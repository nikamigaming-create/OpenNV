using System.Buffers.Binary;

namespace OpenNV.Runtime.Formats.Gamebryo;

// One distant static can stand in for hundreds of placed parts, even across
// cell boundaries. Keep the references intact. Only group their draw residency.
internal sealed class FalloutMultiReferenceLod
{
    private const uint AggregateStatic = 0x00800000;
    private readonly Dictionary<uint, uint> _aggregate = [];
    private readonly HashSet<uint> _shells = [];

    internal int Shells => _shells.Count;
    internal int Parts => _aggregate.Count;
    internal int Unresolved { get; private set; }
    internal int Indirect { get; private set; }

    internal bool IsShell(uint id) => _shells.Contains(id);
    internal uint Owner(uint id) => _aggregate.GetValueOrDefault(id, id);

    // XLKR has a short unkeyed form. Only the winning named keyword can
    // assign a detail part to an aggregate. An unrelated link is not an LOD.
    internal static void Decode(uint source, ReadOnlySpan<byte> data, List<(uint Source, uint Keyword, uint Target)> links)
    {
        if (data.Length == sizeof(uint)) return;
        if (data.IsEmpty || data.Length % 8 != 0) throw new InvalidDataException($"Invalid XLKR size on {source:X8}");
        for (int p = 0; p < data.Length; p += 8)
        {
            uint key = BinaryPrimitives.ReadUInt32LittleEndian(data[p..]);
            uint target = BinaryPrimitives.ReadUInt32LittleEndian(data[(p + 4)..]);
            if (key != 0) links.Add((source, key, target));
        }
    }

    internal static FalloutMultiReferenceLod Resolve(uint keyword,
        IEnumerable<(uint Source, uint Keyword, uint Target)> links, IReadOnlyDictionary<uint, uint> bases,
        IReadOnlyDictionary<uint, uint> staticFlags)
    {
        var result = new FalloutMultiReferenceLod();
        if (keyword == 0) return result;
        var parents = new Dictionary<uint, uint>();
        foreach (var link in links)
        {
            if (link.Keyword != keyword) continue;
            if (link.Source == 0 || link.Target == 0 || !parents.TryAdd(link.Source, link.Target))
                throw new InvalidDataException($"Ambiguous MultirefLOD link on {link.Source:X8}");
        }
        foreach (var (source, parent) in parents)
        {
            var target = parent;
            int depth = 0;
            bool complete = bases.ContainsKey(source);
            // A target may itself be an ordinary linked part. It remains
            // detailed geometry. Follow its link to the owning static.
            while (parents.TryGetValue(target, out var next))
            {
                if (++depth >= parents.Count) throw new InvalidDataException($"MultirefLOD cycle from {source:X8}");
                complete &= bases.ContainsKey(target);
                target = next;
            }
            if (!complete || !bases.TryGetValue(target, out uint form) ||
                (staticFlags.GetValueOrDefault(form) & AggregateStatic) == 0)
            {
                ++result.Unresolved;
                continue;
            }
            if (target != parent) ++result.Indirect;
            result._aggregate.Add(source, target);
            result._shells.Add(target);
        }
        return result;
    }
}
