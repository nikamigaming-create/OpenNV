using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

// Runtime-created references have their own identity. Their base remains a
// winning owned record; no generated object masquerades as an ESM REFR.
internal sealed record FalloutDroppedReferenceSnapshot(Guid Identity, FalloutFormKey Base,
    FalloutReferencePlacement Placement, FalloutItemVariant Item,
    IReadOnlyList<FalloutObjectPhysicsSnapshot>? Physics = null,
    IReadOnlyList<FalloutItemVariant>? Ammunition = null)
{
    internal FalloutDroppedReferenceSnapshot Copy() => this with
    { Placement = Placement.Copy(), Physics = Physics?.Select(body => body.Copy()).ToArray(), Ammunition = Ammunition?.ToArray() };

    internal void Validate(FalloutPluginStack records)
    {
        ValidateState();
        var type = records.GetEffective(Base).Signature;
        if (!FalloutReferenceWorld.IsInventoryItem(type) || records.GetEffective(Placement.Cell).Signature != "CELL" ||
            type != "WEAP" && (Item.WeaponMods != 0 || Item.Instance is not null || Item.Magazine is not null) ||
            Item.Magazine is { } magazine && !FalloutWeaponPresentation.CanLoad(records.GetEffective(magazine.Ammunition).Signature))
            throw new InvalidDataException("Dropped reference base or cell is invalid.");
        if (Item.ScriptState is { } script)
            _ = script.Resolve(FalloutScriptLocals.AttachedScript(records, records.GetEffective(Base)) ?? throw new InvalidDataException("Dropped reference has a script that its base lacks."));
        if (Item.WeaponMods != 0)
        {
            var declared = FalloutWeaponModifications.Read(records, Base).Aggregate(0, (mask, mod) => mask | (1 << mod.Slot));
            if ((Item.WeaponMods & declared) != Item.WeaponMods) throw new InvalidDataException("Dropped reference has an undeclared weapon modification.");
        }
        if (Item.Magazine is { Generated: true } generated)
            FalloutWeaponRecharge.Validate(FalloutWeaponPresentation.Read(records, Base, weaponMods: Item.WeaponMods), generated);
    }

    internal void ValidateState()
    {
        if (Identity == Guid.Empty || string.IsNullOrWhiteSpace(Base.OwnerPlugin) || Base.ObjectId == 0 || Item.Count <= 0 || Item.Hotkey is not null ||
            (Item.WeaponMods & ~7) != 0 || Item.Condition is { } condition && (!float.IsFinite(condition) || condition is < 0 or > 1) ||
            Item.Instance is { } instance && (instance == Guid.Empty || Item.Count != 1) || Item.ScriptState is not null && Item.Count != 1 ||
            Item.Magazine is { } magazine && (Item.Instance is null || magazine.Loaded < 0 || magazine.Ammunition.ObjectId == 0 ||
                !double.IsFinite(magazine.RechargeSeconds) || magazine.RechargeSeconds < 0 || !magazine.Generated && magazine.RechargeSeconds != 0))
            throw new InvalidDataException("Dropped reference has invalid identity, base, contents or placement.");
        Placement.Validate();
        if (Physics is not null) FalloutObjectPhysicsSnapshot.ValidateSet(Physics);
        if ((Ammunition?.Sum(extra => extra.Count) ?? 0) != (Item.Magazine is { Generated: false } physical ? physical.Loaded : 0) ||
            Ammunition?.Any(extra => extra.Count <= 0 || extra.Hotkey is not null || extra.Instance is not null ||
                extra.Magazine is not null || extra.WeaponMods != 0) == true)
            throw new InvalidDataException("Dropped magazine lost its exact ammunition contents.");
    }
}

internal sealed partial class FalloutReferenceWorld
{
    private readonly Dictionary<Guid, FalloutDroppedReferenceSnapshot> _droppedItems = [];
    private readonly Dictionary<Guid, Func<FalloutDroppedReferenceSnapshot>> _droppedCaptures = [];
    internal long DroppedItemRevision { get; private set; }
    internal IReadOnlyList<FalloutDroppedReferenceSnapshot> DroppedItems => _droppedItems.Values.ToArray();

    internal FalloutDroppedReferenceSnapshot PrepareDroppedItem(FalloutPlayerInventory inventory,
        FalloutFormKey form, int variant, int count, FalloutReferencePlacement placement, FalloutFormKey? by = null)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        var item = inventory.Item(form) ?? throw new InvalidOperationException("Dropped item is absent.");
        if (!FalloutInventoryAccess.CanTransfer(records, records.GetEffective(form), true) || item.UnequipLocked)
            throw new InvalidOperationException("This item cannot be dropped.");
        var extra = inventory.Instances(form)[variant].Extra;
        if (count <= 0 || count > extra.Count) throw new ArgumentOutOfRangeException(nameof(count));
        // Its script goes with it, and is told that it was dropped. A stack that never had one apiece has nobody to tell.
        var script = count == 1 ? FalloutInventoryScriptState.Prepare(records, records.GetEffective(form), extra with { Count = 1 }) : null;
        var result = new FalloutDroppedReferenceSnapshot(Guid.NewGuid(), form, placement.Copy(), extra with
        { Count = count, Hotkey = null, ScriptState = script?.Admit(by ?? records.RuntimeFormKey(0x14), FalloutInventoryScriptState.Dropped) });
        if (extra.Magazine is { Loaded: > 0, Generated: false } contents)
            result = result with { Ammunition = inventory.RemovalExtras(contents.Ammunition, contents.Loaded) };
        result.Validate(records);
        return result;
    }

    internal FalloutInventoryChangeLease PrepareDroppedPublication(FalloutDroppedReferenceSnapshot item)
    {
        item.Validate(records);
        var added = false;
        return new(() =>
        {
            if (!_droppedItems.TryAdd(item.Identity, item.Copy())) throw new InvalidOperationException("Dropped identity was already published.");
            added = true;
            ++DroppedItemRevision;
        }, () =>
        {
            if (added)
            {
                _droppedItems.Remove(item.Identity);
                ++DroppedItemRevision;
            }
        });
    }

    internal void TakeDroppedItem(Guid identity, FalloutPlayerInventory inventory, int level,
        FalloutGlobalState? globals, FalloutInventoryChangeLease presentation)
    {
        var item = _droppedItems.GetValueOrDefault(identity) ?? throw new InvalidOperationException("Dropped item is no longer available.");
        var player = records.RuntimeFormKey(0x14);
        var removed = false;
        using var effects = new FalloutInventoryChangeLease(() =>
        {
            if (!_droppedItems.Remove(identity)) throw new InvalidOperationException("Dropped item changed during pickup.");
            removed = true;
            ++DroppedItemRevision;
            presentation.Commit();
        }, () =>
        {
            presentation.Dispose();
            if (removed)
            {
                _droppedItems.Add(identity, item);
                ++DroppedItemRevision;
            }
        }, presentation.Complete);
        inventory.AddWithPreparedOwner(records, item.Base, item.Item.Count, level, false, effects, globals, item.Item, told: player,
            stageAddition: staged =>
            {
                if (item.Item.Magazine is { Loaded: > 0, Generated: false } magazine)
                    foreach (var extra in item.Ammunition!)
                        staged.Add(records, magazine.Ammunition, extra.Count, level, true, globals, extra, told: player);
            });
    }

    internal void BindDroppedCapture(Guid identity, Func<FalloutDroppedReferenceSnapshot> capture)
    {
        if (!_droppedItems.ContainsKey(identity) || !_droppedCaptures.TryAdd(identity, capture))
            throw new InvalidOperationException("Dropped reference has no unique physical owner.");
    }

    internal void RetireDroppedCapture(Guid identity, Func<FalloutDroppedReferenceSnapshot> capture)
    {
        if (!_droppedCaptures.TryGetValue(identity, out var owner) || !ReferenceEquals(owner, capture)) return;
        if (_droppedItems.ContainsKey(identity)) _droppedItems[identity] = Current(_droppedItems[identity], capture);
        _droppedCaptures.Remove(identity);
    }

    internal IReadOnlyList<FalloutDroppedReferenceSnapshot> CaptureDroppedItems() => _droppedItems.Values
        .Select(item => _droppedCaptures.TryGetValue(item.Identity, out var capture) ? Current(item, capture) : item.Copy()).ToArray();

    // The body knows where it lies; what the thing is and what its script remembers are kept here.
    private static FalloutDroppedReferenceSnapshot Current(FalloutDroppedReferenceSnapshot item, Func<FalloutDroppedReferenceSnapshot> capture) =>
        capture().Copy() with { Item = item.Item };

    /// <summary>The dropped things whose scripts have something to do: those told of something, and all that lie where the player is.</summary>
    internal IReadOnlyList<FalloutDroppedReferenceSnapshot> ScriptedDroppedItems(bool gameMode) => _droppedItems.Count == 0 ? [] : [.. _droppedItems.Values.Where(item =>
        item.Item.ScriptState is { Error: null } state && (state.Events is { Count: > 0 } || gameMode && _droppedCaptures.ContainsKey(item.Identity)))];

    internal bool IsDropped(Guid identity) => _droppedItems.ContainsKey(identity);

    internal void StoreDroppedScript(Guid identity, FalloutInventoryScriptState state)
    {
        state.ValidateShape();
        if (_droppedItems.TryGetValue(identity, out var item)) _droppedItems[identity] = item with { Item = item.Item with { ScriptState = state } };
    }

    internal void TellDropped(Guid identity, uint mask)
    {
        if (_droppedItems.GetValueOrDefault(identity)?.Item.ScriptState is { Error: null } state) StoreDroppedScript(identity, state.Admit(records.RuntimeFormKey(0x14), mask));
    }

    /// <summary>A dropped thing that its own script does away with.</summary>
    internal void RemoveDropped(Guid identity)
    {
        if (_droppedItems.Remove(identity)) ++DroppedItemRevision;
    }

    internal void RestoreDroppedItems(IReadOnlyList<FalloutDroppedReferenceSnapshot>? items)
    {
        if (_droppedItems.Count != 0 || _droppedCaptures.Count != 0) throw new InvalidOperationException("Dropped reference restoration needs a fresh world.");
        var values = items ?? [];
        foreach (var item in values) item.Validate(records);
        if (values.Select(item => item.Identity).Distinct().Count() != values.Count)
            throw new InvalidDataException("Saved dropped reference identity is duplicated.");
        foreach (var item in values) _droppedItems.Add(item.Identity, item.Copy());
        ++DroppedItemRevision;
    }
}
