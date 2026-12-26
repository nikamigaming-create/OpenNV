namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>One thing that can be said: the key of its text, and what the triggers call it when it was said. Without a key nothing is heard, and the triggers go off all the same.</summary>
internal readonly record struct TacticsLine(string Key, string Event);

/// <summary>What somebody says when spoken to or in passing. One of the lines is picked at random.</summary>
/// <param name="InWindow">Said in a window while the game waits, and not floating over the head.</param>
/// <param name="Event">What the triggers call it when any of the lines was said.</param>
internal sealed record TacticsSpeech(string Name, bool InWindow, IReadOnlyList<TacticsLine> Lines, string Event)
{
    private const int Most = 6;

    /// <summary>What the editor writes where no line was chosen.</summary>
    private const string Nobody = "None";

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
            var (key, happens) = (reader.Text(), reader.Text());
            if (key == Nobody) key = "";
            if (key.Length > 0 || happens.Length > 0) lines.Add(new(key, happens));
        }
        return new(name, inWindow, lines, reader.Text());
    }
}
