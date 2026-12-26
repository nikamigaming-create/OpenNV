using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed record FalloutReferenceInventorySnapshot(FalloutOpeningInventoryGrant Contents,
    IReadOnlyList<FalloutFormKey> Unequipped, bool InitialArmorResolved = false, FalloutInventoryTraversal? Traversal = null,
    bool WeaponSelectionResolved = false, bool WeaponSelectionRefreshPending = false);

internal sealed class FalloutReferenceInventory
{
    internal FalloutReferenceInventory(ulong? randomState = null) => Contents = new(randomState);
    internal FalloutReferenceInventory(FalloutPlayerInventory contents) => Contents = contents;
    internal FalloutPlayerInventory Contents { get; }
    // Script changes are independent of the AI's initial equipment selection.
    // An unresolved initial weapon choice is not an authoritative empty list.
    internal HashSet<FalloutFormKey> Unequipped { get; } = [];
    internal bool InitialArmorResolved { get; set; }
    private bool _weaponSelectionPublished;
    private FalloutFormKey? _publishedWeapon;
    private long? _weaponSelectionRevision;
    private bool _restoredWeaponSelectionRefreshPending;
    internal bool WeaponSelectionRefreshPending => _restoredWeaponSelectionRefreshPending ||
        _weaponSelectionPublished && _weaponSelectionRevision != Contents.Revision;
    internal bool WeaponSelectionResolved => _weaponSelectionPublished && (_publishedWeapon is { } weapon
        ? Contents.Item(weapon) is { RecordType: "WEAP" } selected && Contents.Equipped.Contains(selected.RuntimeFormId)
        : !Contents.Items.Any(item => item.RecordType == "WEAP" && Contents.Equipped.Contains(item.RuntimeFormId)));

    // Only the actor's selection owner publishes this decision. A null choice
    // is explicit unarmed state, not an inference from a missing attachment.
    internal void ResolveWeaponSelection(FalloutPluginStack records, FalloutFormKey? selected)
    {
        if (selected is { } weapon && (Contents.Item(weapon)?.RecordType != "WEAP" || Unequipped.Contains(weapon)))
            throw new InvalidDataException("Actor selected weapon is absent, not a weapon or explicitly unequipped.");
        var current = Contents.EquippedObject(records, 5);
        if (current != selected)
        {
            // What a script fixed in somebody's hand is their first choice as long as it is any use. Out of rounds it is let go.
            if (current is { } previous && Contents.Item(previous)!.UnequipLocked)
            {
                _ = Contents.Unequip(records, previous, force: true);
                current = null;
            }
            if (selected is { } chosen) Contents.Equip(records, chosen);
            else if (current is { } old) _ = Contents.Unequip(records, old);
        }
        if (Contents.EquippedObject(records, 5) != selected)
            throw new InvalidOperationException("Actor weapon selection was not committed to its inventory.");
        _publishedWeapon = selected;
        _weaponSelectionPublished = true;
        _weaponSelectionRevision = Contents.Revision;
        _restoredWeaponSelectionRefreshPending = false;
    }
    internal FalloutReferenceInventorySnapshot Capture() => new(Contents.Capture(), Unequipped.OrderBy(key => key.ToString(), StringComparer.Ordinal).ToArray(),
        InitialArmorResolved, Contents.CaptureTraversal(), WeaponSelectionResolved, WeaponSelectionRefreshPending);
    internal void Restore(FalloutReferenceInventorySnapshot state, FalloutPluginStack records)
    {
        if (state.Unequipped is null || state.Unequipped.Distinct().Count() != state.Unequipped.Count ||
            state.Unequipped.Any(key => records.GetEffective(key).Signature is not ("ARMO" or "WEAP")))
            throw new InvalidDataException("Saved actor unequipped items are invalid.");
        Contents.Restore(state.Contents.Inventory, state.Contents.EquippedRuntimeFormIds.ToArray(), state.Contents.InventoryRandomState);
        FalloutWeaponRecharge.ValidateSource(records, Contents.Items);
        Contents.RestoreTraversal(records, state.Traversal);
        Unequipped.UnionWith(state.Unequipped);
        InitialArmorResolved = state.InitialArmorResolved;
        _publishedWeapon = state.WeaponSelectionResolved ? Contents.EquippedObject(records, 5) : null;
        _weaponSelectionPublished = state.WeaponSelectionResolved;
        _weaponSelectionRevision = Contents.Revision;
        _restoredWeaponSelectionRefreshPending = state.WeaponSelectionRefreshPending;
    }
}

internal readonly record struct FalloutArmorCandidate(FalloutFormKey Item, uint Slots, float Threshold, float Resistance);

internal static class FalloutActorArmorSelection
{
    // Rank the actual retained items, then admit disjoint biped slots. Exact
    // retail tie ordering is unverified; equal ratings retain inventory order.
    internal static IReadOnlyList<FalloutFormKey> Select(IReadOnlyList<FalloutArmorCandidate> candidates)
    {
        if (candidates.Select(value => value.Item).Distinct().Count() != candidates.Count ||
            candidates.Any(value => !float.IsFinite(value.Threshold) || !float.IsFinite(value.Resistance) ||
                value.Threshold < 0 || value.Resistance < 0))
            throw new InvalidDataException("Actor armor candidates are invalid or duplicated.");
        uint occupied = 0;
        var selected = new List<FalloutFormKey>();
        foreach (var item in candidates.OrderByDescending(value => value.Threshold).ThenByDescending(value => value.Resistance))
        {
            if ((occupied & item.Slots) != 0) continue;
            occupied |= item.Slots;
            selected.Add(item.Item);
        }
        return selected;
    }
}

internal sealed partial class FalloutReferenceWorld
{
    private FalloutReferenceInventory? _playerInventory;

    internal void BindPlayerInventory(FalloutPlayerInventory inventory)
    {
        inventory.BindLeveledItems(LeveledItems);
        inventory.BindPlayerEquipmentProcess(FormLists);
        inventory.BindScriptContainer(records.RuntimeFormKey(0x14), item => InventorySourceContribution(records.RuntimeFormKey(0x14), item));
        _playerInventory = new(inventory) { InitialArmorResolved = true };
    }

    private FalloutReferenceInstance InventoryOwner(FalloutFormKey reference)
    {
        var instance = Get(reference);
        if (records.GetEffective(instance.Base).Signature is not ("NPC_" or "CREA" or "CONT"))
            throw new InvalidDataException($"Reference {reference} has no container inventory.");
        return instance;
    }

    private FalloutFormKey InventoryBase(FalloutFormKey reference) => reference == records.RuntimeFormKey(0x14)
        ? records.RuntimeFormKey(7) : InventoryOwner(reference).Base;

    internal FalloutReferenceInventory Inventory(FalloutFormKey reference, int level, FalloutGlobalState? globals = null)
    {
        if (reference == records.RuntimeFormKey(0x14))
        {
            _playerInventory ??= SourceInventory(records.GetEffective(records.RuntimeFormKey(7)), level, globals);
            _playerInventory.Contents.BindScriptContainer(reference, item => InventorySourceContribution(reference, item));
            return _playerInventory;
        }
        var actor = InventoryOwner(reference);
        var npc = records.GetEffective(actor.Base);
        if (npc.Signature is "NPC_" or "CREA") InitializeActorTemplates(reference, level, globals);
        actor.Inventory ??= SourceInventory(actor, npc, level, globals);
        actor.Inventory.Contents.BindLeveledItems(LeveledItems);
        actor.Inventory.Contents.BindScriptContainer(reference, item => InventorySourceContribution(reference, item), npc.Signature is "NPC_" or "CREA");
        BindInventoryRemoval(actor);
        return actor.Inventory;
    }

    private int InventorySourceContribution(FalloutFormKey reference, FalloutFormKey item)
    {
        FalloutPluginRecord source;
        if (reference == records.RuntimeFormKey(0x14)) source = records.GetEffective(records.RuntimeFormKey(7));
        else
        {
            var instance = InventoryOwner(reference);
            var definition = records.GetEffective(instance.Base);
            source = definition.Signature is "NPC_" or "CREA"
                ? FalloutActorTemplateOwner.Resolve(records, definition, 256, instance.Templates) : definition;
        }
        var count = 0;
        foreach (var field in source.ReadSubrecords())
        {
            if (field.Signature != "CNTO") continue;
            if (field.Data.Length != 8) throw new InvalidDataException("Source inventory count extent is invalid.");
            if (source.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) != item) continue;
            count = checked(count + BinaryPrimitives.ReadInt32LittleEndian(field.Data.Span[4..]));
        }
        if (count < 0) throw new NotSupportedException("Script entry base contribution needs its signed-count owner.");
        return count;
    }

    private FalloutReferenceInventory SourceInventory(FalloutReferenceInstance actor, FalloutPluginRecord npc,
        int level, FalloutGlobalState? globals, ulong? randomState = null)
    {
        var owner = npc.Signature is "NPC_" or "CREA" ? FalloutActorTemplateOwner.Resolve(records, npc, 256, actor.Templates) : npc;
        var inventoryLevel = actor.Templates?.Level ??
            (ReferenceEncounterZone(actor) is { } zone ? EncounterLevel(zone, level) : level);
        return SourceInventory(owner, inventoryLevel, globals, randomState);
    }

    private FalloutReferenceInventory SourceInventory(FalloutPluginRecord owner, int inventoryLevel,
        FalloutGlobalState? globals, ulong? randomState = null)
    {
        var fields = owner.ReadSubrecords().ToArray();
        var inventory = new FalloutReferenceInventory(randomState);
        inventory.Contents.BindLeveledItems(LeveledItems);
        var declarations = new List<(FalloutFormKey Form, int Count, FalloutItemVariant? Extra)>();
        for (var index = 0; index < fields.Length; index++)
        {
            if (fields[index].Signature != "CNTO") continue;
            var bytes = fields[index].Data.Span;
            if (bytes.Length != 8) throw new InvalidDataException("Actor inventory entry extent is invalid.");
            var item = owner.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(bytes));
            var count = BinaryPrimitives.ReadInt32LittleEndian(bytes[4..]);
            // A merchant's stock is written below nothing where it is filled up again; the number is how many.
            count = Math.Abs(count);
            if (count == 0)
            {
                if (index + 1 < fields.Length && fields[index + 1].Signature == "COED") ++index;
                continue;
            }
            FalloutItemVariant? extra = null;
            if (index + 1 < fields.Length && fields[index + 1].Signature == "COED")
            {
                var data = fields[++index].Data.Span;
                if (data.Length != 12) throw new InvalidDataException("Actor item extra-data extent is invalid.");
                var itemOwner = owner.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data));
                var argument = BinaryPrimitives.ReadUInt32LittleEndian(data[4..]);
                var condition = BinaryPrimitives.ReadSingleLittleEndian(data[8..]);
                var type = itemOwner is { } key ? records.GetEffective(key).Signature : null;
                if (type is not (null or "NPC_" or "FACT")) throw new NotSupportedException("Actor item owner type is unbound.");
                if (itemOwner is null && argument != 0)
                    throw new NotSupportedException("Initial container order has an unrepresented ownerless COED argument.");
                extra = new(count, condition, itemOwner, type == "NPC_" ? owner.Plugin.AdjustOptionalFormId(argument) : null,
                    type == "FACT" ? unchecked((int)argument) : null);
            }
            // One box was given a piece of scenery to hold. It cannot be carried, so it is not in there.
            if (records.GetEffective(item).Signature is var kind && kind != "LVLI" && !IsInventoryItem(kind))
            {
                Console.WriteLine($"OPENNV_INVENTORY_SKIPPED owner={owner.FormKey} item={item} kind={kind}");
                continue;
            }
            declarations.Add((item, count, extra));
        }
        // The source loader prepends CNTO occurrences, including duplicates.
        declarations.Reverse();
        var changed = new List<FalloutFormKey>();
        foreach (var entry in declarations)
        {
            var additions = inventory.Contents.Add(records, entry.Form, entry.Count, inventoryLevel, true, globals, entry.Extra,
                nativeContainerOrder: true, leveledItems: LeveledItems);
            if (records.GetEffective(entry.Form).Signature != "LVLI") continue;
            // Resolve retains each temporary container's actual traversal.
            // Changed entries merge in place and new forms append.
            foreach (var addition in additions)
                if (!changed.Contains(addition.Form)) changed.Add(addition.Form);
        }
        var forms = declarations.Where(entry => records.GetEffective(entry.Form).Signature != "LVLI")
            .Select(entry => entry.Form).Distinct().Concat(changed).Distinct().ToArray();
        // Repeated direct food rows use per-entry base counts in the native
        // lookup. A flattened materialized-form history does not own those
        // counts after consumption. Inventory remains real; multi-food choice
        // keeps its explicit unknown-order boundary for this source shape.
        var duplicateBaseFood = declarations.GroupBy(entry => entry.Form).Any(group => group.Count() > 1 &&
            records.GetEffective(group.Key).Signature != "LVLI" && IsActorFood(group.Key));
        if (!duplicateBaseFood)
            inventory.Contents.RestoreTraversal(records, new(owner.FormKey,
                Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(owner.ReadData())), forms));
        inventory.Contents.ReserveSourceChangeEntries(changed,
            form => declarations.Where(value => value.Form == form).Sum(value => value.Count), null);
        inventory.Contents.InitializeSourceInventoryScripts(records,
            declarations.Select(entry => (entry.Form, entry.Count)).ToArray(), Menus.Query(null) == 0);
        return inventory;
    }

    internal void ResetInventory(FalloutFormKey reference, int level, FalloutGlobalState? globals = null)
    {
        var inventory = Inventory(reference, level, globals);
        var random = inventory.Contents.Capture().InventoryRandomState;
        var replacement = reference == records.RuntimeFormKey(0x14)
            ? SourceInventory(records.GetEffective(records.RuntimeFormKey(7)), level, globals, random)
            : SourceInventory(InventoryOwner(reference), records.GetEffective(Get(reference).Base), level, globals, random);
        inventory.Contents.Replace(replacement.Contents.Capture());
        inventory.Contents.RestoreTraversal(records, replacement.Contents.CaptureTraversal());
        inventory.Unequipped.Clear();
        inventory.InitialArmorResolved = false;
        if (records.GetEffective(InventoryBase(reference)).Signature == "NPC_") InvalidateActorAppearance(reference);
    }

    internal void InventoryChanged(FalloutFormKey reference)
    {
        if (records.GetEffective(InventoryBase(reference)).Signature == "NPC_") InvalidateActorAppearance(reference);
    }

    internal void EquipItem(FalloutFormKey reference, FalloutFormKey item, bool noUnequip, int level, FalloutGlobalState? globals = null)
    {
        if (reference != records.RuntimeFormKey(0x14)) _ = Actor(reference);
        var inventory = Inventory(reference, level, globals);
        if (inventory.Contents.Item(item) is null) return;
        _ = EquippedArmor(reference, level, globals);
        var revision = inventory.Contents.Revision;
        inventory.Contents.Equip(records, item, noUnequip);
        if (inventory.Contents.Revision == revision) return;
        inventory.Unequipped.Remove(item);
        if (reference != records.RuntimeFormKey(0x14))
        {
            Get(reference).Happen("OnActorEquip", item: item);
            Worn(reference, item);
        }
        if (records.GetEffective(InventoryBase(reference)).Signature == "NPC_") InvalidateActorAppearance(reference);
    }

    internal bool IsEquipped(FalloutFormKey reference, FalloutFormKey item, int level, FalloutGlobalState? globals = null) =>
        FalloutEquippedItems.Any(records, item, direct =>
        {
            var source = records.GetEffective(direct);
            if (source.Signature == "WEAP") return EquippedObject(reference, 5, level, globals) == direct;
            if (source.Signature == "ARMO") _ = EquippedArmor(reference, level, globals);
            return Inventory(reference, level, globals).Contents.IsEquipped(records, direct);
        }, FormLists);

    internal FalloutFormKey? EquippedObject(FalloutFormKey reference, uint slot, int level, FalloutGlobalState? globals = null)
    {
        if (reference != records.RuntimeFormKey(0x14)) _ = Actor(reference);
        var inventory = Inventory(reference, level, globals);
        if (slot != 5) _ = EquippedArmor(reference, level, globals);
        if ((slot == 5 || slot >= 20) && !inventory.WeaponSelectionResolved && inventory.Contents.Items.Any(item => item.RecordType == "WEAP" &&
                !inventory.Unequipped.Contains(item.FormKey)) && !inventory.Contents.Equipped.Any(id => records.GetEffective(records.RuntimeFormKey(id)).Signature == "WEAP"))
            throw new NotSupportedException("Actor weapon selection is not yet owned by its active process.");
        return inventory.Contents.EquippedObject(records, slot);
    }

    internal void UnequipItem(FalloutFormKey reference, FalloutFormKey item, int level, FalloutGlobalState? globals = null)
    {
        if (records.GetEffective(item).Signature is not ("ARMO" or "WEAP")) throw new InvalidDataException("UnequipItem needs armor or a weapon.");
        var inventory = Inventory(reference, level, globals);
        if (inventory.Contents.Item(item) is null) return;
        var taken = inventory.Contents.Unequip(records, item, force: true);
        if (taken && reference != records.RuntimeFormKey(0x14)) Get(reference).Happen("OnActorUnequip", item: item);
        inventory.Unequipped.Add(item);
        if (records.GetEffective(InventoryBase(reference)).Signature == "NPC_") InvalidateActorAppearance(reference);
    }

    internal IReadOnlyList<FalloutFormKey> EquippedArmor(FalloutFormKey reference, int level, FalloutGlobalState? globals = null)
    {
        var inventory = Inventory(reference, level, globals);
        if (!inventory.InitialArmorResolved)
        {
            if (records.GetEffective(InventoryBase(reference)).Signature == "CREA")
            {
                // Creatures can carry armor as loot, but do not wear NPC biped equipment.
                inventory.InitialArmorResolved = true;
                return [];
            }
            var armor = inventory.Contents.Items.Where(item => item.RecordType == "ARMO" &&
                !inventory.Unequipped.Contains(item.FormKey)).ToArray();
            var candidates = new List<FalloutArmorCandidate>();
            foreach (var item in armor)
            {
                var record = records.GetEffective(item.FormKey);
                var data = record.ReadSubrecords().Single(field => field.Signature == "BMDT").Data;
                if (data.Length != 8) throw new InvalidDataException("Actor armor slots have an invalid extent.");
                var slots = BinaryPrimitives.ReadUInt32LittleEndian(data.Span);
                var condition = FalloutWeaponCondition.SelectedCondition(item);
                if (condition <= 0) continue;
                var defense = FalloutArmorDefense.Read(record);
                var factor = FalloutArmorDefense.ConditionShare(records, condition);
                candidates.Add(new(item.FormKey, slots, defense.Threshold * factor, defense.Resistance * factor));
            }
            // Keep all competing items for loot; only the worn slot set changes.
            foreach (var item in FalloutActorArmorSelection.Select(candidates))
            {
                inventory.Contents.Equip(records, item);
                if (reference != records.RuntimeFormKey(0x14))
                {
                    Get(reference).Happen("OnActorEquip", item: item);
                    Worn(reference, item);
                }
            }
            inventory.InitialArmorResolved = true;
        }
        return inventory.Contents.Equipped.Select(records.RuntimeFormKey)
            .Where(key => records.GetEffective(key).Signature == "ARMO").ToArray();
    }
}
