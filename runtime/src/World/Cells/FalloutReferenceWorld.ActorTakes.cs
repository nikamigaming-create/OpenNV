using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>
    /// Somebody other than the player picks up a thing that lies about, all of it that lies there, and has it on them from then on. False when
    /// it is not there to be picked up any more, or is nothing that anyone could carry.
    /// </summary>
    internal bool TakeFor(FalloutFormKey actor, FalloutFormKey thing, int level, FalloutGlobalState? globals)
    {
        var state = Get(thing);
        var kind = records.GetEffective(state.Base);
        if (records.GetEffective(thing).Signature != "REFR" || !IsInventoryItem(kind.Signature) || !CanActivate(thing)) return false;
        var stack = PlacedStack(thing);
        var taken = false;
        using var lease = new FalloutInventoryChangeLease(() =>
        {
            state.Taken = true;
            taken = true;
        }, () =>
        {
            if (taken) state.Taken = false;
        });
        Inventory(actor, level, globals).Contents.AddWithPreparedOwner(records, state.Base, stack.Count, level, true, lease, globals, stack);
        return true;
    }

    // What they were told to look for, as many as they were told to get. Only what can be carried is taken along: a person or a door is just found.
    internal void TakeFound(FalloutFormKey actor, FalloutPluginRecord record, int level, FalloutGlobalState? globals)
    {
        var wanted = FalloutPackageTarget.Read(record);
        FalloutReferencePlacement? first = null;
        for (var turn = 0; turn < (wanted.Type is 1 or 2 ? Math.Clamp(wanted.CountOrDistance, 1, 16) : 1); turn++)
            try
            {
                var found = FindTarget(actor, record.FormKey);
                var at = Placement(found);
                if (Apart(first ??= at, at) > 512 || !TakeFor(actor, found, level, globals)) return;
            }
            catch (Exception error) when (RoutineFault(error)) { return; } // nothing more of it around
    }
}
