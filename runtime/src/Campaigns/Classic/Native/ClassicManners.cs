namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The gestures that suit one mood, by the name of their clip.</summary>
internal sealed record ClassicMannerSet(string[] Talking, string[] Listening);

/// <summary>Which of the later games' gestures go with which mood. A woman's stance has clips of its own where <c>FemaleForms</c> says so.</summary>
internal sealed record ClassicMannerRecipe(string Schema, string Folder, Dictionary<string, string> FemaleForms,
    Dictionary<ClassicMood, ClassicMannerSet> Standing, Dictionary<ClassicMood, ClassicMannerSet> Seated)
{
    internal const string Current = "opennv-classic-manners/v1";

    internal void Validate()
    {
        if (Schema != Current || string.IsNullOrEmpty(Folder) || FemaleForms is null || !Complete(Standing) || !Complete(Seated))
            throw new InvalidDataException("The recipe of conversation manners is incomplete.");
        static bool Complete(Dictionary<ClassicMood, ClassicMannerSet>? sets) => sets is not null && Enum.GetValues<ClassicMood>()
            .All(mood => sets.TryGetValue(mood, out var set) && set.Talking is { Length: > 1 } && set.Listening is { Length: > 1 });
    }

    /// <summary>Every clip somebody could need in a conversation, those for their present mood first.</summary>
    internal string[] Clips(bool seated, bool female, ClassicMood mood) => (seated ? Seated : Standing)
        .OrderBy(row => row.Key != mood).SelectMany(row => Clips(seated, female, row.Key, true).Concat(Clips(seated, female, row.Key, false))).Distinct().ToArray();

    internal string[] Clips(bool seated, bool female, ClassicMood mood, bool talking)
    {
        var set = (seated ? Seated : Standing)[mood];
        var names = talking ? set.Talking : set.Listening;
        return female ? names.Select(name => FemaleForms.GetValueOrDefault(name, name)).ToArray() : names;
    }
}

/// <summary>Picks what the hands do next.</summary>
internal static class ClassicManners
{
    /// <summary>Nobody starts to gesture on their last word.</summary>
    private const double ShortestWorthwhile = .8;
    /// <summary>How long after the words a movement may still go on.</summary>
    private const double AfterTheLine = .5;

    /// <summary>
    /// One of the clips at hand that is over about when the line is, and never the one that was seen last. When all are too long the
    /// shortest will do. <paramref name="roll"/> gives a number below the one it is asked for.
    /// </summary>
    internal static string? Choose(IReadOnlyList<(string Name, double Seconds)> ready, double lineLeft, string? last, Func<int, int> roll)
    {
        if (lineLeft < ShortestWorthwhile) return null;
        var others = ready.Where(clip => clip.Name != last).ToArray();
        if (others.Length == 0) return null;
        var fitting = others.Where(clip => clip.Seconds <= lineLeft + AfterTheLine).ToArray();
        return fitting.Length > 0 ? fitting[roll(fitting.Length)].Name : others.MinBy(clip => clip.Seconds).Name;
    }
}
