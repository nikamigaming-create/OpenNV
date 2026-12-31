using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

/// <summary>
/// Nobody fights for ever with nobody there to see it. Whoever goes out of sight in a fight, or on the way to a noise, notices no one any more
/// and gives up after the same time as in full view. Then their day goes on from where they stand.
/// </summary>
internal sealed partial class FalloutReferenceWorld
{
    private static bool Roused(FalloutReferenceInstance state) => state is not { Engagement: null, Investigation: null };

    private void CoolDown(FalloutFormKey actor)
    {
        var state = Get(actor);
        if (IsResident(actor) || !Roused(state) || !_lastLooked.TryGetValue(actor, out var since)) return;
        var now = UnseenNow;
        var packages = UnloadedPackages!;
        var seconds = packages.Seconds(Math.Max(0, now - since));
        var patience = FalloutSearchPatience.Read(records);
        var here = WhereLeft(actor);
        double late;
        if (state.Engagement is { } fight)
        {
            var search = fight.Search ?? new(Found: true);
            var units = packages.UnitsToMetres;
            var (next, over) = (search with { Ordered = search.Ordered || state.PlayerTeammate }).Misses(seconds,
                fight.Position ?? [here.Position[0] * units, here.Position[2] * units, -here.Position[1] * units], resident: false, patience, HitRoll);
            if (!over)
            {
                state.Engagement = fight with { Search = next with { Ordered = search.Ordered } };
                return;
            }
            late = next.UnseenSeconds - next.Patience;
        }
        else
        {
            var (next, over) = state.Investigation!.Advance(seconds, there: false, patience);
            if (!over)
            {
                state.Investigation = next;
                return;
            }
            late = Math.Max(next.OnTheWay - patience.Away, next.Looking - patience.NeverSeen);
        }
        LeaveOff(actor);
        state.Placement = OnLand(here).Copy();
        state.Engagement = null;
        state.Investigation = null;
        // What was left of the time already belongs to whatever they do next.
        _lastLooked[actor] = now - Math.Clamp(packages.Hours(late), 0, Math.Max(0, now - since));
    }

    private FalloutReferencePlacement WhereLeft(FalloutFormKey actor)
    {
        try { return PlacementOf(actor); }
        catch (Exception error) when (RoutineFault(error)) { return Placement(actor); }
    }
}
