using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

// Who comes along with the player.
internal sealed partial class FalloutReferenceWorld
{
    internal const byte FollowProcedure = 1, AccompanyProcedure = 7;
    private const byte DialogueProcedure = 15;

    /// <summary>Whether somebody is alive, awake and free to go anywhere.</summary>
    internal bool AbleToTravel(FalloutFormKey actor)
    {
        if (records.RuntimeFormId(actor) == 0x14 || !_instances.TryGetValue(actor, out var state)) return false;
        return state is { Deleted: false, DeletePending: false, Restrained: false, Unconscious: false, Ragdoll: null } && state.Injury?.Dead != true && state.Templates?.Absent != true &&
            IsEnabled(actor) && !Stopped(actor);
    }

    /// <summary>
    /// Whether somebody's orders at this moment are to follow the player. Wanting a word with the player first does not change them, but being
    /// told to wait does.
    /// </summary>
    internal bool ToldToFollowPlayer(FalloutFormKey actor)
    {
        if (UnloadedPackages is not { } packages) return false;
        try
        {
            if (packages.Due(actor, package => FalloutPackageData.Read(package).Procedure != DialogueProcedure) is not { } orders ||
                FalloutPackageData.Read(orders).Procedure is not (FollowProcedure or AccompanyProcedure) || ToldToWait(actor, orders.FormKey)) return false;
            return FalloutFollowContinuation.ReadResident(orders).ResolveTarget(() => GetLinkedRef(actor), kind => PackagePlace(actor, 4, kind))?.Target == records.RuntimeFormKey(0x14);
        }
        catch (Exception error) when (RoutineFault(error))
        {
            Godot.GD.PushWarning($"OPENNV_FOLLOWER_ORDERS_UNREAD reference={actor}: {error.Message}");
            return false;
        }
    }

    /// <summary>The player's companions who are somewhere out of sight and have been told to come along.</summary>
    internal IReadOnlyList<FalloutFormKey> CompanionsLeftBehind() => [.. _instances.Values.Where(state => state.PlayerTeammate && !IsResident(state.Reference))
        .Select(state => state.Reference).Where(actor => AbleToTravel(actor) && ToldToFollowPlayer(actor))];

    /// <summary>Puts somebody where the player is going, off whatever seat they were on.</summary>
    internal void BringAlong(FalloutFormKey actor, FalloutReferencePlacement placement)
    {
        if (!IsResident(actor)) RiseFromSeat(actor);
        SetPlacement(actor, placement);
    }
}
