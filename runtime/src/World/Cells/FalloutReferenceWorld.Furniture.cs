using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    private readonly Dictionary<(FalloutFormKey Reference, int Index), FalloutFormKey> _furnitureSeats = [];

    internal int GetSleeping(FalloutFormKey reference)
    {
        var actor = Actor(reference);
        var phase = actor.QuerySleeping?.Invoke() ?? actor.FurnitureContinuation?.SleepingState ?? 0;
        return phase is >= 0 and <= 4 ? phase :
            throw new InvalidDataException("Physical sleeping owner returned an invalid procedure state.");
    }

    internal int GetSitting(FalloutFormKey reference, Func<FalloutFormKey, int>? live = null)
    {
        var player = records.RuntimeFormId(reference) == 0x14;
        if (!player) _ = Actor(reference);
        var state = live is not null ? live(reference) : !player && Actor(reference).QuerySitting is { } query ? query() :
            !player && Actor(reference).FurnitureContinuation is { } retained ? retained.SittingState :
            throw new NotSupportedException($"GetSitting actor {reference} has no physical furniture owner.");
        if (state is < 0 or > 4) throw new InvalidDataException("Physical sitting owner returned an invalid procedure state.");
        return state;
    }

    internal bool CanReserveFurnitureSeat(FalloutFormKey furniture, int index, FalloutFormKey actor)
    {
        if (index is < 0 or >= 30 || records.GetEffective(Get(furniture).Base).Signature != "FURN")
            throw new InvalidDataException("Furniture reservation has no source seat owner.");
        var player = records.RuntimeFormId(actor) == 0x14;
        if (!player) _ = Actor(actor);
        if (!IsEnabled(furniture) || !player && !IsEnabled(actor)) return false;
        return !_furnitureSeats.TryGetValue((furniture, index), out var occupant) || occupant == actor;
    }

    internal bool ReserveFurnitureSeat(FalloutFormKey furniture, int index, FalloutFormKey actor)
    {
        if (!CanReserveFurnitureSeat(furniture, index, actor)) return false;
        _furnitureSeats[(furniture, index)] = actor;
        return true;
    }

    internal void ReleaseFurnitureSeat(FalloutFormKey furniture, int index, FalloutFormKey actor)
    {
        var seat = (furniture, index);
        if (_furnitureSeats.TryGetValue(seat, out var occupant) && occupant == actor) _furnitureSeats.Remove(seat);
    }

    internal bool OwnsFurnitureSeat(FalloutFormKey furniture, int index, FalloutFormKey actor) =>
        _furnitureSeats.TryGetValue((furniture, index), out var occupant) && occupant == actor;

    /// <summary>Whether this is nobody's, the player's own, or of a group that they are high enough in.</summary>
    internal bool PlayerMayUse(FalloutFormKey reference)
    {
        var ownership = Ownership(reference); var player = records.RuntimeFormKey(0x14);
        // Rented for as long as a global variable says so.
        if (ownership.Global is { } rented && Selecting?.Globals?.Get(rented) is not (null or 0)) return true;
        return ownership.Owner is not { } owner || owner == records.RuntimeFormKey(0x7) || owner == player ||
            records.GetEffective(owner).Signature == "FACT" && ActorFactions(player).GetValueOrDefault(owner, (sbyte)-1) >= Math.Max(0, ownership.FactionRank ?? 0);
    }

    internal bool ActorMayUseFurniture(FalloutFormKey actor, FalloutFormKey furniture)
    {
        var actorState = Actor(actor);
        if (records.GetEffective(Get(furniture).Base).Signature != "FURN")
            throw new InvalidDataException("Furniture access requires a winning FURN reference.");
        if (!CanActivate(furniture)) return false;
        var ownership = Ownership(furniture);
        if (ownership.Global is not null)
            throw new NotSupportedException("Furniture global ownership needs its access-condition owner.");
        if (ownership.Owner is not { } owner) return true;
        return records.GetEffective(owner).Signature switch
        {
            "NPC_" or "CREA" => owner == actorState.Base,
            "ACHR" or "ACRE" => owner == actor,
            "FACT" => ActorFactions(actor).GetValueOrDefault(owner, (sbyte)-1) >= Math.Max(0, ownership.FactionRank ?? 0),
            _ => throw new InvalidDataException("Furniture has invalid source ownership."),
        };
    }
}
