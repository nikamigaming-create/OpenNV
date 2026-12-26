using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Climbable tiles that stand on each other.</summary>
internal sealed record TacticsLadder(TacticsPoint From, TacticsPoint To)
{
    internal static List<TacticsLadder> All(TacticsMap map)
    {
        var ladders = new List<TacticsLadder>();
        var rungs = map.Placements.Where(placed => placed.Traits.HasFlag(TacticsTraits.Climbable));
        foreach (var shaft in rungs.GroupBy(placed => (placed.From.X, placed.From.Z, placed.To.X, placed.To.Z)))
        {
            TacticsLadder? ladder = null;
            foreach (var rung in shaft.OrderBy(placed => placed.From.Y))
            {
                if (ladder is not null && rung.From.Y <= ladder.To.Y + 1)
                {
                    ladder = ladder with { To = rung.To };
                    continue;
                }
                if (ladder is not null) ladders.Add(ladder);
                ladder = new(rung.From, rung.To);
            }
            ladders.Add(ladder!);
        }
        return ladders;
    }
}
