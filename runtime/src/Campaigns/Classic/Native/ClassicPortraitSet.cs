using System.Text;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Original dialogue heads and sets use two different indexed lists. Entry zero is reserved.</summary>
internal static class ClassicPortraitSet
{
    internal static string Head(Func<string, byte[]> read, int head) => Entry(read, "heads", head);

    internal static string? Find(Func<string, byte[]> read, int head, int background)
    {
        if (head <= 0 || background <= 0) return null;
        _ = Head(read, head);
        var room = Entry(read, "backgrnd", background);
        if (!room.EndsWith(".frm", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException($"Dialogue background {background} is not a frame.");
        return $"art/backgrnd/{room.ToLowerInvariant()}";

    }

    private static string Entry(Func<string, byte[]> read, string kind, int index)
    {
        var file = $"art/{kind}/{kind}.lst";
        var rows = Encoding.ASCII.GetString(read(file)).Replace("\r", "", StringComparison.Ordinal).Split('\n');
        if ((uint)index >= rows.Length) throw new InvalidDataException($"Dialogue index {index} is outside {file}.");
        var name = rows[index].Split(',', ';', '#')[0].Trim();
        if (name.Length == 0 || name.Any(c => !char.IsAsciiLetterOrDigit(c) && c != '_' && c != '.'))
            throw new InvalidDataException($"Dialogue index {index} does not name a file in {file}.");
        return name;
    }
}
