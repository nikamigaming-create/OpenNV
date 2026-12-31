using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>One line that can be said in a mission.</summary>
/// <param name="Voice">The sound file with it, if somebody recorded it.</param>
internal sealed record TacticsSpokenLine(string Key, string? Text, string? Voice, string Event);

/// <summary>One speech and everybody who may give it.</summary>
/// <param name="Speakers">Their tags, or their names where they have no tag.</param>
internal sealed record TacticsSpokenSpeech(TacticsSpeech Speech, IReadOnlyList<TacticsSpokenLine> Lines, IReadOnlyList<string> Speakers);

/// <summary>Who says what in a mission, and in which file it is heard. A voice lies beside the texts and is called like the key of its line.</summary>
/// <param name="Briefing">The text and the voice before the mission begins.</param>
/// <param name="Reports">What else has a voice and is said by nobody in the mission: how it went, and why it failed.</param>
internal sealed record TacticsVoices(TacticsTexts Texts, TacticsSpokenLine? Briefing, IReadOnlyList<TacticsSpokenSpeech> Speeches, IReadOnlyList<TacticsSpokenLine> Reports)
{
    /// <summary>The key of the briefing is made of these two, mostly with the number of the mission in between.</summary>
    private const string BriefingStart = "MISSION_", BriefingEnd = "BRIEF";

    internal static TacticsVoices Read(TacticsInstall install, TacticsTexts texts, TacticsMissionContent mission)
    {
        var file = mission.File.Head.Texts;
        var folder = file[..(file.LastIndexOfAny(['/', '\\']) + 1)];
        string? Voice(string key) => install.Has($"{folder}{key}.mp3") ? $"{folder}{key}.mp3" : null;
        var briefing = texts.Keys.FirstOrDefault(IsBriefing) is { } start ? new TacticsSpokenLine(start, texts[start], Voice(Path.GetFileNameWithoutExtension(file) + "_brief"), "") : null;
        var speakers = Speakers(mission);
        var speeches = mission.File.Speeches.Select(speech => new TacticsSpokenSpeech(speech,
            [.. speech.Lines.Select(line => new TacticsSpokenLine(line.Key, texts[line.Key], Voice(line.Key), line.Event))], [.. speakers[speech.Name].Distinct(StringComparer.Ordinal)]));
        var said = mission.File.Speeches.SelectMany(speech => speech.Lines).Select(line => line.Key).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var reports = texts.Keys.Where(key => !said.Contains(key) && Voice(key) is not null).Select(key => new TacticsSpokenLine(key, texts[key], Voice(key), ""));
        return new(texts, briefing, [.. speeches], [.. reports]);
    }

    private static bool IsBriefing(string key)
    {
        // One of them is marked as said in a window, as the lines of people are.
        var bare = key.EndsWith("_W", StringComparison.OrdinalIgnoreCase) ? key[..^2] : key;
        return bare.StartsWith(BriefingStart, StringComparison.OrdinalIgnoreCase) && bare.EndsWith(BriefingEnd, StringComparison.OrdinalIgnoreCase)
            && !bare.EndsWith("DE" + BriefingEnd, StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>Somebody says a speech because they have it from the beginning or because a trigger gives it to them.</summary>
    private static ILookup<string, string> Speakers(TacticsMissionContent mission)
    {
        var pairs = new List<(string? Speech, string? Speaker)>();
        foreach (var actor in mission.Actors)
        {
            var speaker = actor.Placed.Tag ?? actor.Placed.Name;
            pairs.Add((actor.SaysInPassing, speaker));
            pairs.Add((actor.SaysWhenAsked, speaker));
        }
        foreach (var action in mission.Rules.SelectMany(rule => rule.Actions))
        {
            if (action is TacticsAction.Say say) pairs.Add((say.Speech, say.Tag));
            if (action is TacticsAction.SetSpeech set) pairs.Add((set.Speech, set.Tag));
        }
        return pairs.Where(pair => pair is { Speech: not null, Speaker: not null }).ToLookup(pair => pair.Speech!, pair => pair.Speaker!, StringComparer.OrdinalIgnoreCase);
    }
}
