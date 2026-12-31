using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    private long _meleeAttacks;

    private static bool IsMeleeWeapon(FalloutWeaponPresentation weapon)
        => weapon.IsMeleeWeapon;

    // The blow under way: what it makes of the damage, and what else it does to whoever it meets.
    private (float Share, bool Fells, double Dazes) _blow = (1, false, 0);
    private double _heavyHeld = -1, _guard = -1, _guardHit = -1;
    /// <summary>The time that dust in the eyes lasts, and what the praetorians' charge adds. Both are our own.</summary>
    private const double DustSeconds = 3;
    private const float ChargeShare = 1.5f;

    /// <summary>Holding the aim with a blade or bare hands wards off blows.</summary>
    internal bool Guarding => _aiming && _weaponHandling is { Drawn: true } && _firstPerson?.Weapon is { IsMeleeWeapon: true, WeaponAnimationType: 0 or 1 or 2 } && _weaponAction is null && !VatsExecuting && !VatsMenuActive;

    // A short press strikes on letting go; one held strikes hard.
    private bool HoldsBlow(FalloutWeaponPresentation weapon) => weapon.IsMeleeWeapon && !weapon.Automatic && !VatsExecuting && _firstPerson!.CanAct("attackpower");

    private void AdvanceMelee(double delta)
    {
        if (_heavyHeld >= 0 && _firstPerson?.Weapon is { } weapon && (_heavyHeld += delta) >= _presentationRecords!.NumericSettings.Float("fPowerAttackDelay"))
        {
            _heavyHeld = -1;
            if (_weaponAction is null && HoldsBlow(weapon)) RequestMeleeWeaponFire(weapon, heavy: true);
        }
        if (!Guarding)
        {
            if (_guard >= 0 && _weaponAction is null)
            {
                _firstPerson?.SetAction(null, 0);
                _thirdPerson?.SetAction(null, 0);
            }
            _guard = _guardHit = -1;
            return;
        }
        _guard = Math.Max(0, _guard) + delta;
        if (_guardHit >= 0) _guardHit += delta;
        var clip = GuardClip(_guardHit >= 0);
        if (_guardHit >= 0 && _guardHit * clip.Sequence.Frequency >= clip.Sequence.StopTime - clip.Sequence.StartTime)
        {
            _guardHit = -1;
            clip = GuardClip(false);
        }
        var struck = _guardHit >= 0;
        var length = (clip.Sequence.StopTime - clip.Sequence.StartTime) / clip.Sequence.Frequency;
        var name = struck ? "blockhit" : "blockidle";
        var at = struck ? _guardHit : length > 0 ? _guard % length : 0;
        _firstPerson!.SetAction(name, at);
        _thirdPerson?.SetAction(name, at);
    }

    private OpenNV.Runtime.Formats.Gamebryo.RuntimeNativeNifAnimation GuardClip(bool struck) => _firstPerson!.PrepareAction(struck ? "blockhit" : "blockidle");

    /// <summary>How much of a blow gets through to the player.</summary>
    internal float Ward(Vector3 from)
    {
        if (!Guarding) return 1;
        var toward = from - GlobalPosition;
        toward.Y = 0;
        if (!toward.IsZeroApprox() && (-GlobalBasis.Z).Normalized().Dot(toward.Normalized()) < .3f) return 1;
        var barehanded = _firstPerson!.Weapon!.AnimationGroup == "h2h";
        _guardHit = 0;
        var warded = FalloutMeleeRules.Warded(_presentationRecords!, _combatActorValue!(barehanded ? 45 : 38), barehanded);
        GD.Print($"OPENNV_PLAYER_BLOCK warded={warded:0.00}");
        return 1 - warded;
    }

    // The movement of a heavy blow and what it does. Four of them are taught by people in New Vegas and work with bare hands.
    private string HeavyBlow(FalloutWeaponPresentation weapon)
    {
        var way = Velocity * GlobalBasis;
        var direction = FalloutMeleeRules.Direction(way.X, -way.Z);
        var perks = _hitReferences?.Perks;
        var self = _presentationRecords!.RuntimeFormKey(0x14);
        _blow = (FalloutMeleeRules.Heavy(_presentationRecords!, direction), false, 0);
        bool Taught(FalloutPerkPoint point) => weapon.AnimationGroup == "h2h" && perks?.Has(point, self, weapon.Form) == true;
        string? move = null;
        if (direction == "forward" && Running && Taught(FalloutPerkPoint.ForwardMove))
        {
            move = "attackcustom1power";
            _blow.Share *= ChargeShare;
        }
        else if (direction == "back" && Taught(FalloutPerkPoint.BackMove))
        {
            move = "attackcustom2power";
            _blow.Fells = true;
        }
        else if (direction == "left" && Taught(FalloutPerkPoint.LeftMove))
        {
            move = "attackcustom4power";
            _blow.Dazes = DustSeconds;
        }
        else if (direction == "right" && Taught(FalloutPerkPoint.RightMove))
        {
            move = "attackcustom5power";
            _blow.Dazes = DustSeconds;
        }
        foreach (var group in new[] { move, "attack" + direction + "power", "attackpower" }) if (group is not null && _firstPerson!.CanAct(group)) return group;
        return weapon.AttackGroup;
    }

    private void RequestMeleeWeaponFire(FalloutWeaponPresentation weapon, bool heavy = false)
    {
        if (!_weaponHandling!.Drawn || !_weaponHandling.CanUse(weapon)) return;
        if (weapon.Automatic && (!float.IsFinite(weapon.AttackShotsPerSecond) || weapon.AttackShotsPerSecond <= 0))
            throw new NotSupportedException("Automatic melee weapon has no valid source attack-shot rate.");
        if (!float.IsFinite(weapon.AttackMultiplier) || weapon.AttackMultiplier <= 0)
            throw new InvalidDataException("WEAP attack multiplier is invalid.");

        var fields = _presentationRecords!.GetEffective(weapon.Form).ReadSubrecords().ToArray();
        var itemData = fields.Single(field => field.Signature == "DATA").Data.Span;
        if (itemData.Length != 15) throw new NotSupportedException("Melee WEAP DATA extent is unbound.");
        var baseDamage = BinaryPrimitives.ReadInt16LittleEndian(itemData[12..]);
        if (baseDamage < 0) throw new InvalidDataException("Melee WEAP damage is negative.");
        _ = (_damage ?? throw new InvalidOperationException("Player damage owner is absent.")).Resolve(weapon.Form, baseDamage) with { Aimed = VatsBurstActive };

        // Admit every actual paired-view candidate before the shared action
        // owner selects its one retained variant. A singular PrepareAction
        // cannot preflight a legitimate multi-variant melee source group.
        var group = weapon.AttackGroup;
        _blow = (1, false, 0);
        if (AimedMove(weapon) is { } aimedMove) group = aimedMove;
        else if (heavy) group = HeavyBlow(weapon);
        // Straight out of warding off a blow, for those whom the scribes taught.
        else if (_guardHit >= 0 && weapon.AnimationGroup == "h2h" && _hitReferences?.Perks.Has(FalloutPerkPoint.CounterMove, _presentationRecords.RuntimeFormKey(0x14), weapon.Form) == true &&
            _firstPerson!.CanAct("attackpower"))
        {
            group = "attackpower";
            _blow = (FalloutMeleeRules.Heavy(_presentationRecords, ""), false, 0);
        }
        _ = PrepareAttackVariants(weapon, group);
        _shot = null;
        _firePreparationError = null;
        RequestWeaponAction(group);
    }

    private bool CanContinueAutomaticFire(FalloutWeaponPresentation weapon)
        => IsMeleeWeapon(weapon) ? _weaponHandling?.Drawn == true && _weaponHandling.CanUse(weapon) : _weaponHandling?.CanFire(weapon) == true;

    private void PublishPendingMeleeStrike(FalloutWeaponPresentation weapon)
    {
        var fields = _presentationRecords!.GetEffective(weapon.Form).ReadSubrecords().ToArray();
        var dnam = fields.Single(field => field.Signature == "DNAM").Data.Span;
        var itemData = fields.Single(field => field.Signature == "DATA").Data.Span;
        if (dnam.Length < 12 || itemData.Length != 15) throw new NotSupportedException("Melee WEAP layout is unbound.");
        var objectReach = weapon.WeaponAnimationType switch
        {
            0 => "fObjectHitH2HReach",
            1 => "fObjectHitOneHandReach",
            2 => "fObjectHitTwoHandReach",
            _ => "fObjectHitWeaponReach"
        };
        var range = FalloutGameSettingFloats.Read(_presentationRecords, objectReach) * UnitsToMeters;
        if (!float.IsFinite(range) || range <= 0) throw new InvalidDataException("Melee source reach is invalid.");

        Transform3D aim;
        if (_xr is { } xr)
        {
            if (!xr.RightAim.GetHasTrackingData()) return;
            aim = xr.RightAim.GlobalTransform;
        }
        // PublishThirdPersonCamera has already published the player-eye frame
        // used by world audio this tick. Camera pullback must never move the
        // attack origin backwards or consume the weapon's physical reach.
        else aim = _sourceAudioFramePublished ? _sourceFirstPersonAudioFrame :
            throw new InvalidOperationException("Melee has no published player-eye frame.");
        MakeNoise(null);
        var origin = aim.Origin;
        var direction = -aim.Basis.Z.Normalized();
        var end = origin + direction * range;
        if (!origin.IsFinite() || !direction.IsFinite() || direction.LengthSquared() < .99f || !end.IsFinite())
            throw new InvalidDataException("Melee attack transform is invalid.");
        // An aimed blow lands on whoever it was meant for, or on nobody.
        var aimedShot = CaptureVatsShotOwner();
        var aimed = aimedShot?.Attack;
        var selectedActor = aimed is null ? SelectPlayerMeleeActor(weapon, aim) : AimedContact(aimed, weapon);
        using var collision = selectedActor is null && aimed is null ? CastShotRay(origin, end) : new Godot.Collections.Dictionary();
        var collider = collision.TryGetValue("collider", out var value) ? value.AsGodotObject() as Node : null;
        var point = collision.TryGetValue("position", out var position) ? position.AsVector3() : end;
        var normal = collision.TryGetValue("normal", out var colNorm) ? colNorm.AsVector3() : -direction;

        if (selectedActor is { } selected)
        {
            collider = selected.Collider;
            point = selected.Point;
            normal = selected.Normal;
        }

        var reference = ShotReference(collider);
        var hitReference = HitReference(collider);
        var impactBytes = fields.SingleOrDefault(field => field.Signature == "INAM").Data;
        FalloutActorHit? hit = null;
        _damageError = null;
        try
        {
            if (collider is not null && RuntimeNativeDestructible.Find(collider) is { } destructible)
            {
                var baseDamage = BinaryPrimitives.ReadInt16LittleEndian(itemData[12..]);
                destructible.Hit(_damage!.Resolve(weapon.Form, baseDamage).Amount * _blow.Share, _presentationRecords.RuntimeFormKey(0x14));
            }
            if (collider is not null && RuntimeNativeActorCombat.Find(collider) is { } combat)
            {
                var baseDamage = BinaryPrimitives.ReadInt16LittleEndian(itemData[12..]);
                var damage = (_damage ?? throw new InvalidOperationException("Player damage owner is absent."))
                    .Resolve(weapon.Form, baseDamage) with
                { Aimed = aimed is not null };
                if (aimed is not null && weapon.Automatic) damage = damage with { Amount = damage.Amount * _presentationRecords.NumericSettings.Float("fVATSAutomaticMeleeDamageMult") };
                damage = damage with { Amount = damage.Amount * _blow.Share * combat.Ward(GlobalPosition) };
                hit = combat.Hit(collider, damage, _presentationRecords.RuntimeFormKey(0x14),
                    _combatLevel!(), _combatGlobals!, weapon.OnHitBehavior, _weaponHandling!.NextShotRandomUnit,
                    hitWeapon: weapon.Form);
                combat.ReceiveMeleeKnockback(GlobalPosition, damage.Amount);
                if (_blow.Fells || _blow.Dazes > 0) combat.Overpower(_blow.Fells, _blow.Dazes);
            }
            else if (collider is not null)
                MarkWeaponHit(hitReference, _presentationRecords.RuntimeFormKey(0x14), weapon.Form, FalloutReferenceHitKind.Melee);
        }
        catch (Exception error)
        {
            _damageError = error.Message;
            throw;
        }
        DeliverMoveEffect(aimed, hit);
        RecordVatsImpact(aimedShot, hit);
        PublishVatsShot();
        _weaponHandling!.ApplyMeleeConditionWear(weapon, _presentationRecords!, PerkValue(FalloutPerkPoint.ItemWear, 1, weapon.Form));
        FalloutImpact? impact = null;
        if (collider is not null && !impactBytes.IsEmpty)
        {
            TryShotEffect("melee-impact", () =>
            {
                if (impactBytes.Length != 4) throw new InvalidDataException("Melee WEAP impact-set extent is invalid.");
                var set = _presentationRecords.GetEffective(weapon.Form).Plugin.AdjustOptionalFormId(
                    BinaryPrimitives.ReadUInt32LittleEndian(impactBytes.Span));
                if (set is null) return;
                var material = hit is { } actorHit
                    ? checked((int)actorHit.ImpactMaterial)
                    : collision.ContainsKey("collider") ? ShotMaterial(collision) : 6;
                impact = FalloutImpact.Resolve(_presentationRecords, set.Value, material);
                if (impact is not { } source) return;
                EnsureWeaponSounds();
                _shotEffects ??= new(_presentationRecords, RuntimeLiveContentSource.Current!, UnitsToMeters, this, CollisionMask, _weaponSounds);
                if (!_shotEffects.IsInsideTree()) AddChild(_shotEffects);
                _shotEffects.Impact(source, point, normal, direction);
            });
        }
        var ordinal = ++_meleeAttacks;
        _lastShot = new
        {
            ordinal,
            kind = "source-melee-Hit",
            weapon = weapon.Form.ToString(),
            reference,
            part = hit?.Part,
            point = new[] { point.X, point.Y, point.Z },
            distanceMeters = origin.DistanceTo(point),
            hit = hit is not null,
            damage = hit?.HealthDamage,
            limbDamage = hit?.LimbDamage,
            healthBefore = hit?.HealthBefore,
            healthAfter = hit?.HealthAfter,
            impact = impact?.Form.ToString(),
            impactError = _shotEffectErrors.GetValueOrDefault("melee-impact"),
            unbound = "attack-specific-audio"
        };
        GD.Print($"OPENNV_WEAPON_MELEE weapon={weapon.Form} reference={reference} part={hit?.Part} damage={hit?.HealthDamage}");
    }
}
