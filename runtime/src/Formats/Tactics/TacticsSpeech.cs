namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>One thing that can be said: the key of its text, and what the triggers call it when it was said.</summary>
internal readonly record struct TacticsLine(string Key, string Event);

/// <summary>What somebody says when spoken to or in passing. One of the lines is picked at random.</summary>
/// <param name="InWindow">Said in a window while the game waits, and not floating over the head.</param>
/// <param name="Event">What the triggers call it when any of the lines was said.</param>
internal sealed record TacticsSpeech(string Name, bool InWindow, IReadOnlyList<TacticsLine> Lines, string Event)
{
    private const int Most = 6;

    internal static TacticsSpeech[] ReadAll(TacticsReader reader)
    {
        if (reader.Part("<speechList>") != 1) throw reader.Wrong("the speeches have an unknown version");
        return reader.List(14, () => Read(reader));
    }

    private static TacticsSpeech Read(TacticsReader reader)
    {
        if (reader.Part("<speech_node>") != 3) throw reader.Wrong("the speech has an unknown version");
        var inWindow = reader.Switch();
        var name = reader.Text();
        var lines = new List<TacticsLine>(Most);
        for (var number = 0; number < Most; number++)
        {
            var line = new TacticsLine(reader.Text(), reader.Text());
            if (line.Key.Length > 0) lines.Add(line);
            else if (line.Event.Length > 0) throw reader.Wrong("something happens when nothing is said");
        }
        return new(name, inWindow, lines, reader.Text());
    }
}
