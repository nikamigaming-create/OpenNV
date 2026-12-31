namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>How somebody feels about the player while they talk. The numbers are the ones scripts open a conversation with.</summary>
internal enum ClassicMood { Good = 1, Neutral = 4, Bad = 7 }

/// <summary>What moves a mood: how a conversation opens, and how each thing said is taken.</summary>
internal static class ClassicMoods
{
    /// <summary>What a script writes beside a line that is taken as neither well nor badly.</summary>
    internal const int Indifferent = 50;
    private const int Pleased = Indifferent - 1, Offended = Indifferent + 1;

    /// <summary>The mood a conversation opens in. Somebody who keeps an opinion of the player holds it as 1 for bad, 2 for neutral or 3 for good.</summary>
    internal static ClassicMood Opening(int asked, int? opinion) => opinion switch
    {
        1 => ClassicMood.Bad,
        2 => ClassicMood.Neutral,
        3 => ClassicMood.Good,
        _ => Read(asked),
    };

    /// <summary>A conversation about to open may ask for a mood number that nobody has. That is no particular mood.</summary>
    internal static ClassicMood Read(int number) => number switch
    {
        (int)ClassicMood.Good => ClassicMood.Good,
        (int)ClassicMood.Bad => ClassicMood.Bad,
        _ => ClassicMood.Neutral,
    };

    /// <summary>Each thing taken well or badly moves the mood by one step.</summary>
    internal static ClassicMood After(ClassicMood mood, int reaction) => (mood, reaction) switch
    {
        (ClassicMood.Bad, Pleased) => ClassicMood.Neutral,
        (_, Pleased) => ClassicMood.Good,
        (ClassicMood.Good, Offended) => ClassicMood.Neutral,
        (_, Offended) => ClassicMood.Bad,
        _ => mood,
    };
}
