using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>Shared player item state for native source commands and saves.</summary>
internal sealed partial class FalloutPlayerInventory
{
    internal FalloutPlayerInventory(ulong? randomState = null)
    {
        if (randomState is { } state) _random = new(state);
    }
    private readonly Dictionary<FalloutFormKey, FalloutCampaignItem> _items = [];
    private readonly HashSet<uint> _equipped = [];
    private FalloutSoundRandomState _random = new(BitConverter.ToUInt64(System.Security.Cryptography.RandomNumberGenerator.GetBytes(sizeof(ulong))));
    internal FalloutHudNotifications Notifications { get; } = new();
    internal long Revision { get; private set; }
    private IFalloutLeveledItemChanges? _leveledItems;
    internal void BindLeveledItems(IFalloutLeveledItemChanges owner) => _leveledItems = owner;
    internal IReadOnlyList<FalloutCampaignItem> Items => _items.Values.OrderBy(item => item.RuntimeFormId).ToArray();
    // Asked for many times a frame and hardly ever another one: it is only put in order again when something else is worn.
    private uint[] _equippedInOrder = [];
    internal IReadOnlyList<uint> Equipped
    {
        get
        {
            var known = _equippedInOrder;
            if (known.Length == _equipped.Count && Array.TrueForAll(known, _equipped.Contains)) return known;
            return _equippedInOrder = [.. _equipped.Order()];
        }
    }
    internal FalloutCampaignItem? Item(FalloutFormKey form) => _items.GetValueOrDefault(form);
    internal void TransferTo(FalloutPlayerInventory target, FalloutFormKey form, int count, int? variantIndex = null, bool force = false)
        => ApplyRemovalTransaction(target, (source, destination) => source.TransferToCore(destination!, form, count, variantIndex, force));

    private void TransferToCore(FalloutPlayerInventory target, FalloutFormKey form, int count, int? variantIndex, bool force,
        bool retainOwnership = true)
    {
        if (ReferenceEquals(this, target)) throw new InvalidOperationException("Inventory transfer needs distinct owners.");
        var source = Item(form) ?? throw new InvalidOperationException("Transferred item is absent.");
        // Such a lock keeps its wearer from taking a thing off, not somebody else from taking it off their body.
        if (source.UnequipLocked && !force && _scriptContainer is not { ObjectId: not 0x14 }) throw new InvalidOperationException("Locked equipped items cannot be transferred.");
        if (count <= 0 || count > source.Count) throw new ArgumentOutOfRangeException(nameof(count));
        var worn = _equipped.Contains(source.RuntimeFormId);
        var wornInstance = source.RecordType == "WEAP" && worn
            ? (source.Variants ?? [new(source.Count)])[0].Instance : null;
        // The same removal owner applies before a transaction moves event-list
        // identity to another real inventory; unknown pending handoffs refuse.
        var remaining = (source.Variants ?? [new(source.Count)]).ToList();
        var selected = new List<FalloutItemVariant>();
        var toMove = count;
        foreach (var index in Handed(source, worn))
        {
            if (toMove == 0) break;
            if (variantIndex is { } only && index != only) continue;
            var take = Math.Min(toMove, remaining[index].Count);
            selected.Add(remaining[index] with
            {
                Count = take,
                Hotkey = null,
                Owner = retainOwnership ? remaining[index].Owner : null,
                Global = retainOwnership ? remaining[index].Global : null,
                FactionRank = retainOwnership ? remaining[index].FactionRank : null
            });
            remaining[index] = remaining[index] with { Count = remaining[index].Count - take };
            toMove -= take;
        }
        if (toMove != 0) throw new InvalidOperationException("Selected extra-data stack has too few items.");
        var previous = target.Item(form);
        if (previous is not null && (previous.RuntimeFormId != source.RuntimeFormId ||
            previous.RecordType != source.RecordType || previous.EditorId != source.EditorId))
            throw new InvalidDataException("Transfer inventories disagree on the source item identity.");
        var variants = (previous?.Variants ?? (previous is null ? [] : [new(previous.Count)])).ToList();
        foreach (var item in selected)
        {
            var index = variants.FindIndex(value => value.Instance is null && item.Instance is null && value.Hotkey is null && value.SameItem(item));
            if (index < 0) variants.Add(item);
            else variants[index] = variants[index] with { Count = checked(variants[index].Count + item.Count) };
        }
        var addition = source with
        {
            Count = checked((previous?.Count ?? 0) + count),
            Variants = variants,
            UnequipLocked = previous?.UnequipLocked ?? false
        };
        // Validate all additions before either side changes. Transfers preserve
        // instance condition/ownership and never reroll a leveled source list.
        var sourceAfter = count == source.Count ? null : source with
        { Count = source.Count - count, Variants = remaining.Where(value => value.Count != 0).ToArray() };
        var sourceEntry = _scriptOrder?.SingleOrDefault(entry => entry.Item == form);
        var provenance = sourceEntry is null && _scriptOrder is not null ? false : sourceEntry?.LeveledItem;
        ObserveScriptRemoval(source, sourceAfter);
        target.ObserveNativeAddition([form], provenance);
        target.Publish([addition]);
        MarkScriptTraversalMutation();
        target.MarkScriptTraversalMutation();
        if (count == source.Count)
        {
            _items.Remove(form);
            _equipped.Remove(source.RuntimeFormId);
        }
        else _items[form] = source with { Count = source.Count - count, Variants = remaining.Where(value => value.Count != 0).ToArray() };
        if (wornInstance is not null && selected.Any(extra => extra.Instance == wornInstance) || worn && wornInstance is null && remaining[0].Count == 0) _equipped.Remove(source.RuntimeFormId);
        foreach (var rounds in LoadedRoundTransfers(selected))
            TransferToCore(target, rounds.Ammunition, rounds.Loaded, null, force: true, retainOwnership);
        ++Revision;
    }
    internal void Remove(FalloutFormKey form, int count, bool silent)
    {
        if (count <= 0) throw new ArgumentOutOfRangeException(nameof(count));
        if (Item(form) is not { } item)
        {
            MarkScriptTraversalMutation();
            return;
        }
        var events = silent ? Array.Empty<FalloutHudEvent>() :
            new[] { new FalloutHudEvent(FalloutHudEventKind.ItemRemoved, form, Math.Min(count, item.Count)) };
        Notifications.RequirePublish(events);
        ApplyRemovalTransaction(null, (source, _) => source.RemoveCore(form, count, silent: true));
        Notifications.Publish(events);
    }

    // Selection is a current inventory variant, not an invented persistent
    // item-reference identity. A selection expires after any inventory change.
    internal void RemoveVariant(FalloutFormKey form, int variantIndex, int count, bool silent, long expectedRevision)
    {
        if (Revision != expectedRevision) throw new InvalidOperationException("Selected inventory revision is stale.");
        if (count <= 0) throw new ArgumentOutOfRangeException(nameof(count));
        var item = Item(form) ?? throw new InvalidOperationException("Selected item is absent.");
        var variants = item.Variants ?? [new(item.Count)];
        if (variantIndex < 0 || variantIndex >= variants.Count || count > variants[variantIndex].Count)
            throw new InvalidOperationException("Selected item variant is absent or has too few items.");
        if (TakesWorn(item, variantIndex, count) && item.UnequipLocked)
            throw new InvalidOperationException("What is locked onto its wearer cannot be taken away.");
        var events = silent ? Array.Empty<FalloutHudEvent>() : [new FalloutHudEvent(FalloutHudEventKind.ItemRemoved, form, count)];
        Notifications.RequirePublish(events);
        ApplyRemovalTransaction(null, (source, _) => source.RemoveVariantCore(form, variantIndex, count));
        Notifications.Publish(events);
    }

    /// <summary>In which order several alike are handed over: whoever wears one parts with the others first. A gun goes from the hand.</summary>
    private static IEnumerable<int> Handed(FalloutCampaignItem item, bool worn)
    {
        var kinds = item.Variants?.Count ?? 1;
        return worn && item.RecordType != "WEAP" ? Enumerable.Range(1, kinds - 1).Append(0) : Enumerable.Range(0, kinds);
    }

    // Of several alike the first is the one worn, so any of the others can go while it stays on.
    private bool TakesWorn(FalloutCampaignItem item, int variantIndex, int count) => count != item.Count && _equipped.Contains(item.RuntimeFormId) &&
        variantIndex == 0 && count == (item.Variants ?? [new(item.Count)])[0].Count;

    private void RemoveVariantCore(FalloutFormKey form, int variantIndex, int count)
    {
        var item = Item(form) ?? throw new InvalidOperationException("Selected item is absent.");
        var variants = (item.Variants ?? [new(item.Count)]).ToList();
        if (variantIndex < 0 || variantIndex >= variants.Count || count <= 0 || count > variants[variantIndex].Count)
            throw new InvalidOperationException("Selected item variant changed before removal.");
        if (TakesWorn(item, variantIndex, count)) _equipped.Remove(item.RuntimeFormId);
        MarkScriptTraversalMutation();
        if (count == item.Count)
        {
            ObserveScriptRemoval(item, null);
            _items.Remove(form);
            _equipped.Remove(item.RuntimeFormId);
            ++Revision;
            return;
        }
        variants[variantIndex] = variants[variantIndex] with { Count = variants[variantIndex].Count - count };
        Publish([item with { Count = item.Count - count,
            Variants = item.Variants is null ? null : variants.Where(value => value.Count != 0).ToArray() }]);
    }

    private void RemoveCore(FalloutFormKey form, int count, bool silent)
    {
        if (count <= 0) throw new ArgumentOutOfRangeException(nameof(count));
        MarkScriptTraversalMutation();
        if (Item(form) is not { } previous) return;
        var removed = Math.Min(count, previous.Count);
        if (removed == previous.Count)
        {
            ObserveScriptRemoval(previous, null);
            _items.Remove(form);
            _equipped.Remove(previous.RuntimeFormId);
            ++Revision;
        }
        else
        {
            var remainingCount = previous.Count - removed;
            Publish([previous with { Count = remainingCount, Variants = AfterRemovalVariants(previous, removed) }]);
        }
        if (!silent) Notifications.Publish([new(FalloutHudEventKind.ItemRemoved, form, removed)]);
    }

    private static IReadOnlyList<FalloutItemVariant>? AfterRemovalVariants(FalloutCampaignItem item, int removed)
    {
        if (item.Variants is not { } variants) return null;
        var stacks = variants.ToList();
        var toRemove = removed;
        for (var index = 0; index < stacks.Count && toRemove > 0; index++)
        {
            var take = Math.Min(toRemove, stacks[index].Count);
            stacks[index] = stacks[index] with { Count = stacks[index].Count - take };
            toRemove -= take;
        }
        if (toRemove != 0) throw new InvalidDataException("Item extra-data stacks do not contain the saved count.");
        return stacks.Where(stack => stack.Count != 0).ToArray();
    }
    internal IReadOnlyList<FalloutItemAddition> Add(FalloutPluginStack records, FalloutFormKey form, int count, int level, bool silent,
        FalloutGlobalState? globals = null, FalloutItemVariant? extra = null, Action<FalloutFormKey>? validateAddition = null,
        bool nativeContainerOrder = false, IFalloutLeveledItemChanges? leveledItems = null,
        Func<FalloutItemAddition, FalloutItemAddition>? prepareAddition = null, FalloutFormKey? told = null)
    {
        RequireNoChangeInProgress();
        var random = new FalloutSoundRandomState(_random.State);
        var additions = FalloutLeveledItems.Resolve(records, form, count, level, random.NextBounded, globals is null ? null : globals.Get, extra,
            nativeContainerOrder, leveledItems ?? _leveledItems);
        if (prepareAddition is not null)
            additions = additions.Select(addition =>
            {
                var prepared = prepareAddition(addition);
                if (prepared.Form != addition.Form || prepared.Variant.Count != addition.Variant.Count)
                    throw new InvalidDataException("Prepared addition changed its resolved source identity or count.");
                return prepared;
            }).ToArray();
        if (!nativeContainerOrder)
        {
            var leveledOrigin = records.GetEffective(form).Signature == "LVLI";
            // Several of a thing that has a script are so many single things.
            additions = additions.SelectMany(addition => addition.Variant.Count > 1 && FalloutScriptLocals.AttachedScript(records, records.GetEffective(addition.Form)) is not null
                ? Enumerable.Repeat(addition with { Variant = addition.Variant with { Count = 1 } }, addition.Variant.Count) : [addition]).ToArray();
            additions = additions.Select(addition =>
            {
                var state = FalloutInventoryScriptState.Prepare(records, records.GetEffective(addition.Form), addition.Variant);
                if (state is not null && state.LeveledItem is null && !leveledOrigin)
                    state = state with { LeveledItem = false };
                if (told is { } receiver) state = state?.Admit(receiver, 1);
                return addition with { Variant = addition.Variant with { ScriptState = state } };
            }).ToArray();
        }
        // Leveled sources can resolve to a different set of forms. Check the
        // selected winners before publishing inventory or the random state.
        if (validateAddition is not null)
            foreach (var selected in additions.Select(addition => addition.Form).Distinct()) validateAddition(selected);
        var replacements = new List<FalloutCampaignItem>();
        foreach (var group in additions.GroupBy(addition => addition.Form))
        {
            var source = records.GetEffective(group.Key);
            var name = FalloutDialogueTopic.Text(source.ReadSubrecords().Single(field => field.Signature == "EDID").Data.Span);
            var previous = Item(group.Key);
            var variants = previous?.Variants?.ToList() ?? (previous is null ? [] : [new(previous.Count)]);
            foreach (var addition in group)
            {
                var index = variants.FindIndex(value => value.Instance is null && addition.Variant.Instance is null && value.Hotkey is null && addition.Variant.Hotkey is null && value.SameItem(addition.Variant));
                if (index < 0) variants.Add(addition.Variant);
                else variants[index] = variants[index] with { Count = checked(variants[index].Count + addition.Variant.Count) };
            }
            var total = checked((previous?.Count ?? 0) + group.Sum(addition => addition.Variant.Count));
            replacements.Add(FalloutCampaignInventoryResolver.Resolve(records,
                [new(records.RuntimeFormId(group.Key), name, source.Signature, total)], null).Items.Single() with
            { Variants = variants, UnequipLocked = previous?.UnequipLocked ?? false });
        }
        var notices = silent ? [] : additions.GroupBy(addition => addition.Form)
            .Select(group => new FalloutHudEvent(FalloutHudEventKind.ItemAdded, group.Key, group.Sum(value => value.Variant.Count))).ToArray();
        // Validate the complete HUD publication before committing inventory and
        // random state; a refused notice must not partially apply the pickup.
        Notifications.RequirePublish(notices);
        var previousOrder = _scriptOrder;
        try
        {
            if (!nativeContainerOrder)
                ObserveNativeAddition(replacements.Select(item => item.FormKey), records.GetEffective(form).Signature == "LVLI" ? null : false);
            Publish(replacements);
            _random = random;
        }
        catch
        {
            _scriptOrder = previousOrder;
            throw;
        }
        if (!nativeContainerOrder && additions.Count != 0) MarkScriptTraversalMutation();
        Notifications.Publish(notices);
        return additions;
    }

    /// <summary>Whether its owner has learnt to wear power armour. Unset for everybody but the player.</summary>
    internal Func<bool>? PowerArmorTrained { get; set; }

    internal void Equip(FalloutPluginStack records, FalloutFormKey form, bool? noUnequip = null)
    {
        if (PowerArmorTrained?.Invoke() == false && records.GetEffective(form) is { Signature: "ARMO" } armor &&
            armor.ReadSubrecords().Single(field => field.Signature == "BMDT").Data is { Length: 8 } worn && (worn.Span[4] & 0x20) != 0)
        {
            Notifications.Publish([new(FalloutHudEventKind.ItemEquipped, form, 0, Text: FalloutGameSettingStrings.Read(records, "sCantEquipPowerArmor"))]);
            return;
        }
        EquipOwned(records, form, noUnequip);
    }

    private void EquipOwned(FalloutPluginStack records, FalloutFormKey form, bool? noUnequip) =>
        ApplyRemovalTransaction(null, (staged, _) => staged.EquipCore(records, form, noUnequip));

    private void EquipCore(FalloutPluginStack records, FalloutFormKey form, bool? noUnequip)
    {
        RequireNoChangeInProgress();
        var item = Item(form) ?? throw new InvalidOperationException("Cannot equip an item absent from inventory.");
        if (item.RecordType is not ("ARMO" or "WEAP")) throw new NotSupportedException("Equipped item has no armor/weapon owner.");
        if (item.RecordType == "WEAP") EnsureWeaponInstance(form);
        uint Slots(FalloutFormKey key)
        {
            var data = records.GetEffective(key).ReadSubrecords().Single(field => field.Signature == "BMDT").Data;
            if (data.Length != 8) throw new InvalidDataException("Armor slot extent is invalid.");
            return System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(data.Span);
        }
        var slots = item.RecordType == "ARMO" ? Slots(form) : 0;
        var displaced = new List<uint>();
        foreach (var equipped in _equipped)
        {
            var other = records.GetEffective(records.RuntimeFormKey(equipped));
            if (item.RecordType == "WEAP" && other.Signature == "WEAP" || item.RecordType == "ARMO" &&
                other.Signature == "ARMO" && (slots & Slots(other.FormKey)) != 0)
            {
                if (other.FormKey != form && Item(other.FormKey)!.UnequipLocked) return;
                displaced.Add(equipped);
            }
        }
        var wasEquipped = _equipped.Contains(item.RuntimeFormId);
        var playerAmmoSelection = _playerProcessEquipment && item.RecordType == "WEAP" && !wasEquipped;
        var previousAmmunition = playerAmmoSelection ? displaced.Select(records.RuntimeFormKey)
            .Where(key => Item(key)?.RecordType == "WEAP").Select(key => SelectedWeapon(key).Extra.Magazine?.Ammunition)
            .SingleOrDefault() : null;
        var affected = displaced.Select(records.RuntimeFormKey).Append(form).ToHashSet();
        ObserveNativeAddition(affected, false);
        PrepareInventoryScripts(records, affected);
        foreach (var changed in affected) RequireEquipmentScriptOwner(changed);
        foreach (var equipped in displaced)
        {
            if (equipped != item.RuntimeFormId) AdmitInventoryEquipment(records.RuntimeFormKey(equipped), 8);
            _equipped.Remove(equipped);
        }
        _equipped.Add(item.RuntimeFormId);
        if (playerAmmoSelection)
            MaterializeEquippedPlayerMagazine(FalloutWeaponPresentation.Read(records, form,
                weaponMods: SelectedWeapon(form).Extra.WeaponMods, formLists: _playerAmmoLists), previousAmmunition);
        if (!wasEquipped) AdmitInventoryEquipment(form, 2);
        if (noUnequip is { } locked) _items[form] = _items[form] with { UnequipLocked = locked };
        ++Revision;
    }
    internal bool Unequip(FalloutPluginStack records, FalloutFormKey form, bool force = false)
    {
        var changed = false;
        ApplyRemovalTransaction(null, (staged, _) => changed = staged.UnequipCore(records, form, force));
        return changed;
    }

    private bool UnequipCore(FalloutPluginStack records, FalloutFormKey form, bool force)
    {
        RequireNoChangeInProgress();
        if (Item(form)?.UnequipLocked == true && !force) return false;
        if (!_equipped.Contains(records.RuntimeFormId(form))) return false;
        PrepareInventoryScripts(records, new HashSet<FalloutFormKey> { form });
        RequireEquipmentScriptOwner(form);
        AdmitInventoryEquipment(form, 8);
        _equipped.Remove(records.RuntimeFormId(form));
        if (Item(form) is { UnequipLocked: true } item) _items[form] = item with { UnequipLocked = false };
        ++Revision;
        return true;
    }
    internal void Publish(IReadOnlyCollection<FalloutCampaignItem> replacements)
    {
        RequireNoChangeInProgress();
        if (replacements.Any(item => item.Count <= 0 || item.Variants is { } variants &&
            (variants.Sum(value => value.Count) != item.Count || variants.Any(value => value.Count <= 0 ||
                value.Condition is { } condition && (!float.IsFinite(condition) || condition < 0 || condition > 1) ||
                (value.WeaponMods & ~7) != 0 || value.Hotkey is < 1 or > 8))) ||
            replacements.Select(item => item.FormKey).Distinct().Count() != replacements.Count)
            throw new InvalidDataException("Player inventory transaction contains invalid or duplicate items.");
        ValidateWeaponInstances(_items.Values.Where(item => replacements.All(value => value.FormKey != item.FormKey)).Concat(replacements));
        InvalidateTraversalForInsertions(replacements);
        ObserveScriptPublication(replacements);
        foreach (var item in replacements) _items[item.FormKey] = item;
        if (replacements.Count != 0) ++Revision;
    }
    internal void AddGrant(FalloutOpeningInventoryGrant grant)
    {
        var additions = grant.Inventory.Items.Select(item =>
        {
            var previous = Item(item.FormKey);
            return previous is null ? item : item with
            {
                Count = checked(item.Count + previous.Count),
                Variants = (previous.Variants ?? [new(previous.Count)]).Concat(item.Variants ?? [new(item.Count)]).ToArray(),
                UnequipLocked = previous.UnequipLocked,
            };
        }).ToArray();
        if (grant.EquippedRuntimeFormIds.Any(id => !additions.Any(item => item.RuntimeFormId == id) && !_items.Values.Any(item => item.RuntimeFormId == id)))
            throw new InvalidDataException("Equipped grant item is absent from inventory.");
        Publish(additions);
        _equipped.UnionWith(grant.EquippedRuntimeFormIds);
    }
    internal void Restore(FalloutCampaignInventory inventory, IReadOnlyCollection<uint> equipped, ulong? randomState = null)
    {
        if (_items.Count != 0 || _equipped.Count != 0) throw new InvalidOperationException("Inventory restoration requires a fresh owner.");
        if (equipped.Distinct().Count() != equipped.Count || equipped.Any(id => !inventory.Items.Any(item => item.RuntimeFormId == id)))
            throw new InvalidDataException("Restored equipment is absent or duplicated.");
        if (inventory.Items.Any(item => item.UnequipLocked &&
            (item.RecordType is not ("ARMO" or "WEAP") || !equipped.Contains(item.RuntimeFormId))))
            throw new InvalidDataException("Restored locked equipment is not worn armor or a weapon.");
        if (inventory.Items.Any(item => item.RecordType != "WEAP" && item.Variants?.Any(extra => extra.WeaponMods != 0) == true) ||
            inventory.Items.SelectMany(item => item.Variants ?? []).Where(extra => extra.Hotkey.HasValue)
                .GroupBy(extra => extra.Hotkey).Any(group => group.Count() > 1))
            throw new InvalidDataException("Restored inventory repeats a hotkey or installs weapon mods on another item type.");
        Publish(inventory.Items.ToArray());
        RestoreScriptOrder(inventory);
        ValidateMagazineAmmunition();
        _equipped.UnionWith(equipped);
        if (randomState is { } state) _random = new(state);
    }
    internal FalloutOpeningInventoryGrant Capture() => new(new(Items, null, CopyScriptOrder(_scriptOrder), _scriptInitializations.ToArray(), _partedScripts.Count == 0 ? null : _partedScripts.ToArray()), Equipped, _random.State);
}
