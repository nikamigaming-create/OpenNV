using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>How one of the squad comes in from elsewhere.</summary>
/// <param name="Ahead">Which way they look.</param>
/// <param name="Goal">Where they were on their way to, if they were.</param>
internal sealed record TacticsArrival(TacticsSpot Spot, TacticsSpot Ahead, TacticsStance Stance, TacticsSpot? Goal = null, bool Runs = false)
{
    internal static TacticsArrival Of(TacticsSoldier soldier)
    {
        var walk = soldier.Task as TacticsWalk;
        return new(soldier.Spot, soldier.Ahead, soldier.Stance, walk?.Target, walk?.Runs ?? false);
    }

    /// <summary>The same in a space that begins elsewhere.</summary>
    internal TacticsArrival Moved(TacticsSpot by) => this with { Spot = Spot + by, Goal = Goal + by };
}

/// <summary>The squad on its way over open land, between one mission and the next. The same rules hold there as in any mission.</summary>
internal static class TacticsAfield
{
    // So many units from where they were going they may stop.
    private const float NearGoal = 6;

    /// <summary>What stands for the mission where there is none: nobody else is there and nothing is to be done.</summary>
    internal static TacticsMission Nowhere { get; } = new(new(default, default, [""], [default], default, [], default), [])
    {
        Head = new(new Dictionary<int, string>(), [], TacticsGame.Mission, 0, "", "", "", "", null),
        Groups = ([], []),
        Zones = [],
        Players = [],
        Teams = [],
        Alliances = TacticsAlliances.Peace,
        Speeches = [],
        Marks = [],
        Triggers = [],
        Rules = new(null, [], "", [], ForgetsTriggers: false, IsBunker: false, AllowsVehicles: true),
    };

    internal static TacticsPlay Begin(TacticsBoard board, IReadOnlyList<TacticsTraveller> squad, IReadOnlyList<TacticsArrival> arrivals, ulong chance)
    {
        var gear = new TacticsGearReader();
        var soldiers = squad.Select((traveller, number) => traveller.Arrive(number + 1, gear)).ToArray();
        Gather(board, soldiers, arrivals);
        return new(new() { Board = board, Soldiers = soldiers, Feelings = new(Nowhere) }, new(chance));
    }

    /// <summary>Lets those who came along stand where they have walked in, and go on to where they were going.</summary>
    internal static void Bring(TacticsPlay play, int count, IReadOnlyList<TacticsArrival> arrivals)
    {
        // A mission may have some of the squad itself. They come first.
        var soldiers = play.Command.Members.TakeLast(count).ToArray();
        Gather(play.Board, soldiers, arrivals);
        foreach (var soldier in soldiers) play.Ways.Know(soldier.Foothold);
        foreach (var (soldier, arrival) in soldiers.Zip(arrivals))
            if (arrival.Goal is { } goal) play.Legs.Send(soldier, goal, NearGoal, arrival.Runs);
    }

    /// <summary>Lets everybody stand at a spot of their own, or as near to it as there is room for them.</summary>
    internal static void Gather(TacticsBoard board, IReadOnlyList<TacticsSoldier> soldiers, IReadOnlyList<TacticsArrival> arrivals)
    {
        var taken = new List<TacticsFoothold>();
        for (var number = 0; number < soldiers.Count; number++)
        {
            var soldier = soldiers[number];
            var arrival = arrivals[Math.Min(number, arrivals.Count - 1)];
            if (!board.TryFindRoom(arrival.Spot, soldier.Bearing.Height, taken, out var foothold)) throw new InvalidOperationException($"{soldier.Sheet.Name} has no room to stand near {arrival.Spot}.");
            taken.Add(foothold);
            soldier.StandAt(foothold);
            (soldier.Ahead, soldier.Stance) = (arrival.Ahead, arrival.Stance);
        }
    }
}
