using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.World.Cells;

/// <summary>Special blows out of aiming, the sounds of aiming, and what is said when there is nothing to aim with.</summary>
internal partial class RuntimeNativePlayer
{
    private readonly FalloutSoundRandomState _vatsSoundRandom = new((ulong)Random.Shared.NextInt64());

    private IReadOnlyList<FalloutVatsMove> VatsMoves(FalloutVatsSession.Target? target)
    {
        if (_firstPerson?.Weapon is not { } weapon || !IsMeleeWeapon(weapon) || _presentationRecords is not { } records || _hitReferences is not { } world || _combatActorValue is not { } value) return [];
        var self = records.RuntimeFormKey(0x14);
        var fists = weapon.AnimationGroup == "h2h";
        var taught = new List<FalloutVatsMoves.Taught>();
        void Know(FalloutPerkPoint point, string group, float share, bool fells = false, double dazes = 0)
        {
            if (fists && world.Perks.Has(point, self, weapon.Form)) taught.Add(new(point, group, share, fells, dazes));
        }
        Know(FalloutPerkPoint.ForwardMove, "attackcustom1power", FalloutMeleeRules.Heavy(records, "forward") * ChargeShare);
        Know(FalloutPerkPoint.BackMove, "attackcustom2power", FalloutMeleeRules.Heavy(records, "back"), fells: true);
        Know(FalloutPerkPoint.LeftMove, "attackcustom4power", FalloutMeleeRules.Heavy(records, "left"), dazes: DustSeconds);
        Know(FalloutPerkPoint.CounterMove, "attackpower", FalloutMeleeRules.Heavy(records, ""));
        var lying = target is not null && _vatsActors.TryGetValue(target.Reference, out var actor) && actor.Combat.KnockedDown;
        var moves = FalloutVatsMoves.Of(records, weapon.Form, fists, value(fists || weapon.WeaponAnimationType == 0 ? 45 : 38), FalloutVatsWeaponCost.Read(records, weapon.Form).BaseCost,
            _presentationInventory!.WeaponModMask(weapon.Form) != 0, lying, taught);
        return [.. moves.Select(move => move with { Cost = FalloutPlayerPerkNumericEffects.ApplyContext(40, move.Cost, _combatPerks?.Invoke() ?? [], VatsPerkCondition) })];
    }

    // The movement of a queued special blow, or nothing when the ordinary one is due.
    private string? AimedMove(FalloutWeaponPresentation weapon)
    {
        if (!VatsBurstActive || _vats?.CurrentAttack?.Move is not { } move) return null;
        _blow = (move.Share, move.Fells, move.Dazes);
        return new[] { move.Group, "attackpower" }.FirstOrDefault(_firstPerson!.CanAct) ?? weapon.AttackGroup;
    }

    private void DeliverMoveEffect(FalloutVatsSession.Attack? attack, FalloutActorHit? hit)
    {
        if (attack?.Move?.Effect is { } effect && hit is { Dead: false }) _hitReferences!.ReceiveSpell?.Invoke(hit.Reference, _presentationRecords!.RuntimeFormKey(0x14), effect);
    }

    internal void VatsSound(string editorId)
    {
        if (!IsInsideTree() || _presentationRecords is not { } records) return;
        try
        {
            var record = FalloutSoundRecordReader.Find(records, editorId);
            var player = NativeOwnedSoundPlayback.CreateMenu(FalloutSoundRecordReader.Read(records, record.FormKey), records, RuntimeLiveContentSource.Current!, _vatsSoundRandom);
            // Heard at its own pace, however slow the world goes.
            player.ProcessMode = ProcessModeEnum.Always;
            AddChild(player);
            player.Finished += player.QueueFree;
            player.Play();
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or KeyNotFoundException or FileNotFoundException)
        {
            Godot.GD.PushWarning($"OPENNV_VATS_SOUND_UNBOUND sound={editorId} reason={error.Message}");
        }
    }

    /// <summary>Says why there is no aiming just now. Nothing has gone wrong then.</summary>
    private void RefuseVats(string? why)
    {
        _vatsLastReason = why ?? "nobody-to-aim-at";
        VatsSound("UIVATSEnterFail");
        if (why is not null) _hitReferences?.SayOfHit?.Invoke(why);
    }

    /// <summary>How whole a limb is, from none to one, or nothing for what has no limbs.</summary>
    private float? VatsLimb(FalloutVatsSession.Target target)
    {
        if (!_vatsActors.ContainsKey(target.Reference) || target.PartActorValue is < 25 or > 31 || _hitReferences is not { } world) return null;
        return Math.Clamp(world.LimbCondition(target.Reference, target.PartActorValue) / 100, 0, 1);
    }

    // Why what is in the hands cannot be aimed, or nothing when it can.
    private string? VatsRefusal()
    {
        if (_firstPerson?.Weapon is not { } weapon) return "You have nothing to aim with.";
        if (weapon.IsMine || weapon.IsNonDischargeAction) return "What you hold cannot be aimed at anybody.";
        if (IsMeleeWeapon(weapon)) return null;
        if (weapon.IsThrownWeapon) return (_presentationInventory!.Item(weapon.Form)?.Count ?? 0) > 0 ? null : "There are none left to throw.";
        if (weapon.HasAmmunitionSource && _weaponHandling!.Ammunition(weapon) is null) return FalloutGameSettingStrings.Read(_presentationRecords!, "sVATSMessageNoAmmo");
        try
        {
            FalloutWeaponShot.Read(_presentationRecords!, weapon.Form, _weaponHandling!.Ammunition(weapon), weapon.HasAmmunitionSource).RequireRuntimeAttackOwner();
            return null;
        }
        catch (NotSupportedException error)
        {
            Godot.GD.PushWarning($"OPENNV_VATS_WEAPON_REFUSED weapon={weapon.Form} {error.Message}");
            return "What you hold cannot be aimed at anybody.";
        }
    }
}
