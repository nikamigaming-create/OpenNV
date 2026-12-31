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
internal sealed record TacticsWindow(TacticsWindowKind Kind, IReadOnlyList<string> Texts, int? Speaker, IReadOnlyList<string> Events)
{
    /// <summary>Which of all windows of the mission it is, by which a trigger knows whether its own has been closed.</summary>
    public int Number { get; init; }
}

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
    private int _lastWindow;

    internal Dictionary<string, string> Variables { get; } = new(StringComparer.OrdinalIgnoreCase);
    /// <summary>These are kept from one mission to the next.</summary>
    internal Dictionary<string, string> CampaignVariables { get; } = new(StringComparer.OrdinalIgnoreCase);
    internal Dictionary<string, TacticsTimer> Timers { get; } = new(StringComparer.OrdinalIgnoreCase);
    internal List<TacticsObjective> Objectives { get; } = [];
    internal SortedDictionary<int, string> Debriefing { get; } = [];
    internal Queue<TacticsWindow> Windows { get; } = [];

    /// <summary>What has been said in this mission, for whoever wants to read it again.</summary>
    internal List<TacticsWindow> Said { get; } = [];

    /// <summary>What the mission wants of the world map, the quartermaster and the recruiter once it is over.</summary>
    internal List<TacticsNews> ForCampaign { get; } = [];

    /// <summary>What a trigger asked for and nobody can do yet.</summary>
    internal SortedSet<string> Unsupported { get; } = new(StringComparer.Ordinal);

    internal string? DeathText { get; set; }
    internal int Experience { get; set; }
    /// <summary>What of it is too little to be shared among the squad.</summary>
    internal int Unshared { get; set; }
    internal int Reputation { get; set; }
    internal bool ExitsOpen { get; set; }
    /// <summary>The screen the mission ended on. Null while it goes on.</summary>
    internal string? End { get; set; }

    /// <summary>The screen of the interface that is open, by the game's name, and whose it is.</summary>
    internal (string Name, string With)? Screen { get; private set; }

    /// <summary>Puts a window behind those that already wait to be read, and gives its number.</summary>
    internal int Open(TacticsWindow window)
    {
        Windows.Enqueue(window with { Number = ++_lastWindow });
        return _lastWindow;
    }

    internal TacticsSavedStory Save() => new()
    {
        Moments = _moments,
        Variables = Variables,
        CampaignVariables = CampaignVariables,
        Timers = Timers.ToDictionary(timer => timer.Key, timer => new TacticsSavedTimer(timer.Value.Seconds, timer.Value.Down, timer.Value.Runs, timer.Value.Shown)),
        Objectives = [.. Objectives.Select(objective => new TacticsSavedObjective(objective.Text, objective.Done))],
        Debriefing = Debriefing,
        Windows = [.. Windows],
        Said = Said,
        LastWindow = _lastWindow,
        ForCampaign = ForCampaign,
        Unsupported = [.. Unsupported],
        DeathText = DeathText,
        Experience = Experience,
        Unshared = Unshared,
        Reputation = Reputation,
        ExitsOpen = ExitsOpen,
        End = End,
    };

    /// <summary>Takes up a story again. It has to be a new one, of which nothing has been told yet.</summary>
    internal void Restore(TacticsSavedStory saved)
    {
        foreach (var (what, seconds) in saved.Moments) _moments[what] = seconds;
        foreach (var (name, value) in saved.Variables) Variables[name] = value;
        foreach (var (name, value) in saved.CampaignVariables) CampaignVariables[name] = value;
        foreach (var (name, timer) in saved.Timers) Timers[name] = new() { Seconds = timer.Seconds, Down = timer.Down, Runs = timer.Runs, Shown = timer.Shown };
        Objectives.AddRange(saved.Objectives.Select(objective => new TacticsObjective(objective.Text) { Done = objective.Done }));
        foreach (var (position, text) in saved.Debriefing) Debriefing[position] = text;
        foreach (var window in saved.Windows) Windows.Enqueue(window);
        Said.AddRange(saved.Said);
        ForCampaign.AddRange(saved.ForCampaign);
        Unsupported.UnionWith(saved.Unsupported);
        (DeathText, Experience, Unshared, Reputation, ExitsOpen, End, _lastWindow) = (saved.DeathText, saved.Experience, saved.Unshared, saved.Reputation, saved.ExitsOpen, saved.End, saved.LastWindow);
    }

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
