using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    // Seconds until a body that was searched before it lay still gives up what was taken off it.
    private double? _lootSettles;
    private const double LongestLootWait = 5;

    // A body can be searched the moment it falls, and whatever went wrong in the fight. What is taken is out of sight at once;
    // the shot it may still be firing keeps its weapon until it is over, and only then is the weapon let go.
    private FalloutInventoryChangeLease LootUnsettled(FalloutOpeningInventoryGrant after)
    {
        var gone = new[] { _enemyObject, _packageWeapon }.OfType<NativeActorWeaponAttachment>()
            .Where(attachment => attachment.Attachment.Visible && after.Inventory.Items.All(item => item.FormKey != attachment.Weapon.Form)).ToArray();
        var before = _lootSettles;
        return new(() =>
        {
            foreach (var attachment in gone) attachment.Attachment.Visible = false;
            _lootSettles ??= LongestLootWait;
        },
            () =>
            {
                foreach (var attachment in gone) attachment.Attachment.Visible = true;
                _lootSettles = before;
            });
    }

    private void AdvanceLootedBody(double delta)
    {
        if (_lootSettles is not { } left) return;
        _lootSettles = left - delta;
        if (left > delta && (_enemyMuzzle?.CaptureReady == false || _enemyShotEffects?.CaptureReady == false || _pendingHitscanImpacts != 0)) return;
        SettleLootedBody();
    }

    private void SettleLootedBody()
    {
        if (_lootSettles is null) return;
        _lootSettles = null;
        var carried = _state.Inventory!.Contents;
        bool Gone(FalloutFormKey? form) => form is { } key && carried.Item(key) is null;
        var removed = new[] { _enemyObject, _packageWeapon }.OfType<NativeActorWeaponAttachment>().Where(attachment => Gone(attachment.Weapon.Form)).ToArray();
        var handled = Gone(_enemyWeapon?.Form);
        var packaged = Gone(_packageWeapon?.Weapon.Form);
        if (removed.Length != 0)
        {
            var materials = _skeleton.MaterialChannels.PrepareReplacement(removed.Select(attachment => attachment.Root).ToHashSet(), new());
            var retirement = NativeActorWeaponAttachment.PrepareRetirement(removed, settled: false);
            retirement.Commit();
            _skeleton.MaterialChannels.ReplaceWith(materials);
            if (Gone(_enemyObject?.Weapon.Form)) _enemyObject = null;
            if (packaged)
            {
                _packageWeapon = null;
                _packageWeaponPrepared = false;
                _packageWeaponType = 0;
                _packageAim = null;
                _packageGrip = null;
            }
            retirement.Complete();
        }
        if (handled)
        {
            var muzzle = _embeddedMuzzle;
            _enemyWeapon = null;
            _enemyWeaponHandling = null;
            _enemyMuzzle = null;
            _embeddedMuzzle = null;
            _combatClips.Clear();
            _combatAim = null;
            _combatGrip = null;
            _combatIdle = null;
            _enemyDamage = null;
            _enemyShot = null;
            _enemyWeaponSpread = null;
            if (muzzle is not null && GodotObject.IsInstanceValid(muzzle))
            {
                muzzle.GetParent()?.RemoveChild(muzzle);
                muzzle.Free();
            }
        }
        else if (_enemyWeaponHandling is { } handling)
        {
            var kept = new FalloutWeaponHandling(carried, nativeNpc: true);
            kept.Restore(FalloutWeaponHandling.Reconcile(handling.Capture(), carried.Items), key => _world.WeaponPresentation(key, false), (key, mods) => _world.WeaponPresentation(key, false, mods));
            _enemyWeaponHandling = kept;
        }
        if ((handled || packaged && _enemyWeaponHandling is null) && Activity.Capture() is { WeaponDrawn: true } activity)
            Activity.Restore(activity with { WeaponDrawn = false, Revision = checked(activity.Revision + 1) });
        _state.CorpseEquipment = null;
        if (_state.Engagement is { } engagement) _state.Engagement = engagement with { WeaponHandling = _enemyWeaponHandling?.Capture() };
        GD.Print($"OPENNV_BODY_SEARCHED_EARLY reference={_state.Reference} weapons={removed.Length}");
    }

    private FalloutInventoryChangeLease? PrepareNativeInventoryRemoval(FalloutOpeningInventoryGrant before,
        FalloutOpeningInventoryGrant after)
    {
        if (!Dead)
        {
            if (before.Inventory.Items.Any(item => item.RecordType == "WEAP" &&
                before.EquippedRuntimeFormIds.Contains(item.RuntimeFormId) &&
                ((after.Inventory.Items.SingleOrDefault(value => value.FormKey == item.FormKey)?.Count ?? 0) < item.Count ||
                    !after.EquippedRuntimeFormIds.Contains(item.RuntimeFormId))))
                PrepareInventoryChange();
            return null;
        }
        if (!IsInsideTree() || IsQueuedForDeletion() || _state.PrepareNativeInventoryRemoval != PrepareNativeInventoryRemoval ||
            _state.CaptureCorpseEquipment != CaptureCorpseEquipment || _state.StoppedRetirement is not null ||
            _ragdoll?.Settled != true || _world.HitEvents.SnapshotPending(_state.Reference).Count != 0 ||
            !CorpseEquipmentCaptureReady(false) || !StoppedAiPoseCaptureReady || _lootSettles is not null)
            return LootUnsettled(after);
        // This retains the ordinary independent procedure/head/audio gates.
        // A stopped source fault is captured, not cleared by looting.
        var captured = _state.Capture();
        if (captured.CorpseEquipment is not { } equipment) return null;
        FalloutCorpseEquipmentInventoryChange change;
        try { change = FalloutCorpseEquipmentInventoryChange.Prepare(_records, equipment, before, after, _world.FormLists); }
        catch (NotSupportedException) { return LootUnsettled(after); }
        var enemy = _enemyObject;
        var package = _packageWeapon;
        var weapon = _enemyWeapon;
        var handling = _enemyWeaponHandling;
        var muzzle = _embeddedMuzzle;
        var flash = _enemyMuzzle;
        var oldEquipment = _state.CorpseEquipment;
        var engagement = _state.Engagement;
        var activity = Activity.Capture();
        var packagePrepared = _packageWeaponPrepared;
        var packageType = _packageWeaponType;
        var removed = new[] { enemy, package }.Where(attachment => attachment is not null &&
            change.RemovedWeapons.Contains(attachment.Weapon.Form)).Select(attachment => attachment!).ToArray();
        var attachments = NativeActorWeaponAttachment.PrepareRetirement(removed);
        var materialBefore = _skeleton.MaterialChannels.PrepareReplacement(new HashSet<Node3D>(), new());
        var materialAfter = materialBefore.PrepareReplacement(removed.Select(attachment => attachment.Root).ToHashSet(), new());
        FalloutWeaponHandling? reconciled = handling;
        if (change.RetiresHandling) reconciled = null;
        else if (change.After.WeaponHandling is { } retained && !FalloutActorCorpseEquipment.SameHandling(equipment.WeaponHandling, retained))
        {
            reconciled = new(_state.Inventory!.Contents, nativeNpc: true);
            reconciled.Restore(retained, key => _world.WeaponPresentation(key, false),
                (key, mods) => _world.WeaponPresentation(key, false, mods));
        }
        var muzzleParent = muzzle?.GetParent();
        var muzzleIndex = muzzle?.GetIndex() ?? 0;
        return new(() =>
        {
            if (_state.PrepareNativeInventoryRemoval != PrepareNativeInventoryRemoval || !IsInsideTree() ||
                !FalloutActorCorpseEquipment.SameHandling(handling?.Capture(),
                    equipment.WeaponHandling is { } old ? FalloutWeaponHandling.Reconcile(old, after.Inventory.Items) : null) ||
                !FalloutPlayerInventory.SameSnapshot(_state.Inventory!.Contents.Capture(), after) ||
                _state.Engagement != engagement || !ReferenceEquals(_enemyObject, enemy) || !ReferenceEquals(_packageWeapon, package))
                throw new InvalidOperationException("Corpse equipment binding changed before the authoritative transfer committed.");
            attachments.Commit();
            if (enemy is not null && change.RemovedWeapons.Contains(enemy.Weapon.Form)) _enemyObject = null;
            if (package is not null && change.RemovedWeapons.Contains(package.Weapon.Form))
            {
                _packageWeapon = null;
                _packageWeaponPrepared = false;
                _packageWeaponType = 0;
            }
            _enemyWeaponHandling = reconciled;
            if (change.RetiresHandling)
            {
                _enemyWeapon = null;
                _enemyMuzzle = null;
                _embeddedMuzzle = null;
                if (muzzle is not null) muzzleParent!.RemoveChild(muzzle);
            }
            if (removed.Length != 0) _skeleton.MaterialChannels.ReplaceWith(materialAfter);
            Activity.Restore(change.After.Activity);
            _state.CorpseEquipment = change.After.Copy();
            if (_state.Engagement is { } retainedEngagement)
                _state.Engagement = retainedEngagement with { WeaponHandling = change.After.WeaponHandling };
        }, () =>
        {
            attachments.Dispose();
            if (muzzle is not null && muzzle.GetParent() is null)
            {
                muzzleParent!.AddChild(muzzle);
                muzzleParent.MoveChild(muzzle, muzzleIndex);
            }
            _enemyObject = enemy;
            _packageWeapon = package;
            _enemyWeapon = weapon;
            _enemyWeaponHandling = handling;
            _embeddedMuzzle = muzzle;
            _enemyMuzzle = flash;
            _packageWeaponPrepared = packagePrepared;
            _packageWeaponType = packageType;
            if (removed.Length != 0) _skeleton.MaterialChannels.ReplaceWith(materialBefore);
            Activity.Restore(activity);
            _state.CorpseEquipment = oldEquipment;
            _state.RestoreEngagement(engagement);
        }, () =>
        {
            attachments.Complete();
            if (change.RetiresHandling)
            {
                if (muzzle is not null && GodotObject.IsInstanceValid(muzzle)) muzzle.Free();
                _combatClips.Clear();
                _combatAim = null;
                _combatGrip = null;
                _combatIdle = null;
                _enemyDamage = null;
                _enemyShot = null;
                _enemyWeaponSpread = null;
            }
            if (_packageWeapon is null)
            {
                _packageAim = null;
                _packageGrip = null;
            }
        });
    }
}
