namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Something the squad has to do.</summary>
internal sealed record TacticsObjective(string Text)
{
    internal bool Done { get; set; }
}

internal enum TacticsWindowKind { Text, Speech, Debriefing, Film }

/// <summary>Something that is shown while the mission stands still, until the player closes it.</summary>
/// <param name="Texts">The keys of its texts, or the files of its films.</param>
/// <param name="Speaker">Who says it, if somebody does.</param>
/// <param name="Events">What the triggers call it once it has been said.</param>
internal sealed record TacticsWindow(TacticsWindowKind Kind, IReadOnlyList<string> Texts, int? Speaker, IReadOnlyList<string> Events);

/// <summary>A clock that triggers set and look at.</summary>
internal sealed class TacticsTimer
{
    internal double Seconds { get; set; }
    internal bool Down { get; set; }
    internal bool Runs { get; set; }
    internal bool Shown { get; set; }
}

/// <summary>What has become of a mission: what its triggers remember, what the squad is told, and how it ends.</summary>
internal sealed class TacticsStory
{
    // What was said or done stays here with the moment it last happened, so that triggers that look now and then do not miss it.
    private readonly Dictionary<string, double> _moments = new(StringComparer.OrdinalIgnoreCase);

    internal Dictionary<string, string> Variables { get; } = new(StringComparer.OrdinalIgnoreCase);
    /// <summary>These are kept from one mission to the next.</summary>
    internal Dictionary<string, string> CampaignVariables { get; } = new(StringComparer.OrdinalIgnoreCase);
    internal Dictionary<string, TacticsTimer> Timers { get; } = new(StringComparer.OrdinalIgnoreCase);
    internal List<TacticsObjective> Objectives { get; } = [];
    internal SortedDictionary<int, string> Debriefing { get; } = [];
    internal Queue<TacticsWindow> Windows { get; } = [];

    /// <summary>What the mission wants of the world map, the quartermaster and the recruiter once it is over.</summary>
    internal List<string> ForCampaign { get; } = [];

    /// <summary>What a trigger asked for and nobody can do yet.</summary>
    internal SortedSet<string> Unsupported { get; } = new(StringComparer.Ordinal);

    internal string? DeathText { get; set; }
    internal int Experience { get; set; }
    internal int Reputation { get; set; }
    internal bool ExitsOpen { get; set; }
    /// <summary>The screen the mission ended on. Null while it goes on.</summary>
    internal string? End { get; set; }

    /// <summary>The screen of the interface that is open, by the game's name, and whose it is.</summary>
    internal (string Name, string With)? Screen { get; private set; }

    internal void Note(string what, double seconds) => _moments[what] = seconds;

    internal bool HasHappened(string what, double since) => _moments.TryGetValue(what, out var seconds) && seconds >= since;

    internal void OpenScreen(string name, string with, double seconds)
    {
        Screen = (name, with);
        Note(ScreenEvent(name, ""), seconds);
        if (with.Length > 0) Note(ScreenEvent(name, with), seconds);
    }

    internal void CloseScreen() => Screen = null;

    internal static string ScreenEvent(string name, string with) => $"screen {name} {with}";
    internal static string SpeechEvent(string name) => $"speech {name}";
    internal static string SkillEvent(string who, string skill, string on) => $"skill {who} {skill} {on}";
}
