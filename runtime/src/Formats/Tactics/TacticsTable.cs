using System.Globalization;
using System.Text;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>One cell of a table: a word or a list of further cells.</summary>
internal sealed record TacticsCell(string? Word, IReadOnlyList<TacticsCell> Cells)
{
    internal int Whole => int.Parse(Word ?? "", CultureInfo.InvariantCulture);

    /// <summary>The words of a list, of which some stand in braces of their own.</summary>
    internal IEnumerable<string> Words => Cells.Select(cell => cell.Word ?? cell.Cells.Single().Word!);
}

/// <summary>A file of tables: name = { cells }. Between two cells there need not be a comma.</summary>
internal static class TacticsTable
{
    internal static Dictionary<string, TacticsCell> ReadAll(byte[] bytes, string name)
    {
        var signs = new Queue<string>(Signs(Encoding.Latin1.GetString(bytes)));
        var tables = new Dictionary<string, TacticsCell>(StringComparer.Ordinal);
        while (signs.TryDequeue(out var key))
        {
            if (!signs.TryDequeue(out var equals) || equals != "=" || !signs.TryDequeue(out var open) || open != "{")
                throw new InvalidDataException($"{key} in {name} is no table.");
            tables[Unquoted(key)] = List(signs, name);
        }
        return tables;
    }

    private static TacticsCell List(Queue<string> signs, string name)
    {
        var cells = new List<TacticsCell>();
        while (signs.TryDequeue(out var sign))
        {
            if (sign == "}") return new(null, cells);
            cells.Add(sign == "{" ? List(signs, name) : new(Unquoted(sign), []));
        }
        throw new InvalidDataException($"A table in {name} does not end.");
    }

    private static string Unquoted(string sign) => sign.Trim('"');

    private static IEnumerable<string> Signs(string text)
    {
        var at = 0;
        while (at < text.Length)
        {
            var start = at;
            if (char.IsWhiteSpace(text[at]) || text[at] is ',') at++;
            else if (text.AsSpan(at).StartsWith("//")) at = End(text, '\n', at);
            else if (text[at] is '{' or '}' or '=')
            {
                at++;
                yield return text[start..at];
            }
            else
            {
                if (text[at] == '"') at = End(text, '"', at + 1);
                else while (at < text.Length && !char.IsWhiteSpace(text[at]) && text[at] is not (',' or '{' or '}' or '=')) at++;
                yield return text[start..at];
            }
        }
    }

    private static int End(string text, char last, int from) => text.IndexOf(last, from) is >= 0 and var end ? end + 1 : text.Length;
}
