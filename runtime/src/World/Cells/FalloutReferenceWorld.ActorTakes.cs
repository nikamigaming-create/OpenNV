using System.Buffers.Binary;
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
        var state = Get(thing); var kind = records.GetEffective(state.Base);
        if (records.GetEffective(thing).Signature != "REFR" || !IsInventoryItem(kind.Signature) || !CanActivate(thing)) return false;
        var fields = records.GetEffective(thing).ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Word(string name) => fields.FirstOrDefault(field => field.Signature == name) is { Data.Length: 4 } field ? field.Data : default;
        var count = Word("XCNT") is { IsEmpty: false } many ? Math.Max(1, BinaryPrimitives.ReadInt32LittleEndian(many.Span)) : 1;
        float? health = Word("XHLP") is { IsEmpty: false } worn && BinaryPrimitives.ReadSingleLittleEndian(worn.Span) is var share && float.IsFinite(share) ? Math.Clamp(share / 100, 0, 1) : null;
        var ownership = Ownership(thing);
        var variant = new FalloutItemVariant(count, health, ownership.Owner, ownership.Global, ownership.FactionRank);
        if (count == 1) variant = variant with { ScriptState = Remembered(state) };
        var taken = false;
        using var lease = new FalloutInventoryChangeLease(() => { state.Taken = true; taken = true; }, () => { if (taken) state.Taken = false; });
        Inventory(actor, level, globals).Contents.AddWithPreparedOwner(records, state.Base, count, level, true, lease, globals, variant);
        return true;
    }

    // What they were told to look for, as many as they were told to get. Only what can be carried is taken along: a person or a door is just found.
    internal void TakeFound(FalloutFormKey actor, FalloutPluginRecord record, int level, FalloutGlobalState? globals)
    {
        var wanted = FalloutPackageTarget.Read(record); FalloutReferencePlacement? first = null;
        for (var turn = 0; turn < (wanted.Type is 1 or 2 ? Math.Clamp(wanted.CountOrDistance, 1, 16) : 1); turn++)
            try
            {
                var found = FindTarget(actor, record.FormKey); var at = Placement(found);
                if (Apart(first ??= at, at) > 512 || !TakeFor(actor, found, level, globals)) return;
            }
            catch (Exception error) when (RoutineFault(error)) { return; } // nothing more of it around
    }
}
