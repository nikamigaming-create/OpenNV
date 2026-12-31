using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceInstance
{
    private readonly List<FalloutReferenceScriptEvent> _happenings = [];
    private FalloutActorEngagement? _engagement;

    /// <summary>Whom this one is fighting. Taking up a fight, or turning on somebody else, is something its script hears of.</summary>
    internal FalloutActorEngagement? Engagement
    {
        get => _engagement;
        set
        {
            if (value is { } fight && _engagement?.Target != fight.Target) Happen("OnStartCombat", fight.Target);
            _engagement = value;
        }
    }

    /// <summary>Puts a fight back that was already going on: nothing new has happened.</summary>
    internal void RestoreEngagement(FalloutActorEngagement? engagement) => _engagement = engagement;

    /// <summary>Notes something that its script is told of in its next turn.</summary>
    internal void Happen(string name, FalloutFormKey? by = null, FalloutFormKey? item = null, int? stage = null)
    {
        if (Script is null) return;
        var happening = new FalloutReferenceScriptEvent(name, by, Item: item, Stage: stage);
        if (!_happenings.Contains(happening)) _happenings.Add(happening);
    }

    /// <summary>What the script is told of now. One turn carries one of each kind; the others wait for the next.</summary>
    internal IReadOnlyList<FalloutReferenceScriptEvent> TakeHappenings()
    {
        if (_happenings.Count == 0) return [];
        var now = _happenings.DistinctBy(happening => happening.Name).ToArray();
        _happenings.RemoveAll(happening => now.Contains(happening));
        return now;
    }
}
