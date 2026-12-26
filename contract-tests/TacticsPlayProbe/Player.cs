using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Somebody who plays: gives orders to the squad, waits until they are done, and closes every window after reading it.</summary>
internal sealed class Player(TacticsPlay play)
{
    private const double Patience = 400, Moment = .1;

    /// <summary>The keys of everything that was shown.</summary>
    internal List<string> Read { get; } = [];
    internal List<TacticsHappening> Seen { get; } = [];

    internal void Until(string what, Func<bool> isSo)
    {
        var end = play.Seconds + Patience;
        while (!isSo())
        {
            Check.That(play.Seconds < end && play.Story.End is null, $"in time: {what} (at {play.Seconds:0} s, {string.Join(", ", play.Command.Members.Select(soldier => $"{soldier.Spot} {soldier.Task}"))}; {string.Join(", ", Seen.TakeLast(6))})");
            Wait(Moment);
        }
    }

    internal void Wait(double seconds)
    {
        for (var left = seconds; left > 0; left -= Moment)
        {
            play.Advance(Moment);
            Seen.AddRange(play.TakeHappenings());
            while (play.Story.Windows.TryPeek(out var window))
            {
                Read.AddRange(window.Texts);
                play.CloseWindow();
            }
        }
    }

    internal void WaitForSquad(string what) => Until(what, () => play.Command.Chosen.All(soldier => soldier.Task is null));

    /// <summary>Sends the squad into a zone.</summary>
    internal void GoTo(string zone)
    {
        play.Command.MoveTo(play.Zone(zone)!.Middle, runs: false);
        WaitForSquad($"walking to {zone}");
        Check.That(play.Command.Chosen.All(soldier => play.Zone(zone)!.Contains(soldier.Spot)), $"they are in {zone} and not at {play.Command.Chosen[0].Spot}");
    }

    internal void Kill(string tag)
    {
        foreach (var target in play.Tagged(tag).Where(target => target.IsHere).ToArray())
        {
            play.Command.Attack(target, again: true);
            WaitForSquad($"attacking {tag}");
            Check.That(target.IsDead, $"{tag} is dead, and not: {string.Join(", ", Seen.TakeLast(3))}");
        }
    }

    internal void Touch(int slot)
    {
        play.Command.Touch(slot);
        WaitForSquad($"touching {slot}");
    }

    /// <summary>Takes everything out of a chest or from a body.</summary>
    internal void Empty(int slot)
    {
        Touch(slot);
        Wait(3);
        var soldier = play.Command.Chosen[0];
        var things = play.Store(slot)?.Items ?? play.Soldier(slot)!.Pack;
        foreach (var gear in things.ToArray()) play.Handwork.Take(soldier, things, gear);
        play.Story.CloseScreen();
    }
}
