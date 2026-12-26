using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed partial class FalloutPlayerInventory
{
    internal bool IsEquipped(FalloutPluginStack records, FalloutFormKey item) =>
        _equipped.Contains(records.RuntimeFormId(item));

    internal FalloutFormKey? EquippedObject(FalloutPluginStack records, uint slot)
    {
        var mask = slot < 20 ? 1u << (int)slot : uint.MaxValue;
        var matches = _equipped.Select(records.RuntimeFormKey).Where(key =>
        {
            var record = records.GetEffective(key);
            if (record.Signature == "WEAP") return (mask & (1u << 5)) != 0;
            if (record.Signature != "ARMO") return false;
            var data = record.ReadSubrecords().Single(field => field.Signature == "BMDT").Data;
            if (data.Length != 8) throw new InvalidDataException("Equipped armor has invalid biped slots.");
            return (BinaryPrimitives.ReadUInt32LittleEndian(data.Span) & mask) != 0;
        }).ToArray();
        return matches.Length == 0 ? null : matches[0];
    }

    internal void RemoveAll(FalloutPluginStack records, bool player, FalloutPlayerInventory? destination,
        bool retainOwnership, bool notifyDestination, Func<FalloutPluginRecord, bool>? only = null, FalloutFormKey? told = null)
    {
        if (ReferenceEquals(this, destination)) return;
        var events = notifyDestination ? Items.Where(item => Removable(records, records.GetEffective(item.FormKey), player) && only?.Invoke(records.GetEffective(item.FormKey)) != false)
            .Select(item => new FalloutHudEvent(FalloutHudEventKind.ItemAdded, item.FormKey, item.Count)).ToArray() : [];
        destination?.Notifications.RequirePublish(events);
        ApplyRemovalTransaction(destination, (source, target) =>
        {
            var before = told is null ? [] : target!.RetainedScriptInstances().ToHashSet();
            if (told is not null) source.PrepareInventoryScripts(records, Items.Select(item => item.FormKey).ToHashSet());
            source.RemoveAllCore(records, player, target, retainOwnership, only);
            if (told is { } receiver)
                foreach (var (form, identity) in target!.RetainedScriptInstances().Where(value => !before.Contains(value)))
                    target._items[form] = target.Item(form)! with
                    { Variants = [.. target.Item(form)!.Variants!.Select(variant => variant.ScriptState?.Identity == identity ? variant with { ScriptState = variant.ScriptState.Admit(receiver, 1) } : variant)] };
        });
        destination?.Notifications.Publish(events);
    }

    private void RemoveAllCore(FalloutPluginStack records, bool player, FalloutPlayerInventory? destination, bool retainOwnership,
        Func<FalloutPluginRecord, bool>? only = null)
    {
        if (ReferenceEquals(this, destination)) return;
        // Prepare the whole transaction before publishing either inventory.
        var source = Copy();
        var target = destination?.Copy();
        var removed = Items.Where(item => Removable(records, records.GetEffective(item.FormKey), player) && only?.Invoke(records.GetEffective(item.FormKey)) != false)
            .OrderBy(item => item.RecordType == "WEAP" ? 0 : 1).ToArray();
        foreach (var original in removed)
        {
            if (source.Item(original.FormKey) is not { } item) continue;
            if (target is not null)
            {
                source.TransferToCore(target, item.FormKey, item.Count, null, force: true, retainOwnership);
                target._items[item.FormKey] = target.Item(item.FormKey)! with { UnequipLocked = destination!.Item(item.FormKey)?.UnequipLocked ?? false };
            }
            else source.RemoveCore(item.FormKey, item.Count, silent: true);
        }
        Replace(source.Capture());
        _traversal = source._traversal;
        if (destination is not null)
        {
            destination.Replace(target!.Capture());
            destination._traversal = target!._traversal;
        }
    }

    private static bool Removable(FalloutPluginStack records, FalloutPluginRecord item, bool player)
    {
        if (player && records.QuestObjects.IsQuestObject(item.FormKey)) return false;
        if (item.Signature != "ARMO") return true;
        var data = item.ReadSubrecords().Single(field => field.Signature == "BMDT").Data;
        if (data.Length != 8) throw new InvalidDataException("Removed armor has invalid biped flags.");
        return (data.Span[4] & 0x40) == 0;
    }

    private FalloutPlayerInventory Copy()
    {
        var copy = new FalloutPlayerInventory();
        var snapshot = Capture();
        copy.Restore(snapshot.Inventory, snapshot.EquippedRuntimeFormIds.ToArray(), snapshot.InventoryRandomState);
        copy._traversal = _traversal;
        copy._leveledItems = _leveledItems;
        copy._scriptIterationActive = _scriptIterationActive;
        copy._scriptTraversalOwned = _scriptTraversalOwned;
        copy._runningInventoryScript = _runningInventoryScript;
        copy._scriptMutationRevision = _scriptMutationRevision;
        copy._scriptContainer = _scriptContainer;
        copy._scriptBaseCount = _scriptBaseCount;
        copy._scriptContainerIsActor = _scriptContainerIsActor;
        copy._playerProcessEquipment = _playerProcessEquipment;
        copy._playerAmmoLists = _playerAmmoLists;
        return copy;
    }

    internal void Replace(FalloutOpeningInventoryGrant snapshot)
    {
        RequireNoChangeInProgress();
        var validated = new FalloutPlayerInventory();
        validated.Restore(snapshot.Inventory, snapshot.EquippedRuntimeFormIds.ToArray(), snapshot.InventoryRandomState);
        _items.Clear();
        foreach (var pair in validated._items) _items.Add(pair.Key, pair.Value);
        _equipped.Clear();
        _equipped.UnionWith(validated._equipped);
        _random = validated._random;
        _scriptOrder = CopyScriptOrder(validated._scriptOrder);
        _scriptInitializations = validated._scriptInitializations.ToArray();
        _partedScripts = validated._partedScripts;
        MarkScriptTraversalMutation();
        _traversal = null;
        ++Revision;
    }
}
