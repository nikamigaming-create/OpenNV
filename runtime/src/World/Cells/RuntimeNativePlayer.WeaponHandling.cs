using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    private FalloutWeaponHandling? _weaponHandling;
    private NativeOwnedAnimationSoundPlayer? _weaponSounds;
    private Func<NativeOwnedAnimationSoundPlayer>? _weaponSoundOwner;
    private string? _weaponAction, _weaponActionError;
    private string? _weaponRechargeError;
    private RuntimeNativeNifAnimation? _weaponActionClip;
    private FalloutWeaponAnimationTimeline? _weaponActionKeys;
    private bool _weaponActionLooping, _weaponActionStartPending;
    private double _weaponActionSeconds, _reloadHeld;
    private int _weaponActionHitCount;
    private long _weaponActionShotsAtStart;
    private int? _weaponActionVariant;
    private bool _reloadPressed, _holdHandled;
    private bool _weaponTriggerHeld, _automaticFireStopped;
    private float _throwSpeed = 1;
    private readonly SortedSet<string> _weaponUnboundEvents = new(StringComparer.Ordinal);
    internal FalloutWeaponHandlingSnapshot? CaptureWeaponHandling() => _weaponHandling?.Capture();
    internal bool WeaponDrawn => (_weaponHandling ??
        throw new NotSupportedException("Player weapon draw query has no handling owner.")).Drawn;
    internal NativeHudCondition? WeaponConditionHud
    {
        get
        {
            if (_presentationInventory is null || _presentationRecords is null) return null;
            var weapons = _presentationInventory.Equipped.Select(_presentationRecords.RuntimeFormKey)
                .Where(form => _presentationRecords.GetEffective(form).Signature == "WEAP").ToArray();
            if (weapons.Length == 0) return null;
            if (weapons.Length != 1) throw new NotSupportedException("HUD has multiple equipped weapons.");
            var item = _presentationInventory.Item(weapons[0]) ??
                throw new InvalidOperationException("HUD equipped weapon has no persistent inventory instance.");
            return new(weapons[0], FalloutWeaponCondition.SelectedCondition(item)) { Mods = _presentationInventory.WeaponModMask(weapons[0]) };
        }
    }
    internal NativeHudAmmo? AmmunitionHud => _weaponHandling is { Drawn: true } ? CarriedAmmunition : null;
    /// <summary>The rounds in the weapon and in the bag, whether it is drawn or not.</summary>
    internal NativeHudAmmo? CarriedAmmunition
    {
        get
        {
            if (_weaponHandling is null || _firstPerson?.Weapon is not { ClipSize: > 0, AmmoUse: > 0 } weapon ||
                !weapon.HasAmmunitionSource) return null;
            var ammo = _weaponHandling.Ammunition(weapon);
            var loaded = _weaponHandling.Loaded(weapon.Form);
            return new(loaded, weapon.AmmoRegenerationSeconds > 0 ? weapon.ClipSize :
                ammo is { } form ? Math.Max(0, (_presentationInventory!.Item(form)?.Count ?? 0) - _presentationInventory.LoadedInventoryRounds(form)) : 0);
        }
    }
    /// <summary>The short name of the ammunition in use, where it is a special kind.</summary>
    internal string? AmmunitionKind
    {
        get
        {
            if (AmmunitionHud is null || _weaponHandling!.Ammunition(_firstPerson!.Weapon!) is not { } ammo) return null;
            if (_ammunitionKind.Ammunition == ammo) return _ammunitionKind.Name;
            var name = _presentationRecords!.GetEffective(ammo).ReadSubrecords().FirstOrDefault(part => part.Signature == "QNAM").Data;
            _ammunitionKind = (ammo, name.Length > 1 ? FalloutDialogueTopic.Text(name.Span) : null);
            return _ammunitionKind.Name;
        }
    }
    private (FalloutFormKey? Ammunition, string? Name) _ammunitionKind;
    internal string? WeaponActionNotice => _weaponActionError is null ? null :
        _weaponActionError.StartsWith("Firing", StringComparison.Ordinal) ? "Firing is not implemented yet." : "Weapon action unavailable.";
    internal object WeaponHandlingState => new
    {
        state = CaptureWeaponHandling(),
        action = _weaponAction,
        seconds = _weaponActionSeconds,
        firstPerson = _firstPerson?.ActionSelection,
        thirdPerson = _thirdPerson?.ActionSelection,
        incrementalReload = _incrementalReload is { } reload ? new { phase = reload.Phase.ToString(), weapon = reload.Weapon.ToString(), reload.Instance, ammunition = reload.Ammunition.ToString() } : null,
        error = _weaponActionError ?? _weaponRechargeError,
        sounds = _weaponSounds?.State,
        firing = FiringState,
        unboundEvents = _weaponUnboundEvents.ToArray(),
        unbound = "reload-weapon-condition-groups,source-action-transition-blending,hold-threshold-retail-match,action-cold-continuation"
    };

    private void AdvanceWeaponRecharge(double seconds)
    {
        try
        {
            if (_firstPerson?.Weapon is { AmmoRegenerationSeconds: > 0 } weapon)
                _weaponHandling!.AdvanceRecharge(weapon, seconds);
            _weaponRechargeError = null;
        }
        catch (Exception error)
        {
            if (_weaponRechargeError != error.Message) GD.PushError("OPENNV_WEAPON_RECHARGE_UNBOUND " + error.Message);
            _weaponRechargeError = error.Message;
        }
    }

    private bool WeaponInput(InputEvent input)
    {
        if (FatigueKnockoutActive) return true;
        if (!GetMeta("opennv_source_fighting_enabled", true).AsBool() || _firstPerson?.Weapon is null || _weaponHandling is null) return false;
        var bindings = _configuration.Player.DesktopInput;
        if (input.IsActionPressed(bindings.Reload.Action, allowEcho: false) || input.IsActionReleased(bindings.Reload.Action))
        {
            if (input.IsActionPressed(bindings.Reload.Action, allowEcho: false))
            {
                _reloadPressed = true;
                _holdHandled = false;
                _reloadHeld = 0;
            }
            else
            {
                _reloadPressed = false;
                if (!_holdHandled)
                {
                    if (!_weaponHandling.Drawn) RequestWeaponAction("equip");
                    else if (_firstPerson.Weapon is { ClipSize: > 0, ReloadAnimation: not 255 } weapon) RequestWeaponAction(weapon.ReloadGroup);
                }
            }
            return true;
        }
        if (input.IsActionPressed(bindings.Fire.Action, allowEcho: false) || input.IsActionReleased(bindings.Fire.Action))
        {
            SetWeaponTrigger(input.IsActionPressed(bindings.Fire.Action, allowEcho: false));
            return true;
        }
        return false;
    }

    private void SetWeaponTrigger(bool pressed)
    {
        if (pressed == _weaponTriggerHeld) return;
        if (pressed && (FatigueKnockoutActive || !SourceControls.Fighting ||
            !GetMeta("opennv_source_fighting_enabled", true).AsBool() || _firstPerson?.Weapon is null || _weaponHandling is null))
            return;
        if (pressed && GunRefuses()) return;
        _weaponTriggerHeld = pressed;
        _automaticFireStopped = false;
        if (!pressed && _heavyHeld >= 0)
        {
            _heavyHeld = -1;
            if (_weaponHandling?.Drawn == true) RequestWeaponFire();
            return;
        }
        if (!pressed || InterruptIncrementalReloadForFire(_firstPerson!.Weapon!)) return;
        if (!_weaponHandling!.Drawn) RequestWeaponAction("equip");
        else if (HoldsBlow(_firstPerson!.Weapon!))
        {
            if (_weaponAction is null) _heavyHeld = 0;
        }
        else RequestWeaponFire();
    }

    private void RequestWeaponAction(string group)
    {
        if (_firstPerson?.Weapon is not { } weapon) return;
        if (_weaponAction is not null)
        {
            if (_incrementalReload?.Phase != IncrementalReloadPhase.Closing) return;
            if (group.StartsWith("reload", StringComparison.Ordinal) && !_weaponHandling!.CanReload(weapon)) return;
            CancelWeaponAction();
        }
        _weaponActionError = null;
        try
        {
            if (group.StartsWith("reload", StringComparison.Ordinal))
            {
                if (!_weaponHandling!.CanReload(weapon)) return;
                if (weapon.ReloadAnimation is >= 19 and <= 22)
                {
                    BeginIncrementalReload(weapon);
                    return;
                }
                if (weapon.ReloadAnimation >= 23) throw new NotSupportedException("Source reload animation is unbound.");
            }
            var attack = FalloutWeaponPresentation.IsAttackGroup(group);
            int? variant = null;
            if (attack)
            {
                var first = PrepareAttackVariants(weapon, group);
                variant = FalloutAttackAnimationSelection.Index(first.Count, _weaponHandling!.NextAttackRandomUInt32);
            }
            var clip = _firstPerson.PrepareAction(group, variant);
            _thirdPerson?.PrepareAction(group, variant);
            _weaponActionKeys = ActionTimeline(clip, weapon, attack);
            _weaponActionHitCount = attack ? _weaponActionKeys.Discharges : 0;
            _weaponAction = group;
            _weaponActionClip = clip;
            _weaponActionSeconds = 0;
            _weaponActionShotsAtStart = _shotsFired;
            _weaponActionVariant = variant;
            _firstPerson.SetAction(group, 0, variant);
            _thirdPerson?.SetAction(group, 0, variant);
            _weaponActionStartPending = true;
            _weaponActionLooping = false;
            if (!attack) _aiming = false;
            if (group == "equip")
            {
                _weaponHandling!.SetDrawn(true);
                _firstPerson.SetDrawn(true);
                _thirdPerson?.SetDrawn(true);
            }
            GD.Print($"OPENNV_WEAPON_ACTION_BEGIN weapon={weapon.Form} group={group}");
        }
        catch (Exception error)
        {
            _weaponActionError = error.Message;
            GD.PushError("OPENNV_WEAPON_ACTION_UNBOUND " + error.Message);
        }
    }

    internal static FalloutWeaponAnimationTimeline ActionTimeline(RuntimeNativeNifAnimation clip, FalloutWeaponPresentation weapon, bool attack)
    {
        var sequence = clip.Sequence;
        var timeline = new FalloutWeaponAnimationTimeline(clip.TextKeys, sequence.StartTime, sequence.StopTime, sequence.Frequency,
            weaponCadence: attack && weapon.Automatic && weapon.AttackAnimation == 74 && sequence.CycleType == 0);
        if (attack && timeline.Discharges == 0)
            throw new NotSupportedException("Attack animation has no source Hit, Fire or Release event.");
        if (sequence.CycleType != 2 && !(attack && weapon.Automatic && sequence.CycleType == 0))
            throw new NotSupportedException("A weapon action needs a clamped sequence or an automatic attack loop.");
        return timeline;
    }

    private IReadOnlyList<string> PrepareAttackVariants(FalloutWeaponPresentation weapon, string group)
    {
        var first = _firstPerson!.ActionVariants(group);
        var third = _thirdPerson?.ActionVariants(group);
        if (third is not null && (first.Count != third.Count || first.Where((path, index) =>
            !Path.GetFileName(path).Equals(Path.GetFileName(third[index]), StringComparison.OrdinalIgnoreCase)).Any()))
            throw new NotSupportedException("Player attack views have different source variant catalogs; their mapping is unbound.");
        for (var index = 0; index < first.Count; index++)
        {
            _ = ActionTimeline(_firstPerson.PrepareAction(group, index), weapon, attack: true);
            if (_thirdPerson is not null) _ = ActionTimeline(_thirdPerson.PrepareAction(group, index), weapon, attack: true);
        }
        return first;
    }

    private void AdvanceWeaponHandling(double delta)
    {
        if (_reloadPressed && !_holdHandled && (_reloadHeld += delta) >= .5)
        {
            _holdHandled = true;
            RequestWeaponAction(_weaponHandling!.Drawn ? "unequip" : "equip");
        }
        try { AdvanceMelee(delta); }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
        {
            _heavyHeld = -1;
            _guard = _guardHit = -1;
            _aiming = false;
            GD.PushError("OPENNV_MELEE_UNBOUND " + error.Message);
        }
        if (_weaponAction is null || _weaponActionClip is null) return;
        try
        {
            EnsureWeaponSounds();
            var weapon = _firstPerson!.Weapon!;
            var attack = FalloutWeaponPresentation.IsAttackGroup(_weaponAction);
            var looping = attack && weapon.Automatic && _weaponTriggerHeld && !_automaticFireStopped;
            if (_weaponActionLooping && !looping) _weaponActionSeconds = _weaponActionKeys!.SampleSeconds(_weaponActionSeconds, true);
            _weaponActionLooping = looping;
            var previous = _weaponActionSeconds;
            if (attack && weapon.Automatic)
            {
                var automaticSequence = _weaponActionClip.Sequence;
                var duration = automaticSequence.StopTime - automaticSequence.StartTime;
                if (!float.IsFinite(weapon.AttackShotsPerSecond) || weapon.AttackShotsPerSecond <= 0 ||
                    !float.IsFinite(automaticSequence.Frequency) || automaticSequence.Frequency <= 0 || duration <= 0 || _weaponActionHitCount <= 0)
                    throw new InvalidDataException("Automatic weapon cadence is invalid.");
                _weaponActionSeconds += delta * _weaponActionKeys!.Period * weapon.AttackShotsPerSecond / _weaponActionKeys.Discharges * PerkValue(FalloutPerkPoint.AttackSpeed, 1, weapon.Form);
            }
            // The weapon's own pace is for its blows and its loading. Drawing it takes as long as drawing any other: one device has a hundredth there.
            else _weaponActionSeconds += delta * (_weaponAction is "equip" or "unequip" ? 1 : weapon.AnimationMultiplier) * (attack ? weapon.AttackMultiplier * PerkValue(FalloutPerkPoint.AttackSpeed, 1, weapon.Form) :
                _weaponAction.StartsWith("reload", StringComparison.Ordinal) ? PlayerReloadSpeed() : PerkValue(FalloutPerkPoint.EquipSpeed, 1, weapon.Form));
            if (attack && weapon.IsThrownWeapon && _weaponTriggerHeld && _weaponActionKeys!.Hold is { } hold && previous <= hold)
                _weaponActionSeconds = Math.Min(_weaponActionSeconds, hold);
            // How far the arm went back before the trigger was let go says how hard it throws.
            if (attack && _weaponActionStartPending) _throwSpeed = weapon.IsThrownWeapon && _weaponActionKeys!.Hold is { } first ? FalloutHitRules.Throw(0, first) : 1;
            if (attack && weapon.IsThrownWeapon && _weaponTriggerHeld && _weaponActionKeys!.Hold is { } windUp) _throwSpeed = FalloutHitRules.Throw(_weaponActionSeconds, windUp);
            foreach (var key in _weaponActionKeys!.Crossed(previous, _weaponActionSeconds, _weaponActionStartPending, looping))
                foreach (var text in key.Text.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries).Select(value => value.Trim()))
                {
                    if (FalloutWeaponAnimationTimeline.DischargesWeapon(text) && attack &&
                        (!weapon.Automatic || _weaponTriggerHeld && !_automaticFireStopped || VatsBurstActive && !_automaticFireStopped))
                        _pendingShotCount++;
                    else if (_incrementalReload is not null && text.Equals("Hit", StringComparison.OrdinalIgnoreCase))
                        CommitIncrementalReloadInsert(weapon);
                    else if (text.StartsWith("Sound:", StringComparison.OrdinalIgnoreCase)) _weaponSounds!.Dispatch(key with { Text = text });
                    else if (text.StartsWith("Enum:", StringComparison.OrdinalIgnoreCase) &&
                        weapon.Sounds.TryGetValue(text[5..].Trim().ToLowerInvariant(), out var sound)) _weaponSounds!.DispatchSound(sound);
                    else if (!text.Equals("start", StringComparison.OrdinalIgnoreCase) && !text.Equals("end", StringComparison.OrdinalIgnoreCase) &&
                        !text.StartsWith("Blend:", StringComparison.OrdinalIgnoreCase) && !text.StartsWith("prn:", StringComparison.OrdinalIgnoreCase) &&
                        !text.Equals("Attach", StringComparison.OrdinalIgnoreCase) && !text.Equals("Detach", StringComparison.OrdinalIgnoreCase) &&
                        !text.Equals("Hold", StringComparison.OrdinalIgnoreCase) && !text.Equals("Loop", StringComparison.OrdinalIgnoreCase) &&
                        !_weaponActionKeys.IsRefireMarker(text))
                        _weaponUnboundEvents.Add(text);
                }
            _weaponActionStartPending = false;
            var sequence = _weaponActionClip.Sequence;
            var sourceClock = _weaponActionSeconds * sequence.Frequency;
            var sourceDuration = sequence.StopTime - sequence.StartTime;
            var reachedEnd = !looping && sourceClock >= sourceDuration;
            if (AdvanceIncrementalReloadBoundary(weapon, reachedEnd)) return;
            if (reachedEnd)
            {
                if (_weaponAction.StartsWith("reload", StringComparison.Ordinal) && !_weaponActionReloadMaterialized) _weaponHandling!.CompleteReload(weapon);
                else if (_weaponAction == "unequip")
                {
                    _thirdPerson?.SetDrawn(false);
                    _firstPerson.SetDrawn(false);
                    _weaponHandling!.SetDrawn(false);
                }
                var continueAutomaticFire = weapon.Automatic && _weaponTriggerHeld && !_automaticFireStopped &&
                    CanContinueAutomaticFire(weapon) && _weaponAction != "unequip";
                GD.Print($"OPENNV_WEAPON_ACTION_END weapon={weapon.Form} group={_weaponAction}");
                // Normal save actions capture this shared weapon state. A
                // completed animation must not write the campaign every shot.
                CancelWeaponAction();
                if (continueAutomaticFire) RequestWeaponFire();
            }
            else
            {
                var poseSeconds = _weaponActionKeys.SampleSeconds(_weaponActionSeconds, looping);
                _firstPerson.SetAction(_weaponAction, poseSeconds, _weaponActionVariant);
                _thirdPerson?.SetAction(_weaponAction, poseSeconds, _weaponActionVariant);
            }
            Activity.SetWeaponDrawn(_weaponHandling!.Drawn);
        }
        catch (Exception error)
        {
            CancelWeaponAction();
            _weaponActionError = error.Message;
            GD.PushError("OPENNV_WEAPON_ACTION_UNBOUND " + error.Message);
        }
    }

    private void CancelWeaponAction()
    {
        _incrementalReload = null;
        _weaponActionReloadMaterialized = false;
        _weaponAction = null;
        _weaponActionClip = null;
        _weaponActionKeys = null;
        _weaponActionSeconds = 0;
        _weaponActionHitCount = 0;
        _weaponActionVariant = null;
        _weaponActionShotsAtStart = _shotsFired;
        _firstPerson?.SetAction(null, 0);
        _thirdPerson?.SetAction(null, 0);
    }

    internal void BindWeaponSoundOwner(Func<NativeOwnedAnimationSoundPlayer> owner)
    {
        ArgumentNullException.ThrowIfNull(owner);
        if (_weaponSounds is not null) throw new InvalidOperationException("Active weapon audio cannot change its campaign owner.");
        _weaponSoundOwner = owner;
        _muzzleOwner = 0;
    }

    private void EnsureWeaponSounds() => _weaponSounds ??= (_weaponSoundOwner ??
        throw new NotSupportedException("Player weapon audio has no campaign sound-history owner."))();
}
