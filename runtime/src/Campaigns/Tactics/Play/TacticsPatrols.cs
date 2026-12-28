using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <param name="Next">The numbers of those that may come after it. Empty where the way ends.</param>
/// <param name="Ahead">Which way to look there, if it matters.</param>
internal sealed record TacticsPost(TacticsSpot Spot, IReadOnlyList<int> Next, float Pause, TacticsSpot? Ahead);

/// <summary>Moves the people of the computer while nothing disturbs them.</summary>
internal sealed class TacticsPatrols(TacticsPlay play, TacticsLegs legs, IReadOnlyDictionary<string, SortedDictionary<int, TacticsPost>> routes)
{
    // Several people may share a waypoint, so it is enough to come this near.
    private const float NearMetres = 2;
    private const float FleeMetres = 3;

    /// <summary>At the beginning all who make their rounds look for the way to their first post at once. That takes long, so it is done before anybody waits for it.</summary>
    internal void Prepare()
    {
        foreach (var soldier in play.Soldiers.Where(soldier => soldier is { IsHere: true, IsAwake: true, IsDummy: false, Sleeps: false } && soldier.Sheet.Player != TacticsPlay.Human))
        {
            var command = play.CommandOf(soldier.Sheet.Player);
            if (command is not { Victim: null, Movement: TacticsMovement.Waypoints or TacticsMovement.RandomWaypoints } || !routes.TryGetValue(command.Target, out var route)) continue;
            var post = route.Values.First();
            if (soldier.Spot.MetresTo(post.Spot) > NearMetres) legs.Prepare(soldier, post.Spot, NearMetres / TacticsPoint.Metres);
        }
    }

    internal void Go(TacticsSoldier soldier)
    {
        var command = play.CommandOf(soldier.Sheet.Player);
        if (command.Victim is { } victim) Hunt(soldier, victim);
        else if (command.Movement is TacticsMovement.Waypoints or TacticsMovement.RandomWaypoints) Walk(soldier, command);
        else if (command.Movement == TacticsMovement.Follow) Follow(soldier, command);
        else if (command.Movement == TacticsMovement.Flee) Flee(soldier, command.Retreat);
        else if (soldier.Spot.MetresTo(soldier.Home) > NearMetres) Send(soldier, soldier.Home, 0, runs: false);
    }

    private void Hunt(TacticsSoldier soldier, TacticsVictim victim)
    {
        if (play.Soldiers.Where(other => other.IsHere && victim.Is(other)).MinBy(other => other.Spot.MetresTo(soldier.Spot)) is { } target && target.Spot.MetresTo(soldier.Spot) > FleeMetres)
            Send(soldier, target.Spot, FleeMetres, runs: true);
    }

    private void Walk(TacticsSoldier soldier, TacticsCommand command)
    {
        if (soldier.WayEnds || !routes.TryGetValue(command.Target, out var route)) return;
        var number = soldier.Post ??= route.Keys.First();
        if (!route.TryGetValue(number, out var post))
        {
            soldier.WayEnds = true;
            return;
        }
        if (soldier.Spot.MetresTo(post.Spot) > NearMetres)
        {
            soldier.WayEnds = !Send(soldier, post.Spot, NearMetres, command.Runs);
            return;
        }
        if (soldier.PauseEnds is not { } end)
        {
            soldier.Home = post.Spot;
            soldier.PauseEnds = play.Seconds + post.Pause;
            if (post.Ahead is { } ahead) soldier.Face(soldier.Spot + ahead);
        }
        else if (play.Seconds >= end)
        {
            soldier.PauseEnds = null;
            var next = command.Movement == TacticsMovement.RandomWaypoints ? [.. route.Keys] : post.Next;
            soldier.WayEnds = next.Count == 0;
            if (!soldier.WayEnds) soldier.Post = next[play.Dice.Roll(0, next.Count - 1)];
        }
    }

    private void Follow(TacticsSoldier soldier, TacticsCommand command)
    {
        if (play.Tagged(command.Target).FirstOrDefault(other => other.IsHere) is { } leader) soldier.Task = new TacticsFollow(leader.Slot);
    }

    /// <summary>Runs to the zone somebody retreats to.</summary>
    internal void Flee(TacticsSoldier soldier, string retreat)
    {
        if (play.Zone(retreat) is not { } zone || zone.Contains(soldier.Spot)) return;
        Send(soldier, zone.Middle, MathF.Max(zone.Reach, FleeMetres), runs: true);
    }

    private bool Send(TacticsSoldier soldier, TacticsSpot target, float metres, bool runs)
    {
        // Whoever went down on a knee to shoot gets up again.
        if (soldier.Stance == TacticsStance.Crouch && soldier.Sheet.TakesCover && play.Board.TryStand(soldier.Foothold.X, soldier.Foothold.Z, soldier.Foothold.Y, TacticsBearing.Of(TacticsStance.Stand).Height, out _)) soldier.Stance = TacticsStance.Stand;
        if (!legs.Send(soldier, target, metres / TacticsPoint.Metres, runs)) return false;
        // Whatever they notice on the way comes first.
        if (soldier.Task is TacticsWalk walk) soldier.Task = walk with { IsOwnIdea = true };
        return true;
    }
}
