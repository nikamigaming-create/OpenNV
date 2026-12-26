using System.Globalization;
using System.Reflection.PortableExecutable;
using System.Text;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>What a map sounds like: its music, and the noises heard around it now and then, each with its share of a hundred.</summary>
internal sealed partial record ClassicMapSounds(string? Music, IReadOnlyList<(string Effect, int Share)> Around)
{
    internal static readonly ClassicMapSounds Silence = new(null, []);

    /// <summary>Reads one map's rows of the second game's map list.</summary>
    internal static ClassicMapSounds Read(IReadOnlyDictionary<string, string> fields) =>
        new(fields.GetValueOrDefault("music"), fields.TryGetValue("ambient_sfx", out var around) ? [.. Shares(around)] : []);

    // One row of the game's own list lacks a comma, so the pairs are looked for rather than cut apart.
    private static IEnumerable<(string, int)> Shares(string list) =>
        Pair().Matches(list).Select(pair => (pair.Groups[1].Value, int.Parse(pair.Groups[2].Value, CultureInfo.InvariantCulture)));

    [GeneratedRegex(@"(\w+)\s*:\s*(\d+)")]
    private static partial Regex Pair();

    /// <summary>The noise that a roll from 0 up to the sum of all shares falls on.</summary>
    internal string? Pick(Func<int, int> rollBelow)
    {
        var sum = Around.Sum(row => row.Share);
        if (sum == 0) return null;
        var roll = rollBelow(sum);
        foreach (var (effect, share) in Around)
            if ((roll -= share) < 0) return effect;
        throw new ArgumentOutOfRangeException(nameof(rollBelow));
    }

    /// <summary>
    /// The first game keeps the music of its maps in its own program: one pointer per map, in the order of the maps, each to the
    /// name of a piece. It is the only row of that many pointers in a line that all lead to the names of songs.
    /// </summary>
    internal static string[] ReadProgram(byte[] program, int maps, Func<string, bool> isSong)
    {
        const int pointer = 4;
        using var stream = new MemoryStream(program, writable: false);
        using var image = new PEReader(stream);
        var headers = image.PEHeaders;
        var origin = (long)(headers.PEHeader ?? throw new InvalidDataException("The game's program has no header.")).ImageBase;
        var known = new Dictionary<uint, string?>();

        string? Song(int at)
        {
            var address = BitConverter.ToUInt32(program, at);
            if (known.TryGetValue(address, out var song)) return song;
            var inside = address - origin;
            var section = headers.SectionHeaders.FirstOrDefault(row => inside >= row.VirtualAddress && inside < row.VirtualAddress + (long)row.SizeOfRawData);
            var place = inside - section.VirtualAddress + section.PointerToRawData;
            // Memory that only exists while the program runs has a place that lies past the end of the file.
            if (section.SizeOfRawData == 0 || place >= program.Length) return known[address] = null;
            var from = program.AsSpan((int)place);
            var length = from[..Math.Min(from.Length, 9)].IndexOf((byte)0);
            var name = length > 0 ? Encoding.ASCII.GetString(from[..length]) : null;
            return known[address] = name is not null && isSong(name) ? name : null;
        }

        var row = new List<string>();
        for (var at = 0; at + pointer <= program.Length; at += pointer)
        {
            if (Song(at) is { } song)
            {
                row.Add(song);
                continue;
            }
            if (row.Count >= maps) return [.. row];
            row.Clear();
        }
        throw new InvalidDataException("The game's program does not say which music belongs to its maps.");
    }
}
