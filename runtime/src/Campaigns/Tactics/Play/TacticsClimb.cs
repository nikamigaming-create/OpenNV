namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A way up or down a ladder: where one takes hold of it, and where one gets off.</summary>
internal sealed record TacticsClimb(TacticsFoothold From, TacticsFoothold To)
{
    // Whoever stands within a metre of the foot can take hold.
    private const int ArmsLength = 4;
    // The top of a ladder may end a little below or above the floor it leads to.
    private const int Slack = 5;

    internal int Length => Math.Abs(To.Y - From.Y);

    internal static IEnumerable<TacticsClimb> All(TacticsBoard board)
    {
        foreach (var ladder in board.Ladders)
        {
            var feet = Around(board, ladder, ladder.From.Y);
            var heads = Around(board, ladder, ladder.To.Y);
            foreach (var foot in feet)
            {
                var above = heads.Where(head => head.Y > foot.Y + TacticsBoard.Drop).ToArray();
                if (above.Length > 0) yield return new(foot, above.MinBy(head => Flat(head, foot)));
            }
            foreach (var head in heads)
            {
                var below = feet.Where(foot => foot.Y < head.Y - TacticsBoard.Drop).ToArray();
                if (below.Length > 0) yield return new(head, below.MinBy(foot => Flat(foot, head)));
            }
        }
    }

    /// <summary>Where one can stand beside a ladder at about this height.</summary>
    private static List<TacticsFoothold> Around(TacticsBoard board, TacticsLadder ladder, int height)
    {
        var places = new List<TacticsFoothold>();
        for (var z = ladder.From.Z - ArmsLength; z <= ladder.To.Z + ArmsLength; z++)
            for (var x = ladder.From.X - ArmsLength; x <= ladder.To.X + ArmsLength; x++)
                if (board.TryStand(x, z, height + Slack - TacticsBoard.Step, TacticsBearing.Of(TacticsStance.Stand).Height, out var place) && Math.Abs(place.Y - height) <= Slack)
                    places.Add(place);
        return places;
    }

    private static int Flat(TacticsFoothold one, TacticsFoothold other) => Math.Max(Math.Abs(one.X - other.X), Math.Abs(one.Z - other.Z));
}
