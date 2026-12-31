using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Watches the triggers of a mission, and does one after another what those want that went off.</summary>
internal sealed class TacticsScript
{
    private sealed class Watched(TacticsRule rule)
    {
        internal TacticsRule Rule { get; } = rule;
        internal double NextLook { get; set; }
        internal double LastLook { get; set; }
        internal bool Over { get; set; }
        /// <summary>The action it is at. Null while it waits for its conditions.</summary>
        internal int? At { get; set; }
        internal TacticsPauseOf? Pause { get; set; }
    }

    private readonly TacticsPlay _play;
    private readonly TacticsConditions _conditions;
    private readonly TacticsDeeds _deeds;
    private readonly Watched[] _all;

    internal TacticsScript(TacticsPlay play, IEnumerable<TacticsRule> rules)
    {
        _play = play;
        _conditions = new(play);
        _deeds = new(play, _conditions);
        // The authors put headlines between their triggers. They have no conditions and do nothing.
        _all = rules.Where(rule => rule.Conditions.Count > 0).Select(rule => new Watched(rule)).ToArray();
    }

    internal void Step()
    {
        foreach (var watched in _all)
        {
            if (watched.At is null && !watched.Over && _play.Seconds >= watched.NextLook) Look(watched);
            if (watched.At is not null) GoOn(watched);
            if (_play.Story.End is not null) return;
        }
    }

    internal IReadOnlyList<TacticsSavedTrigger> Save() => [.. _all.Select(watched => new TacticsSavedTrigger(watched.NextLook, watched.LastLook, watched.Over, watched.At, watched.Pause))];

    internal void Restore(IReadOnlyList<TacticsSavedTrigger> saved)
    {
        if (saved.Count != _all.Length) throw new InvalidDataException("The save belongs to a mission with other triggers.");
        foreach (var (watched, trigger) in _all.Zip(saved))
            (watched.NextLook, watched.LastLook, watched.Over, watched.At, watched.Pause) = (trigger.NextLook, trigger.LastLook, trigger.Over, trigger.At, trigger.Pause);
    }

    private void Look(Watched watched)
    {
        var since = watched.LastLook;
        (watched.LastLook, watched.NextLook) = (_play.Seconds, _play.Seconds + watched.Rule.Period);
        if (!watched.Rule.Conditions.All(condition => _conditions.Holds(condition, since))) return;
        watched.At = 0;
        watched.Over = !watched.Rule.Again;
        _play.Tell(new TacticsTriggered(watched.Rule.Name));
    }

    private void GoOn(Watched watched)
    {
        while (watched.At is { } at)
        {
            if (watched.Pause is { } pause && !pause.IsOver(_play)) return;
            watched.Pause = null;
            if (at == watched.Rule.Actions.Count || _play.Story.End is not null)
            {
                watched.At = null;
                return;
            }
            watched.Pause = _deeds.Do(watched.Rule.Actions[at]);
            watched.At = at + 1;
        }
    }
}

/// <summary>What the next action of a trigger waits for: a moment, or a window that has to be closed.</summary>
/// <param name="Window">The number of the window.</param>
internal sealed record TacticsPauseOf(double Until, int? Window)
{
    internal bool IsOver(TacticsPlay play) => play.Seconds >= Until && (Window is null || play.Story.Windows.All(window => window.Number != Window));
}
