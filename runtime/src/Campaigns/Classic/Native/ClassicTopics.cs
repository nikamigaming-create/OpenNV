namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One thing somebody has something to say about: every name it can be asked by, and the line that answers.</summary>
internal sealed record ClassicTopic(string[] Names, int Answer);

/// <summary>
/// What somebody can be asked about by name. No script says any of it: the first game looks a word up in the speaker's own
/// message list, where the names begin at 1000, the answer to each lies a hundred further on, and lines before them serve for
/// whatever the speaker has nothing to say about.
/// </summary>
internal sealed class ClassicTopics
{
    private const int FirstName = 1000, NameToAnswer = 100, FirstAboutSelf = 970, FirstUnknown = 980, LinesOfAKind = 10;
    private static readonly string[] AskingWhoSomebodyIs = ["who", "what", "are", "is", "you", "your", "yourself", "name"];

    private readonly (string[] Words, int Answer)[] _names;

    private ClassicTopics(ClassicTopic[] topics, int[] aboutSelf, int[] unknown)
    {
        Topics = topics;
        AboutSelf = aboutSelf;
        Unknown = unknown;
        // The longest name that fits is the one meant: "water shed" is not a question about water.
        _names = topics.SelectMany(topic => topic.Names.Select(name => (Words(name), topic.Answer)))
            .OrderByDescending(row => row.Item1.Length).ToArray();
    }

    internal IReadOnlyList<ClassicTopic> Topics { get; }
    /// <summary>What the speaker says about themselves.</summary>
    internal IReadOnlyList<int> AboutSelf { get; }
    /// <summary>What the speaker says when a word means nothing to them.</summary>
    internal IReadOnlyList<int> Unknown { get; }

    internal static ClassicTopics Read(IReadOnlyDictionary<int, ClassicMessageLine> lines)
    {
        // A recorded line among the names is an answer that strayed there, and nobody can be asked about what has no answer.
        // Names that lead to the same words are one topic.
        var topics = Enumerable.Range(FirstName, NameToAnswer)
            .Where(id => lines.TryGetValue(id, out var name) && name.VoiceCue is null && Words(name.Text).Length > 0)
            .Where(id => lines.TryGetValue(id + NameToAnswer, out var answer) && answer.Text.Length > 0)
            .GroupBy(id => lines[id + NameToAnswer])
            .Select(same => new ClassicTopic(same.Select(id => lines[id].Text.Trim()).ToArray(), same.First() + NameToAnswer))
            .ToArray();
        return new(topics, Spoken(lines, FirstAboutSelf), Spoken(lines, FirstUnknown));
    }

    private static int[] Spoken(IReadOnlyDictionary<int, ClassicMessageLine> lines, int first) =>
        Enumerable.Range(first, LinesOfAKind).Where(id => lines.TryGetValue(id, out var line) && line.Text.Length > 0).ToArray();

    /// <summary>What somebody who has come across these words could think of asking about, by the first name they would know it by.</summary>
    internal IEnumerable<(string Name, int Answer)> Within(IReadOnlySet<string> met)
    {
        foreach (var topic in Topics)
            if (topic.Names.FirstOrDefault(name => Words(name).All(met.Contains)) is { } name) yield return (name, topic.Answer);
    }

    /// <summary>The lines that could answer a question put in the player's own words. Empty when the speaker has none at all.</summary>
    internal IReadOnlyList<int> Answers(string question, string speaker)
    {
        var asked = Words(question);
        if (asked.Length == 0) return [];
        foreach (var (name, answer) in _names)
            if (Contains(asked, name)) return [answer];
        var aboutSelf = asked.All(AskingWhoSomebodyIs.Concat(Words(speaker)).Contains);
        return aboutSelf && AboutSelf.Count > 0 ? AboutSelf : Unknown;
    }

    private static bool Contains(string[] asked, string[] name) =>
        Enumerable.Range(0, Math.Max(0, asked.Length - name.Length + 1)).Any(at => asked.AsSpan(at, name.Length).SequenceEqual(name));

    /// <summary>The words of a text, in small letters. "Vault-13" is two of them, and the end of "Gizmo's" is none.</summary>
    internal static string[] Words(string text) =>
        new string(text.ToLowerInvariant().Replace('\u0092', '\'').Replace("'s", "", StringComparison.Ordinal).Select(sign => char.IsLetterOrDigit(sign) ? sign : ' ').ToArray())
            .Split(' ', StringSplitOptions.RemoveEmptyEntries);
}
