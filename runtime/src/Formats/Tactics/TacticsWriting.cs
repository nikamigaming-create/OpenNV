using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A colour that a text names itself.</summary>
internal readonly record struct TacticsInk(byte Red, byte Green, byte Blue);

/// <summary>Letters of one colour that follow each other in a row.</summary>
/// <param name="Ink">Null where the text leaves the colour to whoever shows it.</param>
internal readonly record struct TacticsRun(int Left, string Text, TacticsInk? Ink);

/// <summary>
/// A text of the game broken into rows. Signs in it change how it looks: colours, the middle of the row, and a tilde before the letter of a key.
/// </summary>
internal static partial class TacticsWriting
{
    /// <summary>Keys stand out in this colour.</summary>
    internal static readonly TacticsInk KeyInk = new(252, 252, 84);

    private static readonly Dictionary<string, TacticsInk?> Inks = new(StringComparer.Ordinal)
    {
        ["Cr"] = new(252, 0, 0),
        ["Cg"] = new(0, 252, 0),
        ["Cy"] = KeyInk,
        ["Cw"] = new(252, 252, 252),
        ["C-"] = null,
        ["b+"] = KeyInk,
        ["b-"] = null,
    };

    private readonly record struct Letter(char Sign, TacticsInk? Ink);

    /// <param name="width">How many dots a row may be wide.</param>
    /// <param name="centred">Whether the rows stand in the middle even where the text does not ask for it.</param>
    internal static IReadOnlyList<IReadOnlyList<TacticsRun>> Lay(string text, TacticsFont font, int width, bool centred = false)
    {
        var rows = new List<IReadOnlyList<TacticsRun>>();
        foreach (var line in Lines(text, ref centred))
        {
            var start = 0;
            do
            {
                var end = EndOfRow(line, start, font, width);
                var row = line[start..end];
                var left = centred ? Math.Max((width - row.Sum(letter => font[letter.Sign].Width + font.Gap)) / 2, 0) : 0;
                rows.Add(Runs(row, font, left));
                start = end;
                while (start < line.Count && line[start].Sign == ' ') start++;
            }
            while (start < line.Count);
        }
        return rows;
    }

    /// <summary>How wide the widest row is.</summary>
    internal static int WidthOf(IReadOnlyList<IReadOnlyList<TacticsRun>> rows, TacticsFont font) =>
        rows.Where(row => row.Count > 0).Select(row => row[^1].Left + font.WidthOf(row[^1].Text)).DefaultIfEmpty(0).Max();

    /// <summary>Goes to the last blank before the row is full. A word that is wider than the row is cut.</summary>
    private static int EndOfRow(List<Letter> line, int start, TacticsFont font, int width)
    {
        var (used, blank) = (0, -1);
        for (var at = start; at < line.Count; at++)
        {
            if (line[at].Sign == ' ') blank = at;
            used += font[line[at].Sign].Width + font.Gap;
            if (used > width && at > start) return blank > start ? blank : at;
        }
        return line.Count;
    }

    private static List<TacticsRun> Runs(List<Letter> row, TacticsFont font, int left)
    {
        var runs = new List<TacticsRun>();
        for (var start = 0; start < row.Count;)
        {
            var end = start + 1;
            while (end < row.Count && row[end].Ink == row[start].Ink) end++;
            var text = string.Concat(row[start..end].Select(letter => letter.Sign));
            runs.Add(new(left, text, row[start].Ink));
            left += font.WidthOf(text);
            start = end;
        }
        return runs;
    }

    private static List<List<Letter>> Lines(string text, ref bool centred)
    {
        var lines = new List<List<Letter>> { new() };
        TacticsInk? ink = null;
        for (var at = 0; at < text.Length;)
        {
            if (Sign().Match(text, at) is { Success: true } sign)
            {
                if (sign.Value == "<Jc>") centred = true;
                else ink = sign.Groups["red"].Success ? InkOf(sign) : Inks[sign.Groups["name"].Value];
                at += sign.Length;
                continue;
            }
            var isKey = text[at] == '~' && at + 1 < text.Length;
            if (isKey) at++;
            if (text[at] == '\n') lines.Add([]);
            else lines[^1].Add(new(text[at], isKey ? KeyInk : ink));
            at++;
        }
        return lines;
    }

    private static TacticsInk InkOf(Match sign) => new(byte.Parse(sign.Groups["red"].ValueSpan), byte.Parse(sign.Groups["green"].ValueSpan), byte.Parse(sign.Groups["blue"].ValueSpan));

    // Other words between such brackets are part of what is said, such as a cough.
    [GeneratedRegex(@"\G<(?:Jc|(?<name>C[rgyw-]|b[+-])|rgb:(?<red>\d+),(?<green>\d+),(?<blue>\d+))>")]
    private static partial Regex Sign();
}
