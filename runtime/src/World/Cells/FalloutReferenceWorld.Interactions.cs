using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed record FalloutReferenceLock(int Level, FalloutFormKey? Key, bool Leveled);

internal sealed partial class FalloutReferenceWorld
{
    internal static bool IsInventoryItem(string type) => type is "ALCH" or "AMMO" or "ARMO" or "BOOK" or "CCRD" or "CHIP" or "CMNY" or "IMOD" or "INGR" or "KEYM" or "LIGH" or "MISC" or "NOTE" or "WEAP";

    internal FalloutReferenceLock? Lock(FalloutFormKey reference)
    {
        var (state, declaration) = EffectiveLock(reference);
        return state?.Locked == true ? new(GetLockLevel(reference), declaration?.Key,
            ((declaration?.Flags ?? 0) & 4) != 0) : null;
    }

    // A TERM can name a NOTE in PNAM. Once collected the password
    // lives on the Notes page, independent of the physical key ring.
    internal bool PlayerHasKey(FalloutFormKey key, FalloutPlayerInventory player) =>
        player.Item(key) is not null || records.GetEffective(key).Signature == "NOTE" && PlayerNotes.Contains(key);

    internal bool UnlockWithKey(FalloutFormKey reference, FalloutPlayerInventory player)
    {
        var (state, declaration) = EffectiveLock(reference);
        if (state?.Locked != true) return true;
        if (declaration?.Key is not { } key || !PlayerHasKey(key, player)) return false;
        UnlockReference(reference);
        return true;
    }

    // An OnActivate result can pass through the originating switch. It
    // operates the leaf, and cannot use keys, pick locks or transfer cells.
    internal bool CanSwitchOpenDoor(FalloutFormKey reference, FalloutFormKey activator) =>
        records.GetEffective(Get(activator).Base).Signature == "ACTI" && CanActivate(activator) &&
        records.GetEffective(Get(reference).Base).Signature == "DOOR" && CanActivate(reference) &&
        !records.GetEffective(reference).ReadSubrecords().Any(field => field.Signature == "XTEL") &&
        GetLocked(reference) == 0;

    internal bool CanNpcOpenDoor(FalloutFormKey reference, FalloutFormKey actor)
    {
        var instance = Get(reference);
        if (records.GetEffective(instance.Base).Signature != "DOOR")
            throw new InvalidDataException("NPC door access requires a placed door.");
        var activator = Get(actor);
        var source = records.GetEffective(activator.Base);
        if (source.Signature is not ("NPC_" or "CREA") || !CanActivate(actor) || IsDead(actor)) return false;
        if (source.Signature == "CREA")
        {
            // CREA's model template owns its movement/door capabilities.
            var model = FalloutActorTemplateOwner.Resolve(records, source, 64, activator.Templates);
            var flags = model.ReadSubrecords().Single(field => field.Signature == "ACBS").Data;
            if (flags.Length != 24) throw new InvalidDataException("Creature door flags have an invalid extent.");
            if ((BinaryPrimitives.ReadUInt32LittleEndian(flags.Span) & 0x00400000) != 0) return false;
        }
        if (GetLocked(reference) == 0) return true;
        // A zone's default faction rank belongs to the zone. An explicitly
        // named NPC owns its own door independently of the zone's rank.
        // Keep direct and reciprocal XRNK, XGLB and owner overrides intact.
        var owner = Ownership(reference, inheritRank: false);
        // This permission does not unlock it for another caller. Conditional
        // faction/global ownership and NPC key use need their separate owners.
        return owner.Global is null && owner.FactionRank is null &&
            (owner.Owner == activator.Base || owner.Owner == actor);
    }

    internal void Take(FalloutFormKey reference, FalloutPlayerInventory player, int level, FalloutGlobalState? globals)
    {
        var instance = Get(reference);
        if (!CanActivate(reference)) throw new InvalidOperationException("Item is no longer available.");
        if (!IsInventoryItem(records.GetEffective(instance.Base).Signature)) throw new InvalidDataException("Reference is not an inventory item.");
        var source = records.GetEffective(reference);
        var fields = source.ReadSubrecords().ToArray();
        var countField = fields.SingleOrDefault(field => field.Signature == "XCNT").Data;
        if (!countField.IsEmpty && countField.Length != 4) throw new InvalidDataException("Item count has an invalid extent.");
        var count = countField.IsEmpty ? 1 : BinaryPrimitives.ReadInt32LittleEndian(countField.Span);
        var conditionField = fields.SingleOrDefault(field => field.Signature == "XHLP").Data;
        if (!conditionField.IsEmpty && conditionField.Length != 4) throw new InvalidDataException("Item health has an invalid extent.");
        float? condition = conditionField.IsEmpty ? null : BinaryPrimitives.ReadSingleLittleEndian(conditionField.Span) / 100;
        var ownership = Ownership(reference);
        var variant = new FalloutItemVariant(count, condition, ownership.Owner, ownership.Global, ownership.FactionRank);
        if (count == 1) variant = variant with { ScriptState = Remembered(instance) };
        if (TakeWithInventoryEvent(reference, instance, player, level, globals, variant)) return;
        if (records.GetEffective(instance.Base).Signature == "NOTE") RequirePlayerItemAcquisition(records, records.GetEffective(instance.Base), records.RuntimeFormKey(0x14));
        var changed = false;
        using var lease = new FalloutInventoryChangeLease(() =>
        {
            if (!CanActivate(reference) || Ownership(reference) != ownership)
                throw new InvalidOperationException("Item or ownership changed during pickup.");
            instance.Taken = true;
            changed = true;
        }, () => { if (changed) instance.Taken = false; });
        player.AddWithPreparedOwner(records, instance.Base, count, level, false, lease, globals, variant, told: records.RuntimeFormKey(0x14));
    }

    // What its script had worked out while it stood in the world goes into the bag with it.
    private FalloutInventoryScriptState? Remembered(FalloutReferenceInstance instance)
    {
        if (instance.Script is not { } own || FalloutScriptLocals.AttachedScript(records, records.GetEffective(instance.Base))?.FormKey != own.Record.FormKey) return null;
        var state = FalloutInventoryScriptState.Prepare(records, records.GetEffective(instance.Base), new(1))!;
        var locals = state.Resolve(own.Record);
        foreach (var (name, declaration) in own.Declarations)
        {
            var value = instance.Read(declaration.Index);
            locals.Write(name, declaration.Kind == FalloutScriptLocalKind.Form ? FalloutScriptValue.Form(value) : value);
        }
        return state with { Locals = locals.Capture() };
    }
}
