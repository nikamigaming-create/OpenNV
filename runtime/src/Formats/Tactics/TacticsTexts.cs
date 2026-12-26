using System.Text;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A file of texts by their keys: key = {text}. A key may stand there more than once, and then any of its texts will do.</summary>
internal sealed class TacticsTexts
{
    /// <summary>The game was written with the letters of a western Windows, which has quotation marks of its own.</summary>
    private static readonly Encoding Letters = CodePagesEncodingProvider.Instance.GetEncoding(1252)!;

    private readonly Dictionary<string, List<string>> _texts = new(StringComparer.OrdinalIgnoreCase);

    internal IEnumerable<string> Keys => _texts.Keys;

    /// <summary>What stands between the texts and is neither a key nor a remark.</summary>
    internal List<string> NotUnderstood { get; } = [];

    /// <summary>The first text of a key, or nothing if there is none.</summary>
    internal string? this[string key] => _texts.TryGetValue(key, out var texts) ? texts[0] : null;

    internal IReadOnlyList<string> All(string key) => _texts.TryGetValue(key, out var texts) ? texts : [];

    internal static TacticsTexts Read(byte[] bytes, string name)
    {
        var texts = new TacticsTexts();
        var text = Letters.GetString(bytes);
        var at = 0;
        while (NextSign(text, ref at)) texts.ReadOne(text, ref at, name);
        return texts;
    }

    private void ReadOne(string text, ref int at, string name)
    {
        var start = at;
        if (text[at] == '}')
        {
            // One brace too many after the text before.
            at++;
            NotUnderstood.Add("}");
            return;
        }
        string key;
        if (text[at] == '{')
        {
            key = Braced(text, ref at, name);
            while (at < text.Length && text[at] is ' ' or '\t') at++;
        }
        else
        {
            while (at < text.Length && text[at] is not ('=' or '\n')) at++;
            key = text[start..at];
        }
        if (at >= text.Length || text[at] != '=')
        {
            NotUnderstood.Add(text[start..at].Trim());
            return;
        }
        at++;
        if (!NextSign(text, ref at) || text[at] is not ('{' or '"'))
        {
            NotUnderstood.Add(key.Trim());
            return;
        }
        Add(key.Trim(), text[at] == '{' ? Braced(text, ref at, name) : Quoted(text, ref at));
    }

    private void Add(string key, string text)
    {
        if (!_texts.TryGetValue(key, out var texts)) _texts[key] = texts = [];
        // The line breaks of the file do not count, only those that are written as such.
        texts.Add(text.Replace("\r", "").Replace("\n", " ").Replace("\\n", "\n"));
    }

    /// <summary>A few texts stand between quotation marks. Those end with the line at the latest.</summary>
    private static string Quoted(string text, ref int at)
    {
        var start = at + 1;
        var end = text.AsSpan(start).IndexOfAny('"', '\n') is >= 0 and var length ? start + length : text.Length;
        at = Math.Min(end + 1, text.Length);
        return text[start..end];
    }

    private static string Braced(string text, ref int at, string name)
    {
        var end = text.IndexOf('}', at);
        if (end < 0) throw new InvalidDataException($"A text in {name} does not end.");
        var inside = text[(at + 1)..end];
        at = end + 1;
        return inside;
    }

    /// <summary>Goes past blanks and remarks.</summary>
    private static bool NextSign(string text, ref int at)
    {
        while (at < text.Length)
        {
            if (char.IsWhiteSpace(text[at]) || text[at] is '\0' or '\u001a') at++;
            else if (text.AsSpan(at).StartsWith("//")) at = text.IndexOf('\n', at) is >= 0 and var end ? end : text.Length;
            else return true;
        }
        return false;
    }
}
