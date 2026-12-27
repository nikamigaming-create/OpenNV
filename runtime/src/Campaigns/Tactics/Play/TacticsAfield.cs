using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>The squad on its way over open land, between one mission and the next. The same rules hold there as in any mission.</summary>
internal static class TacticsAfield
{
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

    /// <param name="spots">Where each of the squad stands, or as near to it as there is room.</param>
    internal static TacticsPlay Begin(TacticsBoard board, IReadOnlyList<TacticsTraveller> squad, IReadOnlyList<TacticsSpot> spots, ulong chance)
    {
        var gear = new TacticsGearReader();
        var soldiers = squad.Select((traveller, number) => traveller.Arrive(number + 1, gear)).ToArray();
        Gather(board, soldiers, spots);
        return new(new() { Board = board, Soldiers = soldiers, Feelings = new(Nowhere) }, new(chance));
    }

    /// <summary>Lets everybody stand at a spot of their own, or as near to it as there is room for them.</summary>
    internal static void Gather(TacticsBoard board, IReadOnlyList<TacticsSoldier> soldiers, IReadOnlyList<TacticsSpot> spots)
    {
        var taken = new List<TacticsFoothold>();
        for (var number = 0; number < soldiers.Count; number++)
        {
            var soldier = soldiers[number];
            var spot = spots[Math.Min(number, spots.Count - 1)];
            if (!board.TryFindRoom(spot, soldier.Bearing.Height, taken, out var foothold)) throw new InvalidOperationException($"{soldier.Sheet.Name} has no room to stand near {spot}.");
            taken.Add(foothold);
            soldier.StandAt(foothold);
        }
    }
}
