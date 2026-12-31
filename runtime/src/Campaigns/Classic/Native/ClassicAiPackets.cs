using System.Globalization;
using System.Text;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One authored combat personality.</summary>
internal sealed class ClassicAiPacket(Dictionary<string, string> values)
{
    internal int Number(string key, int absent = 0) => values.TryGetValue(key, out var text) &&
        int.TryParse(text, NumberStyles.Integer, CultureInfo.InvariantCulture, out var number) ? number : absent;
    internal string Text(string key) => values.GetValueOrDefault(key, "").ToLowerInvariant();

    /// <summary>Injuries that make this character give up.</summary>
    internal int Unbearable => Text("hurt_too_much").Split(',', StringSplitOptions.TrimEntries).Sum(name => name switch
    {
        "blind" => ClassicHitFlags.Blind,
        "crippled" => ClassicHitFlags.LeftLeg | ClassicHitFlags.RightLeg | ClassicHitFlags.LeftArm | ClassicHitFlags.RightArm,
        "crippled_legs" when !Text("hurt_too_much").Split(',', StringSplitOptions.TrimEntries).Contains("crippled") => ClassicHitFlags.LeftLeg | ClassicHitFlags.RightLeg,
        "crippled_arms" when !Text("hurt_too_much").Split(',', StringSplitOptions.TrimEntries).Contains("crippled") => ClassicHitFlags.LeftArm | ClassicHitFlags.RightArm,
        _ => 0,
    });

    internal static Dictionary<int, ClassicAiPacket> Read(byte[] bytes)
    {
        var result = new Dictionary<int, ClassicAiPacket>();
        Dictionary<string, string>? section = null;
        foreach (var raw in Encoding.Latin1.GetString(bytes).Split('\n').Append("[end]"))
        {
            var line = raw.Split(';')[0].Trim();
            if (line.StartsWith('['))
            {
                if (section is not null && new ClassicAiPacket(section) is var packet && packet.Number("packet_num", -1) is >= 0 and var number) result.TryAdd(number, packet);
                section = new(StringComparer.OrdinalIgnoreCase);
            }
            else if (section is not null && line.IndexOf('=') is > 0 and var split) section[line[..split].Trim()] = line[(split + 1)..].Trim();
        }
        return result;
    }
}
